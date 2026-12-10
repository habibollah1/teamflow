from django.db import IntegrityError, transaction
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, OpenApiResponse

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


@extend_schema(
    summary='List workspace projects',
    description=(
        'Returns all projects belonging to a workspace. '
        'Only workspace members can access this endpoint.'
    ),
    tags=['Projects'],
)
class WorkspaceProjectListView(generics.ListAPIView):

    serializer_class = ProjectListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Project.objects.none()

        workspace = get_object_or_404(
            Workspace.objects.filter(
                memberships__user=self.request.user
            ),
            pk=self.kwargs['workspace_id'],
        )

        return Project.objects.filter(workspace=workspace)


@extend_schema(
    methods=['GET'],
    summary='Retrieve project',
    description='Returns project details. Only workspace members can access it.',
    responses={200: ProjectListSerializer},
    tags=['Projects'],
)
@extend_schema(
    methods=['PATCH'],
    summary='Update project',
    description=(
        'Updates project information. '
        'Only workspace owners and admins can perform this operation. '
        'Project keys are normalized to uppercase and must be unique '
        'within the workspace.'
    ),
    request=ProjectUpdateSerializer,
    responses={
        200: ProjectListSerializer,
        400: OpenApiResponse(description='Invalid project data or duplicate project key.'),
        403: OpenApiResponse(description='Only workspace owners and admins can update projects.'),
    },
    tags=['Projects'],
)
@extend_schema(
    methods=['DELETE'],
    summary='Delete project',
    description='Deletes a project. Only workspace owners and admins can perform this operation.',
    responses={
        204: None,
        403: OpenApiResponse(description='Only workspace owners and admins can delete projects.'),
    },
    tags=['Projects'],
)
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


@extend_schema(
    summary='Create project',
    description=(
        'Creates a project inside the specified workspace. '
        'Only workspace owners and admins can create projects. '
        'The project key is automatically normalized to uppercase '
        'and must be unique within the workspace.'
    ),
    request=ProjectCreateSerializer,
    responses={
        201: ProjectCreateSerializer,
        400: OpenApiResponse(description='Invalid project data or duplicate project key.'),
        403: OpenApiResponse(description='Only workspace owners and admins can create projects.'),
    },
    tags=['Projects'],
)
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
