import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-" + ("x" * 44))

from config import Settings  # noqa: E402
import main  # noqa: E402


def test_cors_origins_default_and_parsing(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    cfg = Settings(_env_file=None, SECRET_KEY=secrets.token_hex(32))
    assert cfg.cors_origins_list == ["http://localhost:5173"]

    cfg_multi = Settings(
        _env_file=None,
        SECRET_KEY=secrets.token_hex(32),
        CORS_ORIGINS="https://app.example.com/, https://admin.example.com ",
    )
    assert cfg_multi.cors_origins_list == [
        "https://app.example.com",
        "https://admin.example.com",
    ]


@pytest.mark.parametrize("bad_origins", ["", "   ", "*", "http://localhost:5173, *"])
def test_cors_origins_rejects_wildcard_or_empty(bad_origins):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            SECRET_KEY=secrets.token_hex(32),
            CORS_ORIGINS=bad_origins,
        )


def test_preflight_allowed_origin():
    client = TestClient(main.app)
    resp = client.options(
        "/api/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert resp.headers.get("access-control-allow-credentials") is None


def test_preflight_disallowed_origin():
    client = TestClient(main.app)
    resp = client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert resp.status_code == 400
    assert "access-control-allow-origin" not in resp.headers


def test_cors_origins_configurable_via_env(tmp_path):
    env = os.environ.copy()
    env["SECRET_KEY"] = secrets.token_hex(32)
    env["DATABASE_URL"] = "sqlite:///" + str(tmp_path / "cors_test.db").replace("\\", "/")
    env["CORS_ORIGINS"] = "https://custom.example.com"
    env["PYTHONPATH"] = str(BACKEND_DIR)

    script = (
        "from fastapi.testclient import TestClient\n"
        "import main\n"
        "c = TestClient(main.app)\n"
        "r_ok = c.options('/api/auth/login', headers={'Origin': 'https://custom.example.com', 'Access-Control-Request-Method': 'POST'})\n"
        "r_bad = c.options('/api/auth/login', headers={'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': 'POST'})\n"
        "print('OK', r_ok.status_code, r_ok.headers.get('access-control-allow-origin'))\n"
        "print('BAD', r_bad.status_code, r_bad.headers.get('access-control-allow-origin'))\n"
        "assert r_ok.status_code == 200 and r_ok.headers.get('access-control-allow-origin') == 'https://custom.example.com'\n"
        "assert r_bad.status_code == 400 and 'access-control-allow-origin' not in r_bad.headers\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
