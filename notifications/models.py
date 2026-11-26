from django.conf import settings
from django.db import models

from tasks.models import Task, Comment


class Notification(models.Model):

    class Verb(models.TextChoices):
        TASK_ASSIGNED = 'task_assigned', 'Task Assigned'
        COMMENT_ADDED = 'comment_added', 'Comment Added'
        TASK_STATUS_CHANGED = 'task_status_changed', 'Task Status Changed'

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_notifications',
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_notifications',
    )

    verb = models.CharField(
        max_length=50,
        choices=Verb.choices,
    )

    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
    )

    comment = models.ForeignKey(
        Comment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
    )

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.recipient} - {self.verb}'
