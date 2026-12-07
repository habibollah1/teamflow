import uuid
from pathlib import Path
from django.conf import settings
from django.db import models
from django.db.models import Q


def attachment_upload_path(instance, filename):
    """
    Generate a unique storage path for each attachment.
    The original filename is stored separately in original_name.
    """
    extension = Path(filename).suffix.lower()
    unique_filename = f"{uuid.uuid4().hex}{extension}"

    if instance.task_id:
        return f"attachments/tasks/{instance.task_id}/{unique_filename}"

    if instance.project_id:
        return f"attachments/projects/{instance.project_id}/{unique_filename}"

    return f"attachments/workspaces/{instance.workspace_id}/{unique_filename}"


class Attachment(models.Model):
    file = models.FileField(
        upload_to=attachment_upload_path
    )

    original_name = models.CharField(
        max_length=255
    )

    file_size = models.PositiveBigIntegerField()

    content_type = models.CharField(
        max_length=100
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attachments",
    )

    workspace = models.ForeignKey(
        "workspaces.Workspace",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attachments",
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attachments",
    )

    task = models.ForeignKey(
        "tasks.Task",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attachments",
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        Q(workspace__isnull=False)
                        & Q(project__isnull=True)
                        & Q(task__isnull=True)
                    )
                    |
                    (
                        Q(workspace__isnull=True)
                        & Q(project__isnull=False)
                        & Q(task__isnull=True)
                    )
                    |
                    (
                        Q(workspace__isnull=True)
                        & Q(project__isnull=True)
                        & Q(task__isnull=False)
                    )
                ),
                name="attachment_exactly_one_parent",
            ),
        ]

    def __str__(self):
        return self.original_name
