
from rest_framework import serializers

from workspaces.models import WorkspaceMembership
from .models import Comment, Task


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


class TaskUpdateSerializer(serializers.ModelSerializer):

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

        read_only_fields = [
            'id',
            'project',
            'created_by',
            'created_at',
            'updated_at',
        ]

    def validate_assigned_to(self, value):
        request = self.context['request']
        workspace = self.context['workspace']

        membership = WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=request.user,
        ).first()

        if membership is None:
            raise serializers.ValidationError(
                'You are not a member of this workspace.'
            )

        if membership.role not in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
        ]:
            raise serializers.ValidationError(
                'Members cannot change the assigned user.'
            )

        if value is None:
            return value

        if not WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=value,
        ).exists():
            raise serializers.ValidationError(
                'Assigned user must be a member of this workspace.'
            )

        return value

    def validate(self, attrs):
        if self.instance is not None and 'project' in self.initial_data:
            incoming = self.initial_data.get('project')
            if str(incoming) != str(self.instance.project_id):
                raise serializers.ValidationError({
                    'project': 'Task project cannot be changed.',
                })

        request = self.context.get('request')
        workspace = self.context.get('workspace')
        if request is None or workspace is None:
            return attrs

        membership = WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=request.user,
        ).first()
        if (
            membership is not None
            and membership.role == WorkspaceMembership.Role.MEMBER
        ):
            blocked = [
                field
                for field in self.initial_data
                if field != 'status'
            ]
            if blocked:
                raise serializers.ValidationError({
                    field: (
                        'Members can only change the status of '
                        'their assigned tasks.'
                    )
                    for field in blocked
                })

        return attrs


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = [
            'id',
            'task',
            'user',
            'content',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'task', 'user', 'created_at', 'updated_at']


class WriteCommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ['content',]

    def validate_content(self, value):
        value = value.strip()
        if value == '':
            raise serializers.ValidationError('Comment text cannot be empty.')
        return value
