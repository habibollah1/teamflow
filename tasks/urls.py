from django.urls import path

from .views import TaskCreateView, TaskDetailView, TaskListView, TaskStatisticsView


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
]
