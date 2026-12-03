from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from django.urls import reverse

from projects.models import Project
from workspaces.models import Workspace, WorkspaceMembership


User = get_user_model()


class ProjectListAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='project_owner',
            password='TestPassword123!',
        )

        self.member = User.objects.create_user(
            username='project_member',
            password='TestPassword123!',
        )

        self.outsider = User.objects.create_user(
            username='project_outsider',
            password='TestPassword123!',
        )

        self.workspace = Workspace.objects.create(
            name='Test Workspace',
            description='Workspace for project tests',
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

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Website',
            key='WEB',
            description='Website project',
            created_by=self.owner,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/projects/'
        )

    def test_workspace_member_can_list_projects(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]['id'],
            self.project.id,
        )

    def test_owner_can_list_projects(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

    def test_non_member_cannot_list_workspace_projects(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_list_projects(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_list_contains_only_projects_of_requested_workspace(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        Project.objects.create(
            workspace=another_workspace,
            name='Mobile App',
            key='MOB',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]['id'],
            self.project.id,
        )


class ProjectDetailAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='detail_owner',
            password='TestPassword123!',
        )
        self.member = User.objects.create_user(
            username='detail_member',
            password='TestPassword123!',
        )
        self.outsider = User.objects.create_user(
            username='detail_outsider',
            password='TestPassword123!',
        )

        self.workspace = Workspace.objects.create(
            name='Detail Workspace',
            description='Workspace for detail tests',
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

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Website',
            key='WEB',
            description='Website project',
            created_by=self.owner,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/'
        )

    def test_workspace_member_can_retrieve_project(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.project.id)
        self.assertEqual(response.data['name'], 'Website')

    def test_workspace_owner_can_retrieve_project(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_non_member_cannot_retrieve_project(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_retrieve_project(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_cannot_retrieve_project_from_another_workspace(self):
        self.client.force_authenticate(user=self.member)

        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            description='Another workspace',
            created_by=self.owner,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Mobile App',
            key='MOB',
            description='Mobile application',
            created_by=self.owner,
        )

        url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{another_project.id}/'
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_nonexistent_project_returns_404(self):
        self.client.force_authenticate(user=self.member)

        url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/99999/'
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ProjectCreateAPITests(APITestCase):

    def setUp(self):
        User = get_user_model()

        self.owner = User.objects.create_user(
            username='create_owner',
            password='testpass123',
        )

        self.admin = User.objects.create_user(
            username='create_admin',
            password='testpass123',
        )

        self.member = User.objects.create_user(
            username='create_member',
            password='testpass123',
        )

        self.outsider = User.objects.create_user(
            username='create_outsider',
            password='testpass123',
        )

        self.workspace = Workspace.objects.create(
            name='Create Workspace',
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

        self.url = reverse(
            'workspace-project-create',
            kwargs={'workspace_id': self.workspace.id},
        )

        self.data = {
            'name': 'Website',
            'key': 'WEB',
            'description': 'Website project',
        }

    def test_owner_can_create_project(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(Project.objects.count(), 1)

        project = Project.objects.get()

        self.assertEqual(project.workspace, self.workspace)
        self.assertEqual(project.created_by, self.owner)
        self.assertEqual(project.name, 'Website')
        self.assertEqual(project.key, 'WEB')

    def test_admin_can_create_project(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(Project.objects.count(), 1)

    def test_member_cannot_create_project(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.post(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertEqual(Project.objects.count(), 0)

    def test_non_member_cannot_create_project(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.post(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertEqual(Project.objects.count(), 0)

    def test_unauthenticated_user_cannot_create_project(self):
        response = self.client.post(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.assertEqual(Project.objects.count(), 0)

    def test_project_key_is_normalized(self):
        self.client.force_authenticate(user=self.owner)

        data = self.data.copy()
        data['key'] = ' web '

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        project = Project.objects.get()

        self.assertEqual(project.key, 'WEB')

    def test_duplicate_project_key_in_same_workspace_is_rejected(self):
        self.client.force_authenticate(user=self.owner)

        self.client.post(
            self.url,
            self.data,
            format='json',
        )

        duplicate_data = {
            'name': 'Another Website',
            'key': 'WEB',
            'description': 'Another project',
        }

        response = self.client.post(
            self.url,
            duplicate_data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(Project.objects.count(), 1)

    def test_project_key_must_contain_only_english_letters_and_numbers(self):
        self.client.force_authenticate(user=self.owner)

        data = self.data.copy()
        data['key'] = 'WEB-1'

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(Project.objects.count(), 0)


class ProjectUpdateAPITests(APITestCase):

    def setUp(self):
        User = get_user_model()

        self.owner = User.objects.create_user(
            username='update_owner',
            password='testpass123',
        )

        self.admin = User.objects.create_user(
            username='update_admin',
            password='testpass123',
        )

        self.member = User.objects.create_user(
            username='update_member',
            password='testpass123',
        )

        self.outsider = User.objects.create_user(
            username='update_outsider',
            password='testpass123',
        )

        self.workspace = Workspace.objects.create(
            name='Update Workspace',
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

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Website',
            key='WEB',
            description='Website project',
            created_by=self.owner,
        )

        self.url = reverse(
            'workspace-project-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
            },
        )

        self.data = {
            'name': 'Updated Website',
            'key': 'NEW',
            'description': 'Updated description',
        }

    def test_owner_can_update_project(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.project.refresh_from_db()

        self.assertEqual(self.project.name, 'Updated Website')
        self.assertEqual(self.project.key, 'NEW')
        self.assertEqual(
            self.project.description,
            'Updated description',
        )

    def test_admin_can_update_project(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_member_cannot_update_project(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_non_member_cannot_update_project(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.patch(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_update_project(self):
        response = self.client.patch(
            self.url,
            self.data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_member_can_retrieve_project(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_project_key_is_normalized(self):
        self.client.force_authenticate(user=self.owner)

        data = {'key': ' new '}

        response = self.client.patch(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.project.refresh_from_db()

        self.assertEqual(self.project.key, 'NEW')

    def test_duplicate_project_key_in_same_workspace_is_rejected(self):
        Project.objects.create(
            workspace=self.workspace,
            name='Another Project',
            key='APP',
            description='Another project',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'key': 'APP'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_project_key_must_contain_only_english_letters_and_numbers(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'key': 'WEB-1'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_project_can_be_updated_with_partial_data(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'name': 'New Name'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.project.refresh_from_db()

        self.assertEqual(self.project.name, 'New Name')
        self.assertEqual(self.project.key, 'WEB')
        self.assertEqual(
            self.project.description,
            'Website project',
        )
    def test_put_method_is_not_allowed(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.put(
            self.url,
            {},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class ProjectDeleteAPITests(APITestCase):

    def setUp(self):
        User = get_user_model()

        self.owner = User.objects.create_user(
            username='delete_owner',
            password='testpass123',
        )

        self.admin = User.objects.create_user(
            username='delete_admin',
            password='testpass123',
        )

        self.member = User.objects.create_user(
            username='delete_member',
            password='testpass123',
        )

        self.outsider = User.objects.create_user(
            username='delete_outsider',
            password='testpass123',
        )

        self.workspace = Workspace.objects.create(
            name='Delete Workspace',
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

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Website',
            key='WEB',
            description='Website project',
            created_by=self.owner,
        )

        self.url = reverse(
            'workspace-project-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
            },
        )

    def test_owner_can_delete_project(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Project.objects.filter(pk=self.project.pk).exists()
        )

    def test_admin_can_delete_project(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Project.objects.filter(pk=self.project.pk).exists()
        )

    def test_member_cannot_delete_project(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            Project.objects.filter(pk=self.project.pk).exists()
        )

    def test_non_member_cannot_delete_project(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertTrue(
            Project.objects.filter(pk=self.project.pk).exists()
        )

    def test_unauthenticated_user_cannot_delete_project(self):
        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.assertTrue(
            Project.objects.filter(pk=self.project.pk).exists()
        )

    def test_cannot_delete_project_from_another_workspace(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='APP',
            description='Another project',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertTrue(
            Project.objects.filter(pk=another_project.pk).exists()
        )

    def test_deleting_project_removes_tasks_and_comments_and_nulls_notifications(self):
        from notifications.models import Notification
        from tasks.models import Comment, Task

        task = Task.objects.create(
            project=self.project,
            title='Cascade',
            created_by=self.owner,
        )
        comment = Comment.objects.create(
            task=task,
            user=self.owner,
            content='Cascade comment',
        )
        notification = Notification.objects.create(
            recipient=self.member,
            actor=self.owner,
            verb=Notification.Verb.COMMENT_ADDED,
            task=task,
            comment=comment,
        )

        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())
        notification.refresh_from_db()
        self.assertIsNone(notification.task_id)
        self.assertIsNone(notification.comment_id)


class ProjectIntegrityAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='integrity_owner',
            password='TestPassword123!',
        )
        self.outsider = User.objects.create_user(
            username='integrity_outsider',
            password='TestPassword123!',
        )
        self.workspace = Workspace.objects.create(
            name='Integrity Workspace',
            created_by=self.owner,
        )
        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )
        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Website',
            key='WEB',
            created_by=self.owner,
        )

    def test_duplicate_key_integrity_error_returns_400(self):
        from unittest.mock import patch

        self.client.force_authenticate(user=self.owner)
        url = reverse(
            'workspace-project-create',
            kwargs={'workspace_id': self.workspace.id},
        )
        with patch(
            'projects.serializers.ProjectCreateSerializer.validate_key',
            lambda serializer, value: value.strip().upper(),
        ):
            response = self.client.post(
                url,
                {
                    'name': 'Duplicate',
                    'key': 'web',
                    'description': 'Duplicate key',
                },
                format='json',
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('key', response.data)
        self.assertEqual(
            Project.objects.filter(workspace=self.workspace, key='WEB').count(),
            1,
        )

    def test_duplicate_key_on_update_returns_400(self):
        from unittest.mock import patch

        other = Project.objects.create(
            workspace=self.workspace,
            name='Mobile',
            key='APP',
            created_by=self.owner,
        )
        self.client.force_authenticate(user=self.owner)
        url = reverse(
            'workspace-project-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': other.id,
            },
        )
        with patch(
            'projects.serializers.ProjectUpdateSerializer.validate_key',
            lambda serializer, value: value.strip().upper(),
        ):
            response = self.client.patch(
                url,
                {'key': 'web'},
                format='json',
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('key', response.data)
        other.refresh_from_db()
        self.assertEqual(other.key, 'APP')

    def test_unrelated_integrity_error_is_not_hidden_on_create(self):
        from unittest.mock import patch

        from django.db import IntegrityError

        def raise_other(*args, **kwargs):
            cause = Exception('other constraint')
            cause.diag = type(
                'Diag',
                (),
                {'constraint_name': 'projects_project_workspace_id_fkey'},
            )()
            raise IntegrityError('fk') from cause

        self.client.force_authenticate(user=self.owner)
        url = reverse(
            'workspace-project-create',
            kwargs={'workspace_id': self.workspace.id},
        )
        with patch(
            'projects.serializers.ProjectCreateSerializer.save',
            side_effect=raise_other,
        ):
            with self.assertRaises(IntegrityError):
                self.client.post(
                    url,
                    {
                        'name': 'Should Not Save',
                        'key': 'NEW',
                        'description': 'Other error',
                    },
                    format='json',
                )

        self.assertFalse(
            Project.objects.filter(name='Should Not Save').exists()
        )

    def test_unrelated_integrity_error_is_not_hidden_on_update(self):
        from unittest.mock import patch

        from django.db import IntegrityError

        def raise_other(*args, **kwargs):
            cause = Exception('other constraint')
            cause.diag = type(
                'Diag',
                (),
                {'constraint_name': 'projects_project_created_by_id_fkey'},
            )()
            raise IntegrityError('fk') from cause

        self.client.force_authenticate(user=self.owner)
        url = reverse(
            'workspace-project-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
            },
        )
        with patch(
            'projects.serializers.ProjectUpdateSerializer.save',
            side_effect=raise_other,
        ):
            with self.assertRaises(IntegrityError):
                self.client.patch(
                    url,
                    {'name': 'Broken Update'},
                    format='json',
                )

        self.project.refresh_from_db()
        self.assertEqual(self.project.name, 'Website')
        self.assertEqual(self.project.key, 'WEB')

    def test_project_permission_requires_membership_without_queryset(self):
        from rest_framework.test import APIRequestFactory

        from projects.permissions import CanManageWorkspaceProjects

        request = APIRequestFactory().get('/')
        request.user = self.outsider
        self.assertFalse(
            CanManageWorkspaceProjects().has_object_permission(
                request,
                None,
                self.project,
            )
        )

    def test_project_workspace_cannot_change_after_create(self):
        from django.core.exceptions import ValidationError

        other = Workspace.objects.create(
            name='Elsewhere',
            created_by=self.owner,
        )
        self.project.workspace = other
        with self.assertRaises(ValidationError):
            self.project.full_clean()
