from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from django.db.models import Q
from .models import Conversation, Message

Utilisateur = get_user_model()


class ConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        conversations = Conversation.objects.filter(
            Q(participant1=user) | Q(participant2=user)
        ).order_by('-derniere_activite')

        data = []
        for conv in conversations:
            autre = conv.participant2 if conv.participant1 == user else conv.participant1
            dernier_msg = conv.messages.last()
            non_lus = conv.messages.filter(lu=False).exclude(expediteur=user).count()
            data.append({
                'id':             conv.id,
                'avec':           autre.nom_complet,
                'role_avec':      autre.role,
                'dernier_message': dernier_msg.contenu if dernier_msg else '',
                'date':           str(dernier_msg.date_envoi) if dernier_msg else '',
                'non_lus':        non_lus,
            })
        return Response(data)


class EnvoyerMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        destinataire_id = request.data.get('destinataire_id')
        contenu         = request.data.get('contenu')
        session_ref     = request.data.get('session_ref')

        if not destinataire_id or not contenu:
            return Response(
                {'error': 'destinataire_id et contenu sont obligatoires'},
                status=400
            )

        try:
            destinataire = Utilisateur.objects.get(pk=destinataire_id)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Destinataire introuvable'}, status=404)

        # Créer ou récupérer la conversation
        conv = Conversation.objects.filter(
            Q(participant1=request.user, participant2=destinataire) |
            Q(participant1=destinataire, participant2=request.user)
        ).first()

        if not conv:
            conv = Conversation.objects.create(
                participant1=request.user,
                participant2=destinataire
            )

        message = Message.objects.create(
            conversation=conv,
            expediteur=request.user,
            contenu=contenu,
            session_ref=session_ref
        )

        return Response({
            'id':          message.id,
            'contenu':     message.contenu,
            'expediteur':  request.user.nom_complet,
            'destinataire': destinataire.nom_complet,
            'date_envoi':  str(message.date_envoi),
            'message':     'Message envoyé avec succès !',
        }, status=201)


class MessagesConversationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conv_id):
        try:
            conv = Conversation.objects.get(pk=conv_id)
        except Conversation.DoesNotExist:
            return Response({'error': 'Conversation introuvable'}, status=404)

        # Marquer comme lus
        conv.messages.filter(lu=False).exclude(
            expediteur=request.user
        ).update(lu=True)

        messages = conv.messages.all()
        data = [{
            'id':         m.id,
            'contenu':    m.contenu,
            'expediteur': m.expediteur.nom_complet,
            'date':       str(m.date_envoi),
            'lu':         m.lu,
            'session_ref': m.session_ref,
        } for m in messages]

        return Response({
            'conversation_id': conv_id,
            'messages':        data,
            'total':           len(data),
        })