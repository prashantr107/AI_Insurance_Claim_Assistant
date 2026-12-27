import os
import uuid
from pathlib import Path

from fastapi import HTTPException

from config import settings

# Image extensions we accept for content validation.
_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def allowed_extensions() -> list[str]:
    """Return the list of allowed extensions (lowercase, with leading dot)."""
    return settings.allowed_file_extensions_list


def validate_upload_filename(filename: str | None) -> str:
    """Validate the uploaded file's name; return its extension (lowercase).

    Raises HTTPException 400 if no filename or an unsupported extension.
    """
    if not filename:
        raise HTTPException(status_code=400, detail="No file selected.")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in allowed_extensions():
        allowed = ", ".join(allowed_extensions())
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: '{ext or filename}'. Allowed: {allowed}.",
        )
    return ext


def _validate_image_file(path: Path) -> None:
    """Verify that a file with an image extension is a real image."""
    try:
        from PIL import Image

        with Image.open(path) as img:
            img.verify()
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="File content is not a valid image.",
        )


def _validate_pdf_file(path: Path) -> None:
    """Verify that a file with a .pdf extension has a PDF header."""
    try:
        with open(path, "rb") as f:
            head = f.read(1024)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read file for validation.")
    if not head.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="File content is not a valid PDF.")


def save_upload(file, upload_dir: str, max_size: int | None = None) -> str:
    """Stream an uploaded file to disk with validation.

    - Validates the filename extension against the allowlist.
    - Streams the file in chunks and enforces max_size (HTTP 413 if exceeded).
    - Validates content (images via Pillow, PDFs via header) before returning.
    - On any failure the partially written file is removed.

    Returns the absolute path of the saved file.
    """
    max_size = max_size if max_size is not None else settings.MAX_UPLOAD_SIZE
    ext = validate_upload_filename(getattr(file, "filename", None))

    upload_dir_path = Path(upload_dir)
    upload_dir_path.mkdir(parents=True, exist_ok=True)
    dest = upload_dir_path / f"{uuid.uuid4().hex}{ext}"

    total = 0
    try:
        with open(dest, "wb") as out:
            while True:
                chunk = file.file.read(8192)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_size:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum size of {max_size} bytes.",
                    )
                out.write(chunk)
    except Exception:
        dest.unlink(missing_ok=True)
        raise

    if total == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="File is empty.")

    # Content validation (only after the full file is written).
    if ext in _IMAGE_EXTENSIONS:
        _validate_image_file(dest)
    elif ext == ".pdf":
        _validate_pdf_file(dest)

    return str(dest)


def cleanup_saved_files(paths: list[str]) -> None:
    """Remove previously saved upload files (best effort)."""
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception:
            pass


def remove_saved_file(path: str) -> None:
    Path(path).unlink(missing_ok=True)
