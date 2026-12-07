from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.exceptions import PermissionDenied

from attachments.models import Attachment
from projects.models import Project
from workspaces.models import WorkspaceMembership


class AttachmentPermissions(BasePermission):
    def has_permission(self, request, view):
        workspace = view.get_workspace()

        return WorkspaceMembership.objects.filter(
            user=request.user,
            workspace=workspace,
        ).exists()

    def has_object_permission(self, request, view, obj):
        if obj.workspace_id:
            workspace = obj.workspace

        elif obj.project_id:
            workspace = obj.project.workspace

        else:
            workspace = obj.task.project.workspace

        is_member = WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=request.user,
        ).first()

        if is_member is None:
            return False

        if request.method in SAFE_METHODS:
            return True

        if request.method in ['PATCH', 'PUT', 'POST']:
            return False

        if request.method == 'DELETE':
            if is_member.role not in [
                WorkspaceMembership.Role.OWNER,
                WorkspaceMembership.Role.ADMIN,
            ]:
                if obj.uploaded_by_id != request.user.id:
                    return False
            return True
        return False