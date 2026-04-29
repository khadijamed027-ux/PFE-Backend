from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # 🎤 تسميع مباشر
    re_path(
        r'ws/recitation/(?P<session_id>\d+)/$',
        consumers.RecitationConsumer.as_asgi()
    ),
    # 📿 مسبحة رقمية
    re_path(
        r'ws/tasbih/$',
        consumers.TasbihConsumer.as_asgi()
    ),
]
