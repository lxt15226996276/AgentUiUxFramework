# Community Flywheel — Turning Visual Pitfalls into Shared Machine Gates

UI/UX regressions in AI-assisted development repeat across teams and engines: a corner badge vanishes while global SSIM stays at `0.85`, an un-sliced sprite stretches into blurry bars, a full-screen decorative `Image` silently eats all clicks, or a 3D character preview drowns in scene fog.

`AgentUiUxFramework` is designed as an **open community ratchet**: when one developer or studio catches a visual failure mode once, we turn it into a deterministic check so no agent ships that defect again.

---

## Three Ways to Contribute Battle-Tested Experience Back

### 1. New Structural Assertions (R1 Engine Adapters)
Found a visual defect that slipped past existing R1 checks?
- **Unity uGUI**: Add a deterministic EditMode NUnit `[Test]` gate to `adapters/unity-ugui/UiAcceptanceGates.cs` (e.g., `R1_CanvasGroupZeroAlpha_MustNotBlockRaycasts`, `R1_ScrollRect_MustHaveViewportMask`), or contribute a standalone PlayMode post-layout/raycast scanner under `adapters/unity-ugui/`.
- **New Runtime Stacks**: Contribute drop-in R1 adapters under `adapters/<stack>/`:
  - `adapters/web-playwright/` (DOM bounding-box overlap, computed contrast, z-index click-interception)
  - `adapters/unreal-umg/` (DPI curve scaling, safe-zone anchor audit)
  - `adapters/godot-control/` (`Control` minimum size, `mouse_filter = MOUSE_FILTER_IGNORE` whitelist)
  - `adapters/flutter/` (`RenderFlex` overflow & `Semantics` tap target `48x48` gates)

### 2. Spec Linter Signals & Anti-Handoff Rules (`uiux/spec_check.py`)
Notice phrases in specs that consistently cause lower-tier coding models to hallucinate bad layouts?
- Propose additions to `VAGUE_PATTERNS` or `NUMERIC_SIGNALS` in `uiux/spec_check.py`.
- Every new pattern MUST include:
  1. A positive fault-injection case (proving the bad phrase is blocked), and
  2. A negative/negated case (proving legitimate technical prose and explicit `"Never use ..."` warnings are not false-positived).

### 3. Domain Playbooks & Frozen Spec Archetypes (`framework/templates/`)
Have a battle-tested layout recipe for a specific genre or view archetype (e.g., RTS HUD minimap + resource bar, RPG inventory grid + tooltip clamp, mobile portrait card shop, accessibility high-contrast HUD)?
- Submit a quantified, zero-PII template under `framework/templates/` and verify it passes `python uux.py verify-spec <template.md>`.

---

## Contribution Hygiene Gates (Mandatory Before PR)

Every contribution runs through two zero-dependency commands locally:

```bash
python uux.py selftest
python -m unittest discover -s tests -v
```

Both commands verify:
- Fault-injection alarms actually ring when mutated inputs are fed in (`selftest`).
- Zero personal paths, studio codenames, or credentials exist anywhere in the repository.
