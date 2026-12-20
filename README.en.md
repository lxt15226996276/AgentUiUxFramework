# AgentUiUxFramework — Spec-Frozen, Machine-Verifiable UI/UX Engineering & 5-Round Visual Acceptance for AI Agents

[中文主文档 (README.md)](README.md) · [Community Flywheel](docs/community-flywheel.md) · [Five-Round Acceptance System](framework/acceptance/five-round-system.md) · [11-Domain UI/UX Handbook](framework/domains/11-domain-handbook.md)

> **Core Thesis**: Translate "human-obvious" UI/UX defects—collapsed layouts, untextured white blocks, broken 9-slices, clipped CJK glyphs (`□□`), invisible full-screen click blockers, and corner regressions hidden behind a `0.85` global similarity score—into a **Stage-A Frozen Numeric Spec** before coding and a **Stage-B Five-Round Machine Gate** before sign-off.

---

## Why AI Coding Agents Struggle with UI/UX

Across Unity uGUI, Web/H5, and mobile/WeChat MiniGames, agent-authored UI breaks down at two predictable joints:

1. **Ambiguous Aesthetic Prompts**: Handing phrases like *"make it look more premium"* or *"add appropriate whitespace"* to an execution model produces non-deterministic typography, spacing, and anchor drift.
2. **Blind Verification**:
   - Static build checks and prefab YAML diffs miss runtime `0x0` `RectTransform` collapses, missing-sprite white blocks, and decorative overlays with `RaycastTarget = true` eating clicks.
   - Global SSIM / Pearson correlation averages over the whole screen: an 80% dark backdrop keeps the global score above `0.82` even when a corner CTA or 3D preview shrinks `100x`.

`AgentUiUxFramework` closes both gaps with a **zero-dependency pure-Python stdlib CLI**, a **drop-in Unity EditMode NUnit prefab/script gate template**, and **portable `SKILL.md` agent bundles**.

---

## The AISmartTree Open-Source AI Engineering Suite

`AgentUiUxFramework` works standalone or alongside its two sibling repositories:

| Project | Layer | GitHub Repository |
|---|---|---|
| **AiAgentWorkflow** | Cross-client multi-agent workflow, file-domain concurrency & evidence-graded handoff protocol | https://github.com/lxt15226996276/AiAgentWorkflow |
| **NeverTwice** | Cross-model mistake-prevention engine (hit a pitfall once -> compile deterministic `PreToolUse` / `Stop` hooks across clients) | https://github.com/lxt15226996276/NeverTwice |
| **AgentUiUxFramework** *(this repo)* | Stage-A frozen UI/UX specification linter + Stage-B 5-round structural & `3x3` block-wise visual acceptance | https://github.com/lxt15226996276/AgentUiUxFramework |

---

## Quick Start (Zero Dependencies, Python >= 3.10)

```bash
git clone https://github.com/lxt15226996276/AgentUiUxFramework.git
cd AgentUiUxFramework

# 1. Run fault-injection self-tests + zero-PII repository scan
python uux.py selftest

# 2. Lint a Stage-A frozen UI/UX specification (7 required sections, numeric tokens, zero vague words)
python uux.py verify-spec framework/templates/frozen-ui-spec.md

# 3. Run full-frame + 3x3 block-wise visual parity on PNG screenshots (pure stdlib PNG engine)
python uux.py parity --ref baseline.png --cur runtime.png --out-img diff_sbs.png --out-json parity.json

# 4. Verify a downstream project's ui-profile.md against its project fingerprint & acceptance SHA-256
python uux.py resolve-profile --profile Docs/Current/ui-profile.md --acceptance framework/acceptance/five-round-system.md
```

---

## Architecture Overview

1. **Stage A — Frozen 7-Section Numeric Spec (`uux verify-spec`)**:
   Requires quantified tokens (`WxH` viewports, `#RRGGBBAA` colors, `px` spacing/9-slice borders, `ms/s` motion curves) across Canvas/Safe-Area, 70-20-10 Hierarchy, Color/Material, Typography/CJK, 6-State Interaction/Raycast Whitelist, Motion/3D Rhythm, and Mandatory Evidence Screenshots. Blocks vague phrases automatically.
2. **Stage B — Five-Round Runtime Acceptance (`R1 -> R5`)**:
   - **R1 Structural Engine Assertions**: Full **17-check R1 structural specification** in [five-round-system.md](framework/acceptance/five-round-system.md), paired with a drop-in Unity EditMode NUnit prefab/script template [UiAcceptanceGates.cs](adapters/unity-ugui/UiAcceptanceGates.cs) (`Assets/Tests/Editor/UiAcceptanceGates.cs`, requires `UnityEditor` + `NUnit` + `Unity.TextMeshPro`; ships **7 static `[Test]` gates** including 2 opt-in replication flags `BanSpritelessOpaquePlates` and `BanDuplicateSiblingActionSprites` defaulting to `false`, complemented by project PlayMode layout/`firstHit` checks) and [adapters/web-h5-minigame/checklist.md](adapters/web-h5-minigame/checklist.md).
   - **R2 Multi-Viewport & 3D Camera Preflight**: `1920x1080`, `1280x720`, `2340x1080` safe-area + camera far-clip/fog/framing checks.
   - **R3 Full-Frame + `3x3` Block-Wise Parity (`uux parity`)**: Gates on both `overall.pearson >= 0.75` and `worst_block.pearson >= 0.60` while outputting a side-by-side PNG diff sheet.
   - **R4 Real-Entry Interaction & `t1/t2` Temporal Proof**: Verified through the real boot flow (`uux resolve-profile`) with `>= 1000ms` two-frame motion proof.
   - **R5 Post-Mortem Ratchet**: Every visual defect found in review becomes a permanent R1 assertion or spec rule.

## Contributing

We welcome new R1 runtime adapters (Unreal UMG, Godot Control, Flutter, Playwright DOM), spec linter patterns, and quantified frozen-spec archetypes! See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/community-flywheel.md](docs/community-flywheel.md).

## License

[MIT License](LICENSE)
