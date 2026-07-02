from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from .models import (
    Session, Badge, PlanMemorisation,
    StatutSession, KhattmaEleve, Tasbih
)
# ✅ Recitation vient de apps.recitation
from apps.recitation.models import Recitation

Utilisateur = get_user_model()


class SessionListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # ✅ ENSEIGNANT — يرى طلاب محضرته فقط
        if user.role == 'ENSEIGNANT':
            from apps.mahdara.models import MahdaraEnseignant, MahdaraEleve

            mahdara_lien = MahdaraEnseignant.objects.filter(
                enseignant=user, actif=True
            ).first()

            if not mahdara_lien:
                return Response([])

            eleves_mahdara = MahdaraEleve.objects.filter(
                mahdara=mahdara_lien.mahdara
            ).select_related('eleve')

            data = []
            for me in eleves_mahdara:
                eleve    = me.eleve
                sessions = Session.objects.filter(eleve=eleve)
                last     = sessions.order_by('-date').first()
                data.append({
                    'eleve_id':  eleve.id,
                    'eleve':     eleve.nom_complet,
                    'telephone': eleve.telephone,
                    'sourate':   last.sourate if last else '',
                    'statut':    last.statut  if last else '',
                    'sessions':  sessions.count(),
                    'memorises': sessions.filter(statut='MEMORISE').count(),
                })
            return Response(data)

        # ✅ ELEVE — يرى جلساته + إحصائياته (مُصلَح)
        elif user.role == 'ELEVE':
            from apps.mahdara.models import MahdaraEleve

            sessions  = Session.objects.filter(eleve=user).order_by('-date')
            memorises = sessions.filter(statut='MEMORISE').count()

            # متوسط الدرجة من التسميعات
            recitations = Recitation.objects.filter(eleve=user)
            score_moyen = 0
            if recitations.exists():
                score_moyen = sum(r.score_ia for r in recitations) / recitations.count()

            # الحزب الحالي = عدد الأحزاب المحفوظة كمؤشّر
            hizb_actuel = memorises

            return Response({
                'total_sessions': sessions.count(),
                'memorises':      memorises,
                'hizb_actuel':    hizb_actuel,
                'score_moyen':    round(score_moyen, 1),
                'sessions': [{
                    'id':       s.id,
                    'sourate':  s.sourate,
                    'hizb':     s.hizb,
                    'statut':   s.statut,
                    'date':     str(s.date.date()),
                    'score':    (s.recitations.last().score_ia
                                 if s.recitations.exists() else 0),
                    'score_ia': (s.recitations.last().score_ia
                                 if s.recitations.exists() else 0),
                } for s in sessions],
            })

        # ✅ PARENT — يرى جلسات أبنائه
        elif user.role == 'PARENT':
            from apps.finances.models import Paiement
            eleves_ids = Paiement.objects.filter(
                parent=user
            ).values_list('eleve_id', flat=True).distinct()
            sessions = Session.objects.filter(eleve__in=eleves_ids)

        # GERANT — يرى الكل
        else:
            sessions = Session.objects.all()

        data = [{
            'id':      s.id,
            'eleve':   s.eleve.nom_complet,
            'sourate': s.sourate,
            'hizb':    s.hizb,
            'statut':  s.statut,
            'date':    str(s.date),
            'score_ia': s.recitations.last().score_ia
                        if s.recitations.exists() else 0,
        } for s in sessions]
        return Response(data)

    def post(self, request):
        data     = request.data
        eleve_id = data.get('eleve_id')
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        session = Session.objects.create(
            enseignant    = request.user,
            eleve         = eleve,
            sourate       = data.get('sourate', ''),
            hizb          = data.get('hizb', ''),
            duree_minutes = data.get('duree_minutes', 0),
            commentaire   = data.get('commentaire', ''),
            statut        = data.get('statut', StatutSession.EN_COURS),
        )
        return Response({
            'id':      session.id,
            'eleve':   eleve.nom_complet,
            'sourate': session.sourate,
            'statut':  session.statut,
            'message': 'Session enregistrée avec succès !',
        }, status=201)


class ProgressionEleveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, eleve_id):
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        sessions    = Session.objects.filter(eleve=eleve)
        memorises   = sessions.filter(statut='MEMORISE').count()
        en_cours    = sessions.filter(statut='EN_COURS').count()
        badges      = Badge.objects.filter(eleve=eleve)
        recitations = Recitation.objects.filter(eleve=eleve)

        score_moyen = 0
        if recitations.exists():
            score_moyen = (
                sum(r.score_ia for r in recitations) /
                recitations.count()
            )

        return Response({
            'eleve':           eleve.nom_complet,
            'total_sessions':  sessions.count(),
            'memorises':       memorises,
            'en_cours':        en_cours,
            'score_moyen_ia':  round(score_moyen, 2),
            'badges': [{
                'type':        b.type_badge,
                'description': b.description
            } for b in badges],
            'sessions': [{
                'sourate': s.sourate,
                'hizb':    s.hizb,
                'statut':  s.statut,
                'date':    str(s.date),
            } for s in sessions[:10]],
        })


class ClassementMahdaraView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.mahdara.models import MahdaraEleve

        user = request.user

        ma_mahdara = None
        if user.role == 'ELEVE':
            me = MahdaraEleve.objects.filter(
                eleve=user
            ).select_related('mahdara').first()
            if me:
                ma_mahdara = me.mahdara

        liens_eleves = MahdaraEleve.objects.filter(
            actif=True
        ).select_related('eleve', 'mahdara')

        classement = []
        vus = set()

        for me in liens_eleves:
            eleve = me.eleve
            if not eleve or eleve.id in vus:
                continue
            if not me.mahdara:
                continue
            vus.add(eleve.id)

            sessions = Session.objects.filter(
                eleve=eleve, statut='MEMORISE'
            )
            recitations = Recitation.objects.filter(eleve=eleve)
            score = 0
            if recitations.exists():
                score = sum(r.score_ia for r in recitations) / recitations.count()

            classement.append({
                'eleve_id':    eleve.id,
                'nom':         eleve.nom_complet,
                'mahdara':     me.mahdara.nom,
                'memorises':   sessions.count(),
                'score':       round(score, 1),
                'score_moyen': round(score, 1),
                'badges':      Badge.objects.filter(eleve=eleve).count(),
            })

        classement.sort(
            key=lambda x: (x['memorises'], x['score']),
            reverse=True
        )

        for i, item in enumerate(classement):
            item['rang'] = i + 1

        mon_rang       = None
        mon_classement = None
        if user.role == 'ELEVE':
            for item in classement:
                if item['eleve_id'] == user.id:
                    mon_rang       = item['rang']
                    mon_classement = item
                    break

        return Response({
            'classement':     classement,
            'results':        classement,
            'mon_rang':       mon_rang,
            'mon_classement': mon_classement,
            'total_eleves':   len(classement),
            'ma_mahdara':     ma_mahdara.nom if ma_mahdara else None,
        })


class ProgressionParentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'PARENT':
            return Response(
                {'error': 'Réservé aux parents'}, status=403
            )

        from apps.finances.models import Paiement
        eleves_ids = Paiement.objects.filter(
            parent=request.user
        ).values_list('eleve_id', flat=True).distinct()

        eleves = Utilisateur.objects.filter(
            id__in=eleves_ids, role='ELEVE'
        )

        data = []
        for eleve in eleves:
            sessions   = Session.objects.filter(eleve=eleve)
            memorises  = sessions.filter(statut='MEMORISE').count()
            total_hizb = 60
            pourcentage = round(memorises / total_hizb * 100, 1)
            derniere   = sessions.order_by('-date').first()
            khattmat   = KhattmaEleve.objects.filter(eleve=eleve)

            data.append({
                'eleve_id':          eleve.id,
                'eleve':             eleve.nom_complet,
                'telephone':         eleve.telephone,
                'hizb_memorises':    memorises,
                'pourcentage_coran': pourcentage,
                'barre_progression': (
                    '█' * int(pourcentage / 10) +
                    '░' * (10 - int(pourcentage / 10))
                ),
                'derniere_session': {
                    'sourate': derniere.sourate if derniere else '-',
                    'date':    str(derniere.date) if derniere else '-',
                    'statut':  derniere.statut if derniere else '-',
                } if derniere else None,
                'nb_khattmat': khattmat.filter(
                    complete=True
                ).count(),
                'sessions_vocales': Recitation.objects.filter(
                    eleve=eleve
                ).count(),
            })

        return Response({
            'parent':  request.user.nom_complet,
            'enfants': data,
        })


class KhattmaView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, eleve_id):
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response(
                {'error': 'Élève introuvable'}, status=404
            )

        khattmat    = KhattmaEleve.objects.filter(eleve=eleve)
        recitations = Recitation.objects.filter(eleve=eleve)

        return Response({
            'eleve':            eleve.nom_complet,
            'nb_khattmat':      khattmat.filter(complete=True).count(),
            'sessions_vocales': recitations.count(),
            'khattmat': [{
                'numero':    k.numero_khattma,
                'complete':  k.complete,
                'date_debut': str(k.date_debut),
                'date_fin':   str(k.date_fin) if k.date_fin else '-',
                'nb_sessions_vocales': k.nb_sessions_vocales,
            } for k in khattmat],
        })


class PresenceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import Presence
        from django.contrib.auth import get_user_model
        Utilisateur = get_user_model()

        eleve_id = request.data.get('eleve_id')
        present  = request.data.get('present', True)

        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        from django.utils import timezone
        p, _ = Presence.objects.update_or_create(
            eleve=eleve,
            date=timezone.now().date(),
            defaults={
                'present':    present,
                'enseignant': request.user,
            }
        )
        return Response({
            'message': 'Présence enregistrée',
            'present': present,
        })


class RemarqueView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import RemarqueEnseignant
        from django.contrib.auth import get_user_model
        Utilisateur = get_user_model()

        eleve_id = request.data.get('eleve_id')
        contenu  = request.data.get('contenu', '')
        type_r   = request.data.get('type', 'NEUTRE')

        if not contenu:
            return Response({'error': 'contenu requis'}, status=400)

        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        r = RemarqueEnseignant.objects.create(
            eleve=eleve,
            enseignant=request.user,
            contenu=contenu,
            type_remarque=type_r,
        )
        return Response({
            'message': 'Remarque ajoutée',
            'id':      r.id,
        }, status=201)


class SessionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role == 'ENSEIGNANT':
            from apps.mahdara.models import MahdaraEnseignant, MahdaraEleve

            mahdara_lien = MahdaraEnseignant.objects.filter(
                enseignant=user, actif=True
            ).first()

            if not mahdara_lien:
                return Response([])

            eleves_mahdara = MahdaraEleve.objects.filter(
                mahdara=mahdara_lien.mahdara
            ).select_related('eleve')

            data = []
            for me in eleves_mahdara:
                eleve = me.eleve
                from apps.memorisation.models import Session
                sessions = Session.objects.filter(eleve=eleve)
                last = sessions.order_by('-date').first()
                data.append({
                    'eleve_id':  eleve.id,
                    'eleve':     eleve.nom_complet,
                    'telephone': eleve.telephone,
                    'sourate':   last.sourate if last else '',
                    'statut':    last.statut if last else '',
                    'sessions':  sessions.count(),
                    'memorises': sessions.filter(statut='MEMORISE').count(),
                })
            return Response(data)

        elif user.role == 'ELEVE':
            from apps.memorisation.models import Session
            sessions = Session.objects.filter(eleve=user)
            return Response([{
                'sourate': s.sourate,
                'statut':  s.statut,
                'date':    str(s.date.date()),
            } for s in sessions])

        return Response([])


class NotifierPresenceView(APIView):
    """
    POST /api/memorisation/presence/notifier/
    المعلم يُشعر والد الطالب بالحضور أو الغياب
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        eleve_id  = request.data.get('eleve_id')
        present   = request.data.get('present', True)
        eleve_nom = request.data.get('eleve_nom', '')

        if not eleve_id:
            return Response({'error': 'eleve_id requis'}, status=400)

        from apps.users.models import LienParentEleve
        from apps.notifications.views import creer_notification
        from apps.notifications.models import TypeNotif

        liens = LienParentEleve.objects.filter(
            eleve_id=eleve_id, actif=True
        ).select_related('parent')

        nb_notifies = 0
        for lien in liens:
            creer_notification(
                destinataire=lien.parent,
                type_notif=TypeNotif.ABSENCE if not present
                           else TypeNotif.PROGRESSION,
                titre=(
                    f"✅ حضور {eleve_nom}"
                    if present else
                    f"❌ غياب {eleve_nom}"
                ),
                message=(
                    f"سجّل المعلم {request.user.nom_complet} "
                    f"{'حضور' if present else 'غياب'} "
                    f"ابنك {eleve_nom} اليوم."
                ),
                data_extra={
                    'eleve_id': eleve_id,
                    'present':  present,
                }
            )
            nb_notifies += 1

        return Response({
            'message':      'تم إرسال الإشعار',
            'nb_notifies':  nb_notifies,
        })

class RevisionsAujourdhuiView(APIView):
    """
    GET /api/memorisation/revisions/
    السور المستحقّة للمراجعة اليوم (حسب SM-2)
    """
    permission_classes = [IsAuthenticated]
 
    def get(self, request):
        from django.utils import timezone
        from apps.recitation.models import Recitation
 
        user = request.user
        if user.role != 'ELEVE':
            return Response({'revisions': [], 'total': 0})
 
        plan = PlanMemorisation.objects.filter(eleve=user).first()
        aujourdhui = timezone.now().date()
 
        # ✅ هل حان موعد المراجعة؟
        revision_due = (
            plan is not None and
            plan.prochain_rappel is not None and
            plan.prochain_rappel <= aujourdhui
        )
 
        # السور التي حفظها الطالب (MEMORISE) — مرشّحة للمراجعة
        sessions = Session.objects.filter(
            eleve=user, statut='MEMORISE'
        ).order_by('-date')
 
        # تجميع حسب السورة (آخر تسميع لكل سورة)
        sourates_vues = {}
        for s in sessions:
            if s.sourate not in sourates_vues:
                derniere_recit = Recitation.objects.filter(
                    eleve=user, session__sourate=s.sourate
                ).order_by('-date_heure').first()
                sourates_vues[s.sourate] = {
                    'sourate':       s.sourate,
                    'date_memorise': str(s.date.date()) if hasattr(s.date, 'date') else str(s.date),
                    'score':         round(derniere_recit.score_ia, 1) if derniere_recit else 0,
                }
 
        revisions = list(sourates_vues.values())
 
        return Response({
            'revision_due':    revision_due,
            'prochain_rappel': str(plan.prochain_rappel) if plan and plan.prochain_rappel else None,
            'jours_restants':  (plan.prochain_rappel - aujourdhui).days if plan and plan.prochain_rappel else None,
            'intervalle':      plan.intervalle if plan else 0,
            'repetitions':     plan.repetitions if plan else 0,
            'revisions':       revisions,
            'total':           len(revisions),
        })
 
