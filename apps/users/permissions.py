"""
apps/users/permissions.py
Permissions personnalisées par rôle — Système Mahdara
"""
from rest_framework.permissions import BasePermission
from .models import RoleChoices


class IsGerant(BasePermission):
    """Accès réservé au Gérant uniquement."""
    message = "Accès réservé au Gérant."

    def has_permission(self, request, view):
        return (request.user.is_authenticated and
                request.user.role == RoleChoices.GERANT)


class IsEnseignant(BasePermission):
    """Accès réservé aux Enseignants."""
    message = "Accès réservé aux Enseignants."

    def has_permission(self, request, view):
        return (request.user.is_authenticated and
                request.user.role == RoleChoices.ENSEIGNANT)


class IsParent(BasePermission):
    """Accès réservé aux Parents."""
    message = "Accès réservé aux Parents."

    def has_permission(self, request, view):
        return (request.user.is_authenticated and
                request.user.role == RoleChoices.PARENT)


class IsEleve(BasePermission):
    """Accès réservé aux Élèves."""
    message = "Accès réservé aux Élèves."

    def has_permission(self, request, view):
        return (request.user.is_authenticated and
                request.user.role == RoleChoices.ELEVE)


class IsGerantOrEnseignant(BasePermission):
    """Accès Gérant ou Enseignant."""
    def has_permission(self, request, view):
        return (request.user.is_authenticated and
                request.user.role in [RoleChoices.GERANT, RoleChoices.ENSEIGNANT])


class IsEnseignantOrParent(BasePermission):
    """Accès Enseignant ou Parent."""
    def has_permission(self, request, view):
        return (request.user.is_authenticated and
                request.user.role in [RoleChoices.ENSEIGNANT, RoleChoices.PARENT])


class IsOwnerOrGerant(BasePermission):
    """L'objet appartient à l'utilisateur connecté ou le Gérant."""
    def has_object_permission(self, request, view, obj):
        if request.user.role == RoleChoices.GERANT:
            return True
        return getattr(obj, 'utilisateur', obj) == request.user
