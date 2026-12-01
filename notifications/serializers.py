from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Notification
        fields = [
            'id',
            'actor',
            'verb',
            'task',
            'comment',
            'is_read',
            'created_at',
        ]
        read_only_fields = fields


class NotificationUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Notification
        fields = ['is_read']


class UnreadNotificationCountSerializer(serializers.Serializer):
    unread_count = serializers.IntegerField()