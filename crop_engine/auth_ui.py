"""Streamlit OIDC gate and current-user presentation."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from crop_engine.auth import AuthenticationError, sync_oidc_user
from crop_engine.database import DatabaseConfigurationError, database_url, session_scope
from crop_engine.models import User


def auth_mode() -> str:
    mode = os.getenv("CROP_AUTH_MODE", "oidc").strip().lower()
    if mode not in {"oidc", "disabled"}:
        raise RuntimeError("CROP_AUTH_MODE must be either 'oidc' or 'disabled'.")
    environment = os.getenv("CROP_ENV", "production").strip().lower()
    if mode == "disabled" and environment not in {"development", "test"}:
        raise RuntimeError("Authentication bypass is permitted only in development or test.")
    return mode


def _auth_configuration(streamlit: Any) -> Mapping[str, object] | None:
    try:
        value = streamlit.secrets.get("auth")
    except (AttributeError, KeyError, FileNotFoundError):
        return None
    return value if isinstance(value, Mapping) else None


def oidc_is_configured(streamlit: Any = st) -> bool:
    config = _auth_configuration(streamlit)
    if not config:
        return False
    required = (
        "redirect_uri",
        "cookie_secret",
        "client_id",
        "client_secret",
        "server_metadata_url",
    )
    return all(
        isinstance(config.get(key), str) and str(config.get(key)).strip() for key in required
    )


def require_current_user(streamlit: Any = st) -> User | None:
    """Stop unauthenticated requests before a page renders protected content.

    A None return value is possible only when CROP_AUTH_MODE=disabled in a
    development/test environment. Case management pages must reject that mode.
    """
    mode = auth_mode()
    if mode == "disabled":
        streamlit.warning(
            "Development authentication bypass is active. This mode is for local testing only; "
            "investigation case management remains unavailable."
        )
        return None

    if not oidc_is_configured(streamlit):
        streamlit.error("Named-user authentication is not configured.")
        streamlit.markdown(
            "Configure an OpenID Connect provider in .streamlit/secrets.toml using the example "
            "in docs/authentication-and-cases.md, then restart the application."
        )
        streamlit.stop()

    identity = getattr(streamlit, "user", None)
    if identity is None or not bool(getattr(identity, "is_logged_in", False)):
        streamlit.title("CROP sign in")
        streamlit.write("Sign in through your organization's approved identity provider.")
        streamlit.button("Sign in with organization account", on_click=streamlit.login)
        streamlit.stop()

    claims = dict(identity)
    try:
        with session_scope(database_url()) as session:
            user = sync_oidc_user(
                session,
                claims,
                bootstrap_admin_email=os.getenv("CROP_BOOTSTRAP_ADMIN_EMAIL"),
            )
        with streamlit.sidebar:
            streamlit.markdown("### Signed in")
            streamlit.write(user.display_name or user.email)
            streamlit.caption(f"{user.email} · {user.role}")
            streamlit.button("Sign out", on_click=streamlit.logout, use_container_width=True)
        return user
    except AuthenticationError as exc:
        streamlit.error(str(exc))
        streamlit.button("Sign out and return to login", on_click=streamlit.logout)
        streamlit.stop()
    except (DatabaseConfigurationError, SQLAlchemyError):
        streamlit.error(
            "CROP could not verify your account against the identity registry. "
            "Contact the system administrator."
        )
        streamlit.stop()
