from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response

from projects.models import Project
from .paginatoins import TaskPagination
from .permissions import IsTaskWorkspaceAccess
from .models import Task
from .serializers import TaskCreateSerializer, TaskDetailSerializer, TaskListSerializer, TaskUpdateSerializer
from workspaces.models import WorkspaceMembership


class TaskStatisticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, workspace_id, project_id):
        project = get_object_or_404(
            Project.objects.filter(
                workspace__memberships__user=request.user
            ),
            pk=project_id,
            workspace_id=workspace_id,
        )

        statistics = Task.objects.filter(
            project=project).aggregate(
            total_tasks=Count('id'),
            todo=Count(
                'id',
                filter=Q(status=Task.Status.TODO)
            ),

            in_progress=Count(
                'id',
                filter=Q(status=Task.Status.IN_PROGRESS)
            ),

            review=Count(
                'id',
                filter=Q(status=Task.Status.REVIEW)
            ),

            done=Count(
                'id',
                filter=Q(status=Task.Status.DONE)
            ),

            overdue=Count(
                'id',
                filter=(
                    Q(due_date__lt=timezone.now())
                    & ~Q(status=Task.Status.DONE)
                    & Q(due_date__isnull=False)
                )
            ),
        )

        return Response(statistics)


class TaskListView(generics.ListAPIView):
    serializer_class = TaskListSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = TaskPagination

    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter,]

    filterset_fields = ['status', 'priority', 'assigned_to']

    search_fields = ['title', 'description']

    ordering_fields = ['created_at', 'due_date', 'title']

    def get_queryset(self):
        project = get_object_or_404(
            Project.objects.filter(
                workspace__memberships__user=self.request.user,
            ),
            pk=self.kwargs['project_id'],
            workspace_id=self.kwargs['workspace_id'],
        )

        return Task.objects.filter(project=project)


class TaskDetailView(generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ['get', 'patch', 'head', 'options', 'delete']
    serializer_class = TaskDetailSerializer
    permission_classes = [IsAuthenticated,  IsTaskWorkspaceAccess]

    def get_queryset(self):
        project = get_object_or_404(
            Project.objects.filter(
                workspace__memberships__user=self.request.user,
            ),
            pk=self.kwargs['project_id'],
            workspace_id=self.kwargs['workspace_id'],
        )
        return Task.objects.filter(project=project).order_by('id')

    def get_serializer_class(self):
            if self.request.method == 'PATCH':
                return TaskUpdateSerializer

            return TaskDetailSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()

        membership = get_object_or_404(
            WorkspaceMembership.objects.select_related('workspace'),
            workspace_id=self.kwargs['workspace_id'],
            user=self.request.user,
        )

        context['workspace'] = membership.workspace

        return context


class TaskCreateView(generics.CreateAPIView):
    serializer_class = TaskCreateSerializer
    permission_classes = [IsAuthenticated]

    def get_workspace_membership(self):
        return get_object_or_404(
            WorkspaceMembership.objects.select_related('workspace'),
            workspace_id=self.kwargs['workspace_id'],
            user=self.request.user,
        )

    def get_project(self):
        membership = self.get_workspace_membership()

        if membership.role not in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
        ]:
            raise PermissionDenied(
                'You do not have permission to create tasks.'
            )

        return get_object_or_404(
            Project,
            pk=self.kwargs['project_id'],
            workspace=membership.workspace,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = self.get_workspace_membership()
        context['workspace'] = membership.workspace
        return context

    def perform_create(self, serializer):
        serializer.save(
            project=self.get_project(),
            created_by=self.request.user,
        )
