from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from datetime import timedelta
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.models import Notification
from workspaces.models import Workspace, WorkspaceMembership
from projects.models import Project
from .models import Comment, Task


User = get_user_model()


class TaskListAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner',
            password='pass',
        )
        self.member = User.objects.create_user(
            username='member',
            password='pass',
        )
        self.outsider = User.objects.create_user(
            username='outsider',
            password='pass',
        )
        self.assignee = User.objects.create_user(
            username='assignee',
            password='pass',
        )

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
            user=self.member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.assignee,
            role=WorkspaceMembership.Role.MEMBER,
        )

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Project',
            key='PRJ',
            created_by=self.owner,
        )

        self.another_project = Project.objects.create(
            workspace=self.workspace,
            name='Another Project',
            key='OTHER',
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Login issue',
            description='Login page has an error',
            status=Task.Status.TODO,
            priority=Task.Priority.HIGH,
            assigned_to=self.assignee,
            created_by=self.owner,
        )

        self.another_task = Task.objects.create(
            project=self.project,
            title='Dashboard feature',
            description='Create dashboard',
            status=Task.Status.IN_PROGRESS,
            priority=Task.Priority.MEDIUM,
            created_by=self.owner,
        )

        self.other_project_task = Task.objects.create(
            project=self.another_project,
            title='Other project task',
            created_by=self.owner,
        )

        self.url = reverse(
            'task-list',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
            },
        )

    def test_workspace_member_can_list_tasks(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.task.id,
        )

    def test_workspace_owner_can_list_tasks(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_outsider_cannot_list_tasks(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_user_cannot_list_tasks(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_contains_only_tasks_of_requested_project(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        task_ids = [
            item['id']
            for item in response.data['results']
        ]

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        self.assertNotIn(self.other_project_task.id, task_ids)

    def test_wrong_workspace_returns_404(self):
        another_workspace = Workspace.objects.create(
            name='Another Workspace',
            created_by=self.owner,
        )

        self.client.force_authenticate(user=self.owner)

        url = reverse(
            'task-list',
            kwargs={
                'workspace_id': another_workspace.id,
                'project_id': self.project.id,
            },
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # Filtering tests

    def test_filter_by_status(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {'status': Task.Status.TODO},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.task.id,
        )

    def test_filter_by_priority(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {'priority': Task.Priority.HIGH},
        )

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.task.id,
        )

    def test_filter_by_assigned_to(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {'assigned_to': self.assignee.id},
        )

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.task.id,
        )

    # Search tests

    def test_search_by_title(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {'search': 'Login'},
        )

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.task.id,
        )

    def test_search_by_description(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {'search': 'dashboard'},
        )

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.another_task.id,
        )

    def test_combined_filters_and_search(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {
                'status': Task.Status.TODO,
                'priority': Task.Priority.HIGH,
                'search': 'Login',
            },
        )

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.task.id,
        )

    # Pagination tests

    def test_paginated_response_structure(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('count', response.data)
        self.assertIn('next', response.data)
        self.assertIn('previous', response.data)
        self.assertIn('results', response.data)

    def test_default_page_size_is_20(self):
        self.client.force_authenticate(user=self.owner)

        for i in range(25):
            Task.objects.create(
                project=self.project,
                title=f'Task {i}',
                created_by=self.owner,
            )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 20)
        self.assertEqual(response.data['count'], 27)

    def test_second_page_returns_remaining_tasks(self):
        self.client.force_authenticate(user=self.owner)

        for i in range(25):
            Task.objects.create(
                project=self.project,
                title=f'Task {i}',
                created_by=self.owner,
            )

        response = self.client.get(self.url, {'page': 2})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 7)

    def test_custom_page_size(self):
        self.client.force_authenticate(user=self.owner)

        for i in range(10):
            Task.objects.create(
                project=self.project,
                title=f'Task {i}',
                created_by=self.owner,
            )

        response = self.client.get(
            self.url,
            {'page_size': 5},
        )

        self.assertEqual(len(response.data['results']), 5)

    def test_page_size_is_limited_to_100(self):
        self.client.force_authenticate(user=self.owner)

        for i in range(105):
            Task.objects.create(
                project=self.project,
                title=f'Task {i}',
                created_by=self.owner,
            )

        response = self.client.get(
            self.url,
            {'page_size': 200},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 100)

    def test_invalid_page_returns_404(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            self.url,
            {'page': 999},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
    def test_ordering_by_created_at_ascending(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            self.url,
            {'ordering': 'created_at'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = response.data['results']
        created_dates = [task['created_at'] for task in results]

        self.assertEqual(created_dates, sorted(created_dates))


    def test_ordering_by_created_at_descending(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            self.url,
            {'ordering': '-created_at'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = response.data['results']
        created_dates = [task['created_at'] for task in results]

        self.assertEqual(created_dates, sorted(created_dates, reverse=True))


    def test_ordering_by_title_ascending(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            self.url,
            {'ordering': 'title'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        titles = [task['title'] for task in response.data['results']]

        self.assertEqual(titles, sorted(titles))


    def test_ordering_by_title_descending(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            self.url,
            {'ordering': '-title'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        titles = [task['title'] for task in response.data['results']]

        self.assertEqual(titles, sorted(titles, reverse=True))


    def test_ordering_by_due_date(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            self.url,
            {'ordering': 'due_date'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        due_dates = [task['due_date'] for task in response.data['results']]

        expected = sorted(
            due_dates,
            key=lambda value: (value is None, value or '')
        )

        self.assertEqual(due_dates, expected)


    def test_ordering_with_filter_and_search(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            self.url,
            {
                'status': 'TODO',
                'search': 'login',
                'ordering': '-created_at',
            }
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = response.data['results']

        self.assertTrue(
            all(task['status'] == 'TODO' for task in results)
        )

        self.assertTrue(
            all(
                'login' in task['title'].lower()
                or 'login' in (task.get('description') or '').lower()
                for task in results
            )
        )

        created_dates = [task['created_at'] for task in results]

        self.assertEqual(
            created_dates,
            sorted(created_dates, reverse=True)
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

    def test_assigning_task_to_new_user_creates_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': self.admin.id},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            Notification.objects.filter(
                recipient=self.admin,
                actor=self.owner,
                task=self.task,
                verb=Notification.Verb.TASK_ASSIGNED,
            ).count(),
            1,
        )

    def test_updating_task_without_changing_assignee_does_not_create_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'title': 'Updated homepage'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.count(), 0)

    def test_assigning_same_user_does_not_create_duplicate_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': self.member.id},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.count(), 0)

    def test_removing_assignee_does_not_create_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': None},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.count(), 0)

    def test_changing_task_status_creates_notification_for_assignee(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'status': Task.Status.DONE},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            Notification.objects.filter(
                recipient=self.member,
                actor=self.owner,
                task=self.task,
                verb=Notification.Verb.TASK_STATUS_CHANGED,
            ).count(),
            1,
        )

    def test_updating_task_without_changing_status_does_not_create_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'title': 'Updated homepage'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Notification.objects.filter(
                verb=Notification.Verb.TASK_STATUS_CHANGED,
            ).exists()
        )

    def test_assignee_changing_own_status_notifies_creator_not_self(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'status': Task.Status.DONE},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Notification.objects.filter(
                recipient=self.member,
                verb=Notification.Verb.TASK_STATUS_CHANGED,
            ).exists()
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.owner,
                actor=self.member,
                verb=Notification.Verb.TASK_STATUS_CHANGED,
            ).count(),
            1,
        )


    def test_changing_status_without_assignee_does_not_create_notification(self):
        self.task.assigned_to = None
        self.task.save(update_fields=['assigned_to'])

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'status': Task.Status.DONE},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Notification.objects.filter(
                verb=Notification.Verb.TASK_STATUS_CHANGED,
            ).exists()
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

    def test_creating_task_with_assignee_creates_notification(self):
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

        notification = Notification.objects.get(
            recipient=self.member,
        )

        self.assertEqual(
            notification.actor,
            self.owner,
        )
        self.assertEqual(
            notification.verb,
            Notification.Verb.TASK_ASSIGNED,
        )
        self.assertEqual(
            notification.task.created_by,
            self.owner,
        )
        self.assertFalse(notification.is_read)

    def test_creating_task_without_assignee_does_not_create_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            self.url,
            self.valid_payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Notification.objects.count(), 0)

    def test_creating_task_assigned_to_creator_does_not_create_notification(self):
        self.client.force_authenticate(user=self.owner)

        payload = {
            **self.valid_payload,
            'assigned_to': self.owner.id,
        }

        response = self.client.post(
            self.url,
            payload,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Notification.objects.count(), 0)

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

    def test_member_can_update_status_of_own_assigned_task(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'status': Task.Status.DONE},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.task.status, Task.Status.DONE)

    def test_member_cannot_update_title_of_own_assigned_task(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'title': 'Updated by Member'},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.task.title, 'Original Task')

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

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.task.assigned_to, self.member)

    def test_member_cannot_remove_assigned_to(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'assigned_to': None},
            format='json',
        )

        self.task.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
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


User = get_user_model()

class TaskStatisticsAPITests(APITestCase):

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
            created_by=self.owner,
        )

        self.other_workspace = Workspace.objects.create(
            name='Other Workspace',
            created_by=self.outsider,
        )

        WorkspaceMembership.objects.create(
            workspace=self.other_workspace,
            user=self.outsider,
            role=WorkspaceMembership.Role.OWNER,
        )

        self.other_project = Project.objects.create(
            workspace=self.other_workspace,
            name='Other Project',
            key='OTHER',
            created_by=self.outsider,
        )

        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/statistics/'
        )

    def create_task(
        self,
        title,
        status_value,
        due_date=None,
    ):
        return Task.objects.create(
            project=self.project,
            title=title,
            status=status_value,
            created_by=self.owner,
            due_date=due_date,
        )

    def test_member_can_view_task_statistics(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_owner_can_view_task_statistics(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_admin_can_view_task_statistics(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_outsider_cannot_view_task_statistics(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_user_cannot_view_task_statistics(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_task_statistics_counts_are_correct(self):
        self.client.force_authenticate(user=self.owner)

        self.create_task('Task 1', Task.Status.TODO)
        self.create_task('Task 2', Task.Status.TODO)
        self.create_task('Task 3', Task.Status.IN_PROGRESS)
        self.create_task('Task 4', Task.Status.REVIEW)
        self.create_task('Task 5', Task.Status.DONE)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(response.data['total_tasks'], 5)
        self.assertEqual(response.data['todo'], 2)
        self.assertEqual(response.data['in_progress'], 1)
        self.assertEqual(response.data['review'], 1)
        self.assertEqual(response.data['done'], 1)
        self.assertEqual(response.data['overdue'], 0)

    def test_overdue_tasks_are_counted_correctly(self):
        self.client.force_authenticate(user=self.owner)

        past_date = timezone.now() - timedelta(days=2)

        self.create_task(
            'Overdue Task',
            Task.Status.IN_PROGRESS,
            due_date=past_date,
        )

        self.create_task(
            'Future Task',
            Task.Status.TODO,
            due_date=timezone.now() + timedelta(days=2),
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['overdue'], 1)

    def test_done_task_is_not_counted_as_overdue(self):
        self.client.force_authenticate(user=self.owner)

        past_date = timezone.now() - timedelta(days=2)

        self.create_task(
            'Completed Task',
            Task.Status.DONE,
            due_date=past_date,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['overdue'], 0)

    def test_task_without_due_date_is_not_counted_as_overdue(self):
        self.client.force_authenticate(user=self.owner)

        self.create_task(
            'No Due Date Task',
            Task.Status.IN_PROGRESS,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['overdue'], 0)

    def test_statistics_only_include_tasks_from_requested_project(self):
        self.client.force_authenticate(user=self.owner)

        self.create_task(
            'Project Task',
            Task.Status.TODO,
        )

        Task.objects.create(
            project=self.other_project,
            title='Other Project Task',
            status=Task.Status.DONE,
            created_by=self.outsider,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_tasks'], 1)
        self.assertEqual(response.data['todo'], 1)
        self.assertEqual(response.data['done'], 0)

    def test_statistics_for_nonexistent_project_returns_404(self):
        self.client.force_authenticate(user=self.owner)

        url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/99999/tasks/statistics/'
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


User = get_user_model()

class CommentAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username='owner',
            password='testpass123',
        )
        cls.admin = User.objects.create_user(
            username='admin',
            password='testpass123',
        )
        cls.member = User.objects.create_user(
            username='member',
            password='testpass123',
        )
        cls.other_member = User.objects.create_user(
            username='other_member',
            password='testpass123',
        )
        cls.outsider = User.objects.create_user(
            username='outsider',
            password='testpass123',
        )

        cls.workspace = Workspace.objects.create(
            name='Test Workspace',
            created_by=cls.owner,
        )

        WorkspaceMembership.objects.create(
            workspace=cls.workspace,
            user=cls.owner,
            role=WorkspaceMembership.Role.OWNER,
        )
        WorkspaceMembership.objects.create(
            workspace=cls.workspace,
            user=cls.admin,
            role=WorkspaceMembership.Role.ADMIN,
        )
        WorkspaceMembership.objects.create(
            workspace=cls.workspace,
            user=cls.member,
            role=WorkspaceMembership.Role.MEMBER,
        )
        WorkspaceMembership.objects.create(
            workspace=cls.workspace,
            user=cls.other_member,
            role=WorkspaceMembership.Role.MEMBER,
        )

        cls.project = Project.objects.create(
            workspace=cls.workspace,
            name='Test Project',
            key='TEST',
            created_by=cls.owner,
        )

        cls.task = Task.objects.create(
            project=cls.project,
            title='Test Task',
            created_by=cls.owner,
        )

        cls.owner_comment = Comment.objects.create(
            task=cls.task,
            user=cls.owner,
            content='Owner comment',
        )

        cls.member_comment = Comment.objects.create(
            task=cls.task,
            user=cls.member,
            content='Member comment',
        )

        cls.admin_comment = Comment.objects.create(
            task=cls.task,
            user=cls.admin,
            content='Admin comment',
        )
        cls.url = (
            f'/api/workspaces/{cls.workspace.id}/'
            f'projects/{cls.project.id}/tasks/{cls.task.id}/comments/'
        )

    def authenticate(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}'
        )

    def comment_list_url(self):
        return reverse(
            'comment-list-create',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
                'task_id': self.task.id,
            },
        )

    def comment_detail_url(self, comment):
        return reverse(
            'comment-detail',
            kwargs={
                'workspace_id': self.workspace.id,
                'project_id': self.project.id,
                'task_id': self.task.id,
                'pk': comment.id,
            },
        )

    # -------------------------
    # LIST COMMENTS
    # -------------------------

    def test_workspace_member_can_list_comments(self):
        self.authenticate(self.member)

        response = self.client.get(self.comment_list_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)

    def test_owner_can_list_comments(self):
        self.authenticate(self.owner)

        response = self.client.get(self.comment_list_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_admin_can_list_comments(self):
        self.authenticate(self.admin)

        response = self.client.get(self.comment_list_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_outsider_cannot_list_comments(self):
        self.authenticate(self.outsider)

        response = self.client.get(self.comment_list_url())

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_list_comments(self):
        response = self.client.get(self.comment_list_url())

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # -------------------------
    # CREATE COMMENTS
    # -------------------------

    def test_workspace_member_can_create_comment(self):
        self.authenticate(self.member)

        response = self.client.post(
            self.comment_list_url(),
            {'content': 'New comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['content'], 'New comment')

        comment = Comment.objects.latest('id')
        self.assertEqual(comment.user, self.member)
        self.assertEqual(comment.task, self.task)
        self.assertEqual(comment.user, self.member)
        self.assertEqual(comment.task, self.task)

    def test_owner_can_create_comment(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.comment_list_url(),
            {'content': 'Owner new comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_admin_can_create_comment(self):
        self.authenticate(self.admin)

        response = self.client.post(
            self.comment_list_url(),
            {'content': 'Admin new comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_outsider_cannot_create_comment(self):
        self.authenticate(self.outsider)

        response = self.client.post(
            self.comment_list_url(),
            {'content': 'Outsider comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_comment_with_empty_content(self):
        self.authenticate(self.member)

        response = self.client.post(
            self.comment_list_url(),
            {'content': ''},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_comment_with_whitespace_content(self):
        self.authenticate(self.member)

        response = self.client.post(
            self.comment_list_url(),
            {'content': '     '},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_comment_without_content(self):
        self.authenticate(self.member)

        response = self.client.post(
            self.comment_list_url(),
            {},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # -------------------------
    # RETRIEVE COMMENT
    # -------------------------

    def test_member_can_retrieve_own_comment(self):
        self.authenticate(self.member)

        response = self.client.get(
            self.comment_detail_url(self.member_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_member_can_retrieve_other_members_comment(self):
        self.authenticate(self.member)

        response = self.client.get(
            self.comment_detail_url(self.owner_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_owner_can_retrieve_comment(self):
        self.authenticate(self.owner)

        response = self.client.get(
            self.comment_detail_url(self.member_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_admin_can_retrieve_comment(self):
        self.authenticate(self.admin)

        response = self.client.get(
            self.comment_detail_url(self.owner_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_outsider_cannot_retrieve_comment(self):
        self.authenticate(self.outsider)

        response = self.client.get(
            self.comment_detail_url(self.member_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # -------------------------
    # UPDATE COMMENT
    # -------------------------

    def test_member_can_update_own_comment(self):
        self.authenticate(self.member)

        response = self.client.patch(
            self.comment_detail_url(self.member_comment),
            {'content': 'Updated member comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.member_comment.refresh_from_db()
        self.assertEqual(
            self.member_comment.content,
            'Updated member comment',
        )

    def test_member_cannot_update_other_members_comment(self):
        self.authenticate(self.member)

        response = self.client.patch(
            self.comment_detail_url(self.owner_comment),
            {'content': 'Trying to update owner comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_update_other_members_comment(self):
        self.authenticate(self.admin)

        response = self.client.patch(
            self.comment_detail_url(self.member_comment),
            {'content': 'Trying to update member comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_cannot_update_admin_comment(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            self.comment_detail_url(self.admin_comment),
            {'content': 'Trying to update admin comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_update_own_comment(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            self.comment_detail_url(self.owner_comment),
            {'content': 'Updated owner comment'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_update_comment_with_empty_content(self):
        self.authenticate(self.member)

        response = self.client.patch(
            self.comment_detail_url(self.member_comment),
            {'content': '   '},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_comment_with_whitespace_is_trimmed(self):
        self.authenticate(self.member)

        response = self.client.patch(
            self.comment_detail_url(self.member_comment),
            {'content': '  Updated content  '},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.member_comment.refresh_from_db()
        self.assertEqual(self.member_comment.content, 'Updated content')

    # -------------------------
    # DELETE COMMENT
    # -------------------------

    def test_member_can_delete_own_comment(self):
        self.authenticate(self.member)

        response = self.client.delete(
            self.comment_detail_url(self.member_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Comment.objects.filter(pk=self.member_comment.pk).exists()
        )

    def test_member_cannot_delete_other_members_comment(self):
        self.authenticate(self.member)

        response = self.client.delete(
            self.comment_detail_url(self.owner_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_delete_member_comment(self):
        self.authenticate(self.admin)

        response = self.client.delete(
            self.comment_detail_url(self.member_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_admin_can_delete_owner_comment(self):
        self.authenticate(self.admin)

        response = self.client.delete(
            self.comment_detail_url(self.owner_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_owner_can_delete_admin_comment(self):
        self.authenticate(self.owner)

        response = self.client.delete(
            self.comment_detail_url(self.admin_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_admin_can_delete_own_comment(self):
        self.authenticate(self.admin)

        response = self.client.delete(
            self.comment_detail_url(self.admin_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_owner_can_delete_own_comment(self):
        self.authenticate(self.owner)

        response = self.client.delete(
            self.comment_detail_url(self.owner_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_member_cannot_delete_admin_comment(self):
        self.authenticate(self.member)

        response = self.client.delete(
            self.comment_detail_url(self.admin_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_outsider_cannot_delete_comment(self):
        self.authenticate(self.outsider)

        response = self.client.delete(
            self.comment_detail_url(self.member_comment)
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # -------------------------
    # URL SCOPE
    # -------------------------

    def test_comment_not_accessible_with_wrong_project_id(self):
        self.authenticate(self.member)

        response = self.client.get(
            reverse(
                'comment-detail',
                kwargs={
                    'workspace_id': self.workspace.id,
                    'project_id': self.project.id + 999,
                    'task_id': self.task.id,
                    'pk': self.member_comment.id,
                },
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_comment_not_accessible_with_wrong_workspace_id(self):
        self.authenticate(self.member)

        response = self.client.get(
            reverse(
                'comment-detail',
                kwargs={
                    'workspace_id': self.workspace.id + 999,
                    'project_id': self.project.id,
                    'task_id': self.task.id,
                    'pk': self.member_comment.id,
                },
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_comment_not_accessible_with_wrong_task_id(self):
        self.authenticate(self.member)

        response = self.client.get(
            reverse(
                'comment-detail',
                kwargs={
                    'workspace_id': self.workspace.id,
                    'project_id': self.project.id,
                    'task_id': self.task.id + 999,
                    'pk': self.member_comment.id,
                },
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    def test_creating_comment_creates_notification_for_task_creator(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.post(
            self.url,
            {'content': 'This is a new comment'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        comment = Comment.objects.get(content='This is a new comment')

        notification = Notification.objects.get(
            recipient=self.owner,
            actor=self.member,
            verb=Notification.Verb.COMMENT_ADDED,
        )

        self.assertEqual(notification.task, self.task)
        self.assertEqual(notification.comment, comment)


    def test_task_creator_commenting_on_own_task_does_not_create_notification(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            self.url,
            {'content': 'Owner comment'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(Notification.objects.exists())


    def test_comment_notification_is_not_created_for_other_workspace_member(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.post(
            self.url,
            {'content': 'Member comment'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertEqual(
            Notification.objects.filter(recipient=self.owner).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.admin).count(),
            0,
        )


class TaskRuleAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='rule_owner',
            password='TestPassword123!',
        )
        self.admin = User.objects.create_user(
            username='rule_admin',
            password='TestPassword123!',
        )
        self.member = User.objects.create_user(
            username='rule_member',
            password='TestPassword123!',
        )
        self.other_member = User.objects.create_user(
            username='rule_other_member',
            password='TestPassword123!',
        )
        self.outsider = User.objects.create_user(
            username='rule_outsider',
            password='TestPassword123!',
        )
        self.workspace = Workspace.objects.create(
            name='Rule Workspace',
            created_by=self.owner,
        )
        self.other_workspace = Workspace.objects.create(
            name='Other Rule Workspace',
            created_by=self.owner,
        )
        for user, role, workspace in (
            (self.owner, WorkspaceMembership.Role.OWNER, self.workspace),
            (self.admin, WorkspaceMembership.Role.ADMIN, self.workspace),
            (self.member, WorkspaceMembership.Role.MEMBER, self.workspace),
            (self.other_member, WorkspaceMembership.Role.MEMBER, self.workspace),
            (self.owner, WorkspaceMembership.Role.OWNER, self.other_workspace),
        ):
            WorkspaceMembership.objects.create(
                workspace=workspace,
                user=user,
                role=role,
            )
        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Rules',
            key='RULES',
            created_by=self.owner,
        )
        self.other_project = Project.objects.create(
            workspace=self.other_workspace,
            name='Other',
            key='OTHER',
            created_by=self.owner,
        )
        self.task = Task.objects.create(
            project=self.project,
            title='Original title',
            description='Original description',
            priority=Task.Priority.LOW,
            status=Task.Status.TODO,
            assigned_to=self.member,
            created_by=self.admin,
            due_date=timezone.now() + timedelta(days=3),
        )
        self.url = (
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/{self.task.id}/'
        )

    def test_member_cannot_change_description_priority_or_due_date(self):
        self.client.force_authenticate(user=self.member)
        original_due_date = self.task.due_date

        for payload in (
            {'description': 'Changed'},
            {'priority': Task.Priority.URGENT},
            {'due_date': timezone.now() + timedelta(days=9)},
        ):
            response = self.client.patch(self.url, payload, format='json')
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.task.refresh_from_db()
        self.assertEqual(self.task.description, 'Original description')
        self.assertEqual(self.task.priority, Task.Priority.LOW)
        self.assertEqual(self.task.due_date, original_due_date)

    def test_owner_and_admin_can_edit_task_fields(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            self.url,
            {
                'title': 'Owner title',
                'description': 'Owner description',
                'priority': Task.Priority.HIGH,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, 'Owner title')
        self.assertEqual(self.task.description, 'Owner description')
        self.assertEqual(self.task.priority, Task.Priority.HIGH)

        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            self.url,
            {'title': 'Admin title'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, 'Admin title')

    def test_no_role_can_move_task_to_another_project(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            self.url,
            {'project': self.other_project.id},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.task.refresh_from_db()
        self.assertEqual(self.task.project_id, self.project.id)

    def test_status_change_notifies_creator_and_assignee_once_each(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            self.url,
            {'status': Task.Status.IN_PROGRESS},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        notifications = Notification.objects.filter(
            verb=Notification.Verb.TASK_STATUS_CHANGED,
            task=self.task,
        )
        self.assertEqual(
            set(notifications.values_list('recipient_id', flat=True)),
            {self.member.id, self.admin.id},
        )
        self.assertEqual(notifications.count(), 2)

    def test_status_change_without_assignee_notifies_only_creator(self):
        self.task.assigned_to = None
        self.task.save(update_fields=['assigned_to'])
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'status': Task.Status.DONE},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            list(
                Notification.objects.filter(
                    verb=Notification.Verb.TASK_STATUS_CHANGED,
                ).values_list('recipient_id', flat=True)
            ),
            [self.admin.id],
        )

    def test_deleting_task_keeps_notification_with_null_links(self):
        comment = Comment.objects.create(
            task=self.task,
            user=self.member,
            content='Keep me referenced',
        )
        notification = Notification.objects.create(
            recipient=self.owner,
            actor=self.member,
            verb=Notification.Verb.COMMENT_ADDED,
            task=self.task,
            comment=comment,
        )

        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())
        notification.refresh_from_db()
        self.assertIsNone(notification.task_id)
        self.assertIsNone(notification.comment_id)

    def test_task_list_orders_equal_created_at_by_id(self):
        shared_time = timezone.now()
        first = Task.objects.create(
            project=self.project,
            title='First',
            created_by=self.owner,
        )
        second = Task.objects.create(
            project=self.project,
            title='Second',
            created_by=self.owner,
        )
        Task.objects.filter(pk__in=[first.pk, second.pk, self.task.pk]).update(
            created_at=shared_time,
        )
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            f'/api/workspaces/{self.workspace.id}/'
            f'projects/{self.project.id}/tasks/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            sorted([self.task.id, first.id, second.id]),
        )

    def test_permissions_reject_outsider_without_relying_on_queryset(self):
        from rest_framework.test import APIRequestFactory

        from tasks.permissions import IsTaskWorkspaceAccess

        request = APIRequestFactory().get('/')
        request.user = self.outsider
        self.assertFalse(
            IsTaskWorkspaceAccess().has_object_permission(
                request,
                None,
                self.task,
            )
        )

    def test_member_cannot_change_unassigned_task(self):
        self.task.assigned_to = None
        self.task.save(update_fields=['assigned_to'])
        self.client.force_authenticate(user=self.member)

        response = self.client.patch(
            self.url,
            {'status': Task.Status.DONE},
            format='json',
        )

        self.task.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.task.status, Task.Status.TODO)

    def test_owner_cannot_assign_user_without_membership(self):
        former = User.objects.create_user(
            username='former_member',
            password='TestPassword123!',
        )
        membership = WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=former,
            role=WorkspaceMembership.Role.MEMBER,
        )
        membership.delete()
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'assigned_to': former.id},
            format='json',
        )

        self.task.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.task.assigned_to, self.member)

    def test_admin_cannot_assign_task_outside_workspace_or_change_project(self):
        self.task.assigned_to = self.outsider
        with self.assertRaises(Exception):
            self.task.full_clean()

        self.task.assigned_to = self.member
        self.task.project = self.other_project
        with self.assertRaises(Exception):
            self.task.full_clean()

    def test_comment_admin_rejects_author_outside_workspace(self):
        comment = Comment(
            task=self.task,
            user=self.outsider,
            content='Outside',
        )
        with self.assertRaises(Exception):
            comment.full_clean()

    def test_comment_admin_locks_other_authors_content(self):
        from rest_framework.test import APIRequestFactory

        from tasks.admin import CommentAdmin

        comment = Comment.objects.create(
            task=self.task,
            user=self.member,
            content='Member text',
        )
        request = APIRequestFactory().get('/')
        request.user = self.owner
        readonly = CommentAdmin(Comment, admin_site=None).get_readonly_fields(
            request,
            comment,
        )
        self.assertIn('content', readonly)
        self.assertIn('task', readonly)
        self.assertIn('user', readonly)

        request.user = self.member
        readonly = CommentAdmin(Comment, admin_site=None).get_readonly_fields(
            request,
            comment,
        )
        self.assertNotIn('content', readonly)

    def test_comment_admin_delete_follows_workspace_role(self):
        from django.contrib.admin.sites import AdminSite
        from django.core.exceptions import PermissionDenied
        from rest_framework.test import APIRequestFactory

        from tasks.admin import CommentAdmin

        comment = Comment.objects.create(
            task=self.task,
            user=self.member,
            content='Member text',
        )
        admin_model = CommentAdmin(Comment, AdminSite())
        owner_request = APIRequestFactory().get('/')
        owner_request.user = self.owner
        member_request = APIRequestFactory().get('/')
        member_request.user = self.other_member

        self.assertTrue(
            admin_model._can_delete_comment(owner_request, comment)
        )
        self.assertFalse(
            admin_model._can_delete_comment(member_request, comment)
        )
        with self.assertRaises(PermissionDenied):
            admin_model.delete_model(member_request, comment)
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())

        admin_model.delete_model(owner_request, comment)
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())
