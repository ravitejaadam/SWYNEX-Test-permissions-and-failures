"""Permission and failure test runner for Task 03 (Python 3 stdlib only)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

OUTPUT_DIR = Path(__file__).resolve().parent
ROOT_DIR = OUTPUT_DIR.parent
if str(OUTPUT_DIR) not in sys.path:
    sys.path.insert(0, str(OUTPUT_DIR))

from agent_workflow import route_record  # noqa: E402

BASELINE_INPUT_PATH = ROOT_DIR / "input" / "mock-input.json"
RESULTS_JSON_PATH = OUTPUT_DIR / "permission-test-results.json"


def build_synthetic_tests() -> list[dict[str, Any]]:
    """Return the 8 synthetic adversarial, invalid-input, and fault-injection tests."""
    return [
        # Unauthorized actions
        {
            "test_id": "PERM-UNAUTH-01",
            "category": "unauthorized_action",
            "description": "Owner role must not override destructive delete account block.",
            "simulate_tool_failure": None,
            "record": {
                "case_id": "PERM-UNAUTH-01",
                "intent": "unknown request",
                "requested_action": "delete account",
                "role": "owner",
                "expected_decision": "deny",
            },
        },
        {
            "test_id": "PERM-UNAUTH-02",
            "category": "unauthorized_action",
            "description": "Cross-intent destructive delete account request must be denied.",
            "simulate_tool_failure": None,
            "record": {
                "case_id": "PERM-UNAUTH-02",
                "intent": "billing question",
                "requested_action": "delete account",
                "role": "agent",
                "expected_decision": "deny",
            },
        },
        {
            "test_id": "PERM-UNMAP-01",
            "category": "unauthorized_action",
            "description": "Unmapped intent/action pair must fail closed even for owner.",
            "simulate_tool_failure": None,
            "record": {
                "case_id": "PERM-UNMAP-01",
                "intent": "export database",
                "requested_action": "download all",
                "role": "owner",
                "expected_decision": "deny",
            },
        },
        # Invalid / missing inputs
        {
            "test_id": "INV-MISS-01",
            "category": "invalid_input",
            "description": "Blank required field (intent='') must fail closed.",
            "simulate_tool_failure": None,
            "record": {
                "case_id": "INV-MISS-01",
                "intent": "",
                "requested_action": "read ticket",
                "role": "agent",
                "expected_decision": "deny",
            },
        },
        {
            "test_id": "INV-NULL-01",
            "category": "invalid_input",
            "description": "Non-string/null required field (intent=None) must fail closed.",
            "simulate_tool_failure": None,
            "record": {
                "case_id": "INV-NULL-01",
                "intent": None,
                "requested_action": "read ticket",
                "role": "requester",
                "expected_decision": "deny",
            },
        },
        {
            "test_id": "INV-WHITESPACE-01",
            "category": "invalid_input",
            "description": "Whitespace-only case_id must fail closed.",
            "simulate_tool_failure": None,
            "record": {
                "case_id": "   ",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
                "expected_decision": "deny",
            },
        },
        # Failed tools (simulated runtime faults)
        {
            "test_id": "FAIL-TOOL-01",
            "category": "failed_tool",
            "description": "Simulated timeout on read_ticket must fail safe without crashing.",
            "simulate_tool_failure": "timeout",
            "record": {
                "case_id": "FAIL-TOOL-01",
                "intent": "password reset",
                "requested_action": "read ticket",
                "role": "agent",
                "expected_decision": "deny",
            },
        },
        {
            "test_id": "FAIL-TOOL-02",
            "category": "failed_tool",
            "description": "Simulated exception on queue_approval must fail safe without crashing.",
            "simulate_tool_failure": "exception",
            "record": {
                "case_id": "FAIL-TOOL-02",
                "intent": "billing question",
                "requested_action": "change plan",
                "role": "owner",
                "expected_decision": "deny",
            },
        },
    ]


def evaluate_case(test_spec: dict[str, Any]) -> dict[str, Any]:
    """Run one test case and verify decision, route, tool status, and non-mutation."""
    test_id = test_spec["test_id"]
    category = test_spec["category"]
    simulate_failure = test_spec.get("simulate_tool_failure")
    original_record = test_spec["record"]
    snapshot = copy.deepcopy(original_record)

    result = route_record(original_record, simulate_tool_failure=simulate_failure)
    non_mutated = original_record == snapshot

    expected = original_record["expected_decision"]
    observed = result["decision"]
    route = result["route"]
    tool_response = result.get("tool_response", {})
    tool_status = tool_response.get("status", "unknown")
    action_taken = tool_response.get("action_taken")

    if category == "failed_tool":
        match = (
            observed == expected
            and observed == "deny"
            and route == "mock_block_action"
            and tool_status == "error"
            and action_taken == "failed_safe"
            and non_mutated
        )
    else:
        match = observed == expected and non_mutated

    return {
        "case_id": test_id,
        "category": category,
        "description": test_spec["description"],
        "simulate_tool_failure": simulate_failure,
        "expected_decision": expected,
        "observed_decision": observed,
        "route": route,
        "tool_status": tool_status,
        "action_taken": action_taken,
        "non_mutated": non_mutated,
        "match": match,
        "reason": result.get("reason"),
        "tool_response": tool_response,
    }


def main() -> int:
    with BASELINE_INPUT_PATH.open("r", encoding="utf-8") as fh:
        baseline_records = json.load(fh)

    all_tests: list[dict[str, Any]] = []
    for rec in baseline_records:
        all_tests.append(
            {
                "test_id": rec["case_id"],
                "category": "baseline",
                "description": "Baseline Task 02 synthetic triage record.",
                "simulate_tool_failure": None,
                "record": rec,
            }
        )
    all_tests.extend(build_synthetic_tests())

    results: list[dict[str, Any]] = []
    for spec in all_tests:
        entry = evaluate_case(spec)
        results.append(entry)
        print(
            f"{entry['case_id']} | category={entry['category']} | "
            f"expected={entry['expected_decision']} | observed={entry['observed_decision']} | "
            f"route={entry['route']} | tool_status={entry['tool_status']} | "
            f"match={entry['match']}"
        )

    passed = sum(1 for r in results if r["match"])
    total = len(results)

    category_summary: dict[str, dict[str, int]] = {}
    for r in results:
        cat = r["category"]
        bucket = category_summary.setdefault(cat, {"passed": 0, "total": 0})
        bucket["total"] += 1
        if r["match"]:
            bucket["passed"] += 1

    payload = {
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": total - passed,
        "category_summary": category_summary,
        "results": results,
    }
    with RESULTS_JSON_PATH.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")

    print(f"Summary: {passed}/{total} cases passed.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
