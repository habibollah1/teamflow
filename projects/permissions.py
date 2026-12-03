from rest_framework.permissions import BasePermission, SAFE_METHODS

from workspaces.models import WorkspaceMembership


class IsWorkspaceMember(BasePermission):

    def has_object_permission(self, request, view, obj):
        workspace = getattr(obj, 'workspace', obj)

        return WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=request.user,
        ).exists()


class CanManageWorkspaceProjects(BasePermission):


    def has_object_permission(self, request, view, obj):
        workspace = getattr(obj, 'workspace', obj)

        if request.method in SAFE_METHODS:
            return WorkspaceMembership.objects.filter(
                workspace=workspace,
                user=request.user,
            ).exists()

        return WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=request.user,
            role__in=[
                WorkspaceMembership.Role.OWNER,
                WorkspaceMembership.Role.ADMIN,
            ],
        ).exists()
