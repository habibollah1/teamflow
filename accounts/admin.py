from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'job_title', 'location', 'created_at')
    search_fields = ('user__username', 'user__email', 'job_title')
    readonly_fields = ('created_at', 'updated_at')
