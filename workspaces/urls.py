from django.urls import path

from .views import (
    WorkspaceCreateView,
    WorkspaceDeleteView,
    WorkspaceDetailView,
    WorkspaceLeaveView,
    WorkspaceListView,
    WorkspaceMemberAddView,
    WorkspaceMemberListView,
    WorkspaceMemberRemoveView,
    WorkspaceTransferOwnershipView,
    WorkspaceUpdateView,
)

urlpatterns = [
    path('', WorkspaceListView.as_view(), name='workspace-list'),
    path('create/', WorkspaceCreateView.as_view(), name='workspace-create'),
    path('<int:pk>/', WorkspaceDetailView.as_view(), name='workspace-detail'),
    path('<int:pk>/update/', WorkspaceUpdateView.as_view(), name='workspace-update'),
    path('<int:pk>/delete/', WorkspaceDeleteView.as_view(), name='workspace-delete'),
    path('<int:pk>/members/', WorkspaceMemberListView.as_view(), name='workspace-member-list',),
    path('<int:pk>/members/add/', WorkspaceMemberAddView.as_view(), name='workspace-member-add',),
    path("<int:workspace_id>/members/<int:membership_id>/", WorkspaceMemberRemoveView.as_view(), name="workspace-member-remove",),
    path('<int:workspace_id>/members/me/', WorkspaceLeaveView.as_view(), name='workspace-leave',),
    path('<int:workspace_id>/transfer-ownership/', WorkspaceTransferOwnershipView.as_view(), name='workspace-transfer-ownership',),
]