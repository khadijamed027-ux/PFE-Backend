from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from django.db.models import Q
from .models import Conversation, Message
from apps.notifications.views import creer_notification
from apps.notifications.models import TypeNotif

Utilisateur = get_user_model()


class ConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        conversations = Conversation.objects.filter(
            Q(participant1=user) | Q(participant2=user)
        ).select_related('participant1', 'participant2', 'eleve') \
         .order_by('-derniere_activite')

        data = []
        for conv in conversations:
            autre = conv.participant2 if conv.participant1 == user else conv.participant1
            dernier_msg = conv.messages.last()
            non_lus = conv.messages.filter(lu=False).exclude(expediteur=user).count()

            titre = autre.nom_complet
            if conv.eleve:
                titre = f"{autre.nom_complet} — بخصوص {conv.eleve.nom_complet}"

            data.append({
                'id':              conv.id,
                'avec':            titre,
                'avec_nom':        autre.nom_complet,
                'eleve_nom':       conv.eleve.nom_complet if conv.eleve else '',
                'eleve_id':        conv.eleve.id if conv.eleve else None,
                'role_avec':       autre.role,
                'dernier_message': dernier_msg.contenu if dernier_msg else '',
                'date':            str(dernier_msg.date_envoi) if dernier_msg else '',
                'non_lus':         non_lus,
            })
        return Response(data)


class EnvoyerMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        conversation_id = request.data.get('conversation')
        destinataire_id = request.data.get('destinataire_id')
        eleve_id        = request.data.get('eleve_id')
        contenu         = request.data.get('contenu', '').strip()
        session_ref     = request.data.get('session_ref')

        if not contenu:
            return Response({'error': 'contenu requis'}, status=400)

        conv = None

        if conversation_id:
            try:
                conv = Conversation.objects.get(pk=conversation_id)
            except Conversation.DoesNotExist:
                return Response({'error': 'Conversation introuvable'}, status=404)
            destinataire = (
                conv.participant2
                if conv.participant1 == request.user
                else conv.participant1
            )

        elif destinataire_id:
            try:
                destinataire = Utilisateur.objects.get(pk=destinataire_id)
            except Utilisateur.DoesNotExist:
                return Response({'error': 'Destinataire introuvable'}, status=404)
            conv = Conversation.objects.filter(
                Q(participant1=request.user, participant2=destinataire) |
                Q(participant1=destinataire, participant2=request.user),
                eleve_id=eleve_id,
            ).first()
            if not conv:
                conv = Conversation.objects.create(
                    participant1=request.user,
                    participant2=destinataire,
                    eleve_id=eleve_id,
                )
        else:
            return Response(
                {'error': 'conversation ou destinataire_id requis'},
                status=400
            )

        message = Message.objects.create(
            conversation=conv,
            expediteur=request.user,
            contenu=contenu,
            session_ref=session_ref,
        )

        from django.utils import timezone
        conv.derniere_activite = timezone.now()
        conv.save(update_fields=['derniere_activite'])

        creer_notification(
            destinataire=destinataire,
            type_notif=TypeNotif.MESSAGE,
            titre=f'💬 رسالة من {request.user.nom_complet}',
            message=contenu[:100],
            data_extra={
                'conversation_id': conv.id,
                'expediteur_id':   request.user.id,
            }
        )

        return Response({
            'id':           message.id,
            'contenu':      message.contenu,
            'expediteur':   request.user.nom_complet,
            'destinataire': destinataire.nom_complet,
            'date':         str(message.date_envoi),
            'message':      'Message envoyé avec succès !',
        }, status=201)


class MessagesConversationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conv_id):
        try:
            conv = Conversation.objects.get(pk=conv_id)
        except Conversation.DoesNotExist:
            return Response({'error': 'Conversation introuvable'}, status=404)

        conv.messages.filter(lu=False).exclude(
            expediteur=request.user
        ).update(lu=True)

        messages = conv.messages.all().order_by('date_envoi')
        data = [{
            'id':          m.id,
            'contenu':     m.contenu,
            'expediteur':  m.expediteur.nom_complet,
            'is_mine':     m.expediteur_id == request.user.id,
            'date':        str(m.date_envoi),
            'lu':          m.lu,
            'session_ref': m.session_ref,
        } for m in messages]

        return Response({
            'conversation_id': conv_id,
            'eleve_nom':       conv.eleve.nom_complet if conv.eleve else '',
            'messages':        data,
            'total':           len(data),
        })


class EnvoyerMessageWaliView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        eleve_id = request.data.get('eleve_id')
        contenu  = request.data.get('contenu', '').strip()

        if not eleve_id:
            return Response({'error': 'eleve_id requis'}, status=400)
        if not contenu:
            return Response({'error': 'contenu requis'}, status=400)

        from apps.users.models import LienParentEleve

        wali_lien = LienParentEleve.objects.filter(
            eleve_id=eleve_id, actif=True
        ).select_related('parent').first()

        if not wali_lien:
            return Response({'error': 'لا يوجد وليّ أمر لهذا الطالب'}, status=404)

        destinataire = wali_lien.parent

        conv = Conversation.objects.filter(
            Q(participant1=request.user, participant2=destinataire) |
            Q(participant1=destinataire, participant2=request.user),
            eleve_id=eleve_id,
        ).first()

        if not conv:
            conv = Conversation.objects.create(
                participant1=request.user,
                participant2=destinataire,
                eleve_id=eleve_id,
            )

        message = Message.objects.create(
            conversation=conv,
            expediteur=request.user,
            contenu=contenu,
        )

        from django.utils import timezone
        conv.derniere_activite = timezone.now()
        conv.save(update_fields=['derniere_activite'])

        creer_notification(
            destinataire=destinataire,
            type_notif=TypeNotif.MESSAGE,
            titre=f'💬 رسالة من {request.user.nom_complet}',
            message=contenu[:100],
            data_extra={'conversation_id': conv.id}
        )

        return Response({
            'message':         'تم إرسال الرسالة ✅',
            'conversation_id': conv.id,
            'destinataire':    destinataire.nom_complet,
            'contenu':         message.contenu,
            'date':            str(message.date_envoi),
        }, status=201)


class ConversationAvecEnseignantView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        eleve_id = request.query_params.get('eleve_id')
        if not eleve_id:
            return Response({'error': 'eleve_id requis'}, status=400)

        from apps.mahdara.models import MahdaraEleve

        me = MahdaraEleve.objects.filter(
            eleve_id=eleve_id
        ).select_related('enseignant', 'eleve').first()

        if not me or not me.enseignant:
            return Response({'error': 'لا يوجد معلم لهذا الطالب بعد'}, status=404)

        enseignant = me.enseignant

        conv = Conversation.objects.filter(
            Q(participant1=request.user, participant2=enseignant) |
            Q(participant1=enseignant, participant2=request.user),
            eleve_id=eleve_id,
        ).first()

        if not conv:
            conv = Conversation.objects.create(
                participant1=request.user,
                participant2=enseignant,
                eleve_id=eleve_id,
            )

        return Response({
            'conversation_id': conv.id,
            'enseignant':      enseignant.nom_complet,
            'avec':            enseignant.nom_complet,
            'eleve_nom':       me.eleve.nom_complet,
        })