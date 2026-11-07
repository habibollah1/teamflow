from django.urls import path

from .views import (
    WorkspaceProjectListView,
)


urlpatterns = [
    path(
        'workspaces/<int:workspace_id>/projects/',
        WorkspaceProjectListView.as_view(),
        name='workspace-project-list',
    )
]
