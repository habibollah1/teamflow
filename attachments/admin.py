from django.contrib import admin
from .models import Attachment


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'original_name',
        'file_size',
        'content_type',
        'uploaded_by',
        'workspace',
        'project',
        'task',
        'created_at',
    )

    list_filter = (
        'content_type',
        'created_at',
    )

    search_fields = (
        'original_name',
        'uploaded_by__username',
    )

    readonly_fields = (
        'file',
        'original_name',
        'file_size',
        'content_type',
        'uploaded_by',
        'workspace',
        'project',
        'task',
        'created_at',
    )

    ordering = ('-created_at',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
