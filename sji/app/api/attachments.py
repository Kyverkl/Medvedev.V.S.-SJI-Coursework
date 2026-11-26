import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.incidents import get_visible
from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import Attachment, User
from app.schemas import AttachmentOut

router = APIRouter(prefix="/api", tags=["attachments"])

ALLOWED = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}
BY_EXT = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
MAX_SIZE = 10 * 1024 * 1024


def detect_type(upload: UploadFile) -> str | None:
    if upload.content_type in ALLOWED:
        return upload.content_type
    ext = Path(upload.filename or "").suffix.lower()
    return BY_EXT.get(ext)


@router.post("/incidents/{incident_id}/attachments", response_model=AttachmentOut)
async def upload_attachment(
    incident_id: int,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_visible(db, user, incident_id)
    content_type = detect_type(file)
    if content_type is None:
        raise HTTPException(400, "Допустимы только PDF, JPEG и PNG")
    content = await file.read()
    if not content or len(content) > MAX_SIZE:
        raise HTTPException(400, "Файл пустой или больше 10 МБ")

    folder = Path(settings.files_dir)
    folder.mkdir(parents=True, exist_ok=True)
    key = uuid.uuid4().hex + ALLOWED[content_type]
    (folder / key).write_bytes(content)

    row = Attachment(
        incident_id=incident_id,
        file_name=Path(file.filename or "file").name,
        content_type=content_type,
        storage_key=key,
        size_bytes=len(content),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return AttachmentOut(
        id=row.id,
        file_name=row.file_name,
        content_type=row.content_type,
        size_bytes=row.size_bytes,
    )


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(Attachment, attachment_id)
    if row is None:
        raise HTTPException(404, "Файл не найден")
    get_visible(db, user, row.incident_id)
    path = Path(settings.files_dir) / row.storage_key
    if not path.is_file():
        raise HTTPException(404, "Файл не найден на диске")
    return FileResponse(path, media_type=row.content_type, filename=row.file_name)