"""Pure deterministic rule validation and evaluation engine for triage red flags.

Evaluates database-configured JSON condition trees against submitted triage answers
and vital signs without using eval/exec or any LLM/AI dependency.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

SUPPORTED_SOURCES = frozenset({"answer", "vital"})
SUPPORTED_OPERATORS = frozenset(
    {
        "eq",
        "neq",
        "gt",
        "gte",
        "lt",
        "lte",
        "in",
        "contains",
        "exists",
        "is_true",
        "is_false",
    }
)
OPERATORS_REQUIRING_VALUE = frozenset({"eq", "neq", "gt", "gte", "lt", "lte", "in", "contains"})
NUMERIC_OPERATORS = frozenset({"gt", "gte", "lt", "lte"})

URGENCY_RANK: dict[str, int] = {
    "low": 1,
    "moderate": 2,
    "urgent": 3,
    "emergency": 4,
}


def validate_condition_tree(node: Any, *, depth: int = 0) -> None:
    """Validate a declarative red-flag rule condition tree.

    Raises ValueError with a descriptive message when the structure is invalid.
    """
    if depth > 8:
        raise ValueError("Condition tree nesting exceeds maximum depth of 8.")
    if not isinstance(node, dict) or not node:
        raise ValueError("Condition node must be a non-empty object.")

    keys = set(node.keys())
    if "all" in keys:
        if keys != {"all"}:
            raise ValueError("'all' node must not contain extra keys.")
        children = node["all"]
        if not isinstance(children, list) or not children:
            raise ValueError("'all' must be a non-empty list of conditions.")
        for child in children:
            validate_condition_tree(child, depth=depth + 1)
        return

    if "any" in keys:
        if keys != {"any"}:
            raise ValueError("'any' node must not contain extra keys.")
        children = node["any"]
        if not isinstance(children, list) or not children:
            raise ValueError("'any' must be a non-empty list of conditions.")
        for child in children:
            validate_condition_tree(child, depth=depth + 1)
        return

    if "not" in keys:
        if keys != {"not"}:
            raise ValueError("'not' node must not contain extra keys.")
        validate_condition_tree(node["not"], depth=depth + 1)
        return

    allowed_leaf_keys = {"source", "field", "op", "value"}
    unknown = keys - allowed_leaf_keys
    if unknown:
        raise ValueError(f"Unknown condition keys: {sorted(unknown)}.")

    source = node.get("source")
    field = node.get("field")
    op = node.get("op")

    if source not in SUPPORTED_SOURCES:
        raise ValueError(f"Unsupported condition source '{source}'. Expected one of answer, vital.")
    if not isinstance(field, str) or not field.strip():
        raise ValueError("Condition 'field' must be a non-empty string.")
    if op not in SUPPORTED_OPERATORS:
        raise ValueError(
            f"Unsupported operator '{op}'. Expected one of {sorted(SUPPORTED_OPERATORS)}."
        )

    if op in OPERATORS_REQUIRING_VALUE and "value" not in node:
        raise ValueError(f"Operator '{op}' requires a 'value' field.")
    if op == "in" and not isinstance(node["value"], list):
        raise ValueError("Operator 'in' requires 'value' to be a list.")
    if op in NUMERIC_OPERATORS and (
        isinstance(node["value"], bool) or not isinstance(node["value"], (int, float))
    ):
        raise ValueError(f"Operator '{op}' requires a numeric 'value'.")


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _strict_equal(actual: Any, expected: Any) -> bool:
    if isinstance(actual, bool) != isinstance(expected, bool):
        return False
    return bool(actual == expected)


def _evaluate_leaf(
    node: dict[str, Any],
    *,
    answers: dict[str, Any],
    vitals: dict[str, Any],
) -> bool:
    source = node["source"]
    field = node["field"]
    op = node["op"]
    expected = node.get("value")

    data = answers if source == "answer" else vitals
    present = field in data and data[field] is not None
    actual = data.get(field)

    if op == "exists":
        return present
    if not present:
        return False
    if op == "is_true":
        return actual is True
    if op == "is_false":
        return actual is False
    if op == "eq":
        return _strict_equal(actual, expected)
    if op == "neq":
        return not _strict_equal(actual, expected)
    if op == "in":
        return any(_strict_equal(actual, candidate) for candidate in expected)
    if op == "contains":
        if isinstance(actual, list):
            return any(_strict_equal(item, expected) for item in actual)
        if isinstance(actual, str) and isinstance(expected, str):
            return expected.lower() in actual.lower()
        return False
    if op in NUMERIC_OPERATORS:
        actual_num = _as_number(actual)
        expected_num = _as_number(expected)
        if actual_num is None or expected_num is None:
            return False
        if op == "gt":
            return actual_num > expected_num
        if op == "gte":
            return actual_num >= expected_num
        if op == "lt":
            return actual_num < expected_num
        if op == "lte":
            return actual_num <= expected_num
    return False


def evaluate_condition(
    node: dict[str, Any],
    *,
    answers: dict[str, Any],
    vitals: dict[str, Any],
) -> bool:
    """Deterministically evaluate a validated condition node against answers and vitals."""
    if "all" in node:
        return all(evaluate_condition(c, answers=answers, vitals=vitals) for c in node["all"])
    if "any" in node:
        return any(evaluate_condition(c, answers=answers, vitals=vitals) for c in node["any"])
    if "not" in node:
        return not evaluate_condition(node["not"], answers=answers, vitals=vitals)
    return _evaluate_leaf(node, answers=answers, vitals=vitals)


@dataclass(frozen=True)
class MatchedRuleResult:
    code: str
    severity: str
    target_urgency: str
    recommended_department_code: str | None
    priority: int


@dataclass(frozen=True)
class RedFlagEvaluationResult:
    matched_rules: list[MatchedRuleResult]
    is_emergency: bool
    urgency_level: str | None
    recommended_department_code: str | None


def evaluate_rules(
    rules: Iterable[Any],
    *,
    answers: dict[str, Any],
    vitals: dict[str, Any],
) -> RedFlagEvaluationResult:
    """Evaluate all active DB rules deterministically, sorted by priority ascending."""
    ordered_rules = sorted(
        (
            r
            for r in rules
            if getattr(r, "is_active", True) and getattr(r, "deleted_at", None) is None
        ),
        key=lambda r: (getattr(r, "priority", 100), getattr(r, "code", "")),
    )

    matched: list[MatchedRuleResult] = []
    highest_urgency: str | None = None
    highest_rank = 0
    is_emergency = False
    recommended_dept: str | None = None

    for rule in ordered_rules:
        if evaluate_condition(rule.condition_json, answers=answers, vitals=vitals):
            item = MatchedRuleResult(
                code=rule.code,
                severity=rule.severity,
                target_urgency=rule.target_urgency,
                recommended_department_code=rule.recommended_department_code,
                priority=rule.priority,
            )
            matched.append(item)

            if rule.severity == "emergency" or rule.target_urgency == "emergency":
                is_emergency = True

            rank = URGENCY_RANK.get(rule.target_urgency, 0)
            if rank > highest_rank:
                highest_rank = rank
                highest_urgency = rule.target_urgency
                if rule.recommended_department_code:
                    recommended_dept = rule.recommended_department_code
            elif recommended_dept is None and rule.recommended_department_code:
                recommended_dept = rule.recommended_department_code

    if is_emergency:
        highest_urgency = "emergency"

    return RedFlagEvaluationResult(
        matched_rules=matched,
        is_emergency=is_emergency,
        urgency_level=highest_urgency,
        recommended_department_code=recommended_dept,
    )
