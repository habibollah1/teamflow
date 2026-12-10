from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    inline_serializer,
    OpenApiResponse,
)

from .models import Notification
from .serializers import NotificationSerializer, NotificationUpdateSerializer, UnreadNotificationCountSerializer


@extend_schema_view(
    get=extend_schema(
        summary='List notifications',
        description=(
            'Returns notifications belonging to the currently '
            'authenticated user, ordered according to the queryset.'
        ),
        responses={
            200: NotificationSerializer(many=True),
        },
        tags=['Notifications'],
    ),
)
class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Notification.objects.none()

        return Notification.objects.filter(
            recipient=self.request.user,
            ).select_related(
                'actor',
                'task',
                'comment',
            )


@extend_schema_view(
    patch=extend_schema(
        summary='Update notification',
        description=(
            'Updates the read status of a notification. '
            'Users can only update their own notifications.'
        ),
        request=NotificationUpdateSerializer,
        responses={
            200: NotificationUpdateSerializer,
            400: OpenApiResponse(description='Invalid notification data.'),
            404: OpenApiResponse(description='Notification not found.'),
        },
        tags=['Notifications'],
    ),
)
class NotificationUpdateView(generics.UpdateAPIView):
    serializer_class = NotificationUpdateSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['patch', 'head', 'options']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Notification.objects.none()

        return Notification.objects.filter(
            recipient=self.request.user,
        )


MarkAllNotificationsAsReadResponseSerializer = inline_serializer(
    name='MarkAllNotificationsAsReadResponse',
    fields={
        'updated_count': serializers.IntegerField(),
    },
)
@extend_schema(
    summary='Mark all notifications as read',
    description=(
        'Marks all unread notifications belonging to the '
        'currently authenticated user as read.'
    ),
    request=None,
    responses={
        200: MarkAllNotificationsAsReadResponseSerializer,
    },
    tags=['Notifications'],
)
class MarkAllNotificationsAsReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(is_read=True)

        return Response({
            'updated_count': updated_count,
        })


@extend_schema(
    summary='Get unread notification count',
    description=(
        'Returns the number of unread notifications belonging '
        'to the currently authenticated user.'
    ),
    request=None,
    responses={
        200: UnreadNotificationCountSerializer,
    },
    tags=['Notifications'],
)
class UnreadNotificationCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()

        serializer = UnreadNotificationCountSerializer({
            'unread_count': unread_count,
        })

        return Response(serializer.data)