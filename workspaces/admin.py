
from django.contrib import admin
from .models import Workspace, WorkspaceMembership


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
