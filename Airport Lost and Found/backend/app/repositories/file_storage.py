import os
import uuid
from app.config import settings


class FileValidationError(Exception):
    pass


def save_report_photo(filename: str, content_type: str, data: bytes) -> str:
    if content_type not in settings.ALLOWED_PHOTO_TYPES:
        raise FileValidationError("Only JPEG and PNG photos are allowed.")
    if len(data) > settings.MAX_PHOTO_BYTES:
        raise FileValidationError("Photo exceeds the 5 MB size limit.")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    ext = ".jpg" if content_type == "image/jpeg" else ".png"
    safe_name = f"{uuid.uuid4().hex}{ext}"
    full_path = os.path.join(settings.UPLOAD_DIR, safe_name)
    with open(full_path, "wb") as f:
        f.write(data)
    return safe_name


def get_photo_disk_path(filename: str) -> str:
    safe_name = os.path.basename(filename)
    return os.path.join(settings.UPLOAD_DIR, safe_name)