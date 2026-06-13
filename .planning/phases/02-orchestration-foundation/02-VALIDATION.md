---
phase: 02
slug: orchestration-foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-06-13
---

# Phase 02 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest-asyncio (matching existing — conftest.py already provides event_loop, db_engine, db_session fixtures) |
| **Config file** | pyproject.toml (existing — `[tool.pytest.ini_options]` with `asyncio_mode = "auto"`) |
| **Quick run command** | `pytest tests/test_prediction_cycle.py -x -v` |
| **Full suite command** | `pytest tests/ -x -v` |
| **Estimated runtime** | ~30s unit / ~120s full suite |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_prediction_cycle.py -x -v` (~30s)
- **After every plan wave:** Run `pytest tests/ -x -v`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** ~120 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 02-01 | 01 | 1 | ORCH-01 | T-02-01 | Graph executes nodes in declared order; invalid edges raise ValueError | unit | `pytest tests/test_prediction_cycle.py -x -v` | ❌ W0 | ⬜ pending |
| 02-01 | 01 | 1 | ORCH-03 | T-02-01 | Hub-and-spoke: blackboard entries keyed by agent_id | unit | `pytest tests/test_prediction_cycle.py -x -v` | ❌ W0 | ⬜ pending |
| 02-01 | 01 | 1 | ORCH-04 | T-02-01 | Pydantic schema rejects invalid confidence, direction, missing fields | unit | `pytest tests/test_prediction_cycle.py -x -v` | ❌ W0 | ⬜ pending |
| 02-02 | 02 | 2 | ORCH-02 | T-02-01 | Send API fans out to N agents; all reports collected in blackboard | unit | `pytest tests/test_prediction_cycle.py -x -v` | ❌ W0 | ⬜ pending |
| 02-02 | 02 | 2 | ORCH-06 | T-02-03 | Agent registry: register, list, get by name; duplicate raises | unit | `pytest tests/test_agent_registry.py -x -v` | ❌ W0 | ⬜ pending |
| 02-03 | 03 | 2 | ORCH-05 | T-02-01 | ModelRouter returns correct model_id per task_type; unknown type raises | unit | `pytest tests/test_model_router.py -x -v` | ❌ W0 | ⬜ pending |
| 02-04 | 04 | 3 | ORCH-07 | T-02-02 | Cycle state persisted to TimescaleDB audit table; reload restores | integration | `pytest tests/test_persistence.py -x -v` | ❌ W0 | ⬜ pending |
| 02-05 | 05 | 3 | ORCH-01 | T-02-01 | Ticker universe validation rejects unknown symbols | unit | `pytest tests/test_security.py -x -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_prediction_cycle.py` — graph node order, parallel fan-out, blackboard schema/isolation (ORCH-01, ORCH-02, ORCH-03, ORCH-04)
- [ ] `tests/test_agent_registry.py` — agent registration and discovery (ORCH-06)
- [ ] `tests/test_model_router.py` — ModelRouter routing by task type (ORCH-05)
- [ ] `tests/test_persistence.py` — cycle state persistence (ORCH-07)
- [ ] `tests/test_security.py` — ticker universe validation, schema constraints (ORCH-01, ORCH-04)
- [ ] `tests/conftest.py` — SqliteSaver in-memory fixture for checkpointing tests
- [ ] `sqlite3` is stdlib — no additional install needed

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| CLI trigger `fin-prediction predict AAPL` invokes graph | ORCH-01 | Typer click integration requires subprocess test; stubbed in unit tests | Run `fin-prediction predict AAPL` and verify JSON output with AgentReport[] |

---

## Validation Sign-Off

- [ ] All tasks have automated verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 120s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
