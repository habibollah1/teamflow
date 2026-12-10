from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiResponse,
)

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


@extend_schema(
    summary='List my workspaces',
    description='Returns all workspaces where the authenticated user is a member.',
    tags=['Workspaces'],
)
class WorkspaceListView(generics.ListAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Workspace.objects.none()

        return Workspace.objects.filter(
            memberships__user=self.request.user
        )


@extend_schema(
    summary='Create workspace',
    description=(
        'Creates a new workspace. '
        'The authenticated user automatically becomes its owner.'
    ),
    tags=['Workspaces'],
    responses={
        201: WorkspaceSerializer,
        400: OpenApiResponse(description='Invalid workspace data.'),
    },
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


@extend_schema(
    summary='Retrieve workspace',
    description='Returns details of a workspace where the user is a member.',
    tags=['Workspaces'],
)
class WorkspaceDetailView(generics.RetrieveAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user
        )


@extend_schema(
    summary='Update workspace',
    description='Only workspace owners and admins can update workspace details.',
    tags=['Workspaces'],
    responses={
        200: WorkspaceSerializer,
        403: OpenApiResponse(description='Only owners and admins can update the workspace.'),
    },
)
class WorkspaceUpdateView(generics.UpdateAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated, IsWorkspaceOwnerOrAdmin]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user
        )


@extend_schema(
    summary='Delete workspace',
    description='Only the workspace owner can delete the workspace.',
    tags=['Workspaces'],
    responses={
        204: None,
        403: OpenApiResponse(description='Only the workspace owner can delete it.'),
    },
)
class WorkspaceDeleteView(generics.DestroyAPIView):

    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user,
            memberships__role=WorkspaceMembership.Role.OWNER,
        )


@extend_schema(
    summary='List workspace members',
    description='Returns all members of a workspace. Only workspace members can access this endpoint.',
    tags=['Workspace Members'],
)
class WorkspaceMemberListView(generics.ListAPIView):

    serializer_class = WorkspaceMembershipSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return WorkspaceMembership.objects.none()

        workspace = get_object_or_404(
            Workspace.objects.filter(memberships__user=self.request.user),
            pk=self.kwargs['pk'],
        )

        return WorkspaceMembership.objects.filter(
            workspace=workspace
        ).select_related('user')



@extend_schema(
    summary='Add workspace member',
    description=(
        'Adds an existing user to the workspace. '
        'The user is assigned the MEMBER role automatically. '
        'Only workspace owners and admins can perform this operation.'
    ),
    request=WorkspaceMemberAddSerializer,
    responses={
        201: WorkspaceMembershipSerializer,
        400: OpenApiResponse(description='User does not exist or is already a member.'),
        403: OpenApiResponse(description='Insufficient permissions.'),
    },
    tags=['Workspace Members'],
)
class WorkspaceMemberAddView(APIView):
    permission_classes = [
        IsAuthenticated,
        IsWorkspaceOwnerOrAdmin,
    ]

    @extend_schema(
        request=WorkspaceMemberAddSerializer,
        responses={201: WorkspaceMembershipSerializer},
    )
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


@extend_schema(
    summary='Remove workspace member',
    description=(
        'Removes a member from the workspace. '
        'Owners can remove admins and regular members. '
        'Admins can only remove regular members. '
        'Users cannot remove themselves through this endpoint.'
    ),
    responses={
        204: None,
        403: OpenApiResponse(description='Insufficient permissions.'),
    },
    tags=['Workspace Members'],
)
class WorkspaceMemberRemoveView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = WorkspaceMembershipSerializer

    queryset = WorkspaceMembership.objects.all()

    lookup_url_kwarg = "membership_id"

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return WorkspaceMembership.objects.none()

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


@extend_schema(
    summary='Leave workspace',
    description=(
        'Allows the authenticated user to leave a workspace. '
        'The workspace owner must transfer ownership before leaving.'
    ),
    request=None,
    responses={
        204: None,
        403: OpenApiResponse(description='Workspace owners must transfer ownership first.'),
    },
    tags=['Workspace Members'],
)
class WorkspaceLeaveView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None,
        responses={204: None},
    )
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


@extend_schema(
    summary='Transfer workspace ownership',
    description=(
        'Transfers workspace ownership to another existing workspace member. '
        'The new owner must currently have the ADMIN or MEMBER role. '
        'The previous owner becomes a regular MEMBER.'
    ),
    request=WorkspaceTransferOwnershipSerializer,
    responses={
        200: WorkspaceMembershipSerializer,
        400: OpenApiResponse(description='Invalid or ineligible new owner.'),
        403: OpenApiResponse(description='Only the current owner can transfer ownership.'),
    },
    tags=['Workspace Members'],
)
class WorkspaceTransferOwnershipView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=WorkspaceTransferOwnershipSerializer,
        responses={200: WorkspaceMembershipSerializer},
    )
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
