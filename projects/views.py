from django.db import IntegrityError, transaction
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from .permissions import CanManageWorkspaceProjects
from workspaces.models import Workspace

from .models import Project
from .serializers import ProjectCreateSerializer, ProjectListSerializer, ProjectUpdateSerializer

PROJECT_KEY_CONSTRAINT = 'unique_project_key_per_workspace'


def raise_if_duplicate_project_key(exc):
    cause = exc.__cause__
    diag = getattr(cause, 'diag', None)
    if getattr(diag, 'constraint_name', None) != PROJECT_KEY_CONSTRAINT:
        raise
    raise ValidationError({
        'key': 'This project key is already used in this workspace.',
    }) from exc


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

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as exc:
            raise_if_duplicate_project_key(exc)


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

        try:
            with transaction.atomic():
                serializer.save(
                    workspace=workspace,
                    created_by=self.request.user,
                )
        except IntegrityError as exc:
            raise_if_duplicate_project_key(exc)
