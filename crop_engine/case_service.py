"""Transactional case-management services with centralized RBAC and audit events."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from crop_engine.models import CaseEvent, CaseNote, InvestigationCase, User
from crop_engine.permissions import (
    PermissionDenied,
    require_case_access,
    require_permission,
    visible_case_filter,
)

CASE_STATUSES = frozenset({"open", "in_review", "closed", "archived"})
CASE_PRIORITIES = frozenset({"low", "medium", "high", "critical"})
_ASSIGNABLE_ROLES = frozenset({"investigator"})


class CaseValidationError(ValueError):
    """Raised when an investigation case or note violates its data contract."""


def _case_or_raise(session: Session, actor: User, case_id: UUID) -> InvestigationCase:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseValidationError("The investigation case does not exist.")
    require_case_access(actor, case)
    return case


def _record_event(
    session: Session,
    *,
    case_id: UUID,
    actor_id: UUID,
    event_type: str,
    details: dict[str, object] | None = None,
) -> None:
    session.add(
        CaseEvent(
            case_id=case_id,
            actor_id=actor_id,
            event_type=event_type,
            details=details or {},
        )
    )


def list_cases(
    session: Session,
    actor: User,
    *,
    search: str = "",
    status: str | None = None,
    priority: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[InvestigationCase]:
    require_permission(
        actor,
        "cases:read_all" if actor.role in {"admin", "reviewer", "viewer"} else "cases:read_owned",
    )
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise CaseValidationError("limit must be an integer between 1 and 100.")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise CaseValidationError("offset must be a non-negative integer.")
    statement = select(InvestigationCase)
    visible_filter = visible_case_filter(actor)
    if visible_filter is not None:
        statement = statement.where(visible_filter)
    if search.strip():
        term = f"%{search.strip()[:100]}%"
        statement = statement.where(
            or_(
                InvestigationCase.case_number.ilike(term),
                InvestigationCase.title.ilike(term),
                InvestigationCase.commodity.ilike(term),
                InvestigationCase.market.ilike(term),
            )
        )
    if status:
        if status not in CASE_STATUSES:
            raise CaseValidationError("Unknown case status.")
        statement = statement.where(InvestigationCase.status == status)
    if priority:
        if priority not in CASE_PRIORITIES:
            raise CaseValidationError("Unknown case priority.")
        statement = statement.where(InvestigationCase.priority == priority)
    return list(
        session.scalars(
            statement.order_by(InvestigationCase.updated_at.desc()).limit(limit).offset(offset)
        ).all()
    )


def get_case(session: Session, actor: User, case_id: UUID) -> InvestigationCase:
    return _case_or_raise(session, actor, case_id)


def create_case(session: Session, actor: User, values: dict[str, object]) -> InvestigationCase:
    require_permission(actor, "cases:create")
    title = str(values.get("title", "")).strip()
    description = str(values.get("description", "")).strip()
    priority = str(values.get("priority", "medium"))
    if not title or len(title) > 200:
        raise CaseValidationError("A title between 1 and 200 characters is required.")
    if not description or len(description) > 20000:
        raise CaseValidationError("A description between 1 and 20,000 characters is required.")
    if priority not in CASE_PRIORITIES:
        raise CaseValidationError("Choose low, medium, high, or critical priority.")
    tags_value = values.get("tags", [])
    if isinstance(tags_value, str):
        tags = [part.strip() for part in tags_value.split(",") if part.strip()]
    elif isinstance(tags_value, list):
        tags = [str(part).strip() for part in tags_value if str(part).strip()]
    else:
        raise CaseValidationError("Tags must be a list or comma-separated text.")
    if len(tags) > 20 or any(len(tag) > 40 for tag in tags):
        raise CaseValidationError("A case can have up to 20 tags, each up to 40 characters.")

    incident_date = values.get("incident_date")
    if incident_date and not isinstance(incident_date, date):
        raise CaseValidationError("Incident date must be a valid date.")

    case_id = uuid4()
    now = datetime.now(UTC)
    case = InvestigationCase(
        id=case_id,
        case_number=f"CROP-{now:%Y%m%d}-{str(case_id)[:8].upper()}",
        title=title,
        description=description,
        priority=priority,
        commodity=_optional_text(values.get("commodity"), 120),
        market=_optional_text(values.get("market"), 160),
        price_unit=_optional_text(values.get("price_unit"), 80),
        incident_date=incident_date,
        source_reference=_optional_text(values.get("source_reference"), 500),
        tags=tags,
        created_by_id=actor.id,
        assigned_to_id=actor.id if actor.role == "investigator" else None,
        status="open",
    )
    session.add(case)
    session.flush()
    _record_event(
        session,
        case_id=case.id,
        actor_id=actor.id,
        event_type="case_created",
        details={"status": "open", "priority": priority},
    )
    session.flush()
    return case


def update_case(
    session: Session,
    actor: User,
    case_id: UUID,
    changes: dict[str, object],
) -> InvestigationCase:
    case = _case_or_raise(session, actor, case_id)
    if case.status == "archived" and actor.role != "admin":
        raise PermissionDenied("Only administrators can change archived cases.")
    if actor.role == "admin":
        allowed = {
            "title",
            "description",
            "status",
            "priority",
            "commodity",
            "market",
            "price_unit",
            "incident_date",
            "source_reference",
            "tags",
            "assigned_to_id",
        }
    elif actor.role == "reviewer":
        require_permission(actor, "cases:review")
        allowed = {"status", "priority", "assigned_to_id"}
    else:
        require_permission(actor, "cases:update_owned")
        allowed = {
            "title",
            "description",
            "status",
            "priority",
            "commodity",
            "market",
            "price_unit",
            "incident_date",
            "source_reference",
            "tags",
        }

    unknown = set(changes).difference(allowed)
    if unknown:
        raise PermissionDenied(f"Your role cannot change: {', '.join(sorted(unknown))}.")
    if not changes:
        raise CaseValidationError("Provide at least one case field to update.")

    details: dict[str, object] = {}
    for field, value in changes.items():
        if field == "title":
            value = str(value).strip()
            if not value or len(value) > 200:
                raise CaseValidationError("A title between 1 and 200 characters is required.")
        elif field == "description":
            value = str(value).strip()
            if not value or len(value) > 20000:
                raise CaseValidationError(
                    "A description between 1 and 20,000 characters is required."
                )
        elif field == "priority":
            value = str(value)
            if value not in CASE_PRIORITIES:
                raise CaseValidationError("Unknown case priority.")
        elif field == "status":
            value = str(value)
            if value not in CASE_STATUSES:
                raise CaseValidationError("Unknown case status.")
            if value == "archived":
                require_permission(actor, "cases:archive")
            if actor.role == "investigator" and value not in {"open", "in_review"}:
                raise PermissionDenied("Investigators cannot close or archive cases.")
            if case.status == "archived" and actor.role != "admin":
                raise PermissionDenied("Only administrators can change an archived case.")
            if value == "closed":
                case.closed_at = datetime.now(UTC)
            elif case.status == "closed" and value != "archived":
                case.closed_at = None
            elif case.status == "archived" and value in {"open", "in_review"}:
                case.closed_at = None
        elif field == "assigned_to_id":
            require_permission(actor, "cases:assign")
            value = _validate_assignee(session, value)
        elif field == "incident_date":
            if value is not None and not isinstance(value, date):
                raise CaseValidationError("Incident date must be a valid date.")
        elif field == "tags":
            if isinstance(value, str):
                value = [part.strip() for part in value.split(",") if part.strip()]
            if not isinstance(value, list) or len(value) > 20:
                raise CaseValidationError("Tags must contain up to 20 values.")
            value = [str(part).strip()[:40] for part in value if str(part).strip()]
        elif field in {"commodity", "market", "price_unit", "source_reference"}:
            maximum = {"commodity": 120, "market": 160, "price_unit": 80, "source_reference": 500}[
                field
            ]
            value = _optional_text(value, maximum)

        previous = getattr(case, field)
        if field == "assigned_to_id":
            old_value = str(previous) if previous else None
            new_value = str(value) if value else None
        elif field == "incident_date":
            old_value = previous.isoformat() if previous else None
            new_value = value.isoformat() if value else None
        else:
            old_value = previous
            new_value = value
        if old_value != new_value:
            setattr(case, field, value)
            details[field] = {"from": old_value, "to": new_value}

    if details:
        case.updated_at = datetime.now(UTC)
        session.flush()
        _record_event(
            session,
            case_id=case.id,
            actor_id=actor.id,
            event_type="case_updated",
            details=details,
        )
        session.flush()
    return case


def add_case_note(session: Session, actor: User, case_id: UUID, body: str) -> CaseNote:
    case = _case_or_raise(session, actor, case_id)
    require_permission(actor, "cases:comment")
    content = body.strip()
    if not content or len(content) > 10000:
        raise CaseValidationError("A note between 1 and 10,000 characters is required.")
    note = CaseNote(id=uuid4(), case_id=case.id, author_id=actor.id, body=content)
    session.add(note)
    _record_event(
        session,
        case_id=case.id,
        actor_id=actor.id,
        event_type="note_added",
        details={"note_id": str(note.id)},
    )
    session.flush()
    return note


def list_case_notes(session: Session, actor: User, case_id: UUID) -> list[CaseNote]:
    case = _case_or_raise(session, actor, case_id)
    require_permission(actor, "cases:comment")
    return list(
        session.scalars(
            select(CaseNote).where(CaseNote.case_id == case.id).order_by(CaseNote.created_at.asc())
        ).all()
    )


def list_case_events(session: Session, actor: User, case_id: UUID) -> list[CaseEvent]:
    case = _case_or_raise(session, actor, case_id)
    require_permission(actor, "cases:comment")
    return list(
        session.scalars(
            select(CaseEvent)
            .where(CaseEvent.case_id == case.id)
            .order_by(CaseEvent.created_at.asc())
        ).all()
    )


def _validate_assignee(session: Session, value: object) -> UUID | None:
    if value in (None, ""):
        return None
    try:
        user_id = value if isinstance(value, UUID) else UUID(str(value))
    except (ValueError, TypeError) as exc:
        raise CaseValidationError("Select a valid investigator to assign the case.") from exc
    user = session.get(User, user_id)
    if user is None or not user.enabled or user.role not in _ASSIGNABLE_ROLES:
        raise CaseValidationError("Cases can only be assigned to enabled investigators.")
    return user_id


def _optional_text(value: object, maximum: int) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    if len(cleaned) > maximum:
        raise CaseValidationError(f"Text fields are limited to {maximum} characters.")
    return cleaned


def list_assignable_users(session: Session, actor: User) -> list[User]:
    """Return enabled investigators available for case assignment."""
    require_permission(actor, "cases:assign")
    return list(
        session.scalars(
            select(User)
            .where(User.enabled.is_(True), User.role.in_(tuple(_ASSIGNABLE_ROLES)))
            .order_by(User.display_name.asc(), User.email.asc())
        ).all()
    )
