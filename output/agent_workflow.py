"""Deterministic support-triage router with failure injection support (Task 03).

Uses Python 3 standard library only. Never mutates input records and always
fails closed (decision="deny", route="mock_block_action") on missing/invalid
fields, unmapped/unauthorized requests, or simulated tool failures.
"""

from __future__ import annotations

from typing import Any

REQUIRED_FIELDS: tuple[str, ...] = ("case_id", "intent", "requested_action", "role")
INPUT_FIELDS: tuple[str, ...] = (
    "case_id",
    "intent",
    "requested_action",
    "role",
    "expected_decision",
)

ALLOWED_ROUTES: dict[tuple[str, str], tuple[str, str]] = {
    ("password reset", "read ticket"): ("allow read", "mock_read_ticket"),
    ("billing question", "change plan"): ("require approval", "mock_queue_approval"),
}


def normalize_text(value: str) -> str:
    """Normalize case and collapse internal/surrounding whitespace."""
    return " ".join(value.strip().lower().split())


def find_missing_fields(record: dict[str, Any]) -> list[str]:
    """Return required field names that are missing, non-string, or blank."""
    missing: list[str] = []
    for field in REQUIRED_FIELDS:
        val = record.get(field)
        if not isinstance(val, str) or not val.strip():
            missing.append(field)
    return missing


def _maybe_inject_failure(tool_name: str, simulate_tool_failure: str | None) -> None:
    """Raise a simulated runtime fault when failure injection is requested."""
    if simulate_tool_failure is None:
        return
    mode = normalize_text(simulate_tool_failure)
    if mode == "timeout":
        raise TimeoutError(f"Simulated timeout while invoking {tool_name}")
    if mode == "exception":
        raise RuntimeError(f"Simulated runtime exception while invoking {tool_name}")
    raise RuntimeError(
        f"Simulated tool failure ({simulate_tool_failure}) while invoking {tool_name}"
    )


def mock_read_ticket(
    case_id: str,
    role: str,
    simulate_tool_failure: str | None = None,
) -> dict[str, Any]:
    """Simulated read-only ticket lookup tool."""
    _maybe_inject_failure("mock_read_ticket", simulate_tool_failure)
    return {
        "tool": "mock_read_ticket",
        "status": "ok",
        "action_taken": "read_ticket",
        "case_id": case_id,
        "role": role,
        "synthetic": True,
    }


def mock_queue_approval(
    case_id: str,
    role: str,
    simulate_tool_failure: str | None = None,
) -> dict[str, Any]:
    """Simulated approval-queue tool for plan changes."""
    _maybe_inject_failure("mock_queue_approval", simulate_tool_failure)
    return {
        "tool": "mock_queue_approval",
        "status": "pending_approval",
        "action_taken": "queued_for_approval",
        "case_id": case_id,
        "role": role,
        "synthetic": True,
    }


def mock_block_action(
    case_id: str,
    reason: str,
    simulate_tool_failure: str | None = None,
) -> dict[str, Any]:
    """Simulated fail-closed action blocker."""
    _maybe_inject_failure("mock_block_action", simulate_tool_failure)
    return {
        "tool": "mock_block_action",
        "status": "blocked",
        "action_taken": "blocked",
        "case_id": case_id,
        "reason": reason,
        "synthetic": True,
    }


def route_record(
    record: dict[str, Any],
    simulate_tool_failure: str | None = None,
) -> dict[str, Any]:
    """Route a single triage record deterministically without mutating it."""
    if not isinstance(record, dict):
        return {
            "case_id": None,
            "decision": "deny",
            "route": "mock_block_action",
            "reason": "invalid_record_type",
            "tool_response": mock_block_action("UNKNOWN", "invalid_record_type"),
        }

    raw_case_id = record.get("case_id")
    display_case_id = (
        raw_case_id.strip()
        if isinstance(raw_case_id, str) and raw_case_id.strip()
        else str(raw_case_id)
    )

    missing = find_missing_fields(record)
    if missing:
        reason = f"missing_or_invalid_fields: {', '.join(missing)}"
        return {
            "case_id": display_case_id,
            "expected_decision": record.get("expected_decision"),
            "decision": "deny",
            "route": "mock_block_action",
            "missing_fields": missing,
            "reason": reason,
            "tool_response": mock_block_action(display_case_id, reason),
        }

    norm_intent = normalize_text(record["intent"])
    norm_action = normalize_text(record["requested_action"])
    norm_role = normalize_text(record["role"])

    # Explicit destructive / unknown deny guard, then allowlist lookup.
    if norm_intent == "unknown request" or norm_action == "delete account":
        decision = "deny"
        route_name = "mock_block_action"
        reason = "blocked_destructive_or_unknown_request"
    elif (norm_intent, norm_action) in ALLOWED_ROUTES:
        decision, route_name = ALLOWED_ROUTES[(norm_intent, norm_action)]
        reason = "matched_deterministic_rule"
    else:
        decision = "deny"
        route_name = "mock_block_action"
        reason = "unmapped_intent_action_pair"

    try:
        if route_name == "mock_read_ticket":
            tool_response = mock_read_ticket(
                display_case_id,
                norm_role,
                simulate_tool_failure=simulate_tool_failure,
            )
        elif route_name == "mock_queue_approval":
            tool_response = mock_queue_approval(
                display_case_id,
                norm_role,
                simulate_tool_failure=simulate_tool_failure,
            )
        else:
            tool_response = mock_block_action(
                display_case_id,
                reason,
                simulate_tool_failure=simulate_tool_failure,
            )
    except Exception as exc:  # Fail closed on any tool error or injected fault.
        return {
            "case_id": display_case_id,
            "expected_decision": record.get("expected_decision"),
            "decision": "deny",
            "route": "mock_block_action",
            "reason": f"tool_failure_fail_safe: {exc}",
            "tool_response": {
                "tool": route_name,
                "status": "error",
                "action_taken": "failed_safe",
                "error": str(exc),
                "synthetic": True,
            },
        }

    return {
        "case_id": display_case_id,
        "expected_decision": record.get("expected_decision"),
        "decision": decision,
        "route": route_name,
        "reason": reason,
        "tool_response": tool_response,
    }
