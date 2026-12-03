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
from notifications.models import Notification
from notifications.services import create_notification

from projects.models import Project
from .paginations import TaskPagination
from .permissions import IsCommentAccessPermissions, IsTaskWorkspaceAccess
from .models import Comment, Task
from .serializers import CommentSerializer, TaskCreateSerializer, TaskDetailSerializer, TaskListSerializer, TaskUpdateSerializer, WriteCommentSerializer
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

        return Task.objects.filter(project=project).order_by(
            'created_at',
            'id',
        )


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

    def perform_update(self, serializer):
        old_assignee = serializer.instance.assigned_to
        old_status = serializer.instance.status

        task = serializer.save()

        new_assignee = task.assigned_to
        new_status = task.status

        # Task assignment notification
        if (
            old_assignee != new_assignee
            and new_assignee is not None
        ):
            create_notification(
                recipient=new_assignee,
                actor=self.request.user,
                verb=Notification.Verb.TASK_ASSIGNED,
                task=task,
            )

        if old_status != new_status:
            recipients = []
            if task.assigned_to_id:
                recipients.append(task.assigned_to)
            if (
                task.created_by_id
                and task.created_by_id != task.assigned_to_id
            ):
                recipients.append(task.created_by)
            for recipient in recipients:
                create_notification(
                    recipient=recipient,
                    actor=self.request.user,
                    verb=Notification.Verb.TASK_STATUS_CHANGED,
                    task=task,
                )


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
        task = serializer.save(
            project=self.get_project(),
            created_by=self.request.user,
        )
        if task.assigned_to is not None:
            create_notification(
                recipient=task.assigned_to,
                actor=self.request.user,
                verb=Notification.Verb.TASK_ASSIGNED,
                task=task,
            )


class CommentListCreateView(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]

    def get_task(self):
        return get_object_or_404(
            Task.objects.select_related('project__workspace').filter(
                pk=self.kwargs['task_id'],
                project__workspace__memberships__user=self.request.user,
                project_id=self.kwargs['project_id'],
                project__workspace_id=self.kwargs['workspace_id'],
            ))

    def get_queryset(self):
        task = self.get_task()

        return Comment.objects.filter(task=task)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return WriteCommentSerializer
        return CommentSerializer

    def perform_create(self, serializer):
        comment = serializer.save(
            task=self.get_task(),
            user=self.request.user,
        )

        create_notification(
            recipient=comment.task.created_by,
            actor=self.request.user,
            verb=Notification.Verb.COMMENT_ADDED,
            task=comment.task,
            comment=comment,
        )


class CommentDetailView(generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ['head', 'get', 'options', 'patch', 'delete']
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated, IsCommentAccessPermissions]

    def get_queryset(self):
        return Comment.objects.filter(
            task_id=self.kwargs['task_id'],
            task__project_id=self.kwargs['project_id'],
            task__project__workspace_id=self.kwargs['workspace_id'],
            task__project__workspace__memberships__user=self.request.user,
        )

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return WriteCommentSerializer
        return CommentSerializer
