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
| **Quick run command** | `pytest tests/test_orchestration.py -x -v` |
| **Full suite command** | `pytest tests/ -x -v` |
| **Estimated runtime** | ~30s unit / ~120s full suite |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_orchestration.py -x -v` (~30s)
- **After every plan wave:** Run `pytest tests/ -x -v`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** ~120 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| TBD | 01 | 1 | ORCH-01 | T-02-01 / — | Graph executes nodes in declared order; invalid edges raise ValueError | unit | `pytest tests/test_orchestration.py::test_graph_node_order -x` | ❌ W0 | ⬜ pending |
| TBD | 01 | 1 | ORCH-02 | T-02-01 / — | Send API fans out to N agents; all reports collected in blackboard | unit | `pytest tests/test_orchestration.py::test_parallel_agent_fanout -x` | ❌ W0 | ⬜ pending |
| TBD | 01 | 1 | ORCH-03 | T-02-01 / — | Hub-and-spoke: blackboard entries keyed by agent_id; no cross-contamination | unit | `pytest tests/test_orchestration.py::test_blackboard_isolation -x` | ❌ W0 | ⬜ pending |
| TBD | 02 | 2 | ORCH-04 | T-02-01 / — | Pydantic schema rejects invalid confidence, direction, missing fields | unit | `pytest tests/test_orchestration.py::test_blackboard_schema -x` | ❌ W0 | ⬜ pending |
| TBD | 02 | 2 | ORCH-05 | T-02-01 / — | ModelRouter returns correct model_id per task_type; unknown type raises | unit | `pytest tests/test_orchestration.py::test_model_router_routing -x` | ❌ W0 | ⬜ pending |
| TBD | 02 | 2 | ORCH-06 | T-02-01 / — | Agent registry: register, list, get by name; duplicate raises | unit | `pytest tests/test_orchestration.py::test_agent_registration -x` | ❌ W0 | ⬜ pending |
| TBD | 03 | 3 | ORCH-07 | T-02-01 / — | Cycle state persisted to SqliteSaver; reload restores exact state | integration | `pytest tests/test_orchestration.py::test_cycle_persistence -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_orchestration.py` — stubs for ORCH-01 through ORCH-07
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
