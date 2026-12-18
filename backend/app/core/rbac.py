from enum import Enum
from typing import Dict, Set


class RoleName(str, Enum):
    SUPER_ADMIN = "super_admin"
    ORGANIZATION_OWNER = "organization_owner"
    ORGANIZATION_ADMIN = "organization_admin"
    CONTENT_MANAGER = "content_manager"
    EDITOR_REVIEWER = "editor_reviewer"


ROLE_PERMISSIONS: Dict[RoleName, Set[str]] = {
    RoleName.SUPER_ADMIN: {"*"},
    RoleName.ORGANIZATION_OWNER: {
        "org:read",
        "org:manage",
        "org:delete",
        "org:export",
        "team:read",
        "team:manage",
        "billing:read",
        "billing:manage",
        "settings:credentials",
        "workspace:read",
        "workspace:write",
        "niche:read",
        "niche:write",
        "campaign:read",
        "campaign:write",
        "agent:run",
        "video:read",
        "video:write",
        "approval:read",
        "approval:decide",
        "social:read",
        "social:manage",
        "publish:execute",
        "analytics:read",
    },
    RoleName.ORGANIZATION_ADMIN: {
        "org:read",
        "team:read",
        "team:manage",
        "billing:read",
        "workspace:read",
        "workspace:write",
        "niche:read",
        "niche:write",
        "campaign:read",
        "campaign:write",
        "agent:run",
        "video:read",
        "video:write",
        "approval:read",
        "approval:decide",
        "social:read",
        "social:manage",
        "publish:execute",
        "analytics:read",
    },
    RoleName.CONTENT_MANAGER: {
        "org:read",
        "workspace:read",
        "niche:read",
        "niche:write",
        "campaign:read",
        "campaign:write",
        "agent:run",
        "video:read",
        "video:write",
        "approval:read",
        "social:read",
        "publish:execute",
        "analytics:read",
    },
    RoleName.EDITOR_REVIEWER: {
        "org:read",
        "workspace:read",
        "niche:read",
        "campaign:read",
        "video:read",
        "video:write",
        "approval:read",
        "approval:decide",
        "social:read",
        "analytics:read",
    },
}


def has_permission(role: str, permission: str, is_super_admin: bool = False) -> bool:
    if is_super_admin or role == RoleName.SUPER_ADMIN.value:
        return True
    try:
        role_enum = RoleName(role)
    except ValueError:
        return False
    perms = ROLE_PERMISSIONS.get(role_enum, set())
    return "*" in perms or permission in perms
