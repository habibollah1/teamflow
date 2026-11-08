from django.contrib.auth import get_user_model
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
