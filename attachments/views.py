from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework import status
from django.http import FileResponse

from projects.models import Project
from tasks.models import Task
from workspaces.models import Workspace
from .serializers import AttachmentSerializer, AttachmentUploadSerializer
from .models import Attachment
from .permissions import AttachmentPermissions


class AttachmentViewSet(ModelViewSet):
    parser_classes = [
    MultiPartParser,
    FormParser,
]
    http_method_names = ['get', 'head', 'options', 'delete', 'post']
    permission_classes = [IsAuthenticated, AttachmentPermissions]

    def get_workspace(self):
        parent = self.get_parent()

        if isinstance(parent, Task):
            return parent.project.workspace

        elif isinstance(parent, Project):
            return parent.workspace

        return parent

    def get_workspace_by_id(self):
        return get_object_or_404(
            Workspace.objects.filter(
                id=self.kwargs['workspace_id'],
                memberships__user=self.request.user,
            )
        )

    def get_project(self):
        return get_object_or_404(
            Project.objects.filter(
                id=self.kwargs['project_id'],
                workspace_id=self.kwargs['workspace_id'],
                workspace__memberships__user=self.request.user,
            )
        )

    def get_task(self):
        return get_object_or_404(
            Task.objects.filter(
                id=self.kwargs['task_id'],
                project_id=self.kwargs['project_id'],
                project__workspace_id=self.kwargs['workspace_id'],
                project__workspace__memberships__user=self.request.user,
            )
        )

    def get_parent(self):
        if 'task_id' in self.kwargs:
            return self.get_task()
        elif 'project_id' in self.kwargs:
            return self.get_project()
        else:
            return self.get_workspace_by_id()

    def get_queryset(self):
        if 'task_id' in self.kwargs:
            return Attachment.objects.filter(
                task=self.get_task(),
            )

        elif 'project_id' in self.kwargs:
            return Attachment.objects.filter(
                project=self.get_project(),
            )

        else:
            return Attachment.objects.filter(
                workspace=self.get_workspace(),
            )

    def get_serializer_class(self):
        if self.action == 'create':
            return AttachmentUploadSerializer
        return AttachmentSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()

        parent = self.get_parent()

        if isinstance(parent, Task):
            parent_field = 'task'

        elif isinstance(parent, Project):
            parent_field = 'project'

        else:
            parent_field = 'workspace'

        context['parent'] = parent
        context['parent_field'] = parent_field

        return context

    def perform_create(self, serializer):
        serializer.save()

    def perform_destroy(self, instance):
        instance.file.delete(save=False)
        instance.delete()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        self.perform_create(serializer)

        response_serializer = AttachmentSerializer(
            serializer.instance,
            context=self.get_serializer_context(),
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )

    def download(self, request, *args, **kwargs):
        attachment = self.get_object()

        file = attachment.file.open('rb')

        return FileResponse(
            file,
            as_attachment=True,
            filename=attachment.original_name,
            content_type=attachment.content_type or 'application/octet-stream',
        )