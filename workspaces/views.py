from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Workspace, WorkspaceMembership
from .serializers import (
    WorkspaceMemberAddSerializer,
    WorkspaceMembershipSerializer,
    WorkspaceSerializer, 
    WorkspaceCreateSerializer
    )
from .permissions import IsWorkspaceOwnerOrAdmin


class WorkspaceListView(generics.ListAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user
        )


class WorkspaceCreateView(generics.CreateAPIView):

    serializer_class = WorkspaceCreateSerializer
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def perform_create(self, serializer):
        workspace = serializer.save(
            created_by=self.request.user
        )

        WorkspaceMembership.objects.create(
            workspace=workspace,
            user=self.request.user,
            role=WorkspaceMembership.Role.OWNER,
        )


class WorkspaceDetailView(generics.RetrieveAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user
        )


class WorkspaceUpdateView(generics.UpdateAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated, IsWorkspaceOwnerOrAdmin]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user
        )


class WorkspaceDeleteView(generics.DestroyAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user,
            memberships__role=WorkspaceMembership.Role.OWNER,
        )


class WorkspaceMemberListView(generics.ListAPIView):

    serializer_class = WorkspaceMembershipSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        workspace = get_object_or_404(
            Workspace.objects.filter(memberships__user=self.request.user),
            pk=self.kwargs['pk'],
        )

        return WorkspaceMembership.objects.filter(
            workspace=workspace
        ).select_related('user')



class WorkspaceMemberAddView(APIView):
    permission_classes = [
        IsAuthenticated,
        IsWorkspaceOwnerOrAdmin,
    ]

    def post(self, request, pk):
        workspace = get_object_or_404(
            Workspace.objects.filter(
                memberships__user=request.user
            ),
            pk=pk,
        )

        self.check_object_permissions(request, workspace)

        serializer = WorkspaceMemberAddSerializer(
            data=request.data,
            context={'workspace': workspace},
        )

        serializer.is_valid(raise_exception=True)

        membership = serializer.save()

        response_serializer = WorkspaceMembershipSerializer(
            membership
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )