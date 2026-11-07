from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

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
