
from django.contrib import admin
from django.db import transaction

from .models import Workspace, WorkspaceMembership
from .views import clear_assigned_tasks_for_membership


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_by', 'created_at')
    search_fields = ('name', 'created_by__username', 'created_by__email')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(WorkspaceMembership)
class WorkspaceMembershipAdmin(admin.ModelAdmin):
    list_display = ('id', 'workspace', 'user', 'role', 'joined_at')
    list_filter = ('role',)
    search_fields = ('workspace__name', 'user__username', 'user__email')
    readonly_fields = ('joined_at',)

    def delete_model(self, request, obj):
        with transaction.atomic():
            clear_assigned_tasks_for_membership(obj)
            super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        with transaction.atomic():
            for membership in queryset:
                clear_assigned_tasks_for_membership(membership)
            super().delete_queryset(request, queryset)
