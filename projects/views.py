from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from workspaces.models import Workspace

from .models import Project
from .serializers import ProjectListSerializer


class WorkspaceProjectListView(generics.ListAPIView):

    serializer_class = ProjectListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        workspace = get_object_or_404(
            Workspace.objects.filter(
                memberships__user=self.request.user
            ),
            pk=self.kwargs['workspace_id'],
        )

        return Project.objects.filter(workspace=workspace)


class WorkspaceProjectDetailView(generics.RetrieveAPIView):

    serializer_class = ProjectListSerializer
    permission_classes = [IsAuthenticated]

    lookup_url_kwarg = 'project_id'

    def get_queryset(self):
        workspace = get_object_or_404(
            Workspace.objects.filter(
                memberships__user=self.request.user
            ),
            pk=self.kwargs['workspace_id'],
        )

        return Project.objects.filter(workspace=workspace)