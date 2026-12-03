from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from linli_workbench.core.config import get_settings


def build_user_upload_object_key(
    event_id: str,
    file_id: str,
    filename: str,
    key_prefix: str = "",
) -> str:
    prefix = key_prefix.strip("/")
    ext = Path(filename).suffix
    object_name = f"{file_id}{ext}" if ext else file_id
    suffix = f"{event_id}/{object_name}"
    return f"{prefix}/{suffix}" if prefix else suffix


def build_legacy_user_upload_object_key(
    event_id: str,
    file_id: str,
    key_prefix: str = "",
) -> str:
    prefix = key_prefix.strip("/")
    suffix = f"{event_id}/{file_id}.bin"
    return f"{prefix}/{suffix}" if prefix else suffix


def build_public_object_url(object_key: str) -> str | None:
    """Permanent public GET URL for an OSS object (bucket must allow public read)."""
    settings = get_settings()
    bucket = (settings.oss_bucket or "").strip()
    if not bucket or not settings.oss_enabled:
        return None
    key = object_key.lstrip("/")
    if not key:
        return None

    if settings.oss_use_cname and settings.oss_endpoint:
        base = settings.oss_endpoint.strip().rstrip("/")
        if not base.startswith(("http://", "https://")):
            base = f"https://{base}"
        return f"{base}/{key}"

    if settings.oss_use_accelerate_endpoint:
        return f"https://{bucket}.oss-accelerate.aliyuncs.com/{key}"

    region = (settings.oss_region or "").strip()
    if region.startswith("oss-"):
        region = region[4:]
    if not region:
        return None
    return f"https://{bucket}.oss-{region}.aliyuncs.com/{key}"


class FileBlobStore(Protocol):
    def save(
        self,
        event_id: str,
        file_id: str,
        content: bytes,
        *,
        filename: str | None = None,
    ) -> None: ...

    def load(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> bytes | None: ...

    def load_object(self, object_key: str) -> bytes | None: ...

    def delete_file(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> None: ...

    def delete_event_files(self, event_id: str) -> None: ...


class LocalFileBlobStore:
    def __init__(self, files_dir: Path | None = None) -> None:
        self.files_dir = files_dir or get_settings().files_dir

    def _blob_path(self, event_id: str, file_id: str) -> Path:
        return self.files_dir / event_id / f"{file_id}.bin"

    def save(
        self,
        event_id: str,
        file_id: str,
        content: bytes,
        *,
        filename: str | None = None,
    ) -> None:
        del filename
        path = self._blob_path(event_id, file_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def load(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> bytes | None:
        del filename, object_key
        path = self._blob_path(event_id, file_id)
        if not path.exists():
            return None
        return path.read_bytes()

    def load_object(self, object_key: str) -> bytes | None:
        return None

    def delete_file(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> None:
        del filename, object_key
        path = self._blob_path(event_id, file_id)
        path.unlink(missing_ok=True)

    def delete_event_files(self, event_id: str) -> None:
        event_dir = self.files_dir / event_id
        if not event_dir.exists():
            return
        for child in event_dir.iterdir():
            child.unlink(missing_ok=True)
        event_dir.rmdir()


class OssFileBlobStore:
    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        endpoint: str | None = None,
        key_prefix: str = "",
        use_cname: bool = False,
        use_internal_endpoint: bool = False,
        use_accelerate_endpoint: bool = False,
        client: Any | None = None,
    ) -> None:
        self.bucket = bucket
        self.region = region
        self.endpoint = endpoint
        self.key_prefix = key_prefix.strip("/")
        self.client = client or self._build_client(
            region=region,
            endpoint=endpoint,
            use_cname=use_cname,
            use_internal_endpoint=use_internal_endpoint,
            use_accelerate_endpoint=use_accelerate_endpoint,
        )

    def _build_client(
        self,
        *,
        region: str,
        endpoint: str | None,
        use_cname: bool,
        use_internal_endpoint: bool,
        use_accelerate_endpoint: bool,
    ) -> Any:
        import alibabacloud_oss_v2 as oss

        cfg = oss.config.load_default()
        cfg.credentials_provider = self._credentials_provider(oss)
        cfg.region = region
        if endpoint:
            cfg.endpoint = endpoint
        cfg.use_cname = use_cname
        cfg.use_internal_endpoint = use_internal_endpoint
        cfg.use_accelerate_endpoint = use_accelerate_endpoint
        return oss.Client(cfg)

    @staticmethod
    def _credentials_provider(oss: Any) -> Any:
        settings = get_settings()
        if settings.oss_access_key_id and settings.oss_access_key_secret:
            return oss.credentials.StaticCredentialsProvider(
                settings.oss_access_key_id,
                settings.oss_access_key_secret,
                settings.oss_session_token,
            )
        return oss.credentials.EnvironmentVariableCredentialsProvider()

    def _object_key(self, event_id: str, file_id: str, filename: str) -> str:
        return build_user_upload_object_key(event_id, file_id, filename, self.key_prefix)

    def _legacy_object_key(self, event_id: str, file_id: str) -> str:
        return build_legacy_user_upload_object_key(event_id, file_id, self.key_prefix)

    def _event_prefix(self, event_id: str) -> str:
        suffix = f"{event_id}/"
        return f"{self.key_prefix}/{suffix}" if self.key_prefix else suffix

    def save(
        self,
        event_id: str,
        file_id: str,
        content: bytes,
        *,
        filename: str | None = None,
    ) -> None:
        import alibabacloud_oss_v2 as oss

        self.client.put_object(
            oss.PutObjectRequest(
                bucket=self.bucket,
                key=self._object_key(event_id, file_id, filename or "upload.bin"),
                body=content,
            )
        )

    def _read_object(self, key: str) -> bytes | None:
        import alibabacloud_oss_v2 as oss

        try:
            result = self.client.get_object(
                oss.GetObjectRequest(
                    bucket=self.bucket,
                    key=key,
                )
            )
        except Exception as exc:
            if self._is_missing_object(exc):
                return None
            raise

        body = result.body
        if hasattr(body, "__enter__"):
            with body as stream:
                return stream.read()

        try:
            return body.read()
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                close()

    def load(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> bytes | None:
        if object_key:
            content = self.load_object(object_key)
            if content is not None:
                return content

        if filename:
            content = self._read_object(self._object_key(event_id, file_id, filename))
            if content is not None:
                return content

        return self._read_object(self._legacy_object_key(event_id, file_id))

    def load_object(self, object_key: str) -> bytes | None:
        import alibabacloud_oss_v2 as oss

        key = object_key.lstrip("/")
        try:
            result = self.client.get_object(
                oss.GetObjectRequest(
                    bucket=self.bucket,
                    key=key,
                )
            )
        except Exception as exc:
            if self._is_missing_object(exc):
                return None
            raise

        body = result.body
        if hasattr(body, "__enter__"):
            with body as stream:
                return stream.read()

        try:
            return body.read()
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                close()

    def delete_file(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> None:
        import alibabacloud_oss_v2 as oss

        keys: list[str] = []
        if object_key:
            keys.append(object_key.lstrip("/"))
        if filename:
            keys.append(self._object_key(event_id, file_id, filename))
        keys.append(self._legacy_object_key(event_id, file_id))

        seen: set[str] = set()
        for key in keys:
            if key in seen:
                continue
            seen.add(key)
            self.client.delete_object(
                oss.DeleteObjectRequest(bucket=self.bucket, key=key)
            )

    def delete_event_files(self, event_id: str) -> None:
        import alibabacloud_oss_v2 as oss

        prefix = self._event_prefix(event_id)
        token: str | None = None
        while True:
            result = self.client.list_objects_v2(
                oss.ListObjectsV2Request(
                    bucket=self.bucket,
                    prefix=prefix,
                    continuation_token=token,
                )
            )
            for item in result.contents or []:
                key = getattr(item, "key", None)
                if key:
                    self.client.delete_object(
                        oss.DeleteObjectRequest(bucket=self.bucket, key=key)
                    )
            token = result.next_continuation_token
            if not result.is_truncated or not token:
                break

    def _is_missing_object(self, exc: Exception) -> bool:
        candidates: list[Exception] = [exc]
        unwrap = getattr(exc, "unwrap", None)
        if callable(unwrap):
            try:
                inner = unwrap()
                if isinstance(inner, Exception):
                    candidates.append(inner)
            except Exception:
                pass

        for candidate in candidates:
            code = getattr(candidate, "code", None) or getattr(candidate, "error_code", None)
            status_code = getattr(candidate, "status_code", None)
            if code in {"NoSuchKey", "NoSuchObject"}:
                return True
            if status_code == 404 and code in {None, "NoSuchKey", "NoSuchObject", "NotFound"}:
                return True

        message = str(exc)
        return "Error Code: NoSuchKey" in message or "Error Code: NoSuchObject" in message

    def put_object(self, object_key: str, content: bytes) -> None:
        import alibabacloud_oss_v2 as oss

        key = object_key.lstrip("/")
        self.client.put_object(
            oss.PutObjectRequest(
                bucket=self.bucket,
                key=key,
                body=content,
            )
        )


class HybridFileBlobStore:
    """Local staging (always) + optional async OSS persistence."""

    def __init__(
        self,
        local: LocalFileBlobStore,
        oss: OssFileBlobStore | None = None,
    ) -> None:
        self.local = local
        self.oss = oss

    @property
    def oss_enabled(self) -> bool:
        return self.oss is not None

    def save(
        self,
        event_id: str,
        file_id: str,
        content: bytes,
        *,
        filename: str | None = None,
    ) -> None:
        self.local.save(event_id, file_id, content, filename=filename)

    def save_staging(
        self,
        event_id: str,
        file_id: str,
        content: bytes,
        *,
        filename: str | None = None,
    ) -> None:
        self.save(event_id, file_id, content, filename=filename)

    def local_staging_exists(self, event_id: str, file_id: str) -> bool:
        return self.local._blob_path(event_id, file_id).exists()

    def delete_local_staging(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
    ) -> None:
        self.local.delete_file(event_id, file_id, filename=filename)

    def put_object(self, object_key: str, content: bytes) -> None:
        if self.oss is None:
            raise RuntimeError("OSS 未配置，无法上传对象")
        self.oss.put_object(object_key, content)

    def load(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
        prefer_oss: bool = True,
    ) -> bytes | None:
        if prefer_oss and self.oss is not None and object_key:
            content = self.oss.load_object(object_key)
            if content is not None:
                return content
        return self.local.load(event_id, file_id, filename=filename, object_key=object_key)

    def load_object(self, object_key: str) -> bytes | None:
        if self.oss is None:
            return None
        return self.oss.load_object(object_key)

    def delete_file(
        self,
        event_id: str,
        file_id: str,
        *,
        filename: str | None = None,
        object_key: str | None = None,
    ) -> None:
        self.local.delete_file(event_id, file_id, filename=filename, object_key=object_key)
        if self.oss is not None:
            self.oss.delete_file(
                event_id,
                file_id,
                filename=filename,
                object_key=object_key,
            )

    def delete_event_files(self, event_id: str) -> None:
        self.local.delete_event_files(event_id)
        if self.oss is not None:
            self.oss.delete_event_files(event_id)


_blob_store: HybridFileBlobStore | None = None


def _build_oss_store() -> OssFileBlobStore | None:
    settings = get_settings()
    if not settings.oss_enabled:
        return None
    if not settings.oss_bucket or not settings.oss_region:
        return None
    return OssFileBlobStore(
        bucket=settings.oss_bucket,
        region=settings.oss_region,
        endpoint=settings.oss_endpoint,
        key_prefix=settings.oss_key_prefix,
        use_cname=settings.oss_use_cname,
        use_internal_endpoint=settings.oss_use_internal_endpoint,
        use_accelerate_endpoint=settings.oss_use_accelerate_endpoint,
    )


def get_blob_store() -> HybridFileBlobStore:
    global _blob_store
    if _blob_store is None:
        _blob_store = HybridFileBlobStore(
            local=LocalFileBlobStore(),
            oss=_build_oss_store(),
        )
    return _blob_store


def get_local_blob_store() -> LocalFileBlobStore:
    return get_blob_store().local


def reset_blob_store() -> None:
    global _blob_store
    _blob_store = None
