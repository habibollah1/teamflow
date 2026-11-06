from rest_framework import serializers
from django.contrib.auth import get_user_model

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


User = get_user_model()

class WorkspaceMemberAddSerializer(serializers.Serializer):
    username = serializers.CharField()

    def validate_username(self, value):
        try:
            user = User.objects.get(username=value)
        except User.DoesNotExist:
            raise serializers.ValidationError(
                'User with this username does not exist.'
            )

        return user

    def validate(self, attrs):
        workspace = self.context['workspace']
        user = attrs['username']

        if WorkspaceMembership.objects.filter(
            workspace=workspace,
            user=user,
        ).exists():
            raise serializers.ValidationError(
                'This user is already a member of this workspace.'
            )

        return attrs

    def create(self, validated_data):
        user = validated_data['username']
        workspace = self.context['workspace']

        return WorkspaceMembership.objects.create(
            workspace=workspace,
            user=user,
            role=WorkspaceMembership.Role.MEMBER,
        )


class WorkspaceTransferOwnershipSerializer(serializers.Serializer):
    new_owner_id = serializers.IntegerField()

    def validate_new_owner_id(self, value):
        workspace = self.context['workspace']
        requester = self.context['request'].user

        if value == requester.id:
            raise serializers.ValidationError(
                'You are already the owner of this workspace.'
            )

        membership = WorkspaceMembership.objects.filter(
            workspace=workspace,
            user_id=value,
        ).first()

        if membership is None:
            raise serializers.ValidationError(
                'The selected user is not a member of this workspace.'
            )

        if membership.role not in [
            WorkspaceMembership.Role.ADMIN,
            WorkspaceMembership.Role.MEMBER,
        ]:
            raise serializers.ValidationError(
                'The selected user cannot become the owner.'
            )

        return value
