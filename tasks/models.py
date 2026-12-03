from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Task(models.Model):

    class Status(models.TextChoices):
        TODO = 'TODO', 'To Do'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        REVIEW = 'REVIEW', 'Review'
        DONE = 'DONE', 'Done'

    class Priority(models.TextChoices):
        LOW = 'LOW', 'Low'
        MEDIUM = 'MEDIUM', 'Medium'
        HIGH = 'HIGH', 'High'
        URGENT = 'URGENT', 'Urgent'

    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='tasks',
    )

    title = models.CharField(max_length=200)

    description = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.TODO,
    )

    priority = models.CharField(
        max_length=10,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_tasks',
    )

    due_date = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        errors = {}

        if self.pk:
            original_project_id = (
                Task.objects.filter(pk=self.pk)
                .values_list('project_id', flat=True)
                .first()
            )
            if (
                original_project_id is not None
                and self.project_id != original_project_id
            ):
                errors['project'] = 'Task project cannot be changed.'

        if self.assigned_to_id and self.project_id:
            from projects.models import Project
            from workspaces.models import WorkspaceMembership

            workspace_id = (
                Project.objects.filter(pk=self.project_id)
                .values_list('workspace_id', flat=True)
                .first()
            )
            if not WorkspaceMembership.objects.filter(
                workspace_id=workspace_id,
                user_id=self.assigned_to_id,
            ).exists():
                errors['assigned_to'] = (
                    'Assigned user must be a member of this workspace.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class Comment(models.Model):
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='comments',
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='task_comments',
    )

    content = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def clean(self):
        if not self.user_id or not self.task_id:
            return

        from workspaces.models import WorkspaceMembership

        workspace_id = self.task.project.workspace_id
        if not WorkspaceMembership.objects.filter(
            workspace_id=workspace_id,
            user_id=self.user_id,
        ).exists():
            raise ValidationError({
                'user': (
                    'Comment author must be a member of this workspace.'
                ),
            })

    def __str__(self):
        return f'Comment on {self.task.title}'
