from django.urls import path

from .views import WorkspaceCreateView, WorkspaceDetailView, WorkspaceListView, WorkspaceUpdateView


urlpatterns = [
    path('', WorkspaceListView.as_view(), name='workspace-list'),
    path('create/', WorkspaceCreateView.as_view(), name='workspace-create'),
    path('<int:pk>/', WorkspaceDetailView.as_view(), name='workspace-detail'),
    path('<int:pk>/update/', WorkspaceUpdateView.as_view(), name='workspace-update'),
]