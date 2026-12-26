from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from crop_engine.auth import (
    AuthenticationError,
    UserManagementError,
    create_pending_user,
    list_user_events,
    set_user_enabled,
    sync_oidc_user,
    update_user_role,
)
from crop_engine.models import User


def claims(
    email: str = "admin@example.test", *, subject: str = "subject-1", now: int = 1_800_000_000
):
    return {
        "iss": "https://identity.example.test",
        "sub": subject,
        "email": email,
        "email_verified": True,
        "name": "Named User",
        "iat": now - 30,
        "exp": now + 3600,
    }


def test_bootstrap_admin_is_created_and_oidc_subject_is_bound(db_session: Session) -> None:
    user = sync_oidc_user(
        db_session,
        claims(),
        bootstrap_admin_email="ADMIN@example.test",
        now=1_800_000_000,
    )
    assert user.email == "admin@example.test"
    assert user.role == "admin"
    assert user.oidc_issuer == "https://identity.example.test"
    assert user.oidc_subject == "subject-1"
    assert user.last_login_at is not None

    again = sync_oidc_user(
        db_session,
        claims(),
        bootstrap_admin_email="admin@example.test",
        now=1_800_000_100,
    )
    assert again.id == user.id
    assert len(db_session.scalars(select(User)).all()) == 1


def test_preprovisioned_user_is_linked_only_after_verified_login(
    db_session: Session, users: dict[str, User]
) -> None:
    pending = create_pending_user(
        db_session,
        users["admin"],
        email="new-investigator@example.test",
        display_name="New Investigator",
        role="investigator",
    )
    linked = sync_oidc_user(
        db_session,
        claims("new-investigator@example.test", subject="new-subject"),
        now=1_800_000_000,
    )
    assert linked.id == pending.id
    assert linked.oidc_subject == "new-subject"
    assert linked.role == "investigator"


def test_unknown_identity_is_denied_without_open_registration(db_session: Session) -> None:
    try:
        sync_oidc_user(db_session, claims("stranger@example.test"), now=1_800_000_000)
    except AuthenticationError as exc:
        assert "not been provisioned" in str(exc)
    else:
        raise AssertionError("Unprovisioned identity was accepted.")


def test_unverified_email_and_expired_token_are_rejected(db_session: Session) -> None:
    unverified = claims("unverified@example.test")
    unverified["email_verified"] = False
    try:
        sync_oidc_user(db_session, unverified, now=1_800_000_000)
    except AuthenticationError as exc:
        assert "email_verified" in str(exc)
    else:
        raise AssertionError("Unverified email was accepted.")

    expired = claims("expired@example.test")
    expired["exp"] = 1_799_999_999
    try:
        sync_oidc_user(db_session, expired, now=1_800_000_000)
    except AuthenticationError as exc:
        assert "expired" in str(exc)
    else:
        raise AssertionError("Expired identity token was accepted.")


def test_identity_cannot_be_rebound_to_a_different_oidc_subject(
    db_session: Session,
) -> None:
    sync_oidc_user(
        db_session,
        claims(),
        bootstrap_admin_email="admin@example.test",
        now=1_800_000_000,
    )
    try:
        sync_oidc_user(
            db_session,
            claims(subject="attacker-subject"),
            now=1_800_000_000,
        )
    except AuthenticationError as exc:
        assert "different identity-provider" in str(exc)
    else:
        raise AssertionError("An existing email was rebound to a different identity.")


def test_disabled_user_cannot_sign_in(db_session: Session, users: dict[str, User]) -> None:
    disabled = users["investigator"]
    disabled.oidc_issuer = "https://identity.example.test"
    disabled.oidc_subject = "disabled-subject"
    disabled.enabled = False
    db_session.flush()
    try:
        sync_oidc_user(
            db_session,
            claims(disabled.email, subject="disabled-subject"),
            now=1_800_000_000,
        )
    except AuthenticationError as exc:
        assert "disabled" in str(exc)
    else:
        raise AssertionError("Disabled user was allowed to sign in.")


def test_admin_can_provision_and_change_roles(db_session: Session, users: dict[str, User]) -> None:
    pending = create_pending_user(
        db_session,
        users["admin"],
        email="pending-reviewer@example.test",
        role="reviewer",
    )
    assert pending.oidc_subject is None
    changed = update_user_role(db_session, users["admin"], pending.id, "investigator")
    assert changed.role == "investigator"


def test_non_admin_cannot_provision_users(db_session: Session, users: dict[str, User]) -> None:
    try:
        create_pending_user(
            db_session,
            users["investigator"],
            email="nope@example.test",
            role="viewer",
        )
    except PermissionError:
        pass
    else:
        raise AssertionError("Investigator provisioned a user.")


def test_last_enabled_admin_cannot_be_demoted_or_disabled(
    db_session: Session, users: dict[str, User]
) -> None:
    admin = users["admin"]
    try:
        update_user_role(db_session, admin, admin.id, "viewer")
    except UserManagementError as exc:
        assert "At least one enabled administrator" in str(exc)
    else:
        raise AssertionError("Last administrator was demoted.")

    try:
        set_user_enabled(db_session, admin, admin.id, False)
    except UserManagementError as exc:
        assert "cannot disable your own" in str(exc)
    else:
        raise AssertionError("Administrator disabled their own account.")


def test_account_administration_changes_are_audited(db_session: Session, users) -> None:
    admin = users["admin"]
    pending = create_pending_user(
        db_session,
        admin,
        email="audited@example.test",
        role="viewer",
    )
    update_user_role(db_session, admin, pending.id, "investigator")
    set_user_enabled(db_session, admin, pending.id, False)
    events = list_user_events(db_session, admin, pending.id)
    assert {event.event_type for event in events} == {
        "user_provisioned",
        "user_role_changed",
        "user_disabled",
    }


def test_bootstrap_email_cannot_escalate_a_preprovisioned_non_admin(
    db_session: Session, users: dict[str, User]
) -> None:
    pending = create_pending_user(
        db_session,
        users["admin"],
        email="bootstrap@example.test",
        role="investigator",
    )
    try:
        sync_oidc_user(
            db_session,
            claims("bootstrap@example.test", subject="bootstrap-subject"),
            bootstrap_admin_email="bootstrap@example.test",
            now=1_800_000_000,
        )
    except AuthenticationError as exc:
        assert "explicitly change its role" in str(exc)
    else:
        raise AssertionError("Bootstrap login escalated a pre-provisioned investigator.")
    assert pending.role == "investigator"


def test_bootstrap_admin_is_not_recreated_after_initial_admin_exists(
    db_session: Session, users: dict[str, User]
) -> None:
    try:
        sync_oidc_user(
            db_session,
            claims("second-admin@example.test", subject="second-subject"),
            bootstrap_admin_email="second-admin@example.test",
            now=1_800_000_000,
        )
    except AuthenticationError as exc:
        assert "already initialized" in str(exc)
    else:
        raise AssertionError("A second implicit bootstrap administrator was created.")
