import io

import pytest
from fastapi import HTTPException
from PIL import Image
from starlette.datastructures import UploadFile

from services.upload_service import (
    allowed_extensions,
    cleanup_saved_files,
    save_upload,
    validate_upload_filename,
)


def make_upload(filename, content):
    return UploadFile(file=io.BytesIO(content), filename=filename)


def make_png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return buf.getvalue()


def test_allowed_extensions_lists_configured_ones():
    assert allowed_extensions() == [".jpg", ".jpeg", ".png", ".webp", ".pdf"]


def test_validate_upload_filename_accepts_allowed():
    assert validate_upload_filename("photo.jpg") == ".jpg"
    assert validate_upload_filename("doc.PDF") == ".pdf"


def test_validate_upload_filename_rejects_unknown():
    with pytest.raises(HTTPException) as exc:
        validate_upload_filename("malware.exe")
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException) as exc2:
        validate_upload_filename(None)
    assert exc2.value.status_code == 400


def test_save_upload_valid_png(tmp_path):
    upload = make_upload("photo.png", make_png_bytes())
    path = save_upload(upload, str(tmp_path), max_size=1024 * 1024)
    assert path.endswith(".png")
    with open(path, "rb") as f:
        assert f.read(4) == b"\x89PNG"


def test_save_upload_valid_pdf(tmp_path):
    upload = make_upload("doc.pdf", b"%PDF-1.4 fake pdf bytes")
    path = save_upload(upload, str(tmp_path), max_size=1024)
    assert path.endswith(".pdf")


def test_save_upload_rejects_disallowed_extension(tmp_path):
    upload = make_upload("malware.exe", b"MZ fake")
    with pytest.raises(HTTPException) as exc:
        save_upload(upload, str(tmp_path), max_size=1024)
    assert exc.value.status_code == 400


def test_save_upload_rejects_fake_image(tmp_path):
    upload = make_upload("fake.jpg", b"not an image at all")
    with pytest.raises(HTTPException) as exc:
        save_upload(upload, str(tmp_path), max_size=1024)
    assert exc.value.status_code == 400
    # No partial file should remain in the upload dir
    assert list(tmp_path.iterdir()) == []


def test_save_upload_rejects_fake_pdf(tmp_path):
    upload = make_upload("fake.pdf", b"this is not a pdf")
    with pytest.raises(HTTPException) as exc:
        save_upload(upload, str(tmp_path), max_size=1024)
    assert exc.value.status_code == 400
    # No partial file should remain in the upload dir
    assert list(tmp_path.iterdir()) == []


def test_save_upload_rejects_oversized_file(tmp_path):
    upload = make_upload("big.png", b"x" * 100)
    with pytest.raises(HTTPException) as exc:
        save_upload(upload, str(tmp_path), max_size=10)
    assert exc.value.status_code == 413
    # No file should remain in the upload dir
    assert list(tmp_path.iterdir()) == []


def test_save_upload_rejects_empty_file(tmp_path):
    upload = make_upload("empty.png", b"")
    with pytest.raises(HTTPException) as exc:
        save_upload(upload, str(tmp_path), max_size=1024)
    assert exc.value.status_code == 400
    assert list(tmp_path.iterdir()) == []


def test_cleanup_saved_files_removes_paths(tmp_path):
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.png"
    p1.write_bytes(b"x")
    p2.write_bytes(b"y")
    cleanup_saved_files([str(p1), str(p2)])
    assert not p1.exists()
    assert not p2.exists()
