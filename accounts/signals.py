from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .emails import send_welcome_email
from .models import UserProfile


User = get_user_model()


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=UserProfile)
def send_welcome_email_on_profile_creation(sender, instance, created, **kwargs):
    if created:
        transaction.on_commit(
            lambda: send_welcome_email(instance.user)
        )
