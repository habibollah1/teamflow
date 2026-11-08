
from rest_framework import serializers

from .models import Task


class TaskListSerializer(serializers.ModelSerializer):

    class Meta:
        model = Task
        fields = [
            'id',
            'title',
            'status',
            'priority',
            'assigned_to',
            'due_date',
            'created_at',
        ]
        read_only_fields = fields
