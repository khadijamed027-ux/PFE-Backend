import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from apps.users.models import Utilisateur
from rest_framework_simplejwt.tokens import RefreshToken

user  = Utilisateur.objects.get(telephone='32400003')
token = RefreshToken.for_user(user)
print('TOKEN:', str(token.access_token))