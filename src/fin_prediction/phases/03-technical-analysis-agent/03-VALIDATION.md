---
phase: 03
slug: technical-analysis-agent
status: shipped
nyquist_compliant: true
wave_0_complete: true
created: 2026-06-13
completed: 2026-06-14
---

# Phase 03 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.3 + pytest-asyncio 1.4.0 |
| **Config file** | `pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `pytest tests/test_technical_analyst.py -x -v` |
| **Full suite command** | `pytest tests/ -x -v` |
| **Estimated runtime** | ~15 seconds (unit), ~45 seconds (full with Docker integration) |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_technical_analyst.py -x -v`
- **After every plan wave:** Run `pytest tests/ -x -v`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 03-01-01 | 01 | 1 | TECH-01 | T-03-01 | Ticker bound-parameter query; no SQL concatenation | unit | `pytest tests/test_technical_analyst.py::test_reads_precomputed_indicators -x` | ✅ | ✅ green |
| 03-01-02 | 01 | 1 | TECH-02 | — | AgentReport direction enum, confidence 0.0-1.0, reasoning length | unit | `pytest tests/test_technical_analyst.py::test_agent_report_structure -x` | ✅ | ✅ green |
| 03-01-03 | 01 | 1 | TECH-03 | — | No LLM client instantiated or called | unit | `pytest tests/test_technical_analyst.py::test_no_llm_calls -x` | ✅ | ✅ green |
| 03-02-01 | 02 | 2 | D-02/D-09 | — | 25-column majority voting correct direction/confidence | unit | `pytest tests/test_technical_analyst.py::TestTechnicalVoting -x` | ✅ | ✅ green |
| 03-02-02 | 02 | 2 | D-10/D-11 | T-03-02 | Tie resolves to last-known bias from prediction_cycles | integration | `pytest tests/test_technical_analyst.py::test_tie_uses_last_known_bias -x` | ✅ | ✅ green |
| 03-02-03 | 02 | 2 | D-04 | — | Agent uses latest indicator row only | unit | `pytest tests/test_technical_analyst.py::test_reads_precomputed_indicators -x` | ✅ | ✅ green |
| 03-02-04 | 02 | 2 | D-14 | — | Sync/async bridge via asyncio.run() | unit | `pytest tests/test_technical_analyst.py::test_asyncio_run_bridge -x` | ✅ | ✅ green |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [x] `tests/test_technical_analyst.py` — stubs for TECH-01, TECH-02, TECH-03, and all locked voting decisions
- [x] `src/fin_prediction/agents/__init__.py` — package init that imports technical analyst for registration side-effect
- [x] `src/fin_prediction/agents/technical_analyst.py` — agent implementation
- [x] Optional `src/fin_prediction/data/storage/repository.py::get_latest_indicators()` — helper for latest-row lookup

---

## Manual-Only Verifications

All phase behaviors have automated verification.

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 60s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** approved 2026-06-14
