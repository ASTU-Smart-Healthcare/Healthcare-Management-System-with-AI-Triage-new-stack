from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.audit import AuditLog
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.modules.triage import service
from app.modules.triage.red_flags import evaluate_rules, validate_condition_tree
from app.modules.triage.schemas import AISuggestionInput, TriageOverrideCreate, VitalsRecordCreate


def _token(client, permissions: list[str], roles: list[str] | None = None) -> str:
    resp = client.post(
        "/api/v1/dev/token",
        json={
            "user_id": "dev-nurse-1",
            "roles": roles or ["nurse"],
            "permissions": permissions,
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


class _RecordingDB:
    def __init__(self) -> None:
        self.added: list[object] = []
        self.committed = False

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        now = datetime.now(UTC)
        for obj in self.added:
            if getattr(obj, "id", None) is None and hasattr(obj, "id"):
                obj.id = uuid4()
            if getattr(obj, "created_at", None) is None and hasattr(obj, "created_at"):
                obj.created_at = now
            if getattr(obj, "updated_at", None) is None and hasattr(obj, "updated_at"):
                obj.updated_at = now

    def commit(self) -> None:
        self.committed = True

    def refresh(self, _obj: object) -> None:
        pass

    @property
    def audit_logs(self) -> list[AuditLog]:
        return [item for item in self.added if isinstance(item, AuditLog)]


def _make_fake_question(**overrides):
    now = datetime.now(UTC)
    defaults = {
        "id": uuid4(),
        "code": "SYNTH_CHEST_PAIN",
        "prompt_i18n": {"en": "Are you having chest pain?", "am": None, "om": None},
        "question_type": "boolean",
        "options_i18n": None,
        "category": "cardio",
        "display_order": 1,
        "is_required": True,
        "is_active": True,
        "min_value": None,
        "max_value": None,
        "created_at": now,
        "updated_at": now,
        "deleted_at": None,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _make_fake_rule(**overrides):
    now = datetime.now(UTC)
    defaults = {
        "id": uuid4(),
        "code": "SYNTH_RF_CHEST",
        "name_i18n": {"en": "Synthetic chest pain rule", "am": None, "om": None},
        "description_i18n": None,
        "condition_json": {"source": "answer", "field": "SYNTH_CHEST_PAIN", "op": "is_true"},
        "severity": "emergency",
        "target_urgency": "emergency",
        "recommended_department_code": "EMER",
        "priority": 10,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
        "deleted_at": None,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _make_fake_session(**overrides):
    now = datetime.now(UTC)
    defaults = {
        "id": uuid4(),
        "patient_id": uuid4(),
        "appointment_id": None,
        "created_by_user_id": "dev-nurse-1",
        "status": "in_progress",
        "urgency_level": None,
        "is_emergency": False,
        "emergency_locked_at": None,
        "matched_red_flag_codes": [],
        "recommended_department_code": None,
        "recommended_department_id": None,
        "chief_complaint": "Synthetic shortness of breath",
        "ai_suggestion_json": None,
        "evaluated_at": None,
        "created_at": now,
        "updated_at": now,
        "deleted_at": None,
        "answers": [],
        "vitals_records": [],
        "overrides": [],
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


# --- Deterministic red-flag engine tests ---


def test_condition_validation_rejects_invalid_trees():
    with pytest.raises(ValueError):
        validate_condition_tree({})
    with pytest.raises(ValueError):
        validate_condition_tree({"source": "unknown", "field": "x", "op": "is_true"})
    with pytest.raises(ValueError):
        validate_condition_tree({"source": "vital", "field": "spo2_pct", "op": "lt", "value": "90"})
    with pytest.raises(ValueError):
        validate_condition_tree({"source": "answer", "field": "symptom", "op": "in", "value": "a"})
    with pytest.raises(ValueError):
        validate_condition_tree(
            {"all": [{"source": "answer", "field": "a", "op": "is_true"}], "x": 1}
        )


def test_evaluate_rules_deterministic_and_composite():
    rules = [
        _make_fake_rule(
            code="RULE_URGENT",
            severity="urgent",
            target_urgency="urgent",
            priority=50,
            condition_json={
                "source": "answer",
                "field": "SEVERITY",
                "op": "in",
                "value": ["high", "severe"],
            },
        ),
        _make_fake_rule(
            code="RULE_HYPOXIA_OR_CHEST",
            severity="emergency",
            target_urgency="emergency",
            priority=10,
            condition_json={
                "any": [
                    {"source": "vital", "field": "spo2_pct", "op": "lt", "value": 90},
                    {
                        "all": [
                            {"source": "answer", "field": "CHEST_PAIN", "op": "is_true"},
                            {"source": "answer", "field": "SWEATING", "op": "is_true"},
                        ]
                    },
                ]
            },
        ),
    ]

    low_res = evaluate_rules(
        rules,
        answers={"CHEST_PAIN": True, "SWEATING": False},
        vitals={"spo2_pct": 98},
    )
    assert not low_res.is_emergency
    assert low_res.urgency_level is None
    assert low_res.matched_rules == []

    urgent_res = evaluate_rules(rules, answers={"SEVERITY": "high"}, vitals={"spo2_pct": 97})
    assert not urgent_res.is_emergency
    assert urgent_res.urgency_level == "urgent"

    emer_res = evaluate_rules(
        rules,
        answers={"SEVERITY": "high", "CHEST_PAIN": True, "SWEATING": True},
        vitals={"spo2_pct": 96},
    )
    assert emer_res.is_emergency is True
    assert emer_res.urgency_level == "emergency"
    assert [r.code for r in emer_res.matched_rules] == ["RULE_HYPOXIA_OR_CHEST", "RULE_URGENT"]


def test_ai_suggestion_cannot_downgrade_emergency(monkeypatch):
    db = _RecordingDB()
    session = _make_fake_session()
    session.answers.append(
        SimpleNamespace(
            question_code="SYNTH_CHEST_PAIN",
            answer_json={"value": True},
        )
    )
    rule = _make_fake_rule()
    monkeypatch.setattr(service, "list_red_flag_rules", lambda *_args, **_kwargs: [rule])

    actor = AuthenticatedUser(user_id="dev-nurse-1", roles=["nurse"], permissions={"triage:write"})
    blocked, newly_matched = service.apply_deterministic_evaluation(
        db,
        session=session,
        actor=actor,
        ai_suggestion=AISuggestionInput(urgency_level="low", summary="AI says minor"),
    )

    assert blocked is True
    assert newly_matched == ["SYNTH_RF_CHEST"]
    assert session.is_emergency is True
    assert session.urgency_level == "emergency"
    assert session.status == "emergency_escalated"
    assert session.emergency_locked_at is not None
    assert session.ai_suggestion_json["ignored_downgrade"] is True
    actions = {log.action for log in db.audit_logs}
    assert {"STATE_CHANGE", "EMERGENCY_FLAGGED", "AI_DOWNGRADE_BLOCKED"}.issubset(actions)


def test_answer_validation_rejects_wrong_types_and_bounds():
    num_q = _make_fake_question(
        code="SYNTH_DAYS",
        question_type="number",
        min_value=0,
        max_value=365,
    )
    with pytest.raises(AppError) as exc:
        service._validate_answer_value(num_q, True)
    assert exc.value.code == "INVALID_ANSWER"
    with pytest.raises(AppError):
        service._validate_answer_value(num_q, 400)
    service._validate_answer_value(num_q, 3)

    choice_q = _make_fake_question(
        code="SYNTH_LEVEL",
        question_type="single_choice",
        options_i18n=[{"value": "mild", "label_i18n": {"en": "Mild"}}],
    )
    with pytest.raises(AppError):
        service._validate_answer_value(choice_q, "unknown")
    service._validate_answer_value(choice_q, "mild")


# --- API auth, permission, validation, and happy-path tests ---


def test_triage_endpoints_require_auth(client):
    assert client.get("/api/v1/triage/questions").status_code == 401
    resp = client.post("/api/v1/triage/sessions", json={"patient_id": str(uuid4())})
    assert resp.status_code == 401


def test_triage_write_requires_permission(client):
    token = _token(client, ["triage:read"])
    headers = {"Authorization": f"Bearer {token}"}
    assert (
        client.post(
            "/api/v1/triage/sessions",
            headers=headers,
            json={"patient_id": str(uuid4())},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/triage/questions",
            headers=headers,
            json={
                "code": "SYNTH_Q1",
                "prompt_i18n": {"en": "Sample question?"},
                "question_type": "boolean",
            },
        ).status_code
        == 403
    )


def test_triage_validation_rejects_invalid_rule_and_question(client):
    token = _token(client, ["triage:write"])
    headers = {"Authorization": f"Bearer {token}"}

    bad_q = client.post(
        "/api/v1/triage/questions",
        headers=headers,
        json={
            "code": "SYNTH_CHOICE",
            "prompt_i18n": {"en": "Pick one"},
            "question_type": "single_choice",
        },
    )
    assert bad_q.status_code == 422

    bad_rule = client.post(
        "/api/v1/triage/red-flag-rules",
        headers=headers,
        json={
            "code": "SYNTH_BAD_RULE",
            "name_i18n": {"en": "Bad rule"},
            "condition_json": {"source": "vital", "field": "spo2_pct", "op": "bogus"},
        },
    )
    assert bad_rule.status_code == 422


def test_triage_happy_path_endpoints(client, monkeypatch):
    question = _make_fake_question()
    rule = _make_fake_rule()
    session = _make_fake_session()

    monkeypatch.setattr(service, "list_questions", lambda *_args, **_kwargs: [question])
    monkeypatch.setattr(service, "create_question", lambda *_args, **_kwargs: question)
    monkeypatch.setattr(service, "create_red_flag_rule", lambda *_args, **_kwargs: rule)
    monkeypatch.setattr(service, "create_session", lambda *_args, **_kwargs: session)
    monkeypatch.setattr(
        service,
        "submit_answers",
        lambda *_args, **_kwargs: {
            "session": {
                **session.__dict__,
                "status": "emergency_escalated",
                "urgency_level": "emergency",
                "is_emergency": True,
                "matched_red_flag_codes": [rule.code],
                "recommended_department_code": "EMER",
            },
            "matched_red_flag_codes": [rule.code],
            "is_emergency": True,
            "urgency_level": "emergency",
            "recommended_department_code": "EMER",
            "ai_downgrade_blocked": False,
        },
    )

    token = _token(client, ["triage:read", "triage:write"])
    headers = {"Authorization": f"Bearer {token}"}

    q_resp = client.post(
        "/api/v1/triage/questions",
        headers=headers,
        json={
            "code": "SYNTH_CHEST_PAIN",
            "prompt_i18n": {"en": "Are you having chest pain?"},
            "question_type": "boolean",
        },
    )
    assert q_resp.status_code == 201
    assert q_resp.json()["code"] == "SYNTH_CHEST_PAIN"

    list_resp = client.get("/api/v1/triage/questions", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    rule_resp = client.post(
        "/api/v1/triage/red-flag-rules",
        headers=headers,
        json={
            "code": "SYNTH_RF_CHEST",
            "name_i18n": {"en": "Synthetic chest pain rule"},
            "condition_json": {"source": "answer", "field": "SYNTH_CHEST_PAIN", "op": "is_true"},
            "severity": "emergency",
            "target_urgency": "emergency",
            "recommended_department_code": "EMER",
        },
    )
    assert rule_resp.status_code == 201

    sess_resp = client.post(
        "/api/v1/triage/sessions",
        headers=headers,
        json={
            "patient_id": str(session.patient_id),
            "chief_complaint": "Synthetic chest tightness",
        },
    )
    assert sess_resp.status_code == 201
    assert sess_resp.json()["status"] == "in_progress"

    ans_resp = client.post(
        f"/api/v1/triage/sessions/{session.id}/answers",
        headers=headers,
        json={"answers": [{"question_code": "SYNTH_CHEST_PAIN", "value": True}]},
    )
    assert ans_resp.status_code == 200
    assert ans_resp.json()["is_emergency"] is True
    assert ans_resp.json()["matched_red_flag_codes"] == ["SYNTH_RF_CHEST"]


# --- Stage 2: Vitals recording and clinical override tests ---


def test_vitals_validation_rejects_bad_bp_and_missing_fields(client):
    token = _token(client, ["triage:write"])
    headers = {"Authorization": f"Bearer {token}"}
    session_id = uuid4()

    # Diastolic >= systolic must fail validation
    bad_bp = client.post(
        f"/api/v1/triage/sessions/{session_id}/vitals",
        headers=headers,
        json={
            "temperature_c": 37.0,
            "heart_rate_bpm": 80,
            "respiratory_rate": 16,
            "systolic_bp": 90,
            "diastolic_bp": 100,
            "spo2_pct": 98.0,
        },
    )
    assert bad_bp.status_code == 422

    # Missing required core vitals
    missing = client.post(
        f"/api/v1/triage/sessions/{session_id}/vitals",
        headers=headers,
        json={"temperature_c": 37.0},
    )
    assert missing.status_code == 422

    # Out-of-range SpO2
    bad_spo2 = client.post(
        f"/api/v1/triage/sessions/{session_id}/vitals",
        headers=headers,
        json={
            "temperature_c": 37.0,
            "heart_rate_bpm": 80,
            "respiratory_rate": 16,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "spo2_pct": 105.0,
        },
    )
    assert bad_spo2.status_code == 422


def test_vitals_trigger_deterministic_emergency_red_flag(monkeypatch):
    db = _RecordingDB()
    session = _make_fake_session()
    hypoxia_rule = _make_fake_rule(
        code="SYNTH_RF_SPO2",
        condition_json={"source": "vital", "field": "spo2_pct", "op": "lt", "value": 90},
        recommended_department_code="EMER",
    )

    monkeypatch.setattr(service, "get_session", lambda *_args, **_kwargs: session)
    monkeypatch.setattr(service, "list_red_flag_rules", lambda *_args, **_kwargs: [hypoxia_rule])

    actor = AuthenticatedUser(user_id="dev-nurse-1", roles=["nurse"], permissions={"triage:write"})
    payload = VitalsRecordCreate(
        temperature_c=37.4,
        heart_rate_bpm=118,
        respiratory_rate=28,
        systolic_bp=100,
        diastolic_bp=65,
        spo2_pct=84.0,
    )
    result = service.record_vitals(db, session.id, payload, actor)

    assert result.is_emergency is True
    assert result.urgency_level == "emergency"
    assert result.matched_red_flag_codes == ["SYNTH_RF_SPO2"]
    assert session.status == "emergency_escalated"
    assert session.emergency_locked_at is not None
    actions = {log.action for log in db.audit_logs}
    assert {"VITALS_RECORDED", "STATE_CHANGE", "EMERGENCY_FLAGGED"}.issubset(actions)


def test_override_cannot_remove_emergency_classification(monkeypatch):
    db = _RecordingDB()
    session = _make_fake_session(
        status="emergency_escalated",
        urgency_level="emergency",
        is_emergency=True,
        emergency_locked_at=datetime.now(UTC),
        matched_red_flag_codes=["SYNTH_RF_SPO2"],
        recommended_department_code="EMER",
    )
    monkeypatch.setattr(service, "get_session", lambda *_args, **_kwargs: session)
    actor = AuthenticatedUser(
        user_id="dev-doctor-1",
        roles=["doctor"],
        permissions={"triage:override"},
    )

    with pytest.raises(AppError) as exc:
        service.override_triage(
            db,
            session.id,
            TriageOverrideCreate(
                new_urgency="moderate",
                reason="Attempting to downgrade synthetic emergency case",
            ),
            actor,
        )
    assert exc.value.code == "EMERGENCY_OVERRIDE_FORBIDDEN"
    assert exc.value.status_code == 409
    assert session.is_emergency is True
    assert session.urgency_level == "emergency"
    assert any(log.action == "OVERRIDE_BLOCKED" for log in db.audit_logs)


def test_override_can_escalate_non_emergency_and_reroute_emergency(monkeypatch):
    db = _RecordingDB()
    session = _make_fake_session(status="triaged", urgency_level="moderate", is_emergency=False)
    monkeypatch.setattr(service, "get_session", lambda *_args, **_kwargs: session)
    actor = AuthenticatedUser(
        user_id="dev-nurse-1",
        roles=["nurse"],
        permissions={"triage:override"},
    )

    override = service.override_triage(
        db,
        session.id,
        TriageOverrideCreate(
            new_urgency="emergency",
            new_department_code="EMER",
            reason="Synthetic rapid clinical deterioration observed",
        ),
        actor,
    )
    assert override.previous_urgency == "moderate"
    assert override.new_urgency == "emergency"
    assert session.is_emergency is True
    assert session.status == "emergency_escalated"
    assert session.recommended_department_code == "EMER"
    assert any(log.action == "TRIAGE_OVERRIDE" for log in db.audit_logs)

    # Rerouting department while keeping emergency urgency is permitted
    reroute = service.override_triage(
        db,
        session.id,
        TriageOverrideCreate(
            new_urgency="emergency",
            new_department_code="PED",
            reason="Synthetic pediatric emergency transfer",
        ),
        actor,
    )
    assert reroute.new_department_code == "PED"
    assert session.is_emergency is True
    assert session.urgency_level == "emergency"


def test_override_endpoint_permissions_and_reason_validation(client, monkeypatch):
    session_id = uuid4()
    # Unauthenticated
    assert (
        client.post(
            f"/api/v1/triage/sessions/{session_id}/override",
            json={"new_urgency": "urgent", "reason": "Synthetic escalation reason"},
        ).status_code
        == 401
    )

    # Missing triage:override permission
    read_write_token = _token(client, ["triage:read", "triage:write"])
    assert (
        client.post(
            f"/api/v1/triage/sessions/{session_id}/override",
            headers={"Authorization": f"Bearer {read_write_token}"},
            json={"new_urgency": "urgent", "reason": "Synthetic escalation reason"},
        ).status_code
        == 403
    )

    # Whitespace-only / missing reason rejected
    override_token = _token(client, ["triage:override", "triage:read"])
    headers = {"Authorization": f"Bearer {override_token}"}
    assert (
        client.post(
            f"/api/v1/triage/sessions/{session_id}/override",
            headers=headers,
            json={"new_urgency": "urgent", "reason": "   "},
        ).status_code
        == 422
    )

    # Happy path GET vitals and GET overrides
    now = datetime.now(UTC)
    fake_vitals = SimpleNamespace(
        id=uuid4(),
        session_id=session_id,
        patient_id=uuid4(),
        recorded_by_user_id="dev-nurse-1",
        temperature_c=37.0,
        heart_rate_bpm=82,
        respiratory_rate=16,
        systolic_bp=120,
        diastolic_bp=78,
        spo2_pct=98.0,
        pain_score=2,
        gcs_score=15,
        blood_glucose_mg_dl=None,
        weight_kg=68.5,
        height_cm=172.0,
        notes="Synthetic baseline vitals",
        recorded_at=now,
        created_at=now,
        updated_at=now,
    )
    monkeypatch.setattr(service, "list_vitals", lambda *_args, **_kwargs: [fake_vitals])
    vitals_resp = client.get(f"/api/v1/triage/sessions/{session_id}/vitals", headers=headers)
    assert vitals_resp.status_code == 200
    assert vitals_resp.json()[0]["spo2_pct"] == 98.0


def test_strict_equality_prevents_bool_int_coercion():
    rule_eq = _make_fake_rule(
        code="RULE_SCORE_ONE",
        condition_json={"source": "answer", "field": "SCORE", "op": "eq", "value": 1},
    )
    rule_in = _make_fake_rule(
        code="RULE_SCORE_IN",
        condition_json={"source": "answer", "field": "SCORE", "op": "in", "value": [1, 2]},
    )
    res_bool = evaluate_rules([rule_eq, rule_in], answers={"SCORE": True}, vitals={})
    assert res_bool.matched_rules == []

    res_int = evaluate_rules([rule_eq, rule_in], answers={"SCORE": 1}, vitals={})
    assert len(res_int.matched_rules) == 2


def test_ai_suggestion_cannot_downgrade_existing_higher_urgency(monkeypatch):
    db = _RecordingDB()
    session = _make_fake_session(status="triaged", urgency_level="urgent", is_emergency=False)
    monkeypatch.setattr(service, "list_red_flag_rules", lambda *_args, **_kwargs: [])
    actor = AuthenticatedUser(user_id="dev-nurse-1", roles=["nurse"], permissions={"triage:write"})

    blocked, _ = service.apply_deterministic_evaluation(
        db,
        session=session,
        actor=actor,
        ai_suggestion=AISuggestionInput(urgency_level="low", summary="Lower suggestion"),
    )
    assert blocked is True
    assert session.urgency_level == "urgent"
    assert session.ai_suggestion_json["ignored_downgrade"] is True
    assert any(log.action == "AI_DOWNGRADE_BLOCKED" for log in db.audit_logs)


def test_evaluate_session_rejects_closed_session(monkeypatch):
    db = _RecordingDB()
    session = _make_fake_session(status="completed", urgency_level="moderate")
    monkeypatch.setattr(service, "get_session", lambda *_args, **_kwargs: session)
    actor = AuthenticatedUser(user_id="dev-nurse-1", roles=["nurse"], permissions={"triage:write"})

    with pytest.raises(AppError) as exc:
        service.evaluate_session(db, session.id, actor)
    assert exc.value.code == "TRIAGE_SESSION_CLOSED"
