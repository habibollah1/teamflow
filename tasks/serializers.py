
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


class TaskDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = [
            'id',
            'project',
            'title',
            'description',
            'status',
            'priority',
            'assigned_to',
            'created_by',
            'due_date',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields