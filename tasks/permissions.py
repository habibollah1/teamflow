from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.exceptions import PermissionDenied

from tasks.models import Task
from workspaces.models import WorkspaceMembership


class IsTaskWorkspaceMember(BasePermission):

    def has_permission(self, request, view):
        workspace_id = view.kwargs.get('workspace_id')

        return WorkspaceMembership.objects.filter(
            workspace_id=workspace_id,
            user=request.user,
        ).exists()


class IsTaskWorkspaceUpdate(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        workspace_id = obj.project.workspace_id

        membership = WorkspaceMembership.objects.filter(
                    workspace_id=workspace_id,
                    user=request.user,
                ).first()

        if membership is None:
            return False

        if membership.role not in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
        ]:
            if obj.assigned_to == request.user:
                return True

            raise PermissionDenied("You do not have permission to update this task.")


        return True


class IsTaskWorkspaceDelete(BasePermission):
    def has_object_permission(self, request, view, obj):
        workspace_id = obj.project.workspace_id

        membership = WorkspaceMembership.objects.filter(
            workspace_id=workspace_id,
            user=request.user,
        ).first()

        if membership is None:
            return False

        if membership.role not in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
            ]:
            raise PermissionDenied("You do not have permission to delete this task.")
        return True


class IsTaskWorkspaceAccess(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method == 'DELETE':
            return IsTaskWorkspaceDelete().has_object_permission(
                request, view, obj
            )

        return IsTaskWorkspaceUpdate().has_object_permission(
            request, view, obj
        )