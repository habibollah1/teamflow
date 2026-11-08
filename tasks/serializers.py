
from rest_framework import serializers

from workspaces.models import WorkspaceMembership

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


class TaskCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = [
            'id',
            'title',
            'description',
            'status',
            'priority',
            'assigned_to',
            'due_date',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def validate_assigned_to(self, value):
        if value is None:
            return value

        workspace = self.context['workspace']

        if not WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=value,
        ).exists():
            raise serializers.ValidationError(
                'Assigned user must be a member of this workspace.'
            )

        return value