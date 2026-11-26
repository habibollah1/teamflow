from django.test import TestCase
from django.contrib.auth import get_user_model

from workspaces.models import Workspace
from projects.models import Project
from tasks.models import Task, Comment
from notifications.models import Notification
from notifications.services import create_notification


User = get_user_model()


class CreateNotificationTests(TestCase):

    def setUp(self):
        self.actor = User.objects.create_user(
            username='reza',
            password='testpass123'
        )

        self.recipient = User.objects.create_user(
            username='maryam',
            password='testpass123'
        )

        self.workspace = Workspace.objects.create(
            name='Test Workspace',
            description='',
            created_by=self.actor,
        )

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Test Project',
            key='TEST',
            description='',
            created_by=self.actor,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Test Task',
            created_by=self.actor,
        )

        self.comment = Comment.objects.create(
            task=self.task,
            user=self.actor,
            content='Test Comment',
        )

    def test_create_notification_successfully(self):
        notification = create_notification(
            recipient=self.recipient,
            actor=self.actor,
            verb=Notification.Verb.TASK_ASSIGNED,
        )

        self.assertIsInstance(notification, Notification)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(notification.recipient, self.recipient)
        self.assertEqual(notification.actor, self.actor)
        self.assertEqual(
            notification.verb,
            Notification.Verb.TASK_ASSIGNED
        )

    def test_does_not_create_notification_for_self(self):
        result = create_notification(
            recipient=self.actor,
            actor=self.actor,
            verb=Notification.Verb.TASK_ASSIGNED,
        )

        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_create_notification_with_task_and_comment(self):
        notification = create_notification(
            recipient=self.recipient,
            actor=self.actor,
            verb=Notification.Verb.COMMENT_ADDED,
            task=self.task,
            comment=self.comment,
        )

        self.assertEqual(notification.task, self.task)
        self.assertEqual(notification.comment, self.comment)
        self.assertEqual(Notification.objects.count(), 1)

from django.test import TestCase
from django.contrib.auth import get_user_model

from workspaces.models import Workspace
from projects.models import Project
from tasks.models import Task, Comment
from notifications.models import Notification
from notifications.services import create_notification


User = get_user_model()


class CreateNotificationTests(TestCase):

    def setUp(self):
        self.actor = User.objects.create_user(
            username='reza',
            password='testpass123'
        )

        self.recipient = User.objects.create_user(
            username='maryam',
            password='testpass123'
        )

        self.workspace = Workspace.objects.create(
            name='Test Workspace',
            description='',
            created_by=self.actor,
        )

        self.project = Project.objects.create(
            workspace=self.workspace,
            name='Test Project',
            key='TEST',
            description='',
            created_by=self.actor,
        )

        self.task = Task.objects.create(
            project=self.project,
            title='Test Task',
            created_by=self.actor,
        )

        self.comment = Comment.objects.create(
            task=self.task,
            user=self.actor,
            content='Test Comment',
        )

    def test_create_notification_successfully(self):
        notification = create_notification(
            recipient=self.recipient,
            actor=self.actor,
            verb=Notification.Verb.TASK_ASSIGNED,
        )

        self.assertIsInstance(notification, Notification)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(notification.recipient, self.recipient)
        self.assertEqual(notification.actor, self.actor)
        self.assertEqual(
            notification.verb,
            Notification.Verb.TASK_ASSIGNED
        )

    def test_does_not_create_notification_for_self(self):
        result = create_notification(
            recipient=self.actor,
            actor=self.actor,
            verb=Notification.Verb.TASK_ASSIGNED,
        )

        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_create_notification_with_task_and_comment(self):
        notification = create_notification(
            recipient=self.recipient,
            actor=self.actor,
            verb=Notification.Verb.COMMENT_ADDED,
            task=self.task,
            comment=self.comment,
        )

        self.assertEqual(notification.task, self.task)
        self.assertEqual(notification.comment, self.comment)
        self.assertEqual(Notification.objects.count(), 1)
