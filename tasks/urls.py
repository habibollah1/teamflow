from django.urls import path

from .views import TaskListView


urlpatterns = [
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/',
        TaskListView.as_view(),
        name='task-list',
    ),
]
