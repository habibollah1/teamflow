
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Workspace, WorkspaceMembership


User = get_user_model()


class WorkspaceListAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='test_user',
            password='TestPassword123!'
        )

        self.other_user = User.objects.create_user(
            username='other_user',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Test Workspace',
            description='Workspace for API testing',
            created_by=self.user,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.url = '/api/workspaces/'

    def test_authenticated_user_sees_only_own_workspaces(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], self.workspace.id)

    def test_user_without_membership_receives_empty_list(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_unauthenticated_user_cannot_access_workspaces(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class WorkspaceCreateAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='workspace_creator',
            password='TestPassword123!'
        )

        self.url = '/api/workspaces/create/'

        self.client.force_authenticate(user=self.user)

    def test_authenticated_user_can_create_workspace(self):
        data = {
            'name': 'New Workspace',
            'description': 'Created through API',
        }

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertTrue(
            Workspace.objects.filter(
                name='New Workspace',
                created_by=self.user,
            ).exists()
        )

    def test_workspace_creator_automatically_becomes_owner(self):
        data = {
            'name': 'Owner Workspace',
            'description': 'Testing automatic ownership',
        }

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        workspace = Workspace.objects.get(
            name='Owner Workspace'
        )

        membership = WorkspaceMembership.objects.get(
            workspace=workspace,
            user=self.user,
        )

        self.assertEqual(
            membership.role,
            WorkspaceMembership.Role.OWNER,
        )

    def test_workspace_creation_is_rolled_back_if_membership_creation_fails(self):
        data = {
            'name': 'Rollback Workspace',
            'description': 'Testing atomic transaction',
        }

        with patch(
            'workspaces.views.WorkspaceMembership.objects.create',
            side_effect=Exception('Membership creation failed'),
        ):
            with self.assertRaises(Exception):
                self.client.post(
                    self.url,
                    data,
                    format='json',
                )

        self.assertFalse(
            Workspace.objects.filter(
                name='Rollback Workspace',
            ).exists()
        )

    def test_unauthenticated_user_cannot_create_workspace(self):
        self.client.force_authenticate(user=None)

        data = {
            'name': 'Unauthorized Workspace',
            'description': 'Should not be created',
        }

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class WorkspaceDetailAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='detail_user',
            password='TestPassword123!'
        )

        self.other_user = User.objects.create_user(
            username='other_detail_user',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Detail Workspace',
            description='Testing workspace details',
            created_by=self.user,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceMembership.Role.OWNER,
        )

        self.url = f'/api/workspaces/{self.workspace.id}/'

    def test_member_can_retrieve_workspace_details(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], 'Detail Workspace')

    def test_non_member_cannot_retrieve_workspace_details(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_retrieve_workspace_details(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class WorkspaceUpdateAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='update_owner',
            password='TestPassword123!'
        )

        self.admin = User.objects.create_user(
            username='update_admin',
            password='TestPassword123!'
        )

        self.member = User.objects.create_user(
            username='update_member',
            password='TestPassword123!'
        )

        self.other_user = User.objects.create_user(
            username='other_update_user',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Original Workspace',
            description='Original description',
            created_by=self.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.admin,
            role=WorkspaceMembership.Role.ADMIN,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.url = f'/api/workspaces/{self.workspace.id}/update/'

    def test_owner_can_update_workspace_with_put(self):
        self.client.force_authenticate(user=self.owner)

        data = {
            'name': 'Updated Workspace',
            'description': 'Updated description',
        }

        response = self.client.put(self.url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.workspace.refresh_from_db()

        self.assertEqual(self.workspace.name, 'Updated Workspace')
        self.assertEqual(self.workspace.description, 'Updated description')

    def test_owner_can_partially_update_workspace_with_patch(self):
        self.client.force_authenticate(user=self.owner)

        data = {
            'name': 'Patched Workspace',
        }

        response = self.client.patch(self.url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.workspace.refresh_from_db()

        self.assertEqual(self.workspace.name, 'Patched Workspace')
        self.assertEqual(self.workspace.description, 'Original description')

    def test_admin_can_update_workspace(self):
        self.client.force_authenticate(user=self.admin)

        data = {
            'name': 'Admin Updated Workspace',
        }

        response = self.client.patch(self.url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.workspace.refresh_from_db()

        self.assertEqual(self.workspace.name, 'Admin Updated Workspace')

    def test_member_cannot_update_workspace(self):
        self.client.force_authenticate(user=self.member)

        data = {
            'name': 'Unauthorized Update',
        }

        response = self.client.patch(self.url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_member_cannot_update_workspace(self):
        self.client.force_authenticate(user=self.other_user)

        data = {
            'name': 'Unauthorized Update',
        }

        response = self.client.patch(self.url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_update_workspace(self):
        data = {
            'name': 'Unauthorized Update',
        }

        response = self.client.patch(self.url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class WorkspaceDeleteAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='delete_owner',
            password='TestPassword123!'
        )

        self.admin = User.objects.create_user(
            username='delete_admin',
            password='TestPassword123!'
        )

        self.member = User.objects.create_user(
            username='delete_member',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Delete Workspace',
            description='Testing workspace deletion',
            created_by=self.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.admin,
            role=WorkspaceMembership.Role.ADMIN,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.url = f'/api/workspaces/{self.workspace.id}/delete/'

    def test_owner_can_delete_workspace(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Workspace.objects.filter(id=self.workspace.id).exists()
        )

    def test_deleting_workspace_removes_projects_tasks_and_comments(self):
        from notifications.models import Notification
        from projects.models import Project
        from tasks.models import Comment, Task

        project = Project.objects.create(
            workspace=self.workspace,
            name='Cascade',
            key='CASC',
            created_by=self.owner,
        )
        task = Task.objects.create(
            project=project,
            title='Cascade task',
            created_by=self.owner,
        )
        comment = Comment.objects.create(
            task=task,
            user=self.member,
            content='Cascade comment',
        )
        notification = Notification.objects.create(
            recipient=self.admin,
            actor=self.member,
            verb=Notification.Verb.COMMENT_ADDED,
            task=task,
            comment=comment,
        )

        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())
        notification.refresh_from_db()
        self.assertIsNone(notification.task_id)
        self.assertIsNone(notification.comment_id)

    def test_admin_cannot_delete_workspace(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(
            Workspace.objects.filter(id=self.workspace.id).exists()
        )

    def test_member_cannot_delete_workspace(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(
            Workspace.objects.filter(id=self.workspace.id).exists()
        )

    def test_unauthenticated_user_cannot_delete_workspace(self):
        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(
            Workspace.objects.filter(id=self.workspace.id).exists()
        )


class WorkspaceMemberListAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='members_owner',
            password='TestPassword123!'
        )

        self.member = User.objects.create_user(
            username='members_member',
            password='TestPassword123!'
        )

        self.outsider = User.objects.create_user(
            username='members_outsider',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Members Workspace',
            description='Testing member list',
            created_by=self.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.url = f'/api/workspaces/{self.workspace.id}/members/'

    def test_workspace_member_can_see_all_members(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_response_contains_username_and_role(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        usernames = [item['username'] for item in response.data]

        self.assertIn('members_owner', usernames)
        self.assertIn('members_member', usernames)

    def test_non_member_cannot_see_workspace_members(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_see_workspace_members(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)



class WorkspaceMemberAddAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='add_owner',
            password='TestPassword123!'
        )

        self.admin = User.objects.create_user(
            username='add_admin',
            password='TestPassword123!'
        )

        self.member = User.objects.create_user(
            username='add_member',
            password='TestPassword123!'
        )

        self.other_user = User.objects.create_user(
            username='add_other',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Add Member Workspace',
            description='Workspace for add member tests',
            created_by=self.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.admin,
            role=WorkspaceMembership.Role.ADMIN,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/members/add/'
        )

    def test_owner_can_add_member(self):
        self.client.force_authenticate(user=self.owner)

        new_user = User.objects.create_user(
            username='new_user_owner',
            password='TestPassword123!'
        )

        response = self.client.post(
            self.url,
            {'username': new_user.username},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        membership = WorkspaceMembership.objects.get(
            workspace=self.workspace,
            user=new_user,
        )

        self.assertEqual(
            membership.role,
            WorkspaceMembership.Role.MEMBER,
        )

    def test_admin_can_add_member(self):
        self.client.force_authenticate(user=self.admin)

        new_user = User.objects.create_user(
            username='new_user_admin',
            password='TestPassword123!'
        )

        response = self.client.post(
            self.url,
            {'username': new_user.username},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            WorkspaceMembership.objects.filter(
                workspace=self.workspace,
                user=new_user,
                role=WorkspaceMembership.Role.MEMBER,
            ).exists()
        )

    def test_member_cannot_add_member(self):
        self.client.force_authenticate(user=self.member)

        new_user = User.objects.create_user(
            username='new_user_member',
            password='TestPassword123!'
        )

        response = self.client.post(
            self.url,
            {'username': new_user.username},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_non_member_cannot_add_member(self):
        self.client.force_authenticate(user=self.other_user)

        new_user = User.objects.create_user(
            username='new_user_other',
            password='TestPassword123!'
        )

        response = self.client.post(
            self.url,
            {'username': new_user.username},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_add_member(self):
        new_user = User.objects.create_user(
            username='new_user_unauth',
            password='TestPassword123!'
        )

        response = self.client.post(
            self.url,
            {'username': new_user.username},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_cannot_add_nonexistent_user(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            self.url,
            {'username': 'nonexistent_user'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_add_existing_member_again(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            self.url,
            {'username': self.admin.username},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )


class WorkspaceMemberRemoveAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner",
            password="testpass123"
        )

        self.admin = User.objects.create_user(
            username="admin",
            password="testpass123"
        )

        self.member = User.objects.create_user(
            username="member",
            password="testpass123"
        )

        self.other_user = User.objects.create_user(
            username="other",
            password="testpass123"
        )

        self.workspace = Workspace.objects.create(
            name="Test Workspace",
            created_by=self.owner
        )

        self.create_membership(
            self.owner,
            WorkspaceMembership.Role.OWNER
        )

        self.admin_membership = self.create_membership(
            self.admin,
            WorkspaceMembership.Role.ADMIN
        )

        self.member_membership = self.create_membership(
            self.member,
            WorkspaceMembership.Role.MEMBER
        )

    def create_membership(self, user, role):
        return WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=user,
            role=role
        )

    def remove_url(self, membership):
        return (
            f"/api/workspaces/{self.workspace.id}/"
            f"members/{membership.id}/"
        )

    def test_owner_can_remove_member(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            self.remove_url(self.member_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            WorkspaceMembership.objects.filter(
                id=self.member_membership.id
            ).exists()
        )

    def test_owner_can_remove_admin(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            self.remove_url(self.admin_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_owner_cannot_remove_himself(self):
        owner_membership = WorkspaceMembership.objects.get(
            workspace=self.workspace,
            user=self.owner
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            self.remove_url(owner_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_remove_member(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(
            self.remove_url(self.member_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_admin_cannot_remove_another_admin(self):
        another_admin = User.objects.create_user(
            username="admin2",
            password="testpass123"
        )

        another_admin_membership = self.create_membership(
            another_admin,
            WorkspaceMembership.Role.ADMIN
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(
            self.remove_url(another_admin_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_remove_owner(self):
        owner_membership = WorkspaceMembership.objects.get(
            workspace=self.workspace,
            user=self.owner
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(
            self.remove_url(owner_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_cannot_remove_another_member(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(
            self.remove_url(self.admin_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_member_cannot_remove_workspace_member(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.client.delete(
            self.remove_url(self.member_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_remove_member(self):
        response = self.client.delete(
            self.remove_url(self.member_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cannot_remove_nonexistent_membership(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            f"/api/workspaces/{self.workspace.id}/members/99999/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_removing_membership_does_not_delete_user(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            self.remove_url(self.member_membership)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertTrue(
            User.objects.filter(id=self.member.id).exists()
        )


class WorkspaceLeaveAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='leave_owner',
            password='TestPassword123!'
        )

        self.admin = User.objects.create_user(
            username='leave_admin',
            password='TestPassword123!'
        )

        self.member = User.objects.create_user(
            username='leave_member',
            password='TestPassword123!'
        )

        self.outsider = User.objects.create_user(
            username='leave_outsider',
            password='TestPassword123!'
        )

        self.workspace = Workspace.objects.create(
            name='Leave Workspace',
            created_by=self.owner,
        )

        self.owner_membership = self.create_membership(
            self.owner,
            self.workspace,
            WorkspaceMembership.Role.OWNER,
        )

        self.admin_membership = self.create_membership(
            self.admin,
            self.workspace,
            WorkspaceMembership.Role.ADMIN,
        )

        self.member_membership = self.create_membership(
            self.member,
            self.workspace,
            WorkspaceMembership.Role.MEMBER,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/members/me/'
        )

    def create_membership(self, user, workspace, role):
        return WorkspaceMembership.objects.create(
            workspace=workspace,
            user=user,
            role=role,
        )

    def test_member_can_leave_workspace(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            WorkspaceMembership.objects.filter(
                id=self.member_membership.id
            ).exists()
        )

    def test_admin_can_leave_workspace(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            WorkspaceMembership.objects.filter(
                id=self.admin_membership.id
            ).exists()
        )

    def test_owner_cannot_leave_workspace(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            WorkspaceMembership.objects.filter(
                id=self.owner_membership.id
            ).exists()
        )

    def test_non_member_cannot_leave_workspace(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_leave_workspace(self):
        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_leaving_workspace_does_not_delete_user(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertTrue(
            User.objects.filter(id=self.member.id).exists()
        )

    def test_leaving_workspace_does_not_affect_other_memberships(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        another_membership = self.create_membership(
            self.member,
            another_workspace,
            WorkspaceMembership.Role.ADMIN,
        )

        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertTrue(
            WorkspaceMembership.objects.filter(
                id=another_membership.id
            ).exists()
        )

    def test_leaving_workspace_does_not_delete_other_members(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertTrue(
            WorkspaceMembership.objects.filter(
                id=self.owner_membership.id
            ).exists()
        )

        self.assertTrue(
            WorkspaceMembership.objects.filter(
                id=self.admin_membership.id
            ).exists()
        )

    def test_cannot_leave_nonexistent_workspace(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(
            '/api/workspaces/99999/members/me/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )


class WorkspaceTransferOwnershipAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner',
            password='testpass123',
        )
        self.admin = User.objects.create_user(
            username='admin',
            password='testpass123',
        )
        self.member = User.objects.create_user(
            username='member',
            password='testpass123',
        )
        self.outsider = User.objects.create_user(
            username='outsider',
            password='testpass123',
        )

        self.workspace = Workspace.objects.create(
            name='Test Workspace',
            created_by=self.owner,
        )

        self.owner_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )

        self.admin_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.admin,
            role=WorkspaceMembership.Role.ADMIN,
        )

        self.member_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/transfer-ownership/'
        )

    def transfer(self, user, new_owner_id):
        self.client.force_authenticate(user=user)
        return self.client.post(
            self.url,
            {'new_owner_id': new_owner_id},
            format='json',
        )

    def test_owner_can_transfer_ownership_to_member(self):
        response = self.transfer(
            self.owner,
            self.member.id,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.owner_membership.refresh_from_db()
        self.member_membership.refresh_from_db()

        self.assertEqual(
            self.owner_membership.role,
            WorkspaceMembership.Role.MEMBER,
        )
        self.assertEqual(
            self.member_membership.role,
            WorkspaceMembership.Role.OWNER,
        )

    def test_owner_can_transfer_ownership_to_admin(self):
        response = self.transfer(
            self.owner,
            self.admin.id,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.owner_membership.refresh_from_db()
        self.admin_membership.refresh_from_db()

        self.assertEqual(
            self.owner_membership.role,
            WorkspaceMembership.Role.MEMBER,
        )
        self.assertEqual(
            self.admin_membership.role,
            WorkspaceMembership.Role.OWNER,
        )

    def test_non_owner_cannot_transfer_ownership(self):
        response = self.transfer(
            self.admin,
            self.member.id,
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_cannot_transfer_ownership(self):
        response = self.transfer(
            self.member,
            self.admin.id,
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_cannot_transfer_ownership_to_self(self):
        response = self.transfer(
            self.owner,
            self.owner.id,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_cannot_transfer_ownership_to_non_member(self):
        response = self.transfer(
            self.owner,
            self.outsider.id,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_cannot_transfer_ownership_to_invalid_user(self):
        response = self.transfer(
            self.owner,
            999999,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unauthenticated_user_cannot_transfer_ownership(self):
        response = self.client.post(
            self.url,
            {'new_owner_id': self.member.id},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_transfer_does_not_delete_memberships(self):
        response = self.transfer(
            self.owner,
            self.member.id,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            WorkspaceMembership.objects.filter(
                workspace=self.workspace
            ).count(),
            3,
        )

    def test_transfer_preserves_single_owner(self):
        response = self.transfer(
            self.owner,
            self.member.id,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        owner_count = WorkspaceMembership.objects.filter(
            workspace=self.workspace,
            role=WorkspaceMembership.Role.OWNER,
        ).count()

        self.assertEqual(owner_count, 1)

    def test_transfer_to_another_workspace_member_is_not_allowed(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=another_workspace,
            user=self.outsider,
            role=WorkspaceMembership.Role.MEMBER,
        )

        response = self.transfer(
            self.owner,
            self.outsider.id,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_failed_transfer_does_not_change_roles(self):
        response = self.transfer(
            self.owner,
            self.outsider.id,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.owner_membership.refresh_from_db()
        self.member_membership.refresh_from_db()

        self.assertEqual(
            self.owner_membership.role,
            WorkspaceMembership.Role.OWNER,
        )
        self.assertEqual(
            self.member_membership.role,
            WorkspaceMembership.Role.MEMBER,
        )


class MembershipTaskUnassignTests(APITestCase):
    def setUp(self):
        from projects.models import Project
        from tasks.models import Task

        self.Project = Project
        self.Task = Task
        self.owner = User.objects.create_user(
            username='unassign_owner',
            password='TestPassword123!',
        )
        self.admin = User.objects.create_user(
            username='unassign_admin',
            password='TestPassword123!',
        )
        self.member = User.objects.create_user(
            username='unassign_member',
            password='TestPassword123!',
        )
        self.other_member = User.objects.create_user(
            username='unassign_other',
            password='TestPassword123!',
        )
        self.workspace = Workspace.objects.create(
            name='Unassign Workspace',
            created_by=self.owner,
        )
        self.other_workspace = Workspace.objects.create(
            name='Other Unassign Workspace',
            created_by=self.owner,
        )
        self.owner_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )
        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.admin,
            role=WorkspaceMembership.Role.ADMIN,
        )
        self.member_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.other_member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        WorkspaceMembership.objects.create(
            workspace=self.other_workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )
        WorkspaceMembership.objects.create(
            workspace=self.other_workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Main',
            key='MAIN',
            created_by=self.owner,
        )
        self.other_project = Project.objects.create(
            workspace=self.other_workspace,
            name='Other',
            key='OTHR',
            created_by=self.owner,
        )
        self.member_task = Task.objects.create(
            project=self.project,
            title='Member task',
            assigned_to=self.member,
            created_by=self.owner,
        )
        self.other_member_task = Task.objects.create(
            project=self.project,
            title='Other member task',
            assigned_to=self.other_member,
            created_by=self.owner,
        )
        self.other_workspace_task = Task.objects.create(
            project=self.other_project,
            title='Other workspace task',
            assigned_to=self.member,
            created_by=self.owner,
        )

    def test_leave_clears_only_this_workspace_assignments(self):
        self.client.force_authenticate(user=self.member)
        response = self.client.delete(
            f'/api/workspaces/{self.workspace.id}/members/me/'
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.member_task.refresh_from_db()
        self.other_member_task.refresh_from_db()
        self.other_workspace_task.refresh_from_db()
        self.assertIsNone(self.member_task.assigned_to_id)
        self.assertEqual(self.other_member_task.assigned_to_id, self.other_member.id)
        self.assertEqual(self.other_workspace_task.assigned_to_id, self.member.id)
        self.assertTrue(self.Task.objects.filter(pk=self.member_task.pk).exists())

    def test_owner_removal_clears_assignments(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(
            f'/api/workspaces/{self.workspace.id}/members/'
            f'{self.member_membership.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.member_task.refresh_from_db()
        self.other_member_task.refresh_from_db()
        self.other_workspace_task.refresh_from_db()
        self.assertIsNone(self.member_task.assigned_to_id)
        self.assertEqual(self.other_member_task.assigned_to_id, self.other_member.id)
        self.assertEqual(self.other_workspace_task.assigned_to_id, self.member.id)

    def test_admin_removal_clears_assignments(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(
            f'/api/workspaces/{self.workspace.id}/members/'
            f'{self.member_membership.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.member_task.refresh_from_db()
        self.assertIsNone(self.member_task.assigned_to_id)
        self.assertTrue(
            self.Task.objects.filter(pk=self.member_task.pk).exists()
        )

    def test_failed_leave_does_not_leave_partial_unassignment(self):
        self.client.force_authenticate(user=self.member)
        with patch.object(
            WorkspaceMembership,
            'delete',
            side_effect=RuntimeError('stop'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.delete(
                    f'/api/workspaces/{self.workspace.id}/members/me/'
                )

        self.member_task.refresh_from_db()
        self.assertEqual(self.member_task.assigned_to_id, self.member.id)
        self.assertTrue(
            WorkspaceMembership.objects.filter(
                pk=self.member_membership.pk,
            ).exists()
        )


class MembershipAdminDeleteTests(APITestCase):
    def setUp(self):
        from projects.models import Project
        from tasks.models import Comment, Task

        self.Task = Task
        self.Comment = Comment
        self.staff = User.objects.create_superuser(
            username='membership_staff',
            email='staff@example.com',
            password='TestPassword123!',
        )
        self.member = User.objects.create_user(
            username='admin_delete_member',
            password='TestPassword123!',
        )
        self.other_member = User.objects.create_user(
            username='admin_delete_other',
            password='TestPassword123!',
        )
        self.workspace = Workspace.objects.create(
            name='Admin Delete Workspace',
            created_by=self.staff,
        )
        self.other_workspace = Workspace.objects.create(
            name='Other Admin Workspace',
            created_by=self.staff,
        )
        self.member_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        self.other_member_membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.other_member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        WorkspaceMembership.objects.create(
            workspace=self.other_workspace,
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        project = Project.objects.create(
            workspace=self.workspace,
            name='Main',
            key='MAIN',
            created_by=self.staff,
        )
        other_project = Project.objects.create(
            workspace=self.other_workspace,
            name='Other',
            key='OTHR',
            created_by=self.staff,
        )
        self.member_task = Task.objects.create(
            project=project,
            title='Member task',
            assigned_to=self.member,
            created_by=self.staff,
        )
        self.other_member_task = Task.objects.create(
            project=project,
            title='Other member task',
            assigned_to=self.other_member,
            created_by=self.staff,
        )
        self.other_workspace_task = Task.objects.create(
            project=other_project,
            title='Other workspace task',
            assigned_to=self.member,
            created_by=self.staff,
        )
        self.comment = Comment.objects.create(
            task=self.member_task,
            user=self.member,
            content='Keep this comment',
        )
        self.client.force_login(self.staff)

    def test_admin_delete_clears_only_this_workspace_assignments(self):
        url = reverse(
            'admin:workspaces_workspacemembership_delete',
            args=[self.member_membership.pk],
        )

        response = self.client.post(url, {'post': 'yes'})

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertFalse(
            WorkspaceMembership.objects.filter(
                pk=self.member_membership.pk,
            ).exists()
        )
        self.member_task.refresh_from_db()
        self.other_member_task.refresh_from_db()
        self.other_workspace_task.refresh_from_db()
        self.comment.refresh_from_db()
        self.assertIsNone(self.member_task.assigned_to_id)
        self.assertEqual(
            self.other_member_task.assigned_to_id,
            self.other_member.id,
        )
        self.assertEqual(
            self.other_workspace_task.assigned_to_id,
            self.member.id,
        )
        self.assertTrue(self.Task.objects.filter(pk=self.member_task.pk).exists())
        self.assertEqual(self.comment.content, 'Keep this comment')

    def test_admin_bulk_delete_clears_assignments_for_selected_members(self):
        url = reverse('admin:workspaces_workspacemembership_changelist')

        response = self.client.post(
            url,
            {
                'action': 'delete_selected',
                'post': 'yes',
                '_selected_action': [
                    self.member_membership.pk,
                    self.other_member_membership.pk,
                ],
            },
        )

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertFalse(
            WorkspaceMembership.objects.filter(
                pk__in=[
                    self.member_membership.pk,
                    self.other_member_membership.pk,
                ],
            ).exists()
        )
        self.member_task.refresh_from_db()
        self.other_member_task.refresh_from_db()
        self.other_workspace_task.refresh_from_db()
        self.assertIsNone(self.member_task.assigned_to_id)
        self.assertIsNone(self.other_member_task.assigned_to_id)
        self.assertEqual(
            self.other_workspace_task.assigned_to_id,
            self.member.id,
        )
        self.assertTrue(self.Comment.objects.filter(pk=self.comment.pk).exists())

    def test_failed_admin_delete_rolls_back_unassignment(self):
        url = reverse(
            'admin:workspaces_workspacemembership_delete',
            args=[self.member_membership.pk],
        )
        with patch(
            'django.contrib.admin.options.ModelAdmin.delete_model',
            side_effect=RuntimeError('stop'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(url, {'post': 'yes'})

        self.member_task.refresh_from_db()
        self.assertEqual(self.member_task.assigned_to_id, self.member.id)
        self.assertTrue(
            WorkspaceMembership.objects.filter(
                pk=self.member_membership.pk,
            ).exists()
        )

    def test_failed_admin_bulk_delete_rolls_back_every_unassignment(self):
        url = reverse('admin:workspaces_workspacemembership_changelist')
        with patch(
            'django.contrib.admin.options.ModelAdmin.delete_queryset',
            side_effect=RuntimeError('stop'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    url,
                    {
                        'action': 'delete_selected',
                        'post': 'yes',
                        '_selected_action': [
                            self.member_membership.pk,
                            self.other_member_membership.pk,
                        ],
                    },
                )

        self.member_task.refresh_from_db()
        self.other_member_task.refresh_from_db()
        self.assertEqual(self.member_task.assigned_to_id, self.member.id)
        self.assertEqual(
            self.other_member_task.assigned_to_id,
            self.other_member.id,
        )
        self.assertEqual(
            WorkspaceMembership.objects.filter(
                pk__in=[
                    self.member_membership.pk,
                    self.other_member_membership.pk,
                ],
            ).count(),
            2,
        )
