import mimetypes
from pathlib import Path
from rest_framework import serializers

from .models import Attachment
from .validators import (
    validate_file_size,
    validate_file_extension,
)


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = [
            "id",
            "original_name",
            "file_size",
            "content_type",
            "uploaded_by",
            "workspace",
            "project",
            "task",
            "created_at",
        ]
        read_only_fields = fields


class AttachmentUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ["file"]

    def validate_file(self, file):
        validate_file_size(file)
        validate_file_extension(file)

        filename = Path(file.name).name

        if len(filename) > 255:
            raise serializers.ValidationError(
                "Filename cannot exceed 255 characters."
            )

        return file

    def create(self, validated_data):
        request = self.context["request"]
        parent = self.context["parent"]
        parent_field = self.context["parent_field"]

        uploaded_file = validated_data["file"]
        original_name = Path(uploaded_file.name).name

        content_type, _ = mimetypes.guess_type(original_name)

        return Attachment.objects.create(
            file=uploaded_file,
            original_name=original_name,
            file_size=uploaded_file.size,
            content_type=content_type or "application/octet-stream",
            uploaded_by=request.user,
            **{parent_field: parent},
        )
