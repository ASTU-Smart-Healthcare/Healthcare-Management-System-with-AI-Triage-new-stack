from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.core.transition_engine import TransitionEngine, TransitionRule
from app.modules.triage.models import (
    RedFlagRule,
    TriageAnswer,
    TriageOverride,
    TriageQuestion,
    TriageSession,
    TriageVitalsRecord,
)
from app.modules.triage.red_flags import URGENCY_RANK, evaluate_rules
from app.modules.triage.schemas import (
    AISuggestionInput,
    RedFlagRuleCreate,
    RedFlagRuleUpdate,
    TriageAnswersSubmit,
    TriageEvaluationResponse,
    TriageOverrideCreate,
    TriageQuestionCreate,
    TriageQuestionUpdate,
    TriageSessionCreate,
    VitalsRecordCreate,
)

# Intentional safety invariant: no transition leaves "emergency_escalated" back to
# "triaged", "in_progress", or "cancelled".
TRIAGE_TRANSITION_ENGINE = TransitionEngine(
    resource_type="triage_session",
    rules=[
        TransitionRule("in_progress", "triaged", "triage:write"),
        TransitionRule("in_progress", "emergency_escalated", "triage:write"),
        TransitionRule("triaged", "emergency_escalated", "triage:write"),
        TransitionRule("in_progress", "cancelled", "triage:override"),
        TransitionRule("triaged", "completed", "triage:override"),
        TransitionRule("emergency_escalated", "completed", "triage:override"),
    ],
)

# Dedicated transition rules for clinical overrides so actors holding only
# `triage:override` (e.g., doctors without `triage:write`) can escalate sessions.
OVERRIDE_TRANSITION_ENGINE = TransitionEngine(
    resource_type="triage_session",
    rules=[
        TransitionRule("in_progress", "triaged", "triage:override"),
        TransitionRule("in_progress", "emergency_escalated", "triage:override"),
        TransitionRule("triaged", "emergency_escalated", "triage:override"),
    ],
)


def _actor_role(actor: AuthenticatedUser) -> str:
    return ",".join(actor.roles) or "unknown"


def _validate_answer_value(question: TriageQuestion, value: Any) -> None:
    qtype = question.question_type
    if qtype == "boolean":
        if not isinstance(value, bool):
            raise AppError(
                code="INVALID_ANSWER",
                message=f"Question '{question.code}' expects a boolean value.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    elif qtype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AppError(
                code="INVALID_ANSWER",
                message=f"Question '{question.code}' expects a numeric value.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if question.min_value is not None and value < question.min_value:
            raise AppError(
                code="INVALID_ANSWER",
                message=f"Question '{question.code}' must be >= {question.min_value}.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if question.max_value is not None and value > question.max_value:
            raise AppError(
                code="INVALID_ANSWER",
                message=f"Question '{question.code}' must be <= {question.max_value}.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    elif qtype == "text":
        if not isinstance(value, str) or not value.strip():
            raise AppError(
                code="INVALID_ANSWER",
                message=f"Question '{question.code}' expects a non-empty string.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    elif qtype == "single_choice":
        allowed = {opt["value"] for opt in (question.options_i18n or [])}
        if not isinstance(value, str) or value not in allowed:
            raise AppError(
                code="INVALID_ANSWER",
                message=f"Question '{question.code}' value must be one of {sorted(allowed)}.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    elif qtype == "multi_choice":
        allowed = {opt["value"] for opt in (question.options_i18n or [])}
        if (
            not isinstance(value, list)
            or not value
            or not all(isinstance(v, str) and v in allowed for v in value)
        ):
            raise AppError(
                code="INVALID_ANSWER",
                message=(
                    f"Question '{question.code}' expects a non-empty list of values from "
                    f"{sorted(allowed)}."
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )


def _extract_answers_map(session: TriageSession) -> dict[str, Any]:
    return {ans.question_code: ans.answer_json.get("value") for ans in session.answers}


def _extract_latest_vitals_map(session: TriageSession) -> dict[str, Any]:
    records = getattr(session, "vitals_records", None) or []
    if not records:
        return {}
    latest = max(records, key=lambda r: r.recorded_at)
    return {
        "temperature_c": latest.temperature_c,
        "heart_rate_bpm": latest.heart_rate_bpm,
        "respiratory_rate": latest.respiratory_rate,
        "systolic_bp": latest.systolic_bp,
        "diastolic_bp": latest.diastolic_bp,
        "spo2_pct": latest.spo2_pct,
        "pain_score": latest.pain_score,
        "gcs_score": latest.gcs_score,
        "blood_glucose_mg_dl": latest.blood_glucose_mg_dl,
        "weight_kg": latest.weight_kg,
        "height_cm": latest.height_cm,
    }


def list_questions(
    db: Session,
    *,
    include_inactive: bool = False,
    category: str | None = None,
) -> list[TriageQuestion]:
    stmt = select(TriageQuestion).where(TriageQuestion.deleted_at.is_(None))
    if not include_inactive:
        stmt = stmt.where(TriageQuestion.is_active.is_(True))
    if category:
        stmt = stmt.where(TriageQuestion.category == category)
    stmt = stmt.order_by(TriageQuestion.display_order.asc(), TriageQuestion.code.asc())
    return list(db.scalars(stmt).all())


def get_question(db: Session, question_id: UUID) -> TriageQuestion:
    question = db.scalar(
        select(TriageQuestion).where(
            TriageQuestion.id == question_id,
            TriageQuestion.deleted_at.is_(None),
        )
    )
    if question is None:
        raise AppError(
            code="TRIAGE_QUESTION_NOT_FOUND",
            message="Triage question not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return question


def create_question(
    db: Session,
    payload: TriageQuestionCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> TriageQuestion:
    existing = db.scalar(select(TriageQuestion).where(TriageQuestion.code == payload.code))
    if existing is not None:
        raise AppError(
            code="TRIAGE_QUESTION_CODE_EXISTS",
            message=f"Triage question code '{payload.code}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )
    question = TriageQuestion(
        code=payload.code,
        prompt_i18n=payload.prompt_i18n.model_dump(),
        question_type=payload.question_type,
        options_i18n=(
            [opt.model_dump() for opt in payload.options_i18n] if payload.options_i18n else None
        ),
        category=payload.category,
        display_order=payload.display_order,
        is_required=payload.is_required,
        is_active=payload.is_active,
        min_value=payload.min_value,
        max_value=payload.max_value,
    )
    db.add(question)
    db.flush()
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="CREATE",
        resource_type="triage_question",
        resource_id=str(question.id),
        after_json={"code": question.code, "question_type": question.question_type},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(question)
    return question


def update_question(
    db: Session,
    question_id: UUID,
    payload: TriageQuestionUpdate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> TriageQuestion:
    question = get_question(db, question_id)
    before = {"display_order": question.display_order, "is_active": question.is_active}
    updates = payload.model_dump(exclude_unset=True)
    if "prompt_i18n" in updates and payload.prompt_i18n is not None:
        question.prompt_i18n = payload.prompt_i18n.model_dump()
        updates.pop("prompt_i18n")
    if "options_i18n" in updates:
        if payload.options_i18n is not None and question.question_type not in (
            "single_choice",
            "multi_choice",
        ):
            raise AppError(
                code="INVALID_QUESTION_UPDATE",
                message="options_i18n is only allowed for choice questions.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        question.options_i18n = (
            [opt.model_dump() for opt in payload.options_i18n] if payload.options_i18n else None
        )
        updates.pop("options_i18n")
    for field, value in updates.items():
        if field in ("category", "display_order", "is_required", "is_active") and value is None:
            raise AppError(
                code="INVALID_QUESTION_UPDATE",
                message=f"Field '{field}' cannot be null.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        setattr(question, field, value)

    if (
        question.min_value is not None
        and question.max_value is not None
        and question.min_value > question.max_value
    ):
        raise AppError(
            code="INVALID_QUESTION_UPDATE",
            message="min_value cannot exceed max_value.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="UPDATE",
        resource_type="triage_question",
        resource_id=str(question.id),
        before_json=before,
        after_json={"display_order": question.display_order, "is_active": question.is_active},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(question)
    return question


def delete_question(
    db: Session,
    question_id: UUID,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> None:
    question = get_question(db, question_id)
    question.deleted_at = datetime.now(UTC)
    question.is_active = False
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="DELETE",
        resource_type="triage_question",
        resource_id=str(question.id),
        before_json={"code": question.code},
        ip_address=ip_address,
    )
    db.commit()


def list_red_flag_rules(db: Session, *, include_inactive: bool = False) -> list[RedFlagRule]:
    stmt = select(RedFlagRule).where(RedFlagRule.deleted_at.is_(None))
    if not include_inactive:
        stmt = stmt.where(RedFlagRule.is_active.is_(True))
    stmt = stmt.order_by(RedFlagRule.priority.asc(), RedFlagRule.code.asc())
    return list(db.scalars(stmt).all())


def get_red_flag_rule(db: Session, rule_id: UUID) -> RedFlagRule:
    rule = db.scalar(
        select(RedFlagRule).where(RedFlagRule.id == rule_id, RedFlagRule.deleted_at.is_(None))
    )
    if rule is None:
        raise AppError(
            code="RED_FLAG_RULE_NOT_FOUND",
            message="Red-flag rule not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return rule


def create_red_flag_rule(
    db: Session,
    payload: RedFlagRuleCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> RedFlagRule:
    existing = db.scalar(select(RedFlagRule).where(RedFlagRule.code == payload.code))
    if existing is not None:
        raise AppError(
            code="RED_FLAG_RULE_CODE_EXISTS",
            message=f"Red-flag rule code '{payload.code}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )
    rule = RedFlagRule(
        code=payload.code,
        name_i18n=payload.name_i18n.model_dump(),
        description_i18n=(
            payload.description_i18n.model_dump() if payload.description_i18n else None
        ),
        condition_json=payload.condition_json,
        severity=payload.severity,
        target_urgency=payload.target_urgency,
        recommended_department_code=payload.recommended_department_code,
        priority=payload.priority,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.flush()
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="CREATE",
        resource_type="red_flag_rule",
        resource_id=str(rule.id),
        after_json={
            "code": rule.code,
            "severity": rule.severity,
            "target_urgency": rule.target_urgency,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rule)
    return rule


def update_red_flag_rule(
    db: Session,
    rule_id: UUID,
    payload: RedFlagRuleUpdate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> RedFlagRule:
    rule = get_red_flag_rule(db, rule_id)
    before = {"severity": rule.severity, "is_active": rule.is_active, "priority": rule.priority}
    updates = payload.model_dump(exclude_unset=True)
    if "name_i18n" in updates and payload.name_i18n is not None:
        rule.name_i18n = payload.name_i18n.model_dump()
        updates.pop("name_i18n")
    if "description_i18n" in updates:
        rule.description_i18n = (
            payload.description_i18n.model_dump() if payload.description_i18n else None
        )
        updates.pop("description_i18n")
    for field, value in updates.items():
        if (
            field in ("condition_json", "severity", "target_urgency", "priority", "is_active")
            and value is None
        ):
            raise AppError(
                code="INVALID_RULE_UPDATE",
                message=f"Field '{field}' cannot be null.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        setattr(rule, field, value)

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="UPDATE",
        resource_type="red_flag_rule",
        resource_id=str(rule.id),
        before_json=before,
        after_json={
            "severity": rule.severity,
            "is_active": rule.is_active,
            "priority": rule.priority,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rule)
    return rule


def delete_red_flag_rule(
    db: Session,
    rule_id: UUID,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> None:
    rule = get_red_flag_rule(db, rule_id)
    rule.deleted_at = datetime.now(UTC)
    rule.is_active = False
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="DELETE",
        resource_type="red_flag_rule",
        resource_id=str(rule.id),
        before_json={"code": rule.code},
        ip_address=ip_address,
    )
    db.commit()


def create_session(
    db: Session,
    payload: TriageSessionCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> TriageSession:
    session = TriageSession(
        patient_id=payload.patient_id,
        appointment_id=payload.appointment_id,
        created_by_user_id=actor.user_id,
        chief_complaint=payload.chief_complaint,
        status="in_progress",
        is_emergency=False,
        matched_red_flag_codes=[],
    )
    db.add(session)
    db.flush()
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="CREATE",
        resource_type="triage_session",
        resource_id=str(session.id),
        after_json={
            "patient_id": str(session.patient_id),
            "status": session.status,
        },
        ip_address=ip_address,
    )
    db.commit()
    return get_session(db, session.id)


def list_sessions(
    db: Session,
    *,
    patient_id: UUID | None = None,
    status_filter: str | None = None,
    is_emergency: bool | None = None,
) -> list[TriageSession]:
    stmt = (
        select(TriageSession)
        .options(
            selectinload(TriageSession.answers),
            selectinload(TriageSession.vitals_records),
            selectinload(TriageSession.overrides),
        )
        .where(TriageSession.deleted_at.is_(None))
    )
    if patient_id is not None:
        stmt = stmt.where(TriageSession.patient_id == patient_id)
    if status_filter is not None:
        stmt = stmt.where(TriageSession.status == status_filter)
    if is_emergency is not None:
        stmt = stmt.where(TriageSession.is_emergency.is_(is_emergency))
    stmt = stmt.order_by(TriageSession.created_at.desc())
    return list(db.scalars(stmt).all())


def get_session(db: Session, session_id: UUID) -> TriageSession:
    session = db.scalar(
        select(TriageSession)
        .options(
            selectinload(TriageSession.answers),
            selectinload(TriageSession.vitals_records),
            selectinload(TriageSession.overrides),
        )
        .where(TriageSession.id == session_id, TriageSession.deleted_at.is_(None))
    )
    if session is None:
        raise AppError(
            code="TRIAGE_SESSION_NOT_FOUND",
            message="Triage session not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return session


def list_evaluated_urgencies_batch(
    db: Session,
    *,
    patient_ids: Sequence[UUID] = (),
    session_ids: Sequence[UUID] = (),
) -> list[tuple[UUID, UUID, UUID | None, str]]:
    """Batch read-only lookup of (session_id, patient_id, appointment_id, urgency_level).

    Excludes soft-deleted or unevaluated sessions and avoids loading answers, vitals, or overrides.
    """
    if not patient_ids and not session_ids:
        return []
    filters = []
    if patient_ids:
        filters.append(TriageSession.patient_id.in_(list(set(patient_ids))))
    if session_ids:
        filters.append(TriageSession.id.in_(list(set(session_ids))))

    stmt = (
        select(
            TriageSession.id,
            TriageSession.patient_id,
            TriageSession.appointment_id,
            TriageSession.urgency_level,
        )
        .where(
            TriageSession.deleted_at.is_(None),
            TriageSession.urgency_level.is_not(None),
            or_(*filters),
        )
        .order_by(TriageSession.created_at.desc())
    )
    return [
        (row.id, row.patient_id, row.appointment_id, row.urgency_level)
        for row in db.execute(stmt).all()
        if row.urgency_level is not None
    ]


def apply_deterministic_evaluation(
    db: Session,
    *,
    session: TriageSession,
    actor: AuthenticatedUser,
    ai_suggestion: AISuggestionInput | None = None,
    ip_address: str | None = None,
) -> tuple[bool, list[str]]:
    """Run active DB red-flag rules and safely merge optional AI advisory output.

    Returns (ai_downgrade_blocked, newly_matched_codes).
    """
    rules = list_red_flag_rules(db, include_inactive=False)
    answers_map = _extract_answers_map(session)
    vitals_map = _extract_latest_vitals_map(session)

    result = evaluate_rules(rules, answers=answers_map, vitals=vitals_map)
    now = datetime.now(UTC)

    prior_codes = list(session.matched_red_flag_codes or [])
    matched_codes = [m.code for m in result.matched_rules]
    merged_codes = list(dict.fromkeys(prior_codes + matched_codes))
    newly_matched = [code for code in matched_codes if code not in prior_codes]

    was_emergency = session.is_emergency
    effective_emergency = was_emergency or result.is_emergency

    ai_downgrade_blocked = False
    baseline_urgency = result.urgency_level
    if session.urgency_level is not None and (
        baseline_urgency is None
        or URGENCY_RANK.get(session.urgency_level, 0) > URGENCY_RANK.get(baseline_urgency, 0)
    ):
        baseline_urgency = session.urgency_level

    if ai_suggestion is not None:
        suggestion_payload = ai_suggestion.model_dump()
        ai_urgency = ai_suggestion.urgency_level
        if effective_emergency and ai_urgency is not None and ai_urgency != "emergency":
            ai_downgrade_blocked = True
            suggestion_payload["ignored_downgrade"] = True
        elif (
            baseline_urgency is not None
            and ai_urgency is not None
            and URGENCY_RANK.get(ai_urgency, 0) < URGENCY_RANK.get(baseline_urgency, 0)
        ):
            ai_downgrade_blocked = True
            suggestion_payload["ignored_downgrade"] = True
        session.ai_suggestion_json = suggestion_payload

    session.matched_red_flag_codes = merged_codes
    session.evaluated_at = now

    if effective_emergency:
        session.is_emergency = True
        session.urgency_level = "emergency"
        if session.emergency_locked_at is None:
            session.emergency_locked_at = now
        if result.recommended_department_code:
            session.recommended_department_code = result.recommended_department_code
        if session.status in ("in_progress", "triaged"):
            TRIAGE_TRANSITION_ENGINE.apply(
                db,
                entity=session,
                entity_id=str(session.id),
                target_status="emergency_escalated",
                actor=actor,
                ip_address=ip_address,
            )
        if not was_emergency or newly_matched:
            write_audit_log(
                db,
                actor_id=actor.user_id,
                actor_role=_actor_role(actor),
                action="EMERGENCY_FLAGGED",
                resource_type="triage_session",
                resource_id=str(session.id),
                after_json={
                    "is_emergency": True,
                    "urgency_level": "emergency",
                    "matched_red_flag_codes": merged_codes,
                    "recommended_department_code": session.recommended_department_code,
                },
                ip_address=ip_address,
            )
    else:
        ai_urgency = ai_suggestion.urgency_level if ai_suggestion else None
        if baseline_urgency and ai_urgency:
            chosen = (
                baseline_urgency
                if URGENCY_RANK.get(baseline_urgency, 0) >= URGENCY_RANK.get(ai_urgency, 0)
                else ai_urgency
            )
        else:
            chosen = baseline_urgency or ai_urgency or "low"
        session.urgency_level = chosen
        if result.recommended_department_code:
            session.recommended_department_code = result.recommended_department_code
        elif (
            session.recommended_department_code is None
            and ai_suggestion is not None
            and ai_suggestion.recommended_department_code
        ):
            session.recommended_department_code = ai_suggestion.recommended_department_code

        if session.status == "in_progress":
            TRIAGE_TRANSITION_ENGINE.apply(
                db,
                entity=session,
                entity_id=str(session.id),
                target_status="triaged",
                actor=actor,
                ip_address=ip_address,
            )

    if ai_downgrade_blocked:
        write_audit_log(
            db,
            actor_id=actor.user_id,
            actor_role=_actor_role(actor),
            action="AI_DOWNGRADE_BLOCKED",
            resource_type="triage_session",
            resource_id=str(session.id),
            after_json={
                "effective_urgency": session.urgency_level,
                "is_emergency": session.is_emergency,
                "ai_suggestion": session.ai_suggestion_json,
            },
            ip_address=ip_address,
        )

    return ai_downgrade_blocked, newly_matched


def submit_answers(
    db: Session,
    session_id: UUID,
    payload: TriageAnswersSubmit,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> TriageEvaluationResponse:
    session = get_session(db, session_id)
    if session.status in ("completed", "cancelled"):
        raise AppError(
            code="TRIAGE_SESSION_CLOSED",
            message=f"Cannot submit answers when session status is '{session.status}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    codes = [item.question_code for item in payload.answers]
    questions = list(
        db.scalars(
            select(TriageQuestion).where(
                TriageQuestion.code.in_(codes),
                TriageQuestion.deleted_at.is_(None),
                TriageQuestion.is_active.is_(True),
            )
        ).all()
    )
    question_by_code = {q.code: q for q in questions}
    missing = [code for code in codes if code not in question_by_code]
    if missing:
        raise AppError(
            code="TRIAGE_QUESTION_NOT_FOUND",
            message=f"Active triage question(s) not found: {sorted(set(missing))}.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    existing_by_question = {ans.question_id: ans for ans in session.answers}
    for item in payload.answers:
        question = question_by_code[item.question_code]
        _validate_answer_value(question, item.value)
        if question.id in existing_by_question:
            ans = existing_by_question[question.id]
            ans.answer_json = {"value": item.value}
            ans.answered_by_user_id = actor.user_id
        else:
            ans = TriageAnswer(
                session_id=session.id,
                question_id=question.id,
                question_code=question.code,
                answer_json={"value": item.value},
                answered_by_user_id=actor.user_id,
            )
            db.add(ans)
            session.answers.append(ans)
            existing_by_question[question.id] = ans

    db.flush()
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="ANSWERS_SUBMITTED",
        resource_type="triage_session",
        resource_id=str(session.id),
        after_json={"question_codes": sorted(set(codes))},
        ip_address=ip_address,
    )

    ai_downgrade_blocked, _ = apply_deterministic_evaluation(
        db,
        session=session,
        actor=actor,
        ip_address=ip_address,
    )
    db.commit()
    refreshed = get_session(db, session.id)
    return TriageEvaluationResponse(
        session=refreshed,
        matched_red_flag_codes=list(refreshed.matched_red_flag_codes or []),
        is_emergency=refreshed.is_emergency,
        urgency_level=refreshed.urgency_level,
        recommended_department_code=refreshed.recommended_department_code,
        ai_downgrade_blocked=ai_downgrade_blocked,
    )


# --- Stage 2: Nurse vitals recording and clinical overrides ---


def record_vitals(
    db: Session,
    session_id: UUID,
    payload: VitalsRecordCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> TriageEvaluationResponse:
    """Record validated patient vitals and immediately re-run deterministic red-flag checks."""
    session = get_session(db, session_id)
    if session.status in ("completed", "cancelled"):
        raise AppError(
            code="TRIAGE_SESSION_CLOSED",
            message=f"Cannot record vitals when session status is '{session.status}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    now = datetime.now(UTC)
    vitals = TriageVitalsRecord(
        session_id=session.id,
        patient_id=session.patient_id,
        recorded_by_user_id=actor.user_id,
        temperature_c=payload.temperature_c,
        heart_rate_bpm=payload.heart_rate_bpm,
        respiratory_rate=payload.respiratory_rate,
        systolic_bp=payload.systolic_bp,
        diastolic_bp=payload.diastolic_bp,
        spo2_pct=payload.spo2_pct,
        pain_score=payload.pain_score,
        gcs_score=payload.gcs_score,
        blood_glucose_mg_dl=payload.blood_glucose_mg_dl,
        weight_kg=payload.weight_kg,
        height_cm=payload.height_cm,
        notes=payload.notes,
        recorded_at=now,
    )
    db.add(vitals)
    db.flush()
    session.vitals_records.append(vitals)

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="VITALS_RECORDED",
        resource_type="triage_session",
        resource_id=str(session.id),
        after_json={
            "vitals_id": str(vitals.id),
            "temperature_c": vitals.temperature_c,
            "heart_rate_bpm": vitals.heart_rate_bpm,
            "respiratory_rate": vitals.respiratory_rate,
            "systolic_bp": vitals.systolic_bp,
            "diastolic_bp": vitals.diastolic_bp,
            "spo2_pct": vitals.spo2_pct,
        },
        ip_address=ip_address,
    )

    ai_downgrade_blocked, _ = apply_deterministic_evaluation(
        db,
        session=session,
        actor=actor,
        ip_address=ip_address,
    )
    db.commit()
    refreshed = get_session(db, session.id)
    return TriageEvaluationResponse(
        session=refreshed,
        matched_red_flag_codes=list(refreshed.matched_red_flag_codes or []),
        is_emergency=refreshed.is_emergency,
        urgency_level=refreshed.urgency_level,
        recommended_department_code=refreshed.recommended_department_code,
        ai_downgrade_blocked=ai_downgrade_blocked,
    )


def list_vitals(db: Session, session_id: UUID) -> list[TriageVitalsRecord]:
    get_session(db, session_id)
    stmt = (
        select(TriageVitalsRecord)
        .where(TriageVitalsRecord.session_id == session_id)
        .order_by(TriageVitalsRecord.recorded_at.desc())
    )
    return list(db.scalars(stmt).all())


def override_triage(
    db: Session,
    session_id: UUID,
    payload: TriageOverrideCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> TriageOverride:
    """Apply a clinical override with mandatory reason.

    Safety invariant: overrides may NEVER remove or downgrade an emergency classification.
    """
    session = get_session(db, session_id)
    if session.status in ("completed", "cancelled"):
        raise AppError(
            code="TRIAGE_SESSION_CLOSED",
            message=f"Cannot override triage when session status is '{session.status}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    is_locked_emergency = (
        session.is_emergency
        or session.status == "emergency_escalated"
        or session.urgency_level == "emergency"
    )
    if is_locked_emergency and payload.new_urgency != "emergency":
        write_audit_log(
            db,
            actor_id=actor.user_id,
            actor_role=_actor_role(actor),
            action="OVERRIDE_BLOCKED",
            resource_type="triage_session",
            resource_id=str(session.id),
            before_json={
                "urgency_level": session.urgency_level,
                "is_emergency": session.is_emergency,
            },
            after_json={
                "attempted_urgency": payload.new_urgency,
                "reason": payload.reason,
            },
            ip_address=ip_address,
        )
        db.commit()
        raise AppError(
            code="EMERGENCY_OVERRIDE_FORBIDDEN",
            message=(
                "An emergency classification cannot be removed or downgraded by a clinical "
                "override."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    previous_urgency = session.urgency_level
    previous_dept = session.recommended_department_code
    override = TriageOverride(
        session_id=session.id,
        overridden_by_user_id=actor.user_id,
        previous_urgency=previous_urgency,
        new_urgency=payload.new_urgency,
        previous_department_code=previous_dept,
        new_department_code=payload.new_department_code,
        reason=payload.reason,
    )
    db.add(override)
    db.flush()

    session.urgency_level = payload.new_urgency
    if payload.new_department_code is not None:
        session.recommended_department_code = payload.new_department_code

    if payload.new_urgency == "emergency":
        session.is_emergency = True
        if session.emergency_locked_at is None:
            session.emergency_locked_at = datetime.now(UTC)
        if session.status in ("in_progress", "triaged"):
            OVERRIDE_TRANSITION_ENGINE.apply(
                db,
                entity=session,
                entity_id=str(session.id),
                target_status="emergency_escalated",
                actor=actor,
                ip_address=ip_address,
            )
    elif session.status == "in_progress":
        OVERRIDE_TRANSITION_ENGINE.apply(
            db,
            entity=session,
            entity_id=str(session.id),
            target_status="triaged",
            actor=actor,
            ip_address=ip_address,
        )

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="TRIAGE_OVERRIDE",
        resource_type="triage_session",
        resource_id=str(session.id),
        before_json={
            "urgency_level": previous_urgency,
            "recommended_department_code": previous_dept,
        },
        after_json={
            "override_id": str(override.id),
            "urgency_level": session.urgency_level,
            "recommended_department_code": session.recommended_department_code,
            "reason": payload.reason,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(override)
    return override


def list_overrides(db: Session, session_id: UUID) -> list[TriageOverride]:
    get_session(db, session_id)
    stmt = (
        select(TriageOverride)
        .where(TriageOverride.session_id == session_id)
        .order_by(TriageOverride.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def evaluate_session(
    db: Session,
    session_id: UUID,
    actor: AuthenticatedUser,
    *,
    ai_suggestion: AISuggestionInput | None = None,
    ip_address: str | None = None,
) -> TriageEvaluationResponse:
    session = get_session(db, session_id)
    if session.status in ("completed", "cancelled"):
        raise AppError(
            code="TRIAGE_SESSION_CLOSED",
            message=f"Cannot evaluate triage when session status is '{session.status}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    ai_downgrade_blocked, _ = apply_deterministic_evaluation(
        db,
        session=session,
        actor=actor,
        ai_suggestion=ai_suggestion,
        ip_address=ip_address,
    )
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="EVALUATED",
        resource_type="triage_session",
        resource_id=str(session.id),
        after_json={
            "is_emergency": session.is_emergency,
            "urgency_level": session.urgency_level,
            "matched_red_flag_codes": session.matched_red_flag_codes,
            "ai_downgrade_blocked": ai_downgrade_blocked,
        },
        ip_address=ip_address,
    )
    db.commit()
    refreshed = get_session(db, session.id)
    return TriageEvaluationResponse(
        session=refreshed,
        matched_red_flag_codes=list(refreshed.matched_red_flag_codes or []),
        is_emergency=refreshed.is_emergency,
        urgency_level=refreshed.urgency_level,
        recommended_department_code=refreshed.recommended_department_code,
        ai_downgrade_blocked=ai_downgrade_blocked,
    )
