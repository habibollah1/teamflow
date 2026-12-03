
from django.contrib import admin
from .models import Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'key',
        'workspace',
        'created_by',
        'created_at',
    )

    search_fields = (
        'name',
        'key',
        'workspace__name',
        'created_by__username',
    )

    list_filter = ('workspace',)

    readonly_fields = ('created_at', 'updated_at')

    def get_readonly_fields(self, request, obj=None):
        readonly = list(self.readonly_fields)
        if obj is not None:
            readonly.append('workspace')
        return readonly
