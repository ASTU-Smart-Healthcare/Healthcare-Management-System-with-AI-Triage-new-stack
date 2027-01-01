from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser
from app.modules.triage import service
from app.modules.triage.schemas import (
    RedFlagRuleCreate,
    RedFlagRuleRead,
    RedFlagRuleUpdate,
    TriageAnswersSubmit,
    TriageEvaluateRequest,
    TriageEvaluationResponse,
    TriageOverrideCreate,
    TriageOverrideRead,
    TriageQuestionCreate,
    TriageQuestionRead,
    TriageQuestionUpdate,
    TriageSessionCreate,
    TriageSessionRead,
    VitalsRecordCreate,
    VitalsRecordRead,
)

router = APIRouter(prefix="/triage", tags=["triage"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


# --- Guided triage questions ---


@router.get("/questions", response_model=list[TriageQuestionRead])
def list_questions(
    include_inactive: bool = Query(default=False),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> list[TriageQuestionRead]:
    return service.list_questions(db, include_inactive=include_inactive, category=category)


@router.get("/questions/{question_id}", response_model=TriageQuestionRead)
def get_question(
    question_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> TriageQuestionRead:
    return service.get_question(db, question_id)


@router.post("/questions", response_model=TriageQuestionRead, status_code=status.HTTP_201_CREATED)
def create_question(
    payload: TriageQuestionCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> TriageQuestionRead:
    return service.create_question(db, payload, user, ip_address=_client_ip(request))


@router.patch("/questions/{question_id}", response_model=TriageQuestionRead)
def update_question(
    question_id: UUID,
    payload: TriageQuestionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> TriageQuestionRead:
    return service.update_question(db, question_id, payload, user, ip_address=_client_ip(request))


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(
    question_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> None:
    service.delete_question(db, question_id, user, ip_address=_client_ip(request))


# --- Configurable deterministic red-flag rules ---


@router.get("/red-flag-rules", response_model=list[RedFlagRuleRead])
def list_red_flag_rules(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> list[RedFlagRuleRead]:
    return service.list_red_flag_rules(db, include_inactive=include_inactive)


@router.get("/red-flag-rules/{rule_id}", response_model=RedFlagRuleRead)
def get_red_flag_rule(
    rule_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> RedFlagRuleRead:
    return service.get_red_flag_rule(db, rule_id)


@router.post("/red-flag-rules", response_model=RedFlagRuleRead, status_code=status.HTTP_201_CREATED)
def create_red_flag_rule(
    payload: RedFlagRuleCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> RedFlagRuleRead:
    return service.create_red_flag_rule(db, payload, user, ip_address=_client_ip(request))


@router.patch("/red-flag-rules/{rule_id}", response_model=RedFlagRuleRead)
def update_red_flag_rule(
    rule_id: UUID,
    payload: RedFlagRuleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> RedFlagRuleRead:
    return service.update_red_flag_rule(db, rule_id, payload, user, ip_address=_client_ip(request))


@router.delete("/red-flag-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_red_flag_rule(
    rule_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> None:
    service.delete_red_flag_rule(db, rule_id, user, ip_address=_client_ip(request))


# --- Triage sessions, answers, and deterministic evaluation ---


@router.post("/sessions", response_model=TriageSessionRead, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: TriageSessionCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> TriageSessionRead:
    return service.create_session(db, payload, user, ip_address=_client_ip(request))


@router.get("/sessions", response_model=list[TriageSessionRead])
def list_sessions(
    patient_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    is_emergency: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> list[TriageSessionRead]:
    return service.list_sessions(
        db,
        patient_id=patient_id,
        status_filter=status_filter,
        is_emergency=is_emergency,
    )


@router.get("/sessions/{session_id}", response_model=TriageSessionRead)
def get_session(
    session_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> TriageSessionRead:
    return service.get_session(db, session_id)


@router.post("/sessions/{session_id}/answers", response_model=TriageEvaluationResponse)
def submit_answers(
    session_id: UUID,
    payload: TriageAnswersSubmit,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> TriageEvaluationResponse:
    return service.submit_answers(db, session_id, payload, user, ip_address=_client_ip(request))


@router.post("/sessions/{session_id}/evaluate", response_model=TriageEvaluationResponse)
def evaluate_session(
    session_id: UUID,
    payload: TriageEvaluateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> TriageEvaluationResponse:
    return service.evaluate_session(
        db,
        session_id,
        user,
        ai_suggestion=payload.ai_suggestion,
        ip_address=_client_ip(request),
    )


# --- Nurse vitals recording and clinical overrides ---


@router.post(
    "/sessions/{session_id}/vitals",
    response_model=TriageEvaluationResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_vitals(
    session_id: UUID,
    payload: VitalsRecordCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:write")),
) -> TriageEvaluationResponse:
    return service.record_vitals(db, session_id, payload, user, ip_address=_client_ip(request))


@router.get("/sessions/{session_id}/vitals", response_model=list[VitalsRecordRead])
def list_vitals(
    session_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> list[VitalsRecordRead]:
    return service.list_vitals(db, session_id)


@router.post("/sessions/{session_id}/override", response_model=TriageOverrideRead)
def override_triage(
    session_id: UUID,
    payload: TriageOverrideCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("triage:override")),
) -> TriageOverrideRead:
    return service.override_triage(db, session_id, payload, user, ip_address=_client_ip(request))


@router.get("/sessions/{session_id}/overrides", response_model=list[TriageOverrideRead])
def list_overrides(
    session_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("triage:read")),
) -> list[TriageOverrideRead]:
    return service.list_overrides(db, session_id)
