
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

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
