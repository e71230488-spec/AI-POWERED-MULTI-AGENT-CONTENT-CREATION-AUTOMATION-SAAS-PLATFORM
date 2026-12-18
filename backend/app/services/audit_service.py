from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orchestration import AuditLog, Notification


async def record_audit(
    db: AsyncSession,
    *,
    tenant_id: Optional[str],
    actor_user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            details=details or {},
        )
    )


async def create_notification(
    db: AsyncSession,
    *,
    tenant_id: str,
    title: str,
    message: str,
    category: str = "workflow",
    user_id: Optional[str] = None,
    link_url: Optional[str] = None,
) -> Notification:
    note = Notification(
        tenant_id=tenant_id,
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        link_url=link_url,
    )
    db.add(note)
    return note
