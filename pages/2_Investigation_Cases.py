"""PostgreSQL-backed investigation case register and administrator workspace."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st
from sqlalchemy import select
from sqlalchemy.orm.exc import StaleDataError

from crop_engine.auth import (
    UserManagementError,
    create_pending_user,
    list_user_events,
    list_users,
    set_user_enabled,
    update_user_role,
)
from crop_engine.auth_ui import auth_mode, require_current_user
from crop_engine.case_service import (
    CASE_PRIORITIES,
    CASE_STATUSES,
    CaseValidationError,
    add_case_note,
    create_case,
    list_assignable_users,
    list_case_events,
    list_case_notes,
    list_cases,
    update_case,
)
from crop_engine.database import DatabaseConfigurationError, database_url, session_scope
from crop_engine.models import User
from crop_engine.permissions import PermissionDenied, has_permission

st.set_page_config(page_title="CROP | Investigation Cases", layout="wide")
user = require_current_user(st)
if user is None or auth_mode() != "oidc":
    st.error("Investigation cases require named-user authentication and PostgreSQL.")
    st.stop()

st.title("Investigation Case Management")
st.caption(
    f"Signed in as {user.display_name or user.email} · {user.role}. "
    "Case access and updates are checked by the service layer."
)

try:
    db_url = database_url()
except DatabaseConfigurationError:
    st.error("The case database is not configured. Contact the system administrator.")
    st.stop()

can_create = has_permission(user, "cases:create")
can_read_users = has_permission(user, "users:read")
can_manage_users = has_permission(user, "users:provision")

tab_names = ["Case register"]
if can_create:
    tab_names.append("Create case")
if can_manage_users:
    tab_names.append("User administration")
tabs = st.tabs(tab_names)
tab_index = 0

with tabs[tab_index]:
    st.subheader("Investigation register")
    filters = st.columns([2, 1, 1])
    search = filters[0].text_input("Search cases", placeholder="Case number, title, crop, or mandi")
    status_filter = filters[1].selectbox("Status", ["All", *sorted(CASE_STATUSES)])
    priority_filter = filters[2].selectbox("Priority", ["All", *sorted(CASE_PRIORITIES)])
    try:
        with session_scope(db_url) as session:
            cases = list_cases(
                session,
                user,
                search=search,
                status=None if status_filter == "All" else status_filter,
                priority=None if priority_filter == "All" else priority_filter,
                limit=100,
            )
            users_by_id = (
                {item.id: item.email for item in session.scalars(select(User)).all()}
                if can_read_users
                else {}
            )
        if not cases:
            st.info("No cases match the current filters or your assigned case scope.")
        else:
            rows = [
                {
                    "Case number": item.case_number,
                    "Title": item.title,
                    "Status": item.status,
                    "Priority": item.priority,
                    "Commodity": item.commodity or "",
                    "Market": item.market or "",
                    "Assigned to": users_by_id.get(item.assigned_to_id, "Unassigned")
                    if can_read_users
                    else ("You" if item.assigned_to_id == user.id else "Assigned"),
                    "Updated": item.updated_at,
                }
                for item in cases
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            selected_number = st.selectbox(
                "Open case",
                options=[item.case_number for item in cases],
                format_func=lambda value: value,
            )
            chosen_case = next(item for item in cases if item.case_number == selected_number)
            case_id = chosen_case.id
    except (PermissionDenied, CaseValidationError, DatabaseConfigurationError):
        st.error(
            "The case register could not be loaded. Check your account permissions and database."
        )
        st.stop()

    if cases:
        st.divider()
        st.subheader(f"{chosen_case.case_number} · {chosen_case.title}")
        metrics = st.columns(4)
        metrics[0].metric("Status", chosen_case.status.replace("_", " ").title())
        metrics[1].metric("Priority", chosen_case.priority.title())
        metrics[2].metric("Version", chosen_case.version)
        metrics[3].metric("Created", chosen_case.created_at.strftime("%Y-%m-%d"))
        st.write(chosen_case.description)
        st.caption(
            " · ".join(
                part
                for part in (
                    chosen_case.commodity,
                    chosen_case.market,
                    chosen_case.price_unit,
                    chosen_case.incident_date.isoformat() if chosen_case.incident_date else None,
                )
                if part
            )
        )
        if chosen_case.source_reference:
            st.write(f"Source reference: {chosen_case.source_reference}")
        if chosen_case.tags:
            st.write("Tags: " + ", ".join(chosen_case.tags))

        can_edit = (
            user.role == "admin"
            or (user.role == "reviewer" and chosen_case.status != "archived")
            or (
                user.role == "investigator"
                and (chosen_case.created_by_id == user.id or chosen_case.assigned_to_id == user.id)
            )
        )
        if can_edit:
            with st.expander("Update case", expanded=False):
                with st.form("update_case_form"):
                    changes: dict[str, object] = {}
                    if user.role == "admin":
                        edit_title = st.text_input("Title", value=chosen_case.title)
                        edit_description = st.text_area(
                            "Description", value=chosen_case.description
                        )
                        edit_commodity = st.text_input(
                            "Commodity", value=chosen_case.commodity or ""
                        )
                        edit_market = st.text_input(
                            "Market / mandi", value=chosen_case.market or ""
                        )
                        edit_unit = st.text_input("Price unit", value=chosen_case.price_unit or "")
                        edit_source = st.text_input(
                            "Source reference", value=chosen_case.source_reference or ""
                        )
                        edit_date = st.date_input(
                            "Incident date",
                            value=chosen_case.incident_date or date.today(),
                        )
                        edit_tags = st.text_input(
                            "Tags (comma separated)", value=", ".join(chosen_case.tags)
                        )
                        changes.update(
                            {
                                "title": edit_title,
                                "description": edit_description,
                                "commodity": edit_commodity,
                                "market": edit_market,
                                "price_unit": edit_unit,
                                "source_reference": edit_source,
                                "incident_date": edit_date,
                                "tags": edit_tags,
                            }
                        )
                    elif user.role == "investigator":
                        edit_title = st.text_input("Title", value=chosen_case.title)
                        edit_description = st.text_area(
                            "Description", value=chosen_case.description
                        )
                        edit_commodity = st.text_input(
                            "Commodity", value=chosen_case.commodity or ""
                        )
                        edit_market = st.text_input(
                            "Market / mandi", value=chosen_case.market or ""
                        )
                        changes.update(
                            {
                                "title": edit_title,
                                "description": edit_description,
                                "commodity": edit_commodity,
                                "market": edit_market,
                            }
                        )

                    edit_priority = st.selectbox(
                        "Priority",
                        sorted(CASE_PRIORITIES),
                        index=sorted(CASE_PRIORITIES).index(chosen_case.priority),
                    )
                    changes["priority"] = edit_priority

                    if user.role in {"admin", "reviewer", "investigator"}:
                        status_choices = sorted(
                            CASE_STATUSES
                            if user.role == "admin"
                            else {"open", "in_review"}
                            if user.role == "investigator"
                            else CASE_STATUSES - {"archived"}
                        )
                        if chosen_case.status in status_choices:
                            edit_status = st.selectbox(
                                "Status",
                                status_choices,
                                index=status_choices.index(chosen_case.status),
                            )
                            changes["status"] = edit_status
                        else:
                            st.caption("Archived cases can only be changed by an administrator.")
                        if has_permission(user, "cases:assign"):
                            with session_scope(db_url) as session:
                                assignable = list_assignable_users(session, user)
                            assignee_options = [None, *[item.id for item in assignable]]
                            current_assignee = (
                                chosen_case.assigned_to_id
                                if chosen_case.assigned_to_id in assignee_options
                                else None
                            )
                            chosen_assignee = st.selectbox(
                                "Assign to",
                                assignee_options,
                                index=assignee_options.index(current_assignee),
                                format_func=lambda item_id: (
                                    "Unassigned"
                                    if item_id is None
                                    else next(
                                        (
                                            item.display_name or item.email
                                            for item in assignable
                                            if item.id == item_id
                                        ),
                                        "Unknown",
                                    )
                                ),
                            )
                            changes["assigned_to_id"] = chosen_assignee

                    submitted = st.form_submit_button("Save case changes")
                if submitted:
                    try:
                        with session_scope(db_url) as session:
                            update_case(session, user, chosen_case.id, changes)
                        st.success("Case changes saved.")
                        st.rerun()
                    except (CaseValidationError, PermissionDenied, StaleDataError) as exc:
                        st.error(str(exc))

        if has_permission(user, "cases:comment"):
            notes_col, audit_col = st.columns([1.1, 1])
            with notes_col:
                st.markdown("#### Investigation notes")
                try:
                    with session_scope(db_url) as session:
                        notes = list_case_notes(session, user, chosen_case.id)
                    for note in notes:
                        st.markdown(f"**{note.created_at:%Y-%m-%d %H:%M}**")
                        st.write(note.body)
                        st.divider()
                except (PermissionDenied, CaseValidationError):
                    st.info("Notes are unavailable for this role.")
                with st.form("add_case_note_form"):
                    note_body = st.text_area("Add a note", max_chars=10000)
                    add_note = st.form_submit_button("Add note")
                if add_note:
                    try:
                        with session_scope(db_url) as session:
                            add_case_note(session, user, chosen_case.id, note_body)
                        st.success("Note added to the case audit trail.")
                        st.rerun()
                    except (CaseValidationError, PermissionDenied) as exc:
                        st.error(str(exc))
            with audit_col:
                st.markdown("#### Audit history")
                with session_scope(db_url) as session:
                    events = list_case_events(session, user, chosen_case.id)
                for event in reversed(events):
                    st.caption(f"{event.created_at:%Y-%m-%d %H:%M} · {event.event_type}")
                    if event.details:
                        st.json(event.details, expanded=False)

if can_create:
    tab_index += 1
    with tabs[tab_index]:
        st.subheader("Register an investigation")
        with st.form("create_case_form", clear_on_submit=True):
            title = st.text_input("Case title", max_chars=200)
            description = st.text_area("Investigation summary", max_chars=20000)
            form_cols = st.columns(2)
            commodity = form_cols[0].text_input("Commodity / crop")
            market = form_cols[1].text_input("Market / mandi")
            price_unit = form_cols[0].text_input("Price unit")
            incident_date = form_cols[1].date_input("Incident date", value=None)
            priority = st.selectbox("Priority", sorted(CASE_PRIORITIES), index=1)
            source_reference = st.text_input("Source reference", max_chars=500)
            tags = st.text_input("Tags (comma separated)")
            submitted = st.form_submit_button("Create investigation case", type="primary")
        if submitted:
            try:
                with session_scope(db_url) as session:
                    created = create_case(
                        session,
                        user,
                        {
                            "title": title,
                            "description": description,
                            "commodity": commodity,
                            "market": market,
                            "price_unit": price_unit,
                            "incident_date": incident_date,
                            "priority": priority,
                            "source_reference": source_reference,
                            "tags": tags,
                        },
                    )
                    case_number = created.case_number
                st.success(f"Created investigation {case_number}.")
                st.rerun()
            except (CaseValidationError, PermissionDenied) as exc:
                st.error(str(exc))

if can_manage_users:
    tab_index += 1
    with tabs[tab_index]:
        st.subheader("Named-user administration")
        st.caption(
            "Provisioned users must sign in through the configured identity provider. "
            "Unknown identities are denied; email addresses are matched only after verified OIDC login."
        )
        with st.expander("Provision a user", expanded=True):
            with st.form("provision_user_form", clear_on_submit=True):
                email = st.text_input("User email")
                display_name = st.text_input("Display name")
                new_role = st.selectbox("Role", ["investigator", "reviewer", "viewer", "admin"])
                provision = st.form_submit_button("Create pending account")
            if provision:
                try:
                    with session_scope(db_url) as session:
                        created_user = create_pending_user(
                            session,
                            user,
                            email=email,
                            display_name=display_name,
                            role=new_role,
                        )
                        created_email = created_user.email
                    st.success(f"Provisioned {created_email}. The user can now sign in.")
                    st.rerun()
                except (UserManagementError, PermissionDenied) as exc:
                    st.error(str(exc))

        try:
            with session_scope(db_url) as session:
                managed_users = list_users(session, user)
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Email": item.email,
                            "Name": item.display_name or "",
                            "Role": item.role,
                            "Enabled": item.enabled,
                            "OIDC linked": bool(item.oidc_subject),
                            "Last login": item.last_login_at,
                        }
                        for item in managed_users
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
            selected_user_id = st.selectbox(
                "Select account to manage",
                [item.id for item in managed_users],
                format_func=lambda item_id: next(
                    item.email for item in managed_users if item.id == item_id
                ),
            )
            selected_user = next(item for item in managed_users if item.id == selected_user_id)
            with st.form("manage_user_form"):
                assigned_role = st.selectbox(
                    "Role",
                    ["admin", "investigator", "reviewer", "viewer"],
                    index=["admin", "investigator", "reviewer", "viewer"].index(selected_user.role),
                )
                enabled = st.checkbox("Account enabled", value=selected_user.enabled)
                save_user = st.form_submit_button("Save account permissions")
            if save_user:
                try:
                    with session_scope(db_url) as session:
                        update_user_role(session, user, selected_user_id, assigned_role)
                        set_user_enabled(session, user, selected_user_id, enabled)
                    st.success("Account permissions updated.")
                    st.rerun()
                except (UserManagementError, PermissionDenied) as exc:
                    st.error(str(exc))

            with st.expander("Account administration audit history"):
                with session_scope(db_url) as session:
                    account_events = list_user_events(session, user, selected_user_id)
                if not account_events:
                    st.caption("No account-administration events have been recorded.")
                else:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "Event": item.event_type,
                                    "Actor ID": str(item.actor_id),
                                    "Details": item.details,
                                    "Timestamp": item.created_at,
                                }
                                for item in account_events
                            ]
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )
        except (UserManagementError, PermissionDenied):
            st.error("User administration is unavailable for your role.")

st.caption(
    "CROP · Investigation management · All changes are permission-checked and recorded in PostgreSQL"
)
