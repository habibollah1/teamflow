from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.exceptions import PermissionDenied

from workspaces.models import WorkspaceMembership


class BaseTaskWorkspacePermission(BasePermission):
    def get_membership(self, request, obj):
        return WorkspaceMembership.objects.filter(
            workspace_id=obj.project.workspace_id,
            user=request.user,
        ).first()


class IsTaskWorkspaceUpdate(BaseTaskWorkspacePermission):
    def has_object_permission(self, request, view, obj):
        membership = self.get_membership(request, obj)

        if request.method in SAFE_METHODS:
            return membership is not None

        if membership is None:
            return False

        if membership.role in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
        ]:
            return True

        if obj.assigned_to_id != request.user.id:
            raise PermissionDenied(
                "You do not have permission to update this task."
            )

        payload = getattr(request, 'data', {}) or {}
        extra_fields = set(payload.keys()) - {'status'}
        if extra_fields:
            raise PermissionDenied(
                "Members can only change the status of their assigned tasks."
            )

        return True


class IsTaskWorkspaceDelete(BaseTaskWorkspacePermission):
    def has_object_permission(self, request, view, obj):

        membership = self.get_membership(request, obj)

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


class BaseCommentWorkspacePermission(BasePermission):
    def get_membership(self, request, obj):
        return WorkspaceMembership.objects.filter(
            workspace_id=obj.task.project.workspace_id,
            user=request.user,
        ).first()

    def has_object_permission(self, request, view, obj):
        membership = self.get_membership(request, obj)
        return membership is not None


class CommentUpdateAccessPermissions(BaseCommentWorkspacePermission):
    def has_object_permission(self, request, view, obj):
        membership = self.get_membership(request, obj)

        if membership is None:
            return False

        return obj.user == request.user


class CommentDeleteAccessPermissions(BaseCommentWorkspacePermission):
    def has_object_permission(self, request, view, obj):
        membership = self.get_membership(request, obj)

        if membership is None:
            return False

        if membership.role in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
        ]:
            return True

        return obj.user == request.user


class IsCommentAccessPermissions(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method == 'DELETE':
            return CommentDeleteAccessPermissions().has_object_permission(
                request, view, obj
            )

        if request.method == 'PATCH':
            return CommentUpdateAccessPermissions().has_object_permission(
                request, view, obj
            )

        if request.method in SAFE_METHODS:
            return BaseCommentWorkspacePermission().has_object_permission(
            request, view, obj
        )

        return False
