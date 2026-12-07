from pathlib import Path
from django.core.exceptions import ValidationError


MAX_FILE_SIZE = 20 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".mp4",
    ".webm",
    ".pdf",
    ".docx",
    ".xlsx",
    ".txt",
}


def validate_file_size(file):
    if file.size > MAX_FILE_SIZE:
        raise ValidationError(
            "File size must not exceed 20 MB."
        )

def validate_file_extension(file):
    extension = Path(file.name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            "This file extension is not allowed."
        )