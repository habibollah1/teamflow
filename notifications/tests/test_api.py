from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from notifications.models import Notification
from tasks.models import Task, Comment
from projects.models import Project
from workspaces.models import Workspace, WorkspaceMembership


User = get_user_model()


class NotificationListAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='notification_owner',
            password='testpass123',
        )
        self.member = User.objects.create_user(
            username='notification_member',
            password='testpass123',
        )
        self.outsider = User.objects.create_user(
            username='notification_outsider',
            password='testpass123',
        )

        self.workspace = Workspace.objects.create(
            name='Notification Workspace',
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
            name='Notification Project',
            key='NOTIF',
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Notification Task',
            created_by=self.owner,
            assigned_to=self.member,
        )

        self.comment = Comment.objects.create(
            task=self.task,
            user=self.member,
            content='Test notification comment',
        )

        self.owner_notification = Notification.objects.create(
            recipient=self.owner,
            actor=self.member,
            verb=Notification.Verb.COMMENT_ADDED,
            task=self.task,
            comment=self.comment,
        )

        self.member_notification = Notification.objects.create(
            recipient=self.member,
            actor=self.owner,
            verb=Notification.Verb.TASK_ASSIGNED,
            task=self.task,
        )

        self.url = '/api/notifications/'

    def test_authenticated_user_can_list_own_notifications(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]['id'],
            self.owner_notification.id,
        )

    def test_user_cannot_see_other_users_notifications(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        notification_ids = [
            item['id'] for item in response.data
        ]

        self.assertNotIn(
            self.member_notification.id,
            notification_ids,
        )

    def test_unauthenticated_user_cannot_list_notifications(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_without_notifications_gets_empty_list(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])


class NotificationUpdateAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='update_owner',
            password='testpass123',
        )
        self.other_user = User.objects.create_user(
            username='update_other',
            password='testpass123',
        )

        self.notification = Notification.objects.create(
            recipient=self.owner,
            verb=Notification.Verb.TASK_ASSIGNED,
        )

        self.other_notification = Notification.objects.create(
            recipient=self.other_user,
            verb=Notification.Verb.COMMENT_ADDED,
        )

        self.url = f'/api/notifications/{self.notification.id}/'

    def test_user_can_mark_own_notification_as_read(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'is_read': True},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_user_can_mark_own_notification_as_unread(self):
        self.notification.is_read = True
        self.notification.save(update_fields=['is_read'])

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {'is_read': False},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_read)

    def test_user_cannot_update_other_users_notification(self):
        self.client.force_authenticate(user=self.owner)

        url = f'/api/notifications/{self.other_notification.id}/'

        response = self.client.patch(
            url,
            {'is_read': True},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        self.other_notification.refresh_from_db()
        self.assertFalse(self.other_notification.is_read)

    def test_unauthenticated_user_cannot_update_notification(self):
        response = self.client.patch(
            self.url,
            {'is_read': True},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_update_does_not_change_other_notification_fields(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            self.url,
            {
                'is_read': True,
                'verb': Notification.Verb.COMMENT_ADDED,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.notification.refresh_from_db()

        self.assertTrue(self.notification.is_read)
        self.assertEqual(
            self.notification.verb,
            Notification.Verb.TASK_ASSIGNED,
        )


class MarkAllNotificationsAsReadAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='mark_all_owner',
            password='testpass123',
        )
        self.other_user = User.objects.create_user(
            username='mark_all_other',
            password='testpass123',
        )

        self.unread_notification_1 = Notification.objects.create(
            recipient=self.owner,
            verb=Notification.Verb.TASK_ASSIGNED,
            is_read=False,
        )

        self.unread_notification_2 = Notification.objects.create(
            recipient=self.owner,
            verb=Notification.Verb.COMMENT_ADDED,
            is_read=False,
        )

        self.read_notification = Notification.objects.create(
            recipient=self.owner,
            verb=Notification.Verb.TASK_STATUS_CHANGED,
            is_read=True,
        )

        self.other_user_notification = Notification.objects.create(
            recipient=self.other_user,
            verb=Notification.Verb.TASK_ASSIGNED,
            is_read=False,
        )

        self.url = '/api/notifications/mark-all-as-read/'

    def test_marks_all_own_unread_notifications_as_read(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['updated_count'], 2)

        self.unread_notification_1.refresh_from_db()
        self.unread_notification_2.refresh_from_db()

        self.assertTrue(self.unread_notification_1.is_read)
        self.assertTrue(self.unread_notification_2.is_read)

    def test_does_not_change_already_read_notifications(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.read_notification.refresh_from_db()
        self.assertTrue(self.read_notification.is_read)

    def test_does_not_change_other_users_notifications(self):
        self.client.force_authenticate(user=self.owner)

        self.client.post(self.url)

        self.other_user_notification.refresh_from_db()
        self.assertFalse(self.other_user_notification.is_read)

    def test_repeated_request_returns_zero_updated_count(self):
        self.client.force_authenticate(user=self.owner)

        first_response = self.client.post(self.url)
        second_response = self.client.post(self.url)

        self.assertEqual(first_response.data['updated_count'], 2)
        self.assertEqual(second_response.data['updated_count'], 0)

    def test_user_without_unread_notifications_gets_zero(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['updated_count'], 1)

    def test_unauthenticated_user_cannot_mark_notifications_as_read(self):
        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )



class UnreadNotificationCountAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123',
        )

        self.other_user = User.objects.create_user(
            username='otheruser',
            password='testpass123',
        )

        self.url = '/api/notifications/unread-count/'

    def test_returns_unread_notification_count(self):
        Notification.objects.create(
            recipient=self.user,
            verb=Notification.Verb.TASK_ASSIGNED,
            is_read=False,
        )

        Notification.objects.create(
            recipient=self.user,
            verb=Notification.Verb.COMMENT_ADDED,
            is_read=False,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['unread_count'], 2)

    def test_returns_zero_when_user_has_no_unread_notifications(self):
        Notification.objects.create(
            recipient=self.user,
            verb=Notification.Verb.TASK_ASSIGNED,
            is_read=True,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['unread_count'], 0)

    def test_does_not_count_other_users_notifications(self):
        Notification.objects.create(
            recipient=self.other_user,
            verb=Notification.Verb.TASK_ASSIGNED,
            is_read=False,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['unread_count'], 0)

    def test_anonymous_user_cannot_get_unread_count(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )