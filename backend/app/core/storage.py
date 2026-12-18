import os
import re
from pathlib import Path
from typing import BinaryIO, Optional

from app.core.config import get_settings
from app.core.exceptions import TenantIsolationError


_SAFE_SEG = re.compile(r"[^a-zA-Z0-9._-]")


def _sanitize_segment(seg: str) -> str:
    cleaned = _SAFE_SEG.sub("_", seg.strip())
    if not cleaned or cleaned in (".", ".."):
        raise TenantIsolationError("Invalid storage path segment")
    return cleaned


class TenantStorageService:
    """Tenant-isolated file storage preventing path traversal and cross-tenant reads."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.root = Path(self.settings.LOCAL_STORAGE_PATH).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def tenant_dir(self, tenant_id: str, *parts: str) -> Path:
        if not tenant_id:
            raise TenantIsolationError("tenant_id is required for storage access")
        safe_parts = [_sanitize_segment(tenant_id)] + [_sanitize_segment(p) for p in parts if p]
        target = (self.root / "tenants" / Path(*safe_parts)).resolve()
        tenant_root = (self.root / "tenants" / _sanitize_segment(tenant_id)).resolve()
        if not str(target).startswith(str(tenant_root)):
            raise TenantIsolationError("Attempted directory traversal outside tenant boundary")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def resolve_tenant_file(self, tenant_id: str, relative_key: str) -> Path:
        """Resolves a relative key strictly inside `tenants/{tenant_id}/`."""
        if not tenant_id:
            raise TenantIsolationError("tenant_id is required")
        tenant_root = (self.root / "tenants" / _sanitize_segment(tenant_id)).resolve()
        cleaned = relative_key.lstrip("/\\")
        if cleaned.startswith(f"tenants/{tenant_id}/"):
            cleaned = cleaned[len(f"tenants/{tenant_id}/"):]
        target = (tenant_root / cleaned).resolve()
        if not str(target).startswith(str(tenant_root)):
            raise TenantIsolationError("Cross-tenant storage path access denied")
        return target

    def save_bytes(self, tenant_id: str, category: str, filename: str, data: bytes) -> str:
        folder = self.tenant_dir(tenant_id, category)
        safe_name = _sanitize_segment(filename)
        path = (folder / safe_name).resolve()
        if not str(path).startswith(str(folder)):
            raise TenantIsolationError("Invalid target filename")
        path.write_bytes(data)
        return f"tenants/{_sanitize_segment(tenant_id)}/{_sanitize_segment(category)}/{safe_name}"

    def save_fileobj(self, tenant_id: str, category: str, filename: str, fileobj: BinaryIO) -> str:
        return self.save_bytes(tenant_id, category, filename, fileobj.read())

    def get_file_size_bytes(self, tenant_id: str, relative_key: str) -> Optional[int]:
        path = self.resolve_tenant_file(tenant_id, relative_key)
        if path.exists() and path.is_file():
            return path.stat().st_size
        return None


storage_service = TenantStorageService()
