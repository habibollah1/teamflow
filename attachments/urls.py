from django.urls import path

from .views import AttachmentViewSet


workspace_attachment_list = AttachmentViewSet.as_view({
    'get': 'list',
    'post': 'create',
})

workspace_attachment_detail = AttachmentViewSet.as_view({
    'get': 'retrieve',
    'delete': 'destroy',
})

project_attachment_list = AttachmentViewSet.as_view({
    'get': 'list',
    'post': 'create',
})

project_attachment_detail = AttachmentViewSet.as_view({
    'get': 'retrieve',
    'delete': 'destroy',
})

task_attachment_list = AttachmentViewSet.as_view({
    'get': 'list',
    'post': 'create',
})

task_attachment_detail = AttachmentViewSet.as_view({
    'get': 'retrieve',
    'delete': 'destroy',
})

attachment_download = AttachmentViewSet.as_view({
    'get': 'download',
})


urlpatterns = [
    # Workspace attachments
    path(
        'workspaces/<int:workspace_id>/attachments/',
        workspace_attachment_list,
        name='workspace-attachments',
    ),
    path(
        'workspaces/<int:workspace_id>/attachments/<int:pk>/',
        workspace_attachment_detail,
        name='workspace-attachment-detail',
    ),
    path(
        'workspaces/<int:workspace_id>/attachments/<int:pk>/download/',
        attachment_download,
        name='workspace-attachment-download',
    ),

    # Project attachments
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/attachments/',
        project_attachment_list,
        name='project-attachments',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/attachments/<int:pk>/',
        project_attachment_detail,
        name='project-attachment-detail',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/attachments/<int:pk>/download/',
        attachment_download,
        name='project-attachment-download',
    ),

    # Task attachments
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/<int:task_id>/attachments/',
        task_attachment_list,
        name='task-attachments',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/<int:task_id>/attachments/<int:pk>/',
        task_attachment_detail,
        name='task-attachment-detail',
    ),
    path(
        'workspaces/<int:workspace_id>/projects/<int:project_id>/tasks/<int:task_id>/attachments/<int:pk>/download/',
        attachment_download,
        name='task-attachment-download',
    ),
]
