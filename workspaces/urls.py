from django.urls import path

from .views import WorkspaceCreateView, WorkspaceListView


urlpatterns = [
    path('', WorkspaceListView.as_view(), name='workspace-list'),
    path('create/', WorkspaceCreateView.as_view(), name='workspace-create'),
]