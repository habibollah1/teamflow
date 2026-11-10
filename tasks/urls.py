from django.urls import path

from .views import (
    CommentDetailView,
    CommentListCreateView,
    TaskCreateView,
    TaskDetailView,
    TaskListView,
    TaskStatisticsView
)

urlpatterns = [
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/',
        TaskListView.as_view(),
        name='task-list',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/<int:pk>/',
        TaskDetailView.as_view(),
        name='task-detail',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/create/',
        TaskCreateView.as_view(),
        name='task-create',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/statistics/',
        TaskStatisticsView.as_view(),
        name='task-statistics',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/<int:task_id>/comments/',
        CommentListCreateView.as_view(),
        name='comment-list-create',
    ),

    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/<int:task_id>/comments/<int:pk>/',
        CommentDetailView.as_view(),
        name='comment-detail',
    ),
]
