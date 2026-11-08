
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from projects.models import Project
from tasks.models import Task
from tasks.serializers import TaskDetailSerializer, TaskListSerializer


class TaskListView(generics.ListAPIView):
    serializer_class = TaskListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        project = get_object_or_404(
            Project.objects.filter(
                workspace__memberships__user=self.request.user,
            ),
            pk=self.kwargs['project_id'],
            workspace_id=self.kwargs['workspace_id'],
        )

        return Task.objects.filter(project=project)


class TaskDetailView(generics.RetrieveAPIView):
    serializer_class = TaskDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        project = get_object_or_404(
            Project.objects.filter(
                workspace__memberships__user=self.request.user,
            ),
            pk=self.kwargs['project_id'],
            workspace_id=self.kwargs['workspace_id'],
        )

        return Task.objects.filter(project=project)