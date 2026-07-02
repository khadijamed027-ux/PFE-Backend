from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Notification, TypeNotif


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifs = Notification.objects.filter(
            destinataire=request.user
        )
        data = [{
            'id':         n.id,
            'type':       n.type_notif,
            'titre':      n.titre,
            'message':    n.message,
            'lue':        n.lue,
            'date':       str(n.date_envoi),
            'data_extra': n.data_extra,
        } for n in notifs]
        non_lues = notifs.filter(lue=False).count()
        return Response({
            'total':    len(data),
            'non_lues': non_lues,
            'notifications': data,
        })


class MarquerLueView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        try:
            notif = Notification.objects.get(pk=pk, destinataire=request.user)
        except Notification.DoesNotExist:
            return Response({'error': 'Notification introuvable'}, status=404)
        notif.lue = True
        notif.save()
        return Response({'message': 'Notification marquée comme lue'})


class MarquerToutesLuesView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request):
        Notification.objects.filter(
            destinataire=request.user, lue=False
        ).update(lue=True)
        return Response({'message': 'Toutes les notifications marquées comme lues'})


def creer_notification(destinataire, type_notif, titre, message, data_extra=None):
    """Fonction utilitaire pour créer une notification."""
    Notification.objects.create(
        destinataire=destinataire,
        type_notif=type_notif,
        titre=titre,
        message=message,
        data_extra=data_extra or {}
    )

class NbNonLuesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        nb = Notification.objects.filter(
            destinataire=request.user, lue=False
        ).count()
        return Response({'non_lues': nb})    