from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Utilisateur

@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display  = ['telephone', 'nom', 'prenom', 'role', 'actif']
    list_filter   = ['role', 'actif']
    search_fields = ['telephone', 'nom', 'prenom']
    ordering      = ['-date_inscription']

    fieldsets = (
        (None, {'fields': ('telephone', 'password')}),
        ('Informations', {'fields': ('nom', 'prenom', 'role', 'actif')}),
        ('Permissions', {'fields': ('is_staff', 'is_superuser')}),
    )
    add_fieldsets = (
        (None, {
            'fields': ('telephone', 'nom', 'prenom', 'role', 'password1', 'password2'),
        }),
    )