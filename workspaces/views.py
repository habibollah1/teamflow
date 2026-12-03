from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied

from tasks.models import Task
from .models import Workspace, WorkspaceMembership


def clear_assigned_tasks_for_membership(membership):
    Task.objects.filter(
        assigned_to_id=membership.user_id,
        project__workspace_id=membership.workspace_id,
    ).update(assigned_to=None)
from .serializers import (
    WorkspaceMemberAddSerializer,
    WorkspaceMembershipSerializer,
    WorkspaceSerializer, 
    WorkspaceCreateSerializer,
    WorkspaceTransferOwnershipSerializer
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


class WorkspaceMemberRemoveView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]

    queryset = WorkspaceMembership.objects.all()

    lookup_url_kwarg = "membership_id"

    def get_queryset(self):
        workspace_id = self.kwargs["workspace_id"]

        requester_membership = get_object_or_404(
            WorkspaceMembership,
            workspace_id=workspace_id,
            user=self.request.user
        )

        if requester_membership.role not in [
            WorkspaceMembership.Role.OWNER,
            WorkspaceMembership.Role.ADMIN,
        ]:
            raise PermissionDenied(
                "You do not have permission to remove members."
            )

        return WorkspaceMembership.objects.filter(
            workspace_id=workspace_id
        )

    def perform_destroy(self, instance):
        requester_membership = get_object_or_404(
            WorkspaceMembership,
            workspace_id=self.kwargs["workspace_id"],
            user=self.request.user
        )

        requester_role = requester_membership.role
        target_role = instance.role

        if instance.user_id == self.request.user.id:
            raise PermissionDenied(
                "Use the leave workspace endpoint to leave."
            )

        if requester_role == WorkspaceMembership.Role.OWNER:
            self._delete_membership(instance)
            return

        if requester_role == WorkspaceMembership.Role.ADMIN:
            if target_role != WorkspaceMembership.Role.MEMBER:
                raise PermissionDenied(
                    "Admins can only remove regular members."
                )

            self._delete_membership(instance)
            return

        raise PermissionDenied(
            "You do not have permission to remove members."
        )

    def _delete_membership(self, instance):
        with transaction.atomic():
            clear_assigned_tasks_for_membership(instance)
            instance.delete()


class WorkspaceLeaveView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def delete(self, request, workspace_id):
        membership = get_object_or_404(
            WorkspaceMembership.objects.select_for_update(),
            workspace_id=workspace_id,
            user=request.user,
        )

        if membership.role == WorkspaceMembership.Role.OWNER:
            raise PermissionDenied(
                "Owners must transfer ownership before leaving."
            )

        clear_assigned_tasks_for_membership(membership)
        membership.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceTransferOwnershipView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, workspace_id):
        workspace = get_object_or_404(
            Workspace.objects.select_for_update(),
            pk=workspace_id,
        )

        current_owner = get_object_or_404(
            WorkspaceMembership.objects.select_for_update(),
            workspace=workspace,
            user=request.user,
        )

        if current_owner.role != WorkspaceMembership.Role.OWNER:
            raise PermissionDenied(
                "Only the workspace owner can transfer ownership."
            )

        serializer = WorkspaceTransferOwnershipSerializer(
            data=request.data,
            context={
                'workspace': workspace,
                'request': request,
            },
        )
        serializer.is_valid(raise_exception=True)

        new_owner = get_object_or_404(
            WorkspaceMembership.objects.select_for_update(),
            workspace=workspace,
            user_id=serializer.validated_data['new_owner_id'],
        )

        if new_owner.role not in [
            WorkspaceMembership.Role.ADMIN,
            WorkspaceMembership.Role.MEMBER,
        ]:
            raise PermissionDenied(
                "The selected user cannot become the owner."
            )

        current_owner.role = WorkspaceMembership.Role.MEMBER
        new_owner.role = WorkspaceMembership.Role.OWNER

        WorkspaceMembership.objects.bulk_update(
            [current_owner, new_owner],
            ['role'],
        )

        return Response(
            WorkspaceMembershipSerializer(new_owner).data,
            status=status.HTTP_200_OK,
        )
