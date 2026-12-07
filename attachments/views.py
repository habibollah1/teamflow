from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework import status
from django.http import FileResponse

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
        return get_object_or_404(
            Workspace.objects.filter(
                id=self.kwargs['workspace_id'],
                memberships__user=self.request.user,
            )
        )

    def get_queryset(self):
        return Attachment.objects.filter(
            workspace=self.get_workspace(),
        )

    def get_serializer_class(self):
        if self.action == 'create':
            return AttachmentUploadSerializer
        return AttachmentSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['parent'] = self.get_workspace()
        context['parent_field'] = 'workspace'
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