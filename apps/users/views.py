from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from datetime import timedelta
import random
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from .models import Utilisateur, RoleChoices
from .serializers import (
    VerificationOTPSerializer,
    InscriptionSerializer,
    UtilisateurSerializer
)
from apps.users.models import DemandeInscription
from django.conf import settings
from .sms import envoyer_otp_sms

class InscrireView(APIView):
    permission_classes = [permissions.AllowAny]
 
    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)
 
        if serializer.is_valid():
            user, otp = serializer.save()
 
            # ✅ إرسال الرمز عبر SMS (آمن)
            envoyer_otp_sms(user.telephone, otp, lang='ar')
 
            response_data = {
                'message': f'OTP envoyé au {user.telephone}',
                'telephone': user.telephone,
            }
 
            # ✅ يُظهر الرمز فقط إن كان OTP_SHOW_IN_RESPONSE=True
            if getattr(settings, 'OTP_SHOW_IN_RESPONSE', True):
                response_data['otp_dev'] = otp
 
            if user.role == RoleChoices.ELEVE:
                user.actif = False
                user.save()
 
            return Response(response_data, status=201)
 
        return Response(serializer.errors, status=400)
 
class DemanderOTPView(APIView):
    permission_classes = [permissions.AllowAny]
 
    def post(self, request):
 
        telephone = request.data.get('telephone', '').strip()
 
        # Nettoyage numéro
        telephone = telephone.replace('+222', '')
        telephone = telephone.replace(' ', '')
 
        try:
            user = Utilisateur.objects.get(
                telephone=telephone
            )
 
        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Numéro non trouvé'
            }, status=404)
 
        otp = str(random.randint(100000, 999999))
 
        user.otp_code = otp
        user.otp_expiry = timezone.now() + timedelta(minutes=30)
        user.save()
 
        # ✅ إرسال الرمز عبر SMS (آمن — لا يتعطّل الدخول إن فشل)
        envoyer_otp_sms(telephone, otp, lang='ar')
 
        # ✅ الرد: يُظهر الرمز فقط إن كان OTP_SHOW_IN_RESPONSE=True
        reponse = {'message': 'OTP envoyé'}
        if getattr(settings, 'OTP_SHOW_IN_RESPONSE', True):
            reponse['otp_dev'] = otp
 
        return Response(reponse)

class VerifierOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        telephone = request.data.get('telephone', '').strip()
        telephone = telephone.replace('+222', '')
        telephone = telephone.replace(' ', '')

        data = request.data.copy()
        data['telephone'] = telephone

        serializer = VerificationOTPSerializer(data=data)

        if serializer.is_valid():
            user = serializer.validated_data['user']

            if user.role == RoleChoices.ELEVE:
                user.actif = True
                user.save()
            user.actif = True
            user.otp_code = None
            user.save()

            tokens = serializer.get_tokens(user)

            return Response({
                'message': 'Authentification réussie',
                'tokens': tokens,
                'user': {
                    'id': user.id,
                    'nom': user.nom_complet,
                    'telephone': user.telephone,
                    'role': user.role,
                }
            })

        return Response(serializer.errors, status=400)



# ══════════════════════════════════════════════════════
# استبدل class ListeUtilisateursView في apps/users/views.py
# آمن مع Flutter: يحتفظ بكل الحقول القديمة + يضيف الجديدة
# ══════════════════════════════════════════════════════

class ListeUtilisateursView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        role = request.query_params.get('role')

        if role:
            utilisateurs = Utilisateur.objects.filter(role=role)
        else:
            utilisateurs = Utilisateur.objects.all()

        from apps.mahdara.models import MahdaraEnseignant, MahdaraEleve
        from apps.users.models import LienParentEleve

        data = []

        for u in utilisateurs:
            # ✅ score (يبقى للجميع كما في النسخة القديمة — آمن مع Flutter)
            score = 0
            try:
                score = u.profil_enseignant.score_test_coran
            except Exception:
                pass

            # ✅ الحقول الأساسية (نفس القديمة بالضبط)
            item = {
                'id':               u.id,
                'nom':              u.nom,
                'prenom':           u.prenom,
                'nom_complet':      u.nom_complet,
                'telephone':        u.telephone,
                'role':             u.role,
                'actif':            u.actif,
                'mahdara':          None,   # يُملأ حسب الدور أدناه
                'nb_eleves':        0,
                'score_test_coran': score,
            }

            # ════════ ENSEIGNANT ════════
            if u.role == RoleChoices.ENSEIGNANT:
                liens_mahdara = MahdaraEnseignant.objects.filter(
                    enseignant=u, actif=True
                ).select_related('mahdara')

                noms_mahdara = [
                    lm.mahdara.nom for lm in liens_mahdara if lm.mahdara
                ]

                # ✅ عدد طلابه عبر كل محاضره
                nb_eleves = MahdaraEleve.objects.filter(
                    enseignant=u, actif=True
                ).count()

                # ✅ كل المحاضر (وليس واحدة)
                item['mahdara']     = '، '.join(noms_mahdara) if noms_mahdara else None
                item['mahdaras']    = noms_mahdara
                item['nb_mahdaras'] = len(noms_mahdara)
                item['nb_eleves']   = nb_eleves

            # ════════ PARENT ════════
            elif u.role == RoleChoices.PARENT:
                item['nb_enfants'] = LienParentEleve.objects.filter(
                    parent=u, actif=True
                ).count()

            # ════════ ELEVE ════════
            elif u.role == RoleChoices.ELEVE:
                me = MahdaraEleve.objects.filter(
                    eleve=u, actif=True
                ).select_related('mahdara', 'enseignant').first()

                if me and me.mahdara:
                    item['mahdara'] = me.mahdara.nom
                item['enseignant'] = me.enseignant.nom_complet \
                                     if (me and me.enseignant) else 'غير محدد'

                hizb_actuel = 1
                pourcentage = 0
                try:
                    from apps.memorisation.models import PlanMemorisation, Session
                    plan = PlanMemorisation.objects.get(eleve=u)
                    hizb_actuel = plan.hizb_actuel
                    memorises = Session.objects.filter(
                        eleve=u, statut='MEMORISE'
                    ).count()
                    pourcentage = round(memorises / 60 * 100, 1)
                except Exception:
                    pass

                item['hizb_actuel'] = hizb_actuel
                item['pourcentage'] = pourcentage

            data.append(item)

        return Response(data)

class ValiderUtilisateurView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):

        if request.user.role != RoleChoices.GERANT:
            return Response({
                'error': 'Réservé au Gérant'
            }, status=403)

        try:
            utilisateur = Utilisateur.objects.get(pk=pk)

        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Utilisateur introuvable'
            }, status=404)

        action = request.data.get('action')

        if action == 'valider':
            utilisateur.actif = True
            utilisateur.save()

            return Response({
                'message': 'Utilisateur validé'
            })

        elif action == 'rejeter':
            utilisateur.delete()

            return Response({
                'message': 'Utilisateur supprimé'
            })

        return Response({
            'error': 'Action invalide'
        }, status=400)


class ValiderEnseignantView(ValiderUtilisateurView):
    pass

from apps.users.models import (
    LienParentEleve,
    DemandeInscription
)


class LierEnfantView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != RoleChoices.PARENT:
            return Response({'error': 'Réservé aux parents'}, status=403)

        telephone  = request.data.get('telephone', '').strip()
        niveau     = request.data.get('niveau', 'مبتدئ')
        hizb_debut = request.data.get('hizb_debut', 1)
        mahdara_id = request.data.get('mahdara_id')

        if not telephone:
            return Response({'error': 'telephone requis'}, status=400)

        try:
            eleve = Utilisateur.objects.get(
                telephone=telephone, role=RoleChoices.ELEVE)
            # Vérifier vrai parent
            profil_eleve = eleve.profil_eleve

            if profil_eleve.telephone_parent != request.user.telephone:

                return Response({
                    'error': 'Cet élève ne vous appartient pas',
                    'رسالة': 'لا يمكنك إضافة هذا الطفل'
                }, status=403)    
        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Élève non trouvé',
                'رسالة': 'الطالب غير موجود — تأكد من رقم الهاتف'
            }, status=404)

        mahdara = None
        if mahdara_id:
            try:
                from apps.mahdara.models import Mahdara
                mahdara = Mahdara.objects.get(pk=mahdara_id)
            except Exception:
                pass
           

        if DemandeInscription.objects.filter(
            parent=request.user,
            eleve=eleve,
            inscription_validee=False
        ).exists():

            return Response({
                'error': 'Demande déjà existante'
            }, status=400)


        demande = DemandeInscription.objects.create(
            parent=request.user,
            eleve=eleve,
            mahdara=mahdara,
            niveau=niveau,
            hizb_debut=hizb_debut,
        )
        LienParentEleve.objects.get_or_create(
            parent=request.user,
            eleve=eleve,
            defaults={
                'niveau': niveau,
                'hizb_debut': hizb_debut,
                'mahdara': mahdara,
                'attente_validation': True,
                'actif': True
            }
        )

        return Response({
            'message': 'Demande créée',
            'demande_id': demande.id,
            'attente_paiement': True,
            'eleve_id': eleve.id,
            'mahdara_id': mahdara.id if mahdara else None,
        })

class MesEnfantsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role != RoleChoices.PARENT:
            return Response({'error': 'Réservé aux parents'}, status=403)

        from apps.memorisation.models import Session, Presence, RemarqueEnseignant
        from apps.recitation.models import Recitation
        from apps.mahdara.models import MahdaraEleve

        # ✅ Tous les liens actifs — validés ET en attente
        liens = LienParentEleve.objects.filter(
            parent=request.user, actif=True
        ).select_related('eleve', 'mahdara')

        enfants = []
        for lien in liens:
            eleve     = lien.eleve
            valide    = not lien.attente_validation  # ✅ True = paiement validé

            # Stats mémorisation
            sessions    = Session.objects.filter(eleve=eleve)
            memorises   = sessions.filter(statut='MEMORISE').count()
            recitations = Recitation.objects.filter(eleve=eleve)
            score_moy   = 0
            if recitations.exists():
                score_moy = sum(
                    r.score_ia for r in recitations
                ) / recitations.count()

            # Hizb actuel
            hizb_actuel = lien.hizb_debut
            try:
                from apps.memorisation.models import PlanMemorisation
                plan = PlanMemorisation.objects.get(eleve=eleve)
                hizb_actuel = plan.hizb_actuel
            except Exception:
                pass

            # Présences
            presences   = Presence.objects.filter(eleve=eleve)
            nb_presents = presences.filter(present=True).count()
            nb_absents  = presences.filter(present=False).count()

            # Dernière remarque
            derniere = RemarqueEnseignant.objects.filter(
                eleve=eleve).order_by('-date').first()

            # ✅ Mahdara + enseignant depuis MahdaraEleve (après validation)
            mahdara_nom    = ''
            enseignant_nom = ''
            me = MahdaraEleve.objects.filter(eleve=eleve).first()
            if me:
                mahdara_nom    = me.mahdara.nom if me.mahdara else ''
                enseignant_nom = me.enseignant.nom_complet \
                                 if me.enseignant else ''
            elif lien.mahdara:
                # Avant validation → depuis le lien
                mahdara_nom = lien.mahdara.nom

            enfants.append({
                'id':                  eleve.id,
                'nom':                 eleve.nom_complet,
                'telephone':           eleve.telephone,
                # ✅ statut paiement
                'attente_validation':  lien.attente_validation,
                'paiement_valide':     valide,
                'niveau':              lien.niveau,
                'hizb_debut':          lien.hizb_debut,
                'hizb_actuel':         hizb_actuel,
                'mahdara':             mahdara_nom,
                'mahdara_id':          lien.mahdara.id if lien.mahdara else None,
                'enseignant':          enseignant_nom,
                'memorises':           memorises,
                'score_moyen':         round(score_moy, 1),
                'pourcentage':         round(memorises / 60 * 100, 1),
                'presences': {
                    'presents': nb_presents,
                    'absents':  nb_absents,
                    'total':    presences.count(),
                },
                'derniere_remarque': {
                    'contenu': derniere.contenu,
                    'type':    derniere.type_remarque,
                    'date':    str(derniere.date.date()),
                } if derniere else None,
            })

        return Response({
            'parent':     request.user.nom_complet,
            'nb_enfants': len(enfants),
            'enfants':    enfants,
        })


class DetailEnfantView(APIView):
    """GET /api/auth/enfant/{id}/ — Détails complets d'un enfant."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            eleve = Utilisateur.objects.get(pk=pk, role=RoleChoices.ELEVE)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Introuvable'}, status=404)

        from apps.memorisation.models import Session, Presence, RemarqueEnseignant
        from apps.recitation.models import Recitation

        sessions    = Session.objects.filter(eleve=eleve)
        recitations = Recitation.objects.filter(eleve=eleve)
        presences   = Presence.objects.filter(eleve=eleve)
        remarques   = RemarqueEnseignant.objects.filter(
            eleve=eleve).order_by('-date')

        score_moy = 0
        if recitations.exists():
            score_moy = sum(r.score_ia for r in recitations) / recitations.count()

        return Response({
            'eleve': {
                'id':        eleve.id,
                'nom':       eleve.nom_complet,
                'telephone': eleve.telephone,
            },
            'memorisation': {
                'memorises':   sessions.filter(statut='MEMORISE').count(),
                'en_cours':    sessions.filter(statut='EN_COURS').count(),
                'score_moyen': round(score_moy, 1),
                'sessions': [{
                    'sourate': s.sourate,
                    'hizb':    s.hizb,
                    'statut':  s.statut,
                    'date':    str(s.date.date()),
                } for s in sessions[:10]],
            },
            'presences': {
                'presents':  presences.filter(present=True).count(),
                'absents':   presences.filter(present=False).count(),
                'detail': [{
                    'date':    str(p.date),
                    'present': p.present,
                    'remarque': p.remarque,
                } for p in presences[:20]],
            },
            'remarques': [{
                'contenu':    r.contenu,
                'type':       r.type_remarque,
                'enseignant': r.enseignant.nom_complet,
                'date':       str(r.date.date()),
            } for r in remarques[:10]],
        })


class MonProfilView(APIView):
    """GET /api/auth/profil/ — Profil de l'utilisateur connecté."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        data = {
            'id':              user.id,
            'nom':             user.nom,
            'prenom':          user.prenom,
            'nom_complet':     user.nom_complet,
            'telephone':       user.telephone,
            'role':            user.role,
            'actif':           user.actif,
            'date_inscription': str(user.date_inscription.date()),
        }

        # Dans MonProfilView.get() — section ELEVE — remplacer toute la partie mahdara:

        if user.role == RoleChoices.ELEVE:
            from apps.memorisation.models import Session, PlanMemorisation
            from apps.mahdara.models import MahdaraEleve
            from apps.users.models import LienParentEleve

            sessions = Session.objects.filter(eleve=user)
            data['stats'] = {
                'memorises': sessions.filter(statut='MEMORISE').count(),
                'sessions':  sessions.count(),
            }
            try:
                plan = PlanMemorisation.objects.get(eleve=user)
                data['hizb_actuel'] = plan.hizb_actuel
            except Exception:
                data['hizb_actuel'] = 1

            # Parent
            try:
                lien = LienParentEleve.objects.filter(
                    eleve=user, actif=True).first()
                data['parent'] = {
                    'nom':       lien.parent.nom_complet,
                    'telephone': lien.parent.telephone,
                } if lien else None
            except Exception:
                data['parent'] = None

            # ✅ Mahdara — chercher dans MahdaraEleve en premier
            try:
                me = MahdaraEleve.objects.filter(eleve=user).first()
                if me and me.mahdara:
                    # ✅ Paiement validé — mahdara liée
                    data['mahdara'] = {
                        'nom':        me.mahdara.nom,
                        'enseignant': me.enseignant.nom_complet
                                    if me.enseignant else '',
                        'en_attente': False,
                    }
                else:
                    # Pas encore validé — chercher dans LienParentEleve
                    lien = LienParentEleve.objects.filter(
                        eleve=user, actif=True).first()
                    if lien and lien.mahdara:
                        data['mahdara'] = {
                            'nom':        lien.mahdara.nom,
                            'enseignant': '',
                            # ✅ en_attente seulement si attente_validation=True
                            'en_attente': lien.attente_validation,
                        }
                    else:
                        data['mahdara'] = None
            except Exception:
                data['mahdara'] = None

        elif user.role == RoleChoices.PARENT:
            from apps.users.models import LienParentEleve
            liens = LienParentEleve.objects.filter(
                parent=user, actif=True)
            data['nb_enfants'] = liens.count()

        return Response(data)

    def put(self, request):
        user = request.user
        user.nom    = request.data.get('nom', user.nom)
        user.prenom = request.data.get('prenom', user.prenom)
        user.save()
        return Response({
            'message':     'Profil mis à jour',
            'nom_complet': user.nom_complet,
        })

class InscrireEnseignantView(APIView):
    """
    POST /api/auth/inscrire-enseignant/
    L'enseignant s'inscrit + fait un test Coran
    Il attend la validation du gérant
    """
    permission_classes = []

    def post(self, request):
        telephone     = request.data.get('telephone', '').strip()
        nom           = request.data.get('nom', '').strip()
        prenom        = request.data.get('prenom', '').strip()
        score_test    = request.data.get('score_test', 0)
        sourate_test  = request.data.get('sourate_test', '')

        if not all([telephone, nom, prenom]):
            return Response({
                'error': 'telephone, nom, prenom requis'
            }, status=400)

        if Utilisateur.objects.filter(telephone=telephone).exists():
            return Response({
                'error':   'Numéro déjà utilisé',
                'رسالة':   'هذا الرقم مسجل مسبقاً'
            }, status=400)

        # Créer le compte — inactif jusqu'à validation gérant
        user = Utilisateur.objects.create(
            telephone = telephone,
            nom       = nom,
            prenom    = prenom,
            role      = RoleChoices.ENSEIGNANT,
            actif     = False,  # ← En attente validation
        )
        user.set_password(telephone)
        user.save()

        # Sauvegarder score test Coran
        from apps.users.models import ProfilEnseignant
        ProfilEnseignant.objects.create(
            utilisateur      = user,
            score_test_coran = score_test,
            specialite       = sourate_test,
            valide_par_gerant= False,
        )

        return Response({
            'message': 'Inscription réussie — en attente de validation',
            'رسالة':   'تم التسجيل بنجاح — في انتظار موافقة المدير',
            'user_id': user.id,
        }, status=201)


class SupprimerEnseignantView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        if request.user.role != RoleChoices.GERANT:
            return Response({'error': 'Réservé au gérant'}, status=403)
        try:
            enseignant = Utilisateur.objects.get(
                pk=pk, role=RoleChoices.ENSEIGNANT)
            # إزالة من المحضرة
            from apps.mahdara.models import MahdaraEnseignant
            MahdaraEnseignant.objects.filter(
                enseignant=enseignant).delete()
            enseignant.delete()
            return Response({'message': 'تم الحذف ✅'})
        except Utilisateur.DoesNotExist:
            return Response({'error': 'غير موجود'}, status=404)        

Utilisateur = get_user_model()

class DashboardGerantView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):

        if request.user.role != 'GERANT':
            return Response(
                {'error': 'Réservé au gérant'},
                status=403
            )

        nb_eleves = Utilisateur.objects.filter(
            role='ELEVE'
        ).count()

        nb_enseignants = Utilisateur.objects.filter(
            role='ENSEIGNANT'
        ).count()

        nb_parents = Utilisateur.objects.filter(
            role='PARENT'
        ).count()

        eleves = Utilisateur.objects.filter(
            role='ELEVE',
            actif=True
        )

        eleves_actifs = []

        for e in eleves:
            eleves_actifs.append({
                'id': e.id,
                'nom': e.nom_complet,
                'sessions': 0,
                'memorises': 0,
            })

        return Response({
            'statistiques': {
                'nb_eleves': nb_eleves,
                'nb_enseignants': nb_enseignants,
                'nb_parents': nb_parents,
                'nb_sessions': 0,
            },

            'eleves_actifs': eleves_actifs,
        })            
class SupprimerEleveView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):

        if request.user.role != RoleChoices.GERANT:
            return Response(
                {'error': 'Réservé au gérant'},
                status=403
            )

        try:
            eleve = Utilisateur.objects.get(
                pk=pk,
                role=RoleChoices.ELEVE
            )

            eleve.delete()

            return Response({
                'message': 'Élève supprimé'
            })

        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Élève introuvable'
            }, status=404)


            

class ListeDemandesInscriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):

        if request.user.role != RoleChoices.GERANT:
            return Response(
                {'error': 'Réservé au gérant'},
                status=403
            )

        demandes = DemandeInscription.objects.filter(
            inscription_validee=False
        ).select_related(
            'parent',
            'eleve',
            'mahdara'
        )

        data = []

        for d in demandes:

            data.append({
                'id': d.id,

                'parent': d.parent.nom_complet,

                'eleve': d.eleve.nom_complet,

                'telephone_eleve': d.eleve.telephone,

                'mahdara': d.mahdara.nom,

                'niveau': d.niveau,

                'hizb_debut': d.hizb_debut,

                'paiement_valide': d.paiement_valide,

                'date_creation': d.date_creation,
            })

        return Response(data)

# ══════════════════════════════════════════════════════
# أضف هذا الـ class في apps/users/views.py
# (يمكن وضعه قرب SupprimerEnseignantView)
# ══════════════════════════════════════════════════════

class AjouterEnseignantView(APIView):
    """
    POST /api/auth/ajouter-enseignant/
    المدير يضيف معلماً مباشرة (بدون امتحان، بدون تسجيل ذاتي).
    المعلم يصبح نشطاً فوراً ويُربط بمحضرة.
    يدخل لاحقاً برقمه + OTP → ينتقل لصفحة المعلم.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != RoleChoices.GERANT:
            return Response({'error': 'Réservé au gérant'}, status=403)

        telephone  = request.data.get('telephone', '').strip()
        nom        = request.data.get('nom', '').strip()
        prenom     = request.data.get('prenom', '').strip()
        mahdara_id = request.data.get('mahdara_id')

        # تنظيف الرقم
        telephone = telephone.replace('+222', '').replace(' ', '')

        if not all([telephone, nom, prenom]):
            return Response({
                'error': 'telephone, nom, prenom requis',
                'رسالة': 'الاسم واللقب والهاتف مطلوبة'
            }, status=400)

        if Utilisateur.objects.filter(telephone=telephone).exists():
            return Response({
                'error':  'Numéro déjà utilisé',
                'رسالة':  'هذا الرقم مسجل مسبقاً'
            }, status=400)

        # ✅ إنشاء المعلم — نشط فوراً (المدير امتحنه خارج التطبيق)
        user = Utilisateur.objects.create(
            telephone = telephone,
            nom       = nom,
            prenom    = prenom,
            role      = RoleChoices.ENSEIGNANT,
            actif     = True,   # ← نشط مباشرة
        )
        user.set_password(telephone)
        user.save()

        # ✅ ملف المعلم (مُصادق عليه من المدير)
        from apps.users.models import ProfilEnseignant
        ProfilEnseignant.objects.create(
            utilisateur       = user,
            valide_par_gerant = True,
        )

        # ✅ ربطه بالمحضرة إن حُدّدت
        mahdara_nom = ''
        if mahdara_id:
            try:
                from apps.mahdara.models import Mahdara, MahdaraEnseignant
                mahdara = Mahdara.objects.get(pk=mahdara_id)
                MahdaraEnseignant.objects.get_or_create(
                    mahdara=mahdara,
                    enseignant=user,
                    defaults={'actif': True}
                )
                mahdara_nom = mahdara.nom
            except Mahdara.DoesNotExist:
                pass

        return Response({
            'message':     'تم إضافة المعلم بنجاح ✅',
            'enseignant':  user.nom_complet,
            'telephone':   user.telephone,
            'mahdara':     mahdara_nom,
            'user_id':     user.id,
        }, status=201)