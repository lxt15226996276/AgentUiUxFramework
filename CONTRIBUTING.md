# Contributing to AgentUiUxFramework

Thank you for helping turn "human-obvious" UI/UX failures into deterministic machine gates for AI coding agents!

## What We Welcome

1. **R1 Structural Gates (`adapters/`)**:
   - Additional Unity uGUI / UI Toolkit / TextMeshPro checks in `adapters/unity-ugui/UiAcceptanceGates.cs`.
   - New stack adapters (`adapters/web-playwright/`, `adapters/unreal-umg/`, `adapters/godot-control/`, `adapters/flutter/`).
2. **Stage-A Spec Linter Improvements (`uiux/spec_check.py`)**:
   - New ambiguous-handoff patterns (`VAGUE_PATTERNS`) or token signals (`NUMERIC_SIGNALS`) backed by real agent failure cases.
3. **Quantified Frozen Spec Archetypes (`framework/templates/`)**:
   - Reusable, numeric UI/UX spec templates for common layouts (HUDs, inventory grids, dialog trees, mobile safe-area shops) that pass `python uux.py verify-spec`.

## Local Pre-PR Checklist

`AgentUiUxFramework` uses **zero external dependencies** (pure Python `>= 3.10` standard library):

```bash
# 1. Fault-injection self-tests + repo-wide zero-PII hygiene scan
python uux.py selftest

# 2. Verify canonical frozen spec template
python uux.py verify-spec framework/templates/frozen-ui-spec.md

# 3. Full unit test suite with strict warning gates
python -W error::ResourceWarning -W error::DeprecationWarning -m unittest discover -s tests -v
```

See [docs/community-flywheel.md](docs/community-flywheel.md) for how to distill a real-world visual bug into a shared machine check.
