import tempfile
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from projects.models import Project
from tasks.models import Task
from workspaces.models import Workspace, WorkspaceMembership
from .models import Attachment


User = get_user_model()


class WorkspaceAttachmentDownloadTests(APITestCase):

    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )
        self.media_override.enable()

        self.addCleanup(self.temp_media.cleanup)
        self.addCleanup(self.media_override.disable)

        self.user = User.objects.create_user(
            username="attachment_member",
            password="TestPassword123!",
        )

        self.outsider = User.objects.create_user(
            username="attachment_outsider",
            password="TestPassword123!",
        )

        self.workspace = Workspace.objects.create(
            name="Attachment Workspace",
            created_by=self.user,
        )

        WorkspaceMembership.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceMembership.Role.MEMBER,
        )

        uploaded_file = SimpleUploadedFile(
            "test.png",
            b"fake image content",
            content_type="image/png",
        )

        self.attachment = Attachment.objects.create(
            file=uploaded_file,
            original_name="test.png",
            file_size=uploaded_file.size,
            content_type="image/png",
            uploaded_by=self.user,
            workspace=self.workspace,
        )

        self.url = (
            f"/api/workspaces/{self.workspace.id}/"
            f"attachments/{self.attachment.id}/download/"
        )

    def test_workspace_member_can_download_attachment(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response["Content-Type"],
            "image/png",
        )

        self.assertIn(
            "attachment;",
            response["Content-Disposition"],
        )

        content = b"".join(response.streaming_content)
        self.assertEqual(content, b"fake image content")

    def test_non_member_cannot_download_attachment(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_download_attachment(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class ProjectAndTaskAttachmentTests(APITestCase):

    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )
        self.media_override.enable()

        self.addCleanup(self.temp_media.cleanup)
        self.addCleanup(self.media_override.disable)

        self.member = User.objects.create_user(
            username="attachment_member",
            password="TestPassword123!",
        )
        self.other_member = User.objects.create_user(
            username="attachment_other",
            password="TestPassword123!",
        )
        self.owner = User.objects.create_user(
            username="attachment_owner",
            password="TestPassword123!",
        )
        self.admin = User.objects.create_user(
            username="attachment_admin",
            password="TestPassword123!",
        )
        self.outsider = User.objects.create_user(
            username="attachment_outsider",
            password="TestPassword123!",
        )

        self.workspace = Workspace.objects.create(
            name="Attachment Workspace",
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
            name="Attachment Project",
            key="ATT",
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title="Attachment Task",
            created_by=self.owner,
        )

        self.project_url = (
            f"/api/workspaces/{self.workspace.id}"
            f"/projects/{self.project.id}/attachments/"
        )

        self.task_url = (
            f"/api/workspaces/{self.workspace.id}"
            f"/projects/{self.project.id}"
            f"/tasks/{self.task.id}/attachments/"
        )

    def upload_file(self, user, url):
        self.client.force_authenticate(user=user)

        uploaded_file = SimpleUploadedFile(
            "test.png",
            b"fake image content",
            content_type="image/png",
        )

        return self.client.post(
            url,
            {"file": uploaded_file},
            format="multipart",
        )

    def test_workspace_member_can_upload_project_attachment(self):
        response = self.upload_file(
            self.member,
            self.project_url,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        attachment = Attachment.objects.get(id=response.data["id"])

        self.assertEqual(attachment.project, self.project)
        self.assertIsNone(attachment.workspace)
        self.assertIsNone(attachment.task)
        self.assertEqual(attachment.uploaded_by, self.member)
        self.assertTrue(
            attachment.file.storage.exists(attachment.file.name)
        )

    def test_workspace_member_can_upload_task_attachment(self):
        response = self.upload_file(
            self.member,
            self.task_url,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        attachment = Attachment.objects.get(id=response.data["id"])

        self.assertEqual(attachment.task, self.task)
        self.assertIsNone(attachment.workspace)
        self.assertIsNone(attachment.project)
        self.assertEqual(attachment.uploaded_by, self.member)
        self.assertTrue(
            attachment.file.storage.exists(attachment.file.name)
        )

    def test_member_can_delete_own_attachment(self):
        response = self.upload_file(
            self.member,
            self.task_url,
        )

        attachment = Attachment.objects.get(id=response.data["id"])
        file_name = attachment.file.name

        self.client.force_authenticate(user=self.member)

        delete_response = self.client.delete(
            f"{self.task_url}{attachment.id}/"
        )

        self.assertEqual(
            delete_response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Attachment.objects.filter(id=attachment.id).exists()
        )

        self.assertFalse(
            attachment.file.storage.exists(file_name)
        )

    def test_member_cannot_delete_another_members_attachment(self):
        response = self.upload_file(
            self.other_member,
            self.task_url,
        )

        attachment = Attachment.objects.get(id=response.data["id"])

        self.client.force_authenticate(user=self.member)

        delete_response = self.client.delete(
            f"{self.task_url}{attachment.id}/"
        )

        self.assertEqual(
            delete_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            Attachment.objects.filter(id=attachment.id).exists()
        )

        self.assertTrue(
            attachment.file.storage.exists(attachment.file.name)
        )

    def test_owner_and_admin_can_delete_other_members_attachments(self):
        for user in [self.owner, self.admin]:
            with self.subTest(role=user.username):

                response = self.upload_file(
                    self.member,
                    self.task_url,
                )

                attachment = Attachment.objects.get(
                    id=response.data["id"]
                )

                file_name = attachment.file.name

                self.client.force_authenticate(user=user)

                delete_response = self.client.delete(
                    f"{self.task_url}{attachment.id}/"
                )

                self.assertEqual(
                    delete_response.status_code,
                    status.HTTP_204_NO_CONTENT,
                )

                self.assertFalse(
                    Attachment.objects.filter(id=attachment.id).exists()
                )

                self.assertFalse(
                    attachment.file.storage.exists(file_name)
                )

    def test_non_member_cannot_access_project_attachments(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.project_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_member_cannot_access_task_attachments(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.task_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_access_project_attachments(self):
        response = self.client.get(self.project_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_unauthenticated_user_cannot_access_task_attachments(self):
        response = self.client.get(self.task_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )