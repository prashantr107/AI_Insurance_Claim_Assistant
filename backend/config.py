import os
import sys
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Placeholder/weak secrets that must never be accepted, even if someone
# copies them from an example file or an old README.
_FORBIDDEN_SECRETS = {
    "your-super-secret-jwt-key",
    "your_secret_key_here",
    "your-secret-key",
    "change-me",
    "changeme",
    "secret",
    "fallback-secret-key-change-in-production",
    "fallback-secret-key",
    "mysecretkey",
    "super-secret",
}

_SECRET_MIN_LENGTH = 32


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./sql_app.db"
    # SECRET_KEY is required and validated below; there is intentionally no
    # fallback default so a misconfigured deployment fails immediately.
    SECRET_KEY: str = Field(...)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    GEMINI_API_KEY: str = ""
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    # Comma-separated list of allowed frontend origins (no wildcard '*' allowed).
    CORS_ORIGINS: str = "http://localhost:5173"
    # Directory where uploaded claim files are stored (resolved relative to
    # the backend package so it works regardless of the CWD).
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
    # Maximum size (in bytes) for a single uploaded file.
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024
    # Maximum number of files allowed per claim.
    MAX_FILES_PER_CLAIM: int = 5
    # Comma-separated list of allowed file extensions (without leading dot).
    ALLOWED_FILE_EXTENSIONS: str = ".jpg,.jpeg,.png,.webp,.pdf"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent / ".env"),
        env_file_encoding="utf-8",
    )

    @model_validator(mode="after")
    def validate_secret_key(self):
        secret = self.SECRET_KEY or ""
        problems = []

        if len(secret) < _SECRET_MIN_LENGTH:
            problems.append(
                f"must be at least {_SECRET_MIN_LENGTH} characters "
                f"(got {len(secret)})"
            )
        if secret.strip() != secret or not secret.strip():
            problems.append("must not contain leading/trailing whitespace")
        if secret.strip().lower() in _FORBIDDEN_SECRETS:
            problems.append("looks like a placeholder/example secret")
        lowered = secret.lower()
        for forbidden in _FORBIDDEN_SECRETS:
            if len(forbidden) >= 8 and forbidden in lowered:
                problems.append(f"looks like a placeholder/example secret ({forbidden!r})")
                break

        problems = list(dict.fromkeys(problems))
        if problems:
            raise ValueError("SECRET_KEY is invalid: " + "; ".join(problems))
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        raw = (self.CORS_ORIGINS or "").strip()
        if not raw:
            return []
        origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
        return origins

    @model_validator(mode="after")
    def validate_cors_origins(self):
        origins = self.cors_origins_list
        if not origins:
            raise ValueError("CORS_ORIGINS must contain at least one explicit origin.")
        if any(origin == "*" for origin in origins):
            raise ValueError("CORS_ORIGINS must not contain wildcard '*'.")
        return self

    @property
    def allowed_file_extensions_list(self) -> list[str]:
        return [ext.strip().lower() for ext in self.ALLOWED_FILE_EXTENSIONS.split(",") if ext.strip()]

    @model_validator(mode="after")
    def validate_allowed_file_extensions(self):
        extensions = self.allowed_file_extensions_list
        if not extensions:
            raise ValueError("ALLOWED_FILE_EXTENSIONS must contain at least one extension (e.g. .jpg,.pdf).")
        if any(not ext.startswith(".") for ext in extensions):
            raise ValueError("Each ALLOWED_FILE_EXTENSIONS entry must start with '.'.")
        return self


def _fail_fast(message: str) -> None:
    print(f"CONFIGURATION ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def _sanitize_validation_error(exc: Exception) -> str:
    """Format a pydantic ValidationError without echoing config values."""
    try:
        errors = exc.errors()
    except Exception:
        return str(exc).split("input_value")[0]
    parts = []
    for err in errors:
        loc = ".".join(str(x) for x in err.get("loc", ()) or ())
        parts.append(f"{loc}: {err.get('msg', '')}")
    return "; ".join(parts) if parts else str(exc)


try:
    settings = Settings()
except Exception as exc:  # missing env file, missing/invalid SECRET_KEY, bad types
    detail = _sanitize_validation_error(exc)
    hint = ""
    if "SECRET_KEY" in detail:
        hint = (
            "\nGenerate a strong secret, e.g. with:\n"
            "  python -c \"import secrets; print(secrets.token_hex(32))\"\n"
            "and set SECRET_KEY in the .env file (never commit it)."
        )
    _fail_fast(f"Invalid application configuration: {detail}{hint}")
