from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from workspaces.models import Workspace, WorkspaceMembership
from projects.models import Project
from .models import Task


User = get_user_model()


class TaskListAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='task_owner',
            password='TestPassword123!',
        )

        self.member = User.objects.create_user(
            username='task_member',
            password='TestPassword123!',
        )

        self.outsider = User.objects.create_user(
            username='task_outsider',
            password='TestPassword123!',
        )

        self.workspace = Workspace.objects.create(
            name='Test Workspace',
            description='Workspace for task tests',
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

        self.task = Task.objects.create(
            project=self.project,
            title='Build homepage',
            created_by=self.owner,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/'
        )

    def test_workspace_member_can_list_tasks(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], self.task.id)

    def test_workspace_owner_can_list_tasks(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_non_member_cannot_list_workspace_tasks(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_list_tasks(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_list_contains_only_tasks_of_requested_project(self):
        another_project = Project.objects.create(
            workspace=self.workspace,
            name='Mobile App',
            key='MOB',
            description='Mobile application project',
            created_by=self.owner,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Build mobile app',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], self.task.id)
        self.assertNotEqual(response.data[0]['id'], another_task.id)

    def test_project_from_another_workspace_returns_404(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            description='Another workspace',
            created_by=self.owner,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='OTH',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        wrong_url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{another_project.id}/tasks/'
        )

        response = self.client.get(wrong_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )


class TaskDetailAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='detail_owner',
            password='TestPassword123!',
        )

        self.admin = User.objects.create_user(
            username='detail_admin',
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
            description='Workspace for task detail tests',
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
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Build homepage',
            description='Create the main website homepage',
            status=Task.Status.IN_PROGRESS,
            priority=Task.Priority.HIGH,
            assigned_to=self.member,
            created_by=self.owner,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/'
            f'tasks/{self.task.id}/'
        )

    def test_workspace_owner_can_retrieve_task(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.task.id)
        self.assertEqual(response.data['title'], self.task.title)
        self.assertEqual(response.data['description'], self.task.description)

    def test_workspace_admin_can_retrieve_task(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.task.id)

    def test_workspace_member_can_retrieve_task(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.task.id)

    def test_non_member_cannot_retrieve_task(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_retrieve_task(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_task_from_another_project_returns_404(self):
        another_project = Project.objects.create(
            workspace=self.workspace,
            name='Mobile App',
            key='MOB',
            created_by=self.owner,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Build mobile app',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        wrong_url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/'
            f'tasks/{another_task.id}/'
        )

        response = self.client.get(wrong_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_task_from_another_workspace_returns_404(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='OTH',
            created_by=self.owner,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Another workspace task',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        wrong_url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/'
            f'tasks/{another_task.id}/'
        )

        response = self.client.get(wrong_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_nonexistent_task_returns_404(self):
        self.client.force_authenticate(user=self.owner)

        wrong_url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/'
            f'tasks/999999/'
        )

        response = self.client.get(wrong_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )


User = get_user_model()

class TaskCreateAPITests(APITestCase):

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
            name='Test Project',
            key='TEST',
            description='Test project description',
            created_by=self.owner,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/create/'
        )

        self.valid_payload = {
            'title': 'Test Task',
            'description': 'Test task description',
            'status': Task.Status.TODO,
            'priority': Task.Priority.HIGH,
        }

    def test_owner_can_create_task(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            self.url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Task.objects.count(), 1)

        task = Task.objects.first()

        self.assertEqual(task.title, 'Test Task')
        self.assertEqual(task.project, self.project)
        self.assertEqual(task.created_by, self.owner)

    def test_admin_can_create_task(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Task.objects.count(), 1)

        task = Task.objects.first()

        self.assertEqual(task.created_by, self.admin)
        self.assertEqual(task.project, self.project)

    def test_member_cannot_create_task(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.post(
            self.url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Task.objects.count(), 0)

    def test_outsider_cannot_create_task(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.post(
            self.url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Task.objects.count(), 0)

    def test_anonymous_user_cannot_create_task(self):
        response = self.client.post(
            self.url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Task.objects.count(), 0)

    def test_cannot_create_task_for_project_in_another_workspace(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.outsider,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='OTHER',
            description='Another project description',
            created_by=self.outsider,
        )

        self.client.force_authenticate(user=self.owner)

        url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{another_project.id}/tasks/create/'
        )

        response = self.client.post(
            url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Task.objects.count(), 0)

    def test_cannot_create_task_for_nonexistent_project(self):
        self.client.force_authenticate(user=self.owner)

        url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/99999/tasks/create/'
        )

        response = self.client.post(
            url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Task.objects.count(), 0)

    def test_created_by_is_set_from_request_user(self):
        self.client.force_authenticate(user=self.admin)

        payload = {
            **self.valid_payload,
            'created_by': self.outsider.id,
        }

        response = self.client.post(
            self.url,
            payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        task = Task.objects.get()

        self.assertEqual(task.created_by, self.admin)

    def test_project_is_set_from_url_not_request_data(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.outsider,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='OTHER',
            description='Another project description',
            created_by=self.outsider,
        )

        self.client.force_authenticate(user=self.owner)

        payload = {
            **self.valid_payload,
            'project': another_project.id,
        }

        response = self.client.post(
            self.url,
            payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        task = Task.objects.get()

        self.assertEqual(task.project, self.project)

    def test_member_can_be_assigned_to_task(self):
        self.client.force_authenticate(user=self.owner)

        payload = {
            **self.valid_payload,
            'assigned_to': self.member.id,
        }

        response = self.client.post(
            self.url,
            payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        task = Task.objects.get()

        self.assertEqual(task.assigned_to, self.member)

    def test_cannot_assign_task_to_non_workspace_member(self):
        self.client.force_authenticate(user=self.owner)

        payload = {
            **self.valid_payload,
            'assigned_to': self.outsider.id,
        }

        response = self.client.post(
            self.url,
            payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Task.objects.count(), 0)

    def test_task_is_created_with_default_values(self):
        self.client.force_authenticate(user=self.owner)

        payload = {
            'title': 'Default Task',
        }

        response = self.client.post(
            self.url,
            payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        task = Task.objects.get()

        self.assertEqual(task.status, Task.Status.TODO)
        self.assertEqual(task.priority, Task.Priority.MEDIUM)


class TaskUpdateAPITests(APITestCase):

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
        self.other_member = User.objects.create_user(
            username='other_member',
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
        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.other_member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Test Project',
            key='TEST',
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Original Task',
            created_by=self.owner,
            assigned_to=self.member,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/{self.task.id}/'
        )

    def test_owner_can_update_task(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'title': 'Updated by Owner'},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.task.title, 'Updated by Owner')

    def test_admin_can_update_task(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            self.url,
            {'title': 'Updated by Admin'},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.task.title, 'Updated by Admin')

    def test_member_can_update_own_assigned_task(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'title': 'Updated by Member'},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.task.title, 'Updated by Member')

    def test_member_cannot_update_task_assigned_to_other_user(self):
        self.task.assigned_to = self.other_member
        self.task.save()

        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'title': 'Unauthorized Update'},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.task.title, 'Original Task')

    def test_member_cannot_change_assigned_to(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'assigned_to': self.other_member.id},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.task.assigned_to, self.member)

    def test_member_cannot_remove_assigned_to(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'assigned_to': None},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.task.assigned_to, self.member)

    def test_owner_can_assign_task_to_workspace_member(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': self.other_member.id},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.task.assigned_to, self.other_member)

    def test_owner_can_unassign_task(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': None},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(self.task.assigned_to)

    def test_owner_cannot_assign_task_to_non_workspace_member(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': self.outsider.id},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.task.assigned_to, self.member)

    def test_outsider_cannot_update_task(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.patch(
            self.url,
            {'title': 'Unauthorized Update'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_user_cannot_update_task(self):
        response = self.client.patch(
            self.url,
            {'title': 'Unauthorized Update'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_task_from_another_project_cannot_be_updated(self):
        another_project = Project.objects.create(
            workspace=self.workspace,
            name='Another Project',
            key='OTHER',
            created_by=self.owner,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Another Task',
            created_by=self.owner,
        )

        wrong_url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/{another_task.id}/'
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            wrong_url,
            {'title': 'Unauthorized Update'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_task_from_another_workspace_cannot_be_updated(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.outsider,
        )

        WorkspaceMembership.objects.create(
            workspace=another_workspace,
            user=self.outsider,
            role=WorkspaceMembership.Role.OWNER,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='OTHER',
            created_by=self.outsider,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Another Task',
            created_by=self.outsider,
        )

        wrong_url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/{another_task.id}/'
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            wrong_url,
            {'title': 'Unauthorized Update'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_put_method_is_not_allowed(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.put(
            self.url,
            {'title': 'Updated by PUT'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class TaskDeleteAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner', password='pass')
        self.admin = User.objects.create_user(username='admin', password='pass')
        self.member = User.objects.create_user(username='member', password='pass')
        self.outsider = User.objects.create_user(username='outsider', password='pass')

        self.workspace = Workspace.objects.create(
            name='Workspace',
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
            name='Project',
            key='PRJ',
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Test Task',
            created_by=self.owner,
        )

        self.url = reverse(
            'task-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
                'pk': self.task.id,
            },
        )

    def test_owner_can_delete_task(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())

    def test_admin_can_delete_task(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())

    def test_member_cannot_delete_task(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_outsider_cannot_delete_task(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_anonymous_user_cannot_delete_task(self):
        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cannot_delete_task_from_another_project(self):
        another_project = Project.objects.create(
            workspace=self.workspace,
            name='Another Project',
            key='OTHER',
            created_by=self.owner,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Another Task',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        url = reverse(
            'task-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
                'pk': another_task.id,
            },
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Task.objects.filter(pk=another_task.pk).exists())

    def test_cannot_delete_task_from_another_workspace(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=another_workspace,
            user=self.owner,
            role=WorkspaceMembership.Role.OWNER,
        )

        another_project = Project.objects.create(
            workspace=another_workspace,
            name='Another Project',
            key='OTHER',
            created_by=self.owner,
        )

        another_task = Task.objects.create(
            project=another_project,
            title='Another Task',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        url = reverse(
            'task-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
                'pk': another_task.id,
            },
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Task.objects.filter(pk=another_task.pk).exists())

    def test_put_method_is_not_allowed(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.put(self.url, {})

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)