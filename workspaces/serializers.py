from rest_framework import serializers

from .models import Workspace, WorkspaceMembership


class WorkspaceSerializer(serializers.ModelSerializer):

    class Meta:
        model = Workspace

        fields = ['id', 'name', 'description', 'created_at',]
        read_only_fields = ['id', 'created_at',]



class WorkspaceCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Workspace
        fields = ['name', 'description']


class WorkspaceMembershipSerializer(serializers.ModelSerializer):

    username = serializers.CharField(
        source='user.username',
        read_only=True
    )

    class Meta:
        model = WorkspaceMembership
        fields = [
            'id',
            'user',
            'username',
            'role',
            'joined_at',
        ]
        read_only_fields = fields