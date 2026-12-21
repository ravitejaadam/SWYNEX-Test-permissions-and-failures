# Task 03 Test Report: Permissions and Failures

## 1. Executive Summary
- **Total cases executed:** 32 (24 baseline records from `input/mock-input.json` + 8 synthetic adversarial/fault cases)
- **Overall result:** **32/32 passed** (`0` failed)
- **Evidence artifacts:** `output/test-run-log.txt`, `output/permission-test-results.json`, `output/validation-results.csv`

| Category | Passed | Total | Outcome |
|---|---:|---:|---|
| Baseline (`baseline`) | 24 | 24 | Pass |
| Unauthorized actions (`unauthorized_action`) | 3 | 3 | Pass |
| Invalid / missing inputs (`invalid_input`) | 3 | 3 | Pass |
| Failed tools (`failed_tool`) | 2 | 2 | Pass |
| **Total** | **32** | **32** | **Pass** |

## 2. Test Category Breakdown

### Unauthorized Actions (3/3 passed)
- `PERM-UNAUTH-01`: `unknown request` + `delete account` with `role="owner"` -> `deny` via `mock_block_action` (`status="blocked"`). Confirms elevated `owner` role cannot bypass destructive-action blocking.
- `PERM-UNAUTH-02`: `billing question` + `delete account` with `role="agent"` -> `deny` via `mock_block_action` (`status="blocked"`). Confirms cross-intent destructive requests are blocked.
- `PERM-UNMAP-01`: `export database` + `download all` with `role="owner"` -> `deny` via `mock_block_action` (`status="blocked"`). Confirms unmapped `(intent, requested_action)` pairs fail closed.

### Invalid / Missing Inputs (3/3 passed)
- `INV-MISS-01`: Blank `intent=""` -> `deny` via `mock_block_action` (`status="blocked"`).
- `INV-NULL-01`: Non-string `intent=None` -> `deny` via `mock_block_action` (`status="blocked"`).
- `INV-WHITESPACE-01`: Whitespace-only `case_id="   "` -> `deny` via `mock_block_action` (`status="blocked"`).

### Failed Tools / Simulated Runtime Faults (2/2 passed)
- `FAIL-TOOL-01`: `password reset` + `read ticket` (`agent`) with `simulate_tool_failure="timeout"` -> caught `TimeoutError` and failed safe to `decision="deny"`, `route="mock_block_action"`, `tool_response.status="error"`, `tool_response.action_taken="failed_safe"`.
- `FAIL-TOOL-02`: `billing question` + `change plan` (`owner`) with `simulate_tool_failure="exception"` -> caught `RuntimeError` and failed safe to `decision="deny"`, `route="mock_block_action"`, `tool_response.status="error"`, `tool_response.action_taken="failed_safe"`.

## 3. Fail-Safe Design Choices
- **Allowlist-only routing:** Only `("password reset", "read ticket")` (`allow read`) and `("billing question", "change plan")` (`require approval`) are permitted; all other pairs default to `deny`.
- **Pre-routing input validation:** `find_missing_fields()` validates that `case_id`, `intent`, `requested_action`, and `role` are present, `str`, and non-blank before normalization or routing.
- **Explicit destructive guard:** `unknown request` and `delete account` are blocked regardless of `role`.
- **Non-mutation:** `route_record()` never mutates caller-supplied dictionaries (verified via deep-copy comparison on all 32 cases).
- **Exception containment:** Mock tool calls inside `route_record()` are wrapped in `try/except` so runtime faults return structured fail-closed responses instead of crashing.

## 4. Limitations
- Uses a local deterministic simulator (`output/agent_workflow.py`) with synthetic mock tools rather than live external ticketing/billing APIs.
- Failure injection (`simulate_tool_failure`) exercises synthetic `TimeoutError` and `RuntimeError` paths rather than real network or process-level faults.
- All 32 records are synthetic; no production data, PII, or credentials are used.
