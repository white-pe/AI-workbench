from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_ALIASES: dict[str, str] = {
    "dev": "development",
    "development": "development",
    "prod": "production",
    "production": "production",
}


def backend_root() -> Path:
    return Path(__file__).resolve().parents[3]


def repo_root() -> Path:
    return backend_root().parent


def copaw_skills_dir() -> Path:
    """Canonical CoPaw protocol skill templates (override via LINLI_COMMON_SKILLS_DIR)."""
    settings = get_settings()
    if settings.linli_common_skills_dir is not None:
        return Path(settings.linli_common_skills_dir).resolve()
    return repo_root() / "copaw" / "skills"


def catalog_dir() -> Path:
    return backend_root() / "catalog"


def catalog_managers_file() -> Path:
    return catalog_dir() / "managers.json"


def normalize_linli_env(value: str) -> str:
    key = value.strip().lower()
    normalized = _ENV_ALIASES.get(key)
    if normalized is None:
        msg = f"未知 LINLI_ENV: {value!r}，可用 dev、prod、development、production"
        raise ValueError(msg)
    return normalized


def bootstrap_linli_env(env: str | None) -> str:
    """Ensure LINLI_ENV is set before Settings loads. CLI --env takes precedence when provided."""
    if env is not None:
        os.environ["LINLI_ENV"] = normalize_linli_env(env)
    elif "LINLI_ENV" not in os.environ:
        os.environ["LINLI_ENV"] = "development"
    else:
        os.environ["LINLI_ENV"] = normalize_linli_env(os.environ["LINLI_ENV"])
    return os.environ["LINLI_ENV"]


def resolve_env_file_path() -> Path:
    env = bootstrap_linli_env(None)
    filename = ".env.production" if env == "production" else ".env.development"
    return backend_root() / filename


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file_encoding="utf-8", extra="ignore")

    linli_data_dir: Path | None = Field(default=None, validation_alias="LINLI_DATA_DIR")

    app_name: str = "麟鲤 AI 工作台"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    workbench_public_base_url: str | None = Field(
        default=None, validation_alias="LINLI_WORKBENCH_PUBLIC_BASE_URL"
    )
    linli_api_internal_base_url: str = Field(
        default="http://127.0.0.1:9001",
        validation_alias="LINLI_API_INTERNAL_BASE_URL",
    )
    linli_aibridge_api_key: str | None = Field(
        default=None, validation_alias="LINLI_AIBRIDGE_API_KEY"
    )

    qwenpaw_base_url: str | None = None
    qwenpaw_auth_token: str | None = None
    qwenpaw_default_channel: str = "console"
    agent_backend: Literal["copaw", "agentscope"] = "copaw"
    agentscope_model: str = ""
    agentscope_base_url: HttpUrl | None = None
    agentscope_api_key: SecretStr | None = None
    agentscope_timeout_seconds: float = Field(default=60, gt=0, le=300)
    agentscope_max_iterations: int = Field(default=5, ge=1, le=16)
    agentscope_max_concurrent: int = Field(default=4, ge=1, le=64)
    risk_monitor_agent_id: str | None = Field(
        default="iH7g4f", validation_alias="RISK_MONITOR_AGENT_ID"
    )

    demo_user_name: str = "麟鲤用户"
    demo_user_role: str = "用户"
    # Legacy event visibility (created_by_user_id IS NULL) and migration scripts only — not HTTP auth fallback.
    default_user_id: int = Field(default=5, validation_alias="LINLI_DEFAULT_USER_ID")
    file_cache_sweep_interval_seconds: int = Field(
        default=3600, validation_alias="LINLI_FILE_CACHE_SWEEP_INTERVAL_SECONDS"
    )
    oss_upload_max_retries: int = Field(
        default=3, validation_alias="LINLI_OSS_UPLOAD_MAX_RETRIES"
    )
    oss_bucket: str | None = Field(
        default="linli-ai-workbench", validation_alias="OSS_BUCKET"
    )
    oss_region: str | None = Field(default=None, validation_alias="OSS_REGION")
    oss_endpoint: str | None = Field(default=None, validation_alias="OSS_ENDPOINT")
    oss_key_prefix: str = Field(default="", validation_alias="OSS_KEY_PREFIX")
    oss_use_cname: bool = Field(default=False, validation_alias="OSS_USE_CNAME")
    oss_use_internal_endpoint: bool = Field(
        default=False, validation_alias="OSS_USE_INTERNAL_ENDPOINT"
    )
    oss_use_accelerate_endpoint: bool = Field(
        default=False, validation_alias="OSS_USE_ACCELERATE_ENDPOINT"
    )
    oss_access_key_id: str | None = Field(
        default=None, validation_alias="OSS_ACCESS_KEY_ID"
    )
    oss_access_key_secret: str | None = Field(
        default=None, validation_alias="OSS_ACCESS_KEY_SECRET"
    )
    oss_session_token: str | None = Field(
        default=None, validation_alias="OSS_SESSION_TOKEN"
    )
    agent_file_access_token_seconds: int = Field(
        default=3600, validation_alias="LINLI_AGENT_FILE_ACCESS_TOKEN_SECONDS"
    )
    qwenpaw_file_preview_prefix: str = Field(
        default="/api/files/preview", validation_alias="QWENPAW_FILE_PREVIEW_PREFIX"
    )
    linli_common_skills_dir: Path | None = Field(
        default=None, validation_alias="LINLI_COMMON_SKILLS_DIR"
    )
    copaw_workspace_root: Path = Field(
        default=Path("/root/.copaw/workspaces"),
        validation_alias="COPAW_WORKSPACE_ROOT",
    )
    copaw_skill_pool_root: Path = Field(
        default=Path("/root/.copaw/skill_pool"),
        validation_alias="COPAW_SKILL_POOL_ROOT",
    )
    agent_catalog_sync_interval_seconds: int = Field(
        default=300, validation_alias="AGENT_CATALOG_SYNC_INTERVAL_SECONDS"
    )
    smtp_host: str | None = Field(default=None, validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_username: str | None = Field(default=None, validation_alias="SMTP_USERNAME")
    smtp_password: str | None = Field(default=None, validation_alias="SMTP_PASSWORD")
    smtp_from_email: str | None = Field(
        default=None, validation_alias="SMTP_FROM_EMAIL"
    )
    smtp_from_name: str = Field(
        default="麟鲤 AI 工作台", validation_alias="SMTP_FROM_NAME"
    )
    smtp_use_tls: bool = Field(default=True, validation_alias="SMTP_USE_TLS")
    smtp_use_ssl: bool = Field(default=False, validation_alias="SMTP_USE_SSL")
    smtp_timeout_seconds: float = Field(
        default=15.0, validation_alias="SMTP_TIMEOUT_SECONDS"
    )
    human_confirmation_max_attachment_bytes: int = Field(
        default=10 * 1024 * 1024,
        validation_alias="HUMAN_CONFIRMATION_MAX_ATTACHMENT_BYTES",
    )
    manager_converter_timeout_seconds: int = Field(
        default=120, validation_alias="LINLI_MANAGER_CONVERTER_TIMEOUT_SECONDS"
    )
    manager_converter_max_retries: int = Field(
        default=1, validation_alias="LINLI_MANAGER_CONVERTER_MAX_RETRIES"
    )
    send_file_tool_name: str = Field(
        default="send_file_to_user", validation_alias="LINLI_SEND_FILE_TOOL_NAME"
    )
    browser_use_tool_name: str = Field(
        default="browser_use", validation_alias="LINLI_BROWSER_USE_TOOL_NAME"
    )
    copaw_files_read_mode: str = Field(
        default="local_first", validation_alias="LINLI_COPAW_FILES_READ_MODE"
    )
    converter_context_max_chars: int = Field(
        default=131072, validation_alias="LINLI_CONVERTER_CONTEXT_MAX_CHARS"
    )
    structured_logs_enabled: bool = Field(
        default=True, validation_alias="LINLI_STRUCTURED_LOGS"
    )

    database_url: str | None = Field(default=None, validation_alias="DATABASE_URL")

    def workbench_event_url(self, event_id: str) -> str:
        path = f"/workbench/{event_id}"
        base = (self.workbench_public_base_url or "").strip().rstrip("/")
        if base:
            return f"{base}{path}"
        return path

    @property
    def business_data_enabled(self) -> bool:
        return bool((self.database_url or "").strip())

    @property
    def data_dir(self) -> Path:
        if self.linli_data_dir is not None:
            return self.linli_data_dir.resolve()
        return backend_root() / "data"

    @property
    def events_dir(self) -> Path:
        return self.data_dir / "events"

    @property
    def agents_file(self) -> Path:
        if self.agent_backend == "agentscope":
            return self.data_dir / "agents.agentscope.json"
        return self.data_dir / "agents.json"

    @property
    def managers_file(self) -> Path:
        if self.agent_backend == "agentscope":
            return self.data_dir / "managers.agentscope.json"
        return self.data_dir / "managers.json"

    @property
    def files_dir(self) -> Path:
        return self.data_dir / "files"

    @property
    def human_confirmations_dir(self) -> Path:
        return self.data_dir / "human_confirmations"

    @property
    def qwenpaw_enabled(self) -> bool:
        return self.agent_backend == "copaw" and bool((self.qwenpaw_base_url or "").strip())

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email)

    @property
    def oss_enabled(self) -> bool:
        """Hybrid storage uploads to OSS when bucket, region and credentials are configured."""
        if not self.oss_bucket or not self.oss_region:
            return False
        if self.oss_access_key_id and self.oss_access_key_secret:
            return True
        import os

        return bool(os.environ.get("OSS_ACCESS_KEY_ID") and os.environ.get("OSS_ACCESS_KEY_SECRET"))


@lru_cache
def get_settings() -> Settings:
    """Load only `.env.development` or `.env.production` (see `resolve_env_file_path`)."""
    env_file = resolve_env_file_path()
    if env_file.is_file():
        return Settings(_env_file=env_file)
    return Settings()


def require_qwenpaw_configured() -> None:
    if not (get_settings().qwenpaw_base_url or "").strip():
        raise RuntimeError("QWENPAW_BASE_URL 未配置，应用无法启动")


def require_agent_backend_configured(settings: Settings) -> None:
    if settings.agent_backend == "copaw":
        require_qwenpaw_configured()
        return
    if not settings.agentscope_model.strip() or settings.agentscope_base_url is None:
        raise RuntimeError("AgentScope 模式须配置 AGENTSCOPE_MODEL 与 AGENTSCOPE_BASE_URL")
    if not settings.agentscope_api_key or not settings.agentscope_api_key.get_secret_value().strip():
        raise RuntimeError("AgentScope 模式须配置 AGENTSCOPE_API_KEY")
    from linli_workbench.integrations.agentscope_runtime import require_sdk

    require_sdk()
