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

    def test_workspace_member_can_upload_attachment(self):
        self.client.force_authenticate(user=self.user)

        uploaded_file = SimpleUploadedFile(
            "workspace_file.png",
            b"workspace file content",
            content_type="image/png",
        )

        response = self.client.post(
            f"/api/workspaces/{self.workspace.id}/attachments/",
            {"file": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        attachment = Attachment.objects.get(id=response.data["id"])

        self.assertEqual(attachment.workspace, self.workspace)
        self.assertIsNone(attachment.project)
        self.assertIsNone(attachment.task)
        self.assertEqual(attachment.uploaded_by, self.user)

        self.assertTrue(
            attachment.file.storage.exists(attachment.file.name)
        )

    def test_workspace_member_can_list_attachments(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(
            f"/api/workspaces/{self.workspace.id}/attachments/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        data = response.data
        if isinstance(data, dict):
            data = data["results"]

        attachment_ids = [item["id"] for item in data]

        self.assertIn(self.attachment.id, attachment_ids)

    def test_workspace_member_can_retrieve_attachment_detail(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(
            f"/api/workspaces/{self.workspace.id}/"
            f"attachments/{self.attachment.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["id"],
            self.attachment.id,
        )

    def test_workspace_member_can_delete_own_attachment(self):
        self.client.force_authenticate(user=self.user)

        file_name = self.attachment.file.name

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(
                f"/api/workspaces/{self.workspace.id}/"
                f"attachments/{self.attachment.id}/"
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Attachment.objects.filter(
                id=self.attachment.id
            ).exists()
        )

        self.assertFalse(
            self.attachment.file.storage.exists(file_name)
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

        with self.captureOnCommitCallbacks(execute=True):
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

                with self.captureOnCommitCallbacks(execute=True):
                    delete_response = self.client.delete(
                        f"{self.task_url}{attachment.id}/"
                    )

                self.assertEqual(
                    delete_response.status_code,
                    status.HTTP_204_NO_CONTENT,
                )

                self.assertFalse(
                    Attachment.objects.filter(
                        id=attachment.id
                    ).exists()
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

    def test_upload_rejects_disallowed_file_extension(self):
        self.client.force_authenticate(user=self.member)

        uploaded_file = SimpleUploadedFile(
            "malicious.exe",
            b"fake file content",
            content_type="application/octet-stream",
        )

        response = self.client.post(
            self.project_url,
            {"file": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            Attachment.objects.filter(
                original_name="malicious.exe"
            ).exists()
        )

    def test_upload_rejects_file_larger_than_20_mb(self):
        self.client.force_authenticate(user=self.member)

        uploaded_file = SimpleUploadedFile(
            "large_file.png",
            b"x" * (20 * 1024 * 1024 + 1),
            content_type="image/png",
        )

        response = self.client.post(
            self.project_url,
            {"file": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            Attachment.objects.filter(
                original_name="large_file.png"
            ).exists()
        )

    def test_upload_rejects_missing_file(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.post(
            self.project_url,
            {},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            Attachment.objects.count(),
            0,
        )

    def test_workspace_member_can_list_project_and_task_attachments(self):
        project_response = self.upload_file(
            self.member,
            self.project_url,
        )

        task_response = self.upload_file(
            self.member,
            self.task_url,
        )

        project_attachment_id = project_response.data["id"]
        task_attachment_id = task_response.data["id"]

        self.client.force_authenticate(user=self.member)

        project_list_response = self.client.get(self.project_url)
        task_list_response = self.client.get(self.task_url)

        self.assertEqual(
            project_list_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            task_list_response.status_code,
            status.HTTP_200_OK,
        )

        project_data = project_list_response.data
        task_data = task_list_response.data

        if isinstance(project_data, dict):
            project_data = project_data["results"]

        if isinstance(task_data, dict):
            task_data = task_data["results"]

        self.assertIn(
            project_attachment_id,
            [item["id"] for item in project_data],
        )

        self.assertIn(
            task_attachment_id,
            [item["id"] for item in task_data],
        )

    def test_workspace_member_can_retrieve_task_attachment_detail(self):
        upload_response = self.upload_file(
            self.member,
            self.task_url,
        )

        attachment_id = upload_response.data["id"]

        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            f"{self.task_url}{attachment_id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["id"],
            attachment_id,
        )

    def test_member_can_delete_own_project_attachment(self):
        upload_response = self.upload_file(
            self.member,
            self.project_url,
        )

        attachment = Attachment.objects.get(
            id=upload_response.data["id"]
        )

        file_name = attachment.file.name

        self.client.force_authenticate(user=self.member)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(
                f"{self.project_url}{attachment.id}/"
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Attachment.objects.filter(id=attachment.id).exists()
        )

        self.assertFalse(
            attachment.file.storage.exists(file_name)
        )

    def test_upload_rejects_filename_longer_than_255_characters(self):
        self.client.force_authenticate(user=self.member)

        uploaded_file = SimpleUploadedFile(
            "a" * 251 + ".png",
            b"fake image content",
            content_type="image/png",
        )

        response = self.client.post(
            self.project_url,
            {"file": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            Attachment.objects.count(),
            0,
        )


class AttachmentCascadeFileCleanupTests(APITestCase):

    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()

        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )
        self.media_override.enable()

        self.addCleanup(self.temp_media.cleanup)
        self.addCleanup(self.media_override.disable)

        self.user = User.objects.create_user(
            username="cleanup_user",
            password="TestPassword123!",
        )

        self.workspace = Workspace.objects.create(
            name="Cleanup Workspace",
            created_by=self.user,
        )

        self.project = Project.objects.create(
            workspace=self.workspace,
            name="Cleanup Project",
            key="CLN",
            created_by=self.user,
        )

        self.task = Task.objects.create(
            project=self.project,
            title="Cleanup Task",
            created_by=self.user,
        )

    def create_attachment(self, parent_field, parent):
        uploaded_file = SimpleUploadedFile(
            f"{parent_field}.png",
            b"fake image content",
            content_type="image/png",
        )

        attachment = Attachment.objects.create(
            file=uploaded_file,
            original_name=uploaded_file.name,
            file_size=uploaded_file.size,
            content_type="image/png",
            uploaded_by=self.user,
            **{parent_field: parent},
        )

        return attachment

    def assert_file_deleted(self, attachment):
        self.assertFalse(
            attachment.file.storage.exists(attachment.file.name)
        )

    def test_deleting_task_removes_its_attachment_file(self):
        attachment = self.create_attachment(
            "task",
            self.task,
        )

        with self.captureOnCommitCallbacks(execute=True):
            self.task.delete()

        self.assertFalse(
            Attachment.objects.filter(id=attachment.id).exists()
        )

        self.assert_file_deleted(attachment)

    def test_deleting_project_removes_project_and_task_files(self):
        project_attachment = self.create_attachment(
            "project",
            self.project,
        )

        task_attachment = self.create_attachment(
            "task",
            self.task,
        )

        with self.captureOnCommitCallbacks(execute=True):
            self.project.delete()

        self.assertFalse(
            Attachment.objects.filter(
                id__in=[
                    project_attachment.id,
                    task_attachment.id,
                ]
            ).exists()
        )

        self.assert_file_deleted(project_attachment)
        self.assert_file_deleted(task_attachment)

    def test_deleting_workspace_removes_all_related_files(self):
        workspace_attachment = self.create_attachment(
            "workspace",
            self.workspace,
        )

        project_attachment = self.create_attachment(
            "project",
            self.project,
        )

        task_attachment = self.create_attachment(
            "task",
            self.task,
        )

        with self.captureOnCommitCallbacks(execute=True):
            self.workspace.delete()

        self.assertFalse(
            Attachment.objects.filter(
                id__in=[
                    workspace_attachment.id,
                    project_attachment.id,
                    task_attachment.id,
                ]
            ).exists()
        )

        self.assert_file_deleted(workspace_attachment)
        self.assert_file_deleted(project_attachment)
        self.assert_file_deleted(task_attachment)



class AttachmentAdditionalBehaviorTests(APITestCase):

    def setUp(self):
        self.member = User.objects.create_user(
            username="additional_member",
            password="TestPassword123!",
        )
        self.owner = User.objects.create_user(
            username="additional_owner",
            password="TestPassword123!",
        )
        self.outsider = User.objects.create_user(
            username="additional_outsider",
            password="TestPassword123!",
        )

        self.workspace = Workspace.objects.create(
            name="Additional Workspace",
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
            name="First Project",
            key="FIRST",
            created_by=self.owner,
        )

        self.other_project = Project.objects.create(
            workspace=self.workspace,
            name="Second Project",
            key="SECOND",
            created_by=self.owner,
        )

        self.task = Task.objects.create(
            project=self.project,
            title="First Task",
            created_by=self.owner,
        )

        self.other_task = Task.objects.create(
            project=self.other_project,
            title="Second Task",
            created_by=self.owner,
        )

        self.workspace_url = (
            f"/api/workspaces/{self.workspace.id}/attachments/"
        )

        self.project_url = (
            f"/api/workspaces/{self.workspace.id}/"
            f"projects/{self.project.id}/attachments/"
        )

        self.other_project_url = (
            f"/api/workspaces/{self.workspace.id}/"
            f"projects/{self.other_project.id}/attachments/"
        )

        self.task_url = (
            f"/api/workspaces/{self.workspace.id}/"
            f"projects/{self.project.id}/"
            f"tasks/{self.task.id}/attachments/"
        )

        self.other_task_url = (
            f"/api/workspaces/{self.workspace.id}/"
            f"projects/{self.other_project.id}/"
            f"tasks/{self.other_task.id}/attachments/"
        )

    def create_attachment(self, parent_field, parent):
        uploaded_file = SimpleUploadedFile(
            "additional.png",
            b"fake image content",
            content_type="image/png",
        )

        return Attachment.objects.create(
            file=uploaded_file,
            original_name=uploaded_file.name,
            file_size=uploaded_file.size,
            content_type="image/png",
            uploaded_by=self.member,
            **{parent_field: parent},
        )

    def test_put_is_not_allowed(self):
        self.client.force_authenticate(user=self.member)

        attachment = self.create_attachment(
            "project",
            self.project,
        )

        response = self.client.put(
            f"{self.project_url}{attachment.id}/",
            {},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_patch_is_not_allowed(self):
        self.client.force_authenticate(user=self.member)

        attachment = self.create_attachment(
            "project",
            self.project,
        )

        response = self.client.patch(
            f"{self.project_url}{attachment.id}/",
            {},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_attachment_from_another_project_is_not_accessible_through_wrong_project_url(self):
        self.client.force_authenticate(user=self.member)

        attachment = self.create_attachment(
            "project",
            self.other_project,
        )

        response = self.client.get(
            f"{self.project_url}{attachment.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_task_from_another_project_is_not_accessible_through_wrong_nested_url(self):
        self.client.force_authenticate(user=self.member)

        response = self.client.get(
            f"/api/workspaces/{self.workspace.id}/"
            f"projects/{self.project.id}/"
            f"tasks/{self.other_task.id}/attachments/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_project_attachment_list_is_not_accessible_to_outsider(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.project_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_workspace_attachment_list_is_not_accessible_to_outsider(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.workspace_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_workspace_attachment_list_requires_authentication(self):
        response = self.client.get(self.workspace_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_download_returns_attachment_file_headers(self):
        self.client.force_authenticate(user=self.member)

        attachment = self.create_attachment(
            "project",
            self.project,
        )

        response = self.client.get(
            f"{self.project_url}{attachment.id}/download/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn(
            "attachment",
            response["Content-Disposition"],
        )

        self.assertEqual(
            response["Content-Type"],
            "image/png",
        )

        # response.close()

    def test_uppercase_allowed_extension_is_accepted(self):
        self.client.force_authenticate(user=self.member)

        uploaded_file = SimpleUploadedFile(
            "IMAGE.PNG",
            b"fake image content",
            content_type="image/png",
        )

        response = self.client.post(
            self.project_url,
            {"file": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
