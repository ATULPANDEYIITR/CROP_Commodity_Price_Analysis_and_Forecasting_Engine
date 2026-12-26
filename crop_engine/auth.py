"""OIDC identity verification and PostgreSQL-backed user provisioning.

Passwords are not collected or stored by CROP. Streamlit's native OIDC flow
authenticates users; this module maps verified issuer/subject identities to
pre-provisioned PostgreSQL accounts and roles.
"""

from __future__ import annotations

import re
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crop_engine.models import User, UserEvent
from crop_engine.permissions import require_permission

VALID_ROLES = frozenset({"admin", "investigator", "reviewer", "viewer"})
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthenticationError(PermissionError):
    """Raised when an OIDC identity is invalid, disabled, or not provisioned."""


class UserManagementError(ValueError):
    """Raised when an administrator requests an invalid user-management action."""


def normalize_email(value: str) -> str:
    email = value.strip().casefold()
    if len(email) > 320 or not _EMAIL_RE.fullmatch(email):
        raise UserManagementError("Enter a valid email address.")
    return email


def validate_oidc_claims(
    claims: Mapping[str, object], *, now: int | None = None
) -> dict[str, str | int]:
    """Validate required OIDC claims before they are used as an account identity."""
    issuer = claims.get("iss")
    subject = claims.get("sub")
    email_value = claims.get("email")
    email_verified = claims.get("email_verified")
    issued_at = claims.get("iat")
    expires_at = claims.get("exp")

    if not all(
        isinstance(value, str) and value.strip() for value in (issuer, subject, email_value)
    ):
        raise AuthenticationError(
            "The identity provider did not return issuer, subject, and email."
        )
    if email_verified is not True:
        raise AuthenticationError("The identity provider must assert email_verified=true.")
    if (
        not isinstance(issued_at, (int, float))
        or isinstance(issued_at, bool)
        or not isinstance(expires_at, (int, float))
        or isinstance(expires_at, bool)
    ):
        raise AuthenticationError("The identity token is missing valid iat/exp timestamps.")

    issued_at = int(issued_at)
    expires_at = int(expires_at)
    current_time = int(time.time()) if now is None else now
    if expires_at <= current_time:
        raise AuthenticationError("Your identity token has expired. Sign in again.")
    if issued_at > current_time + 120:
        raise AuthenticationError("The identity token was issued in the future.")
    if expires_at <= issued_at:
        raise AuthenticationError("The identity token timestamps are invalid.")

    try:
        email = normalize_email(email_value)
    except UserManagementError as exc:
        raise AuthenticationError("The identity provider returned an invalid email.") from exc

    name = claims.get("name")
    return {
        "issuer": issuer.strip(),
        "subject": subject.strip(),
        "email": email,
        "display_name": name.strip()[:200] if isinstance(name, str) and name.strip() else "",
        "issued_at": issued_at,
        "expires_at": expires_at,
    }


def sync_oidc_user(
    session: Session,
    claims: Mapping[str, object],
    *,
    bootstrap_admin_email: str | None = None,
    now: int | None = None,
) -> User:
    """Resolve a verified OIDC identity to a provisioned user row.

    Unknown users are denied. A configured bootstrap email may create the
    first administrator; other users must be provisioned by an administrator.
    Pending accounts bind to the first verified OIDC issuer/subject pair.
    """
    identity = validate_oidc_claims(claims, now=now)
    issuer = str(identity["issuer"])
    subject = str(identity["subject"])
    email = str(identity["email"])
    display_name = str(identity["display_name"])
    current = datetime.now(UTC) if now is None else datetime.fromtimestamp(now, UTC)
    try:
        bootstrap_email = normalize_email(bootstrap_admin_email) if bootstrap_admin_email else None
    except UserManagementError as exc:
        raise AuthenticationError(
            "The configured bootstrap administrator email is invalid."
        ) from exc

    user = session.scalar(
        select(User).where(User.oidc_issuer == issuer, User.oidc_subject == subject)
    )

    if user is None:
        user = session.scalar(select(User).where(func.lower(User.email) == email))
        if user is None:
            if bootstrap_email != email:
                raise AuthenticationError(
                    "This account has not been provisioned. Contact a CROP administrator."
                )
            existing_admin = session.scalar(
                select(User.id).where(User.role == "admin", User.enabled.is_(True)).limit(1)
            )
            if existing_admin is not None:
                raise AuthenticationError(
                    "The bootstrap administrator is already initialized. Ask an administrator "
                    "to provision this account."
                )
            user = User(
                email=email,
                display_name=display_name or None,
                role="admin",
                enabled=True,
                oidc_issuer=issuer,
                oidc_subject=subject,
            )
            session.add(user)
        else:
            if user.oidc_subject or user.oidc_issuer:
                raise AuthenticationError(
                    "This email is already linked to a different identity-provider account."
                )
            if bootstrap_email == email and user.role != "admin":
                raise AuthenticationError(
                    "The bootstrap email belongs to a pre-provisioned non-admin account. "
                    "An administrator must explicitly change its role."
                )
            user.oidc_issuer = issuer
            user.oidc_subject = subject
            if display_name:
                user.display_name = display_name

    else:
        if user.email.casefold() != email:
            existing_email = session.scalar(select(User.id).where(func.lower(User.email) == email))
            if existing_email is not None and existing_email != user.id:
                raise AuthenticationError(
                    "Your verified email is already assigned to another CROP account."
                )
            user.email = email
        if display_name:
            user.display_name = display_name

    if not user.enabled:
        raise AuthenticationError("This CROP account has been disabled. Contact an administrator.")
    if user.role not in VALID_ROLES:
        raise AuthenticationError("This CROP account has an invalid role assignment.")

    user.last_login_at = current
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise AuthenticationError(
            "This identity is already linked to another CROP account."
        ) from exc
    return user


def list_users(session: Session, actor: User) -> list[User]:
    require_permission(actor, "users:read")
    return list(session.scalars(select(User).order_by(User.email.asc())).all())


def create_pending_user(
    session: Session,
    actor: User,
    *,
    email: str,
    role: str,
    display_name: str | None = None,
) -> User:
    require_permission(actor, "users:provision")
    normalized_email = normalize_email(email)
    if role not in VALID_ROLES:
        raise UserManagementError("Choose admin, investigator, reviewer, or viewer.")
    existing = session.scalar(select(User.id).where(func.lower(User.email) == normalized_email))
    if existing is not None:
        raise UserManagementError("A CROP account already exists for this email address.")
    user = User(
        email=normalized_email,
        display_name=(display_name or "").strip()[:200] or None,
        role=role,
        enabled=True,
    )
    session.add(user)
    session.flush()
    session.add(
        UserEvent(
            target_user_id=user.id,
            actor_id=actor.id,
            event_type="user_provisioned",
            details={"role": role},
        )
    )
    session.flush()
    return user


def update_user_role(session: Session, actor: User, target_id: UUID, role: str) -> User:
    require_permission(actor, "users:change_role")
    if role not in VALID_ROLES:
        raise UserManagementError("Choose admin, investigator, reviewer, or viewer.")
    target = session.get(User, target_id)
    if target is None:
        raise UserManagementError("The selected user does not exist.")
    if target.role == "admin" and role != "admin" and target.enabled:
        _ensure_another_enabled_admin(session, target.id)
    previous_role = target.role
    target.role = role
    session.flush()
    if previous_role != role:
        session.add(
            UserEvent(
                target_user_id=target.id,
                actor_id=actor.id,
                event_type="user_role_changed",
                details={"from": previous_role, "to": role},
            )
        )
        session.flush()
    return target


def set_user_enabled(session: Session, actor: User, target_id: UUID, enabled: bool) -> User:
    require_permission(actor, "users:disable")
    target = session.get(User, target_id)
    if target is None:
        raise UserManagementError("The selected user does not exist.")
    if target.id == actor.id and not enabled:
        raise UserManagementError("You cannot disable your own active administrator session.")
    if target.role == "admin" and target.enabled and not enabled:
        _ensure_another_enabled_admin(session, target.id)
    previous_enabled = target.enabled
    target.enabled = enabled
    session.flush()
    if previous_enabled != enabled:
        session.add(
            UserEvent(
                target_user_id=target.id,
                actor_id=actor.id,
                event_type="user_enabled" if enabled else "user_disabled",
                details={"enabled": enabled},
            )
        )
        session.flush()
    return target


def _ensure_another_enabled_admin(session: Session, excluded_id: UUID) -> None:
    count = session.scalar(
        select(func.count(User.id)).where(
            User.role == "admin",
            User.enabled.is_(True),
            User.id != excluded_id,
        )
    )
    if not count:
        raise UserManagementError("At least one enabled administrator must remain.")


def list_user_events(session: Session, actor: User, target_id: UUID) -> list[UserEvent]:
    """Return account-administration events; only administrators may inspect them."""
    require_permission(actor, "users:read")
    target = session.get(User, target_id)
    if target is None:
        raise UserManagementError("The selected user does not exist.")
    return list(
        session.scalars(
            select(UserEvent)
            .where(UserEvent.target_user_id == target.id)
            .order_by(UserEvent.created_at.desc())
            .limit(100)
        ).all()
    )
