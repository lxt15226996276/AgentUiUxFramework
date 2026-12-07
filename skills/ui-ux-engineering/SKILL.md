---
name: ui-ux-engineering
description: Two-stage spec-frozen UI/UX engineering workflow for AI coding agents. Freezes a quantified 7-section UI/UX specification (Stage A, validated by `uux verify-spec`) before any UI code is written, then gates delivery on multi-viewport runtime screenshots and 3x3 block-wise visual parity (Stage B, validated by `uux parity`). Use whenever designing, refactoring, or reviewing UI layouts, tokens, HUDs, modals, or interactive views across Unity uGUI, Web/H5, or MiniGame stacks.
---

# UI/UX Engineering Skill (Two-Stage Spec-Frozen Workflow)

## Why This Skill Exists

AI coding agents fail at UI/UX for two predictable reasons:
1. **Vague input prompts** ("make it look more premium", "add appropriate whitespace") cause non-deterministic layout drift across models.
2. **Global screenshot metrics lie**: a full-screen correlation of `0.82` can hide a corner button shrunk `100x`, clipped CJK glyphs (`□□`), or a stretched icon.

This skill enforces a strict separation between **Stage A (Frozen Numeric Spec)** and **Stage B (Runtime Visual Acceptance)**.

---

## Stage A — Freeze the 7-Section Numeric Spec (Before Writing Code)

1. Resolve the project's UI profile if `Docs/Current/ui-profile.md` exists:
   ```bash
   python uux.py resolve-profile --profile Docs/Current/ui-profile.md --acceptance framework/acceptance/five-round-system.md
   ```
2. Draft the panel/screen specification from `framework/templates/frozen-ui-spec.md`. Every spec MUST quantify all 7 sections:
   - **1. Canvas & Safe-Area Adaptation**: Reference `WxH`, `ScaleWithScreenSize` match weight, notch/capsule safe insets in `px`.
   - **2. Visual Hierarchy & 70-20-10 Layout Grid**: 70% surface / 20% secondary frame / 10% primary CTA; `8px` grid spacing tokens; explicit split between *new P0 redlines* and *inherited asset baselines*.
   - **3. Color, Material & 9-Slice Borders**: Explicit `#RRGGBB` / `#RRGGBBAA` tokens; nonzero 9-slice border insets `(L, T, R, B)px` or `Image.Type.Simple`.
   - **4. Typography & CJK Glyph Coverage**: Max 3 font-size tiers in `px`, dynamic CJK fallback (zero `□□`), contrast `>= 4.5:1`, overflow policy.
   - **5. Interaction, 6-State Matrix & Raycast Whitelist**: `Normal / Hover / Pressed / Disabled / Empty / Error`; decorative elements `RaycastTarget = false`; min touch hitbox `44x44px`.
   - **6. Motion, 3D/VFX & Temporal Rhythm**: Easing curves and durations in `ms`/`s`; two-frame `t1/t2` (`>= 1000ms` apart) requirement for animated or 3D views.
   - **7. Mandatory Acceptance Screenshots & Parity Checklist**: Exact viewport list and parity thresholds.
3. Run the machine linter before handing off to implementation:
   ```bash
   python uux.py verify-spec Docs/Specs/<panel-spec>.md
   ```
   - `exit_code = 0` is required to start implementation. Any vague aesthetic phrase or missing numeric signal blocks handoff.

---

## Stage B — Five-Round Runtime Acceptance & 3x3 Visual Parity

Never declare UI work "done" from code inspection or static prefab YAML alone:

1. **R1 Structural & Engine Assertions**: Run `UiAcceptanceGates.cs` (Unity uGUI) or `adapters/web-h5-minigame/checklist.md` (Web/MiniGame) to catch collapsed `RectTransform`s, white untextured blocks, 9-slice misuse, text overflow, aspect distortion, and invisible raycast blockers.
2. **R2 Multi-Viewport Pixel Inspection**: Capture real composited runtime screenshots across baseline (`1920x1080`), compact (`1280x720`), and safe-area (`2340x1080`) viewports.
3. **R3 Full-Frame + 3x3 Block-Wise Visual Parity**:
   ```bash
   python uux.py parity --ref <baseline.png> --cur <current.png> --out-img <diff.png> --out-json <parity.json>
   ```
   Both `overall.pearson >= 0.75` AND `worst_block.pearson >= 0.60` must pass so localized corner defects cannot hide behind high global averages.
4. **R4 Real-Entry Interaction & Motion Proof**: Enter via the real boot/navigation flow; verify 6 states and capture `t1` + `t2` (`delta >= 1000ms`) for any dynamic/3D element.
5. **R5 Post-Mortem Ratchet**: Convert any newly discovered visual defect into a permanent R1 structural check or spec rule so the same UI bug class never ships twice.
