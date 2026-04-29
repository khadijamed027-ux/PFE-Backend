"""
المسبحة الرقمية — Compteur de Dhikr
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from django.db import models

Utilisateur = get_user_model()


class TypeDhikr(models.TextChoices):
    SUBHANALLAH  = 'SUBHANALLAH',  'سبحان الله'
    ALHAMDULILLAH = 'ALHAMDULILLAH', 'الحمد لله'
    ALLAHUAKBAR  = 'ALLAHUAKBAR',  'الله أكبر'
    ASTAGHFIRULLAH = 'ASTAGHFIRULLAH', 'أستغفر الله'
    SALAWAT      = 'SALAWAT',      'الصلاة على النبي'
    CUSTOM       = 'CUSTOM',       'مخصص'


# On stocke les compteurs en mémoire DB
from django.db import models as db_models


def get_tasbih_model():
    from django.apps import apps
    try:
        return apps.get_model('memorisation', 'Tasbih')
    except Exception:
        return None


class TasbihView(APIView):
    """
    GET  /api/memorisation/tasbih/         → voir compteurs
    POST /api/memorisation/tasbih/         → incrémenter
    POST /api/memorisation/tasbih/reset/   → remettre à zéro
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import Tasbih
        tasbihs = Tasbih.objects.filter(utilisateur=request.user)
        return Response({
            'utilisateur': request.user.nom_complet,
            'compteurs': [{
                'id':          t.id,
                'type':        t.type_dhikr,
                'texte':       t.texte_custom or t.get_type_dhikr_display(),
                'compte':      t.compte,
                'objectif':    t.objectif,
                'pourcentage': round(t.compte / t.objectif * 100, 1) if t.objectif > 0 else 0,
                'complete':    t.compte >= t.objectif,
                'date':        str(t.date_creation),
            } for t in tasbihs]
        })

    def post(self, request):
        from .models import Tasbih
        type_dhikr  = request.data.get('type_dhikr', 'SUBHANALLAH')
        objectif    = int(request.data.get('objectif', 33))
        texte_custom = request.data.get('texte_custom', '')
        increment   = int(request.data.get('increment', 1))

        tasbih, created = Tasbih.objects.get_or_create(
            utilisateur=request.user,
            type_dhikr=type_dhikr,
            defaults={
                'objectif':     objectif,
                'texte_custom': texte_custom,
            }
        )
        tasbih.compte += increment
        tasbih.save()

        complete = tasbih.compte >= tasbih.objectif
        return Response({
            'type':        type_dhikr,
            'texte':       texte_custom or tasbih.get_type_dhikr_display(),
            'compte':      tasbih.compte,
            'objectif':    tasbih.objectif,
            'complete':    complete,
            'message':     'مبروك ! اكتملت المسبحة 🌙' if complete else f'{tasbih.compte}/{tasbih.objectif}',
        })


class TasbihResetView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import Tasbih
        type_dhikr = request.data.get('type_dhikr')
        if type_dhikr:
            Tasbih.objects.filter(
                utilisateur=request.user,
                type_dhikr=type_dhikr
            ).update(compte=0)
        else:
            Tasbih.objects.filter(utilisateur=request.user).update(compte=0)
        return Response({'message': 'تم إعادة تعيين المسبحة ✅'})