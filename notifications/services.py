from notifications.models import Notification


def create_notification(recipient, actor, verb, task=None, comment=None):
    if recipient == actor:
        return None

    return Notification.objects.create(
        recipient=recipient,
        actor=actor,
        verb=verb,
        task=task,
        comment=comment,
    )
