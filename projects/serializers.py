from rest_framework import serializers

from .models import Project


class ProjectListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = [
            'id',
            'name',
            'key',
            'description',
            'created_at',
        ]


class ProjectCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Project
        fields = [
            'id',
            'name',
            'key',
            'description',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def validate_key(self, value):
        workspace = self.context['workspace']

        value = value.strip().upper()

        if not value:
            raise serializers.ValidationError(
                'Project key cannot be empty.'
            )

        if not value.isalnum() or not value.isascii():
            raise serializers.ValidationError(
                'Project key can only contain English letters and numbers.'
            )

        if Project.objects.filter(
            workspace=workspace,
            key=value,
        ).exists():
            raise serializers.ValidationError(
                'This project key is already used in this workspace.'
            )

        return value


class ProjectUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ['id', 'name', 'key', 'description', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_key(self, value):
        value = value.strip().upper()

        if not value:
            raise serializers.ValidationError(
                'Project key cannot be empty.'
            )

        if not value.isalnum() or not value.isascii():
            raise serializers.ValidationError(
                'Project key can only contain English letters and numbers.'
            )

        if Project.objects.filter(
            workspace=self.instance.workspace,
            key=value,
        ).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError(
                'This project key is already used in this workspace.'
            )

        return value