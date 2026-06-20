---
phase: 03-technical-analysis-agent
reviewed: 2026-06-14T00:00:00Z
depth: standard
files_reviewed: 6
files_reviewed_list:
  - .planning/phases/03-technical-analysis-agent/03-UAT.md
  - .planning/phases/03-technical-analysis-agent/03-04-PLAN.md
  - src/fin_prediction/__main__.py
  - src/fin_prediction/agents/__init__.py
  - src/fin_prediction/agents/technical_analyst.py
  - src/fin_prediction/orchestration/registry.py
findings:
  critical: 0
  warning: 3
  info: 1
  total: 4
status: issues_found
---

# Phase 03 Plan 04: Fix Agent Registration in CLI Entry Point — Review

**Reviewed:** 2026-06-14T00:00:00Z  
**Depth:** standard  
**Files Reviewed:** 6  
**Status:** issues_found

## Summary

The plan correctly identifies the diagnosed root cause: `src/fin_prediction/__main__.py` never imports `fin_prediction.agents`, so the module-level `register_agent(...)` side-effect in `technical_analyst.py` does not run and the fan-out node logs `no_agents_registered`. Adding the import to `__main__.py` will make the current `python -m fin_prediction` entry point (and the installed `fin-prediction` console script, which points to `fin_prediction.__main__:main`) discover the technical analyst.

However, the plan has executability and completeness gaps:

- The regression test, as specified, may not reliably fail before the fix unless it runs in a clean interpreter.
- The fix is scoped narrowly to `__main__.py`, leaving other launch paths that import `app` directly without an agent registration guarantee.
- The plan does not acknowledge or scope out the other UAT-reported symptoms (`ingest_db_unavailable`, missing `prediction_cycles` table), which could confuse execution or downstream verification.

## Warnings

### WR-01: Regression test lacks isolation guarantee

**File:** `.planning/phases/03-technical-analysis-agent/03-04-PLAN.md:25-33`  
**Issue:** Task 2 says to add a test that imports the CLI entry path and asserts `technical_analyst` is in `get_registered_agents()`. The plan does not require the test to run in a fresh interpreter or to protect against prior imports of `fin_prediction.agents`. If the same test process has already imported the agents package (for example, via `test_technical_analyst.py` test functions or any other module), the registry will already contain `technical_analyst`, so the test could pass even before the `__main__.py` import is added. This undermines the acceptance criterion "Test fails before Task 1 and passes after Task 1."

**Fix:** Implement the regression test with a subprocess so it executes in a clean interpreter where no module has imported `fin_prediction.agents` yet:

```python
import subprocess
import sys


def test_cli_import_registers_technical_analyst():
    code = (
        "import fin_prediction.__main__\n"
        "from fin_prediction.orchestration.registry import get_registered_agents\n"
        "assert 'technical_analyst' in get_registered_agents(), 'technical_analyst not registered'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
```

Alternatively, place the test in a dedicated `tests/test_cli_registration.py` that has no other agent imports and run it in isolation.

### WR-02: Fix is scoped only to `__main__.py`

**File:** `.planning/phases/03-technical-analysis-agent/03-04-PLAN.md:15-19`  
**Issue:** The plan adds the agents import only to `src/fin_prediction/__main__.py`. Because `pyproject.toml` defines the installed console script as `fin_prediction.__main__:main`, this does cover both `python -m fin_prediction` and `fin-prediction`. However, any code path that imports `fin_prediction.cli.app:app` directly (programmatic reuse, future entry points, tests that import `app` directly) will still fail to register agents. The root cause is fixed for the current CLI but not for all CLI launch paths.

**Fix:** Also add `import fin_prediction.agents` (or `from fin_prediction import agents`) in `src/fin_prediction/cli/app.py` near the top, or in `src/fin_prediction/__init__.py`, so agent registration happens whenever the CLI app or package is imported.

### WR-03: Plan does not address other UAT-reported symptoms

**File:** `.planning/phases/03-technical-analysis-agent/03-UAT.md:22-23,64-70`; `.planning/phases/03-technical-analysis-agent/03-04-PLAN.md:9-12`  
**Issue:** The UAT also reports `ingest_db_unavailable` and `prediction_cycles table does not exist`. The plan correctly attributes the empty `agent_reports` to the missing import, but it does not explicitly scope out these secondary symptoms or add any tasks to confirm they are non-fatal. An executor might spend time re-debugging the same log lines or wrongly treat them as separate blockers.

**Fix:** Add a note to the plan (for example, in the Root Cause or Risk section) stating:

- `ingest_db_unavailable` is a non-fatal warning: `ingest_node` catches the exception, logs it, and returns `market_data_loaded=False`, allowing the graph to continue to the agent fan-out.
- The missing `prediction_cycles` table causes `_persist_cycle` to log a warning and skip persistence; the cycle result is still returned.

If either of those behaviors changes or becomes a blocker later, they should be tracked as separate tasks.

## Info

### IN-01: Acceptance criterion omits ticker-universe prerequisite

**File:** `.planning/phases/03-technical-analysis-agent/03-04-PLAN.md:21-23`  
**Issue:** The acceptance criterion says to run `python -m fin_prediction predict AAPL`. The ingest node validates the ticker against `Settings.load().tickers` before reaching the agent. If `AAPL` is not configured or the settings source is unavailable, the command will abort with a validation error regardless of the registration fix.

**Fix:** Add a prerequisite to Task 3 / Verification: "The chosen ticker must be present in the configured ticker universe and `Settings.load()` must succeed."

---

_Reviewed: 2026-06-14T00:00:00Z_  
_Reviewer: the agent (gsd-code-reviewer)_  
_Depth: standard_
