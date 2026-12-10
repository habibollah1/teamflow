import logging
from django.conf import settings
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


def send_welcome_email(user):
    subject = 'Welcome to TeamFlow'

    message = (
        f'Hello {user.username},\n\n'
        'Your TeamFlow account has been created successfully.\n'
        'Welcome aboard!'
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception(
            'Failed to send welcome email to user_id=%s',
            user.pk,
        )
