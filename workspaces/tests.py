
from django.contrib.auth import get_user_model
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
