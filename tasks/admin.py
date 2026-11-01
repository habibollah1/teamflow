
from django.contrib import admin
from .models import Task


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
