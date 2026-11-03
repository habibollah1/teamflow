from rest_framework import serializers

from .models import Workspace


class WorkspaceSerializer(serializers.ModelSerializer):

    class Meta:
        model = Workspace

        fields = ['id', 'name', 'description', 'created_at',]
        read_only_fields = ['id', 'created_at',]



class WorkspaceCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Workspace
        fields = ['name', 'description']