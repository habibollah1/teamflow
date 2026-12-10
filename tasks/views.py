from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from notifications.models import Notification
from notifications.services import create_notification
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    inline_serializer,
    OpenApiParameter,
    OpenApiResponse,
)

from projects.models import Project
from .paginations import TaskPagination
from .permissions import IsCommentAccessPermissions, IsTaskWorkspaceAccess
from .models import Comment, Task
from .serializers import CommentSerializer, TaskCreateSerializer, TaskDetailSerializer, TaskListSerializer, TaskUpdateSerializer, WriteCommentSerializer
from workspaces.models import WorkspaceMembership


TaskStatisticsSerializer = inline_serializer(
    name='TaskStatistics',
    fields={
        'total_tasks': serializers.IntegerField(),
        'todo': serializers.IntegerField(),
        'in_progress': serializers.IntegerField(),
        'review': serializers.IntegerField(),
        'done': serializers.IntegerField(),
        'overdue': serializers.IntegerField(),
    },
)

class TaskStatisticsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Get task statistics',
        description=(
            'Returns task counts for a project, including total tasks, '
            'tasks by status, and overdue tasks.'
        ),
        request=None,
        responses={
            200: TaskStatisticsSerializer,
            404: OpenApiResponse(description='Project not found.'),
        },
        tags=['Tasks'],
    )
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


@extend_schema_view(
    get=extend_schema(
        summary='List project tasks',
        description=(
            'Returns paginated tasks belonging to a project. '
            'Supports filtering by status, priority and assigned user, '
            'searching by title and description, and ordering by '
            'creation date, due date or title.'
        ),
        parameters=[
            OpenApiParameter(
                name='status',
                description='Filter tasks by status.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='priority',
                description='Filter tasks by priority.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='assigned_to',
                description='Filter tasks by assigned user ID.',
                required=False,
                type=int,
            ),
            OpenApiParameter(
                name='search',
                description='Search in task title and description.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='ordering',
                description=(
                    'Order by created_at, due_date or title. '
                    'Prefix with - for descending order.'
                ),
                required=False,
                type=str,
            ),
        ],
        responses={
            200: TaskListSerializer(many=True),
        },
        tags=['Tasks'],
    ),
)
class TaskListView(generics.ListAPIView):
    serializer_class = TaskListSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = TaskPagination

    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter,]

    filterset_fields = ['status', 'priority', 'assigned_to']

    search_fields = ['title', 'description']

    ordering_fields = ['created_at', 'due_date', 'title']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Task.objects.none()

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


@extend_schema_view(
    get=extend_schema(
        summary='Retrieve task details',
        responses={200: TaskDetailSerializer},
        tags=['Tasks'],
    ),
    patch=extend_schema(
        summary='Update a task',
        description=(
            'Updates task fields. Workspace owners and admins can update '
            'all editable fields. Members can only change the status '
            'of tasks assigned to them.'
        ),
        request=TaskUpdateSerializer,
        responses={
            200: TaskUpdateSerializer,
            400: OpenApiResponse(description='Invalid task data.'),
            403: OpenApiResponse(description='Permission denied.'),
        },
        tags=['Tasks'],
    ),
    delete=extend_schema(
        summary='Delete a task',
        description='Only workspace owners and admins can delete tasks.',
        request=None,
        responses={
            204: None,
            403: OpenApiResponse(description='Permission denied.'),
        },
        tags=['Tasks'],
    ),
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


@extend_schema_view(
    post=extend_schema(
        summary='Create a task',
        description=(
            'Creates a task in the specified project. '
            'Only workspace owners and admins can create tasks. '
            'The assigned user must be a member of the workspace.'
        ),
        request=TaskCreateSerializer,
        responses={
            201: TaskCreateSerializer,
            400: OpenApiResponse(description='Invalid task data.'),
            403: OpenApiResponse(description='Permission denied.'),
        },
        tags=['Tasks'],
    ),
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


@extend_schema_view(
    get=extend_schema(
        summary='List task comments',
        description='Returns comments belonging to a task.',
        responses={200: CommentSerializer(many=True)},
        tags=['Task Comments'],
    ),
    post=extend_schema(
        summary='Add a comment',
        description='Adds a comment to a task.',
        request=WriteCommentSerializer,
        responses={
            201: CommentSerializer,
            400: OpenApiResponse(description='Comment content is invalid.'),
        },
        tags=['Task Comments'],
    ),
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
        if getattr(self, 'swagger_fake_view', False):
            return Comment.objects.none()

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


@extend_schema_view(
    get=extend_schema(
        summary='Retrieve a comment',
        responses={200: CommentSerializer},
        tags=['Task Comments'],
    ),
    patch=extend_schema(
        summary='Update a comment',
        description='Only the comment author can edit their comment.',
        request=WriteCommentSerializer,
        responses={
            200: CommentSerializer,
            403: OpenApiResponse(description='Permission denied.'),
        },
        tags=['Task Comments'],
    ),
    delete=extend_schema(
        summary='Delete a comment',
        description=(
            'The comment author can delete their own comment. '
            'Workspace owners and admins can delete any comment.'
        ),
        request=None,
        responses={
            204: None,
            403: OpenApiResponse(description='Permission denied.'),
        },
        tags=['Task Comments'],
    ),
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
