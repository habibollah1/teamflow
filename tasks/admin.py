
from django.contrib import admin
from django.core.exceptions import PermissionDenied

from workspaces.models import WorkspaceMembership
from .models import Comment, Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'title',
        'project',
        'status',
        'priority',
        'assigned_to',
        'created_by',
        'due_date',
    )

    search_fields = (
        'title',
        'project__name',
        'assigned_to__username',
        'created_by__username',
    )

    list_filter = (
        'status',
        'priority',
        'project',
    )

    readonly_fields = ('created_at', 'updated_at')

    date_hierarchy = 'created_at'

    def get_readonly_fields(self, request, obj=None):
        readonly = list(self.readonly_fields)
        if obj is not None:
            readonly.append('project')
        return readonly


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'user', 'created_at')
    search_fields = ('content', 'user__username', 'task__title')
    readonly_fields = ('created_at', 'updated_at')

    def get_readonly_fields(self, request, obj=None):
        readonly = list(self.readonly_fields)
        if obj is not None:
            readonly.extend(['task', 'user'])
            if obj.user_id != request.user.id:
                readonly.append('content')
        return readonly

    def _can_delete_comment(self, request, comment):
        if comment.user_id == request.user.id:
            return True

        return WorkspaceMembership.objects.filter(
            workspace_id=comment.task.project.workspace_id,
            user_id=request.user.id,
            role__in=[
                WorkspaceMembership.Role.OWNER,
                WorkspaceMembership.Role.ADMIN,
            ],
        ).exists()

    def has_delete_permission(self, request, obj=None):
        if not super().has_delete_permission(request, obj):
            return False
        if obj is None:
            return True
        return self._can_delete_comment(request, obj)

    def delete_model(self, request, obj):
        if not self._can_delete_comment(request, obj):
            raise PermissionDenied(
                'You do not have permission to delete this comment.'
            )
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for comment in queryset:
            if not self._can_delete_comment(request, comment):
                raise PermissionDenied(
                    'You do not have permission to delete this comment.'
                )
        super().delete_queryset(request, queryset)
