"""Role-based permission checks used by every case-management operation."""

from __future__ import annotations

from uuid import UUID

from crop_engine.models import InvestigationCase, User


ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset(
        {
            "cases:read_all",
            "cases:create",
            "cases:update_all",
            "cases:assign",
            "cases:archive",
            "cases:comment",
            "users:read",
            "users:provision",
            "users:change_role",
            "users:disable",
        }
    ),
    "investigator": frozenset(
        {"cases:create", "cases:read_owned", "cases:update_owned", "cases:comment"}
    ),
    "reviewer": frozenset(
        {"cases:read_all", "cases:review", "cases:assign", "cases:comment"}
    ),
    "viewer": frozenset({"cases:read_all"}),
}


class PermissionDenied(PermissionError):
    """Raised when the active role cannot perform an operation."""


def has_permission(user: User, permission: str) -> bool:
    return bool(user.enabled and permission in ROLE_PERMISSIONS.get(user.role, frozenset()))


def require_permission(user: User, permission: str) -> None:
    if not has_permission(user, permission):
        raise PermissionDenied(f"Your role ({user.role}) cannot perform this action.")


def can_access_case(user: User, case: InvestigationCase) -> bool:
    if not user.enabled:
        return False
    if has_permission(user, "cases:read_all"):
        return True
    if has_permission(user, "cases:read_owned"):
        return case.created_by_id == user.id or case.assigned_to_id == user.id
    return False


def require_case_access(user: User, case: InvestigationCase) -> None:
    if not can_access_case(user, case):
        raise PermissionDenied("You do not have access to this investigation case.")


def visible_case_filter(user: User):
    """Return a SQLAlchemy predicate enforcing investigator ownership/assignment."""
    from sqlalchemy import or_

    if has_permission(user, "cases:read_all"):
        return None
    if has_permission(user, "cases:read_owned"):
        return or_(
            InvestigationCase.created_by_id == user.id,
            InvestigationCase.assigned_to_id == user.id,
        )
    return InvestigationCase.id == UUID(int=0)
