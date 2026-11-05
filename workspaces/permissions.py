from rest_framework.permissions import BasePermission

from .models import WorkspaceMembership


class IsWorkspaceOwnerOrAdmin(BasePermission):

    def has_object_permission(self, request, view, obj):
        return WorkspaceMembership.objects.filter(
            workspace=obj,
            user=request.user,
            role__in=[
                WorkspaceMembership.Role.OWNER,
                WorkspaceMembership.Role.ADMIN,
            ],
        ).exists()