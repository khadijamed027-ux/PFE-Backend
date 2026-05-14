from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # 🎤 تسميع مع المعلم — النتيجة تُرسل للمعلم والوالد
    re_path(
        r'ws/recitation/(?P<session_id>\d+)/$',
        consumers.RecitationConsumer.as_asgi()
    ),
    # 📖 ختمة القرآن — الطالب يختم بمفرده
    re_path(
        r'ws/khatma/$',
        consumers.KhatmaConsumer.as_asgi()
    ),
    # 📿 مسبحة رقمية
    re_path(
        r'ws/tasbih/$',
        consumers.TasbihConsumer.as_asgi()
    ),
]