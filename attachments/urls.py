from django.urls import path

from .views import AttachmentViewSet


workspace_attachments = AttachmentViewSet.as_view({
    'get': 'list',
    'post': 'create',
})

workspace_attachment_detail = AttachmentViewSet.as_view({
    'get': 'retrieve',
    'delete': 'destroy',
})

urlpatterns = [
    path(
        'workspaces/<int:workspace_id>/attachments/',
        workspace_attachments,
        name='workspace-attachments',
    ),
    path(
        'workspaces/<int:workspace_id>/attachments/<int:pk>/',
        workspace_attachment_detail,
        name='workspace-attachment-detail',
    ),
    path(
        "workspaces/<int:workspace_id>/attachments/<int:pk>/download/",
        AttachmentViewSet.as_view({"get": "download"}),
        name="workspace-attachment-download",
        ),
]