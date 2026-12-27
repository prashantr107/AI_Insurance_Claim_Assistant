import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Allow importing config in CI environments where backend/.env does not exist.
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-" + ("x" * 44))

from config import Settings, _sanitize_validation_error  # noqa: E402


def test_settings_requires_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "bad_secret",
    [
        "",
        "short",
        "a" * 31,
        "your-super-secret-jwt-key",
        "fallback-secret-key-change-in-production",
        "change-me-012345678901234567890123456789",
        " " + ("a" * 32),
        ("a" * 32) + " ",
    ],
)
def test_settings_rejects_weak_or_placeholder_secret_key(monkeypatch, bad_secret):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, SECRET_KEY=bad_secret)


def test_settings_accepts_strong_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    strong = secrets.token_hex(32)
    cfg = Settings(_env_file=None, SECRET_KEY=strong)
    assert cfg.SECRET_KEY == strong


def test_sanitize_validation_error_hides_other_secrets(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    leaked_smtp = "super-sensitive-smtp-password-12345"
    leaked_secret = "short-secret-value"
    try:
        Settings(_env_file=None, SECRET_KEY=leaked_secret, SMTP_PASSWORD=leaked_smtp)
    except ValidationError as exc:
        sanitized = _sanitize_validation_error(exc)
    else:
        pytest.fail("Expected ValidationError for short SECRET_KEY")

    assert leaked_smtp not in sanitized
    assert leaked_secret not in sanitized
    assert "SECRET_KEY" in sanitized


def test_config_module_fails_fast_when_secret_key_empty(tmp_path):
    env = os.environ.copy()
    env["SECRET_KEY"] = ""
    env["PYTHONPATH"] = str(BACKEND_DIR)
    proc = subprocess.run(
        [sys.executable, "-c", "import config"],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    assert "CONFIGURATION ERROR" in proc.stderr
    assert "SECRET_KEY" in proc.stderr


def test_seed_manager_fails_fast_with_short_secret_key(tmp_path):
    env = os.environ.copy()
    env["SECRET_KEY"] = "too-short"
    env["SMTP_PASSWORD"] = "do-not-echo-this-password"
    proc = subprocess.run(
        [
            sys.executable,
            str(BACKEND_DIR / "seed_manager.py"),
            "--name",
            "Admin",
            "--email",
            "admin@example.com",
            "--password",
            "strongpass123",
        ],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    assert "CONFIGURATION ERROR" in proc.stderr
    assert "do-not-echo-this-password" not in proc.stderr
