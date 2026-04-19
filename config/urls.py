"""
URLs principales — Système Mahdara
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenRefreshView
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework.permissions import AllowAny

schema_view = get_schema_view(
    openapi.Info(
        title="API Système Mahdara",
        default_version='v2.0',
        description="API complète pour la gestion des Mahdaras mauritaniennes",
        contact=openapi.Contact(email="contact@mahdara.mr"),
    ),
    public=True,
    permission_classes=[AllowAny],
)

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # Swagger / Documentation
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='swagger-ui'),
    path('redoc/',   schema_view.with_ui('redoc',   cache_timeout=0), name='redoc'),

    # Auth JWT
    path('api/auth/',    include('apps.users.urls')),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # Modules
    path('api/mahdara/',       include('apps.mahdara.urls')),
    path('api/memorisation/',  include('apps.memorisation.urls')),
    path('api/recitation/',    include('apps.recitation.urls')),
    path('api/messagerie/',    include('apps.messagerie.urls')),
    path('api/finances/',      include('apps.finances.urls')),
    path('api/notifications/', include('apps.notifications.urls')),
    path('api/rapports/',      include('apps.rapports.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
