from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # 🎤 تسميع مع المعلم
    re_path(
        r'ws/recitation/(?P<session_id>\d+)/$',
        consumers.RecitationConsumer.as_asgi()
    ),
    # 📖 ختمة القرآن
    re_path(
        r'ws/khatma/$',
        consumers.KhatmaConsumer.as_asgi()
    ),
    # 📿 مسبحة رقمية
    re_path(
        r'ws/tasbih/$',
        consumers.TasbihConsumer.as_asgi()
    ),
    # 📝 اختبار الكورآن للمعلم — بدون مصادقة
    re_path(
        r'ws/test-enseignant/$',
        consumers.TestEnseignantConsumer.as_asgi()
    ),
]