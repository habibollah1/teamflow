from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Attachment


@receiver(post_delete, sender=Attachment)
def delete_attachment_file(sender, instance, **kwargs):
    if not instance.file:
        return

    storage = instance.file.storage
    file_name = instance.file.name

    if file_name:
        transaction.on_commit(
            lambda: storage.delete(file_name)
        )
