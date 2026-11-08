from django.urls import path

from .views import (
    WorkspaceProjectCreateView,
    WorkspaceProjectDetailView,
    WorkspaceProjectListView,
)


urlpatterns = [
    path(
        'workspaces/<int:workspace_id>/projects/',
        WorkspaceProjectListView.as_view(),
        name='workspace-project-list',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/',
        WorkspaceProjectDetailView.as_view(),
        name='workspace-project-detail',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/create/',
        WorkspaceProjectCreateView.as_view(),
        name='workspace-project-create',
    ),
]
