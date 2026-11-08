from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from .permissions import CanManageWorkspaceProjects
from workspaces.models import Workspace

from .models import Project
from .serializers import ProjectCreateSerializer, ProjectListSerializer, ProjectUpdateSerializer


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


class WorkspaceProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    http_method_names = [
    'get',
    'patch',
    'delete',
    'head',
    'options',
    ]

    serializer_class = ProjectListSerializer
    permission_classes = [
        IsAuthenticated,
        CanManageWorkspaceProjects,
    ]
    lookup_url_kwarg = 'project_id'

    def get_serializer_class(self):
        if self.request.method == 'PATCH':
            return ProjectUpdateSerializer

        return ProjectListSerializer

    def get_queryset(self):
        workspace = get_object_or_404(
            Workspace.objects.filter(
                memberships__user=self.request.user
            ),
            pk=self.kwargs['workspace_id'],
        )
        return Project.objects.filter(workspace=workspace)


class WorkspaceProjectCreateView(generics.CreateAPIView):
    serializer_class = ProjectCreateSerializer
    permission_classes = [
        IsAuthenticated,
        CanManageWorkspaceProjects,
    ]

    def get_workspace(self):
        return get_object_or_404(
            Workspace.objects.filter(
                memberships__user=self.request.user
            ),
            pk=self.kwargs['workspace_id'],
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['workspace'] = self.get_workspace()
        return context

    def perform_create(self, serializer):
        workspace = self.get_workspace()

        self.check_object_permissions(
            self.request,
            workspace,
        )

        serializer.save(
            workspace=workspace,
            created_by=self.request.user,
        )