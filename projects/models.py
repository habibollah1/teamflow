
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Project(models.Model):
    workspace = models.ForeignKey(
        'workspaces.Workspace',
        on_delete=models.CASCADE,
        related_name='projects',
    )
    name = models.CharField(max_length=150)
    key = models.CharField(max_length=10)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_projects',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['workspace', 'key'],
                name='unique_project_key_per_workspace',
            )
        ]

    def clean(self):
        if not self.pk:
            return

        original_workspace_id = (
            Project.objects.filter(pk=self.pk)
            .values_list('workspace_id', flat=True)
            .first()
        )
        if (
            original_workspace_id is not None
            and self.workspace_id != original_workspace_id
        ):
            raise ValidationError({
                'workspace': 'Project workspace cannot be changed.',
            })

    def __str__(self):
        return f'{self.key} - {self.name}'
