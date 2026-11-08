from django.urls import path

from .views import TaskDetailView, TaskListView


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
]
