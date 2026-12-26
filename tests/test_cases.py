from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from crop_engine.case_service import (
    CaseValidationError,
    add_case_note,
    create_case,
    get_case,
    list_case_events,
    list_case_notes,
    list_cases,
    update_case,
)
from crop_engine.models import CaseEvent, InvestigationCase
from crop_engine.permissions import PermissionDenied


def sample_case(session: Session, investigator):
    return create_case(
        session,
        investigator,
        {
            "title": "Wheat price discrepancy",
            "description": "Review a discrepancy between reported and reference prices.",
            "commodity": "Wheat",
            "market": "Lucknow",
            "price_unit": "INR/quintal",
            "priority": "high",
            "tags": "price, verification",
        },
    )


def test_investigator_creates_and_sees_own_case(db_session: Session, users) -> None:
    investigator = users["investigator"]
    case = sample_case(db_session, investigator)
    assert case.case_number.startswith("CROP-")
    assert case.created_by_id == investigator.id
    assert case.assigned_to_id == investigator.id
    assert case.status == "open"
    assert case.tags == ["price", "verification"]
    assert list_cases(db_session, investigator) == [case]


def test_investigator_cannot_read_another_investigators_case(db_session: Session, users) -> None:
    case = sample_case(db_session, users["investigator"])
    other = users["investigator_2"]
    assert list_cases(db_session, other) == []
    with pytest.raises(PermissionDenied):
        get_case(db_session, other, case.id)


def test_reviewer_can_read_all_and_change_status_priority_and_assignment(
    db_session: Session, users
) -> None:
    case = sample_case(db_session, users["investigator"])
    reviewer = users["reviewer"]
    updated = update_case(
        db_session,
        reviewer,
        case.id,
        {
            "status": "in_review",
            "priority": "critical",
            "assigned_to_id": users["investigator_2"].id,
        },
    )
    assert updated.status == "in_review"
    assert updated.priority == "critical"
    assert updated.assigned_to_id == users["investigator_2"].id


def test_viewer_is_read_only_and_cannot_access_notes(db_session: Session, users) -> None:
    case = sample_case(db_session, users["investigator"])
    viewer = users["viewer"]
    assert len(list_cases(db_session, viewer)) == 1
    with pytest.raises(PermissionDenied):
        update_case(db_session, viewer, case.id, {"priority": "low"})
    with pytest.raises(PermissionDenied):
        add_case_note(db_session, viewer, case.id, "This must not be added.")
    with pytest.raises(PermissionDenied):
        list_case_notes(db_session, viewer, case.id)


def test_investigator_cannot_change_status_or_an_unassigned_case(
    db_session: Session, users
) -> None:
    case = sample_case(db_session, users["investigator"])
    with pytest.raises(PermissionDenied):
        update_case(db_session, users["investigator"], case.id, {"status": "closed"})
    with pytest.raises(PermissionDenied):
        update_case(db_session, users["investigator_2"], case.id, {"title": "Hijacked"})


def test_case_notes_and_audit_events_are_persisted(db_session: Session, users) -> None:
    investigator = users["investigator"]
    case = sample_case(db_session, investigator)
    note = add_case_note(db_session, investigator, case.id, "Checked source record 2026-12-10.")
    notes = list_case_notes(db_session, investigator, case.id)
    events = list_case_events(db_session, investigator, case.id)
    assert notes[0].id == note.id
    assert [event.event_type for event in events] == ["case_created", "note_added"]
    assert db_session.scalar(select(CaseEvent).where(CaseEvent.case_id == case.id)) is not None


def test_admin_can_archive_and_restore_case(db_session: Session, users) -> None:
    case = sample_case(db_session, users["investigator"])
    archived = update_case(db_session, users["admin"], case.id, {"status": "archived"})
    assert archived.status == "archived"
    restored = update_case(db_session, users["admin"], case.id, {"status": "open"})
    assert restored.status == "open"


def test_reviewer_cannot_archive_case(db_session: Session, users) -> None:
    case = sample_case(db_session, users["investigator"])
    with pytest.raises(PermissionDenied):
        update_case(db_session, users["reviewer"], case.id, {"status": "archived"})


def test_invalid_case_payloads_are_rejected(db_session: Session, users) -> None:
    with pytest.raises(CaseValidationError):
        create_case(
            db_session, users["investigator"], {"title": "", "description": "Missing title."}
        )
    with pytest.raises(CaseValidationError):
        update_case(
            db_session,
            users["admin"],
            sample_case(db_session, users["investigator"]).id,
            {"priority": "urgent"},
        )


def test_pending_case_user_assignment_only_accepts_active_investigators(
    db_session: Session, users
) -> None:
    case = sample_case(db_session, users["investigator"])
    with pytest.raises(CaseValidationError):
        update_case(db_session, users["reviewer"], case.id, {"assigned_to_id": users["viewer"].id})


def test_case_list_validates_pagination_and_filters(db_session: Session, users) -> None:
    sample_case(db_session, users["investigator"])
    assert list_cases(db_session, users["reviewer"], search="wheat", status="open", limit=1)
    with pytest.raises(CaseValidationError):
        list_cases(db_session, users["reviewer"], limit=500)
    with pytest.raises(CaseValidationError):
        list_cases(db_session, users["reviewer"], status="unknown")


def test_database_case_version_increments_on_update(db_session: Session, users) -> None:
    case = sample_case(db_session, users["investigator"])
    old_version = case.version
    update_case(db_session, users["admin"], case.id, {"priority": "low"})
    refreshed = db_session.get(InvestigationCase, case.id)
    assert refreshed.version == old_version + 1



def test_investigator_can_move_scoped_case_into_review_but_not_close(
    db_session: Session, users
) -> None:
    investigator = users["investigator"]
    case = sample_case(db_session, investigator)
    reviewed = update_case(db_session, investigator, case.id, {"status": "in_review"})
    assert reviewed.status == "in_review"
    with pytest.raises(PermissionDenied):
        update_case(db_session, investigator, case.id, {"status": "closed"})
