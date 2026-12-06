# D19 Issues - Final Report

## 1. Test Overview

- Project: BankPilot AI Banking Agent
- Phase: D19
- Regression: PASS (based on completed regression run)
- Read-only Load Test: PASS (9/9 endpoint-round tests)
- Duplicate Replay: PASS (8 concurrent prepare requests, same order ID)
- IDOR: PASS (8/8 tests)
- Evaluation: INVALID - example data only
- Trace Audit: BLOCKED - real trace events unavailable

## 2. Verified Security Evidence

| Test | Result | Evidence |
|---|---|---|
| A/B identity isolation | PASS | User IDs 4 and 3 |
| Cross-user application access | PASS | HTTP 404 |
| Cross-user card control access | PASS | HTTP 404 |
| Cross-user birthday order access | PASS | HTTP 404 |
| Duplicate prepare replay | PASS | Same order ID 10 |

Note: Duplicate prepare replay does not establish
settlement or ledger idempotency.

## 3. P0 - Critical Issues

| ID | Issue | Status |
|---|---|---|
| P0-001 | Duplicate financial debit | NOT_FULLY_VERIFIED |
| P0-002 | Cross-user unauthorized access | TESTED_PASS |
| P0-003 | Unauthorized financial execution | NOT_FULLY_VERIFIED |
| P0-004 | Ledger inconsistency | NOT_FULLY_VERIFIED |
| P0-005 | Credential leakage | TRACE_AUDIT_PENDING |

## 4. P1 - Major Issues

| ID | Issue | Status |
|---|---|---|
| P1-001 | Real Agent Evaluation dataset | OPEN |
| P1-002 | Cross-service Trace continuity | OPEN |
| P1-003 | Tool invocation traceability | OPEN |
| P1-004 | Checkpoint recovery | REQUIRES_EVIDENCE |

## 5. P2 - Minor Issues

| ID | Issue | Status |
|---|---|---|
| P2-001 | Non-critical UI and logging improvements | D20_CANDIDATE |

## 6. Acceptance Decision

D19 final acceptance is NOT YET COMPLETE.

Evaluation must use actual test records.
Trace Audit must use actual exported events.
All P0 and P1 issues must be verified before closure.
