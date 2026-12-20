# Five-Round UI Delivery Acceptance System (R1–R5)

> **Core Premise**: *"Human instant visual judgement = implicit measurement + prior experience."*
> ~90% of recurring AI UI defects (collapsed layouts, white blocks, text overflow, uneven spacing, invisible click blockers, broken 9-slices) can be translated into deterministic machine assertions; the remaining ~10% (silhouette balance, visual hierarchy, temporal rhythm) are governed by 3×3 block parity and two-stage blind visual review.

---

## Overview of the Five Rounds

| Round | Method | Defect Class Eliminated |
|---|---|---|
| **R1 · Structural Assertions** | 17-check R1 spec (`UiAcceptanceGates.cs` ships 7 EditMode Prefab/Script `[Test]` gates + project PlayMode layout/`firstHit` checks) | Layout collapse, bounds overflow, untextured plates, missing `Sliced` borders, null particle textures, missing CJK glyphs, invisible raycast blockers |
| **R2 · Pixel & Frame Inspection** | Real runtime screenshots + crop zoom + HSV white-block & luma scan | Missing backdrops, z-order bleed-through, awkward silhouette balance, mid-transition capture artifacts |
| **R3 · 3×3 Block Baseline Parity** | `uux parity` full-frame + 3×3 grid Pearson/MAE + side-by-side sheet | *"Fix A, break B"* regressions and localized corner defects masked by high global averages |
| **R4 · Real Input & Business Loop** | Real pointer raycast (`firstHit`) + `A -> B -> A` state & reject/reset branches | `onClick.Invoke()` false passes, double-click re-entrancy, stale callbacks surviving panel reset, multi-writer text overwrites |
| **R5 · Fault-Injection & Flywheel** | Temporary fault lab + pitfall promotion into permanent gates | Untested "always-green" assertions and recurring cross-project mistakes |

---

## R1 · The 17 Deterministic Structural Checks

> **Implementation boundary (`adapters/unity-ugui/UiAcceptanceGates.cs`)**: The C# file shipped in this repository is a drop-in **EditMode NUnit Prefab & Script gate template** (`Assets/Tests/Editor/UiAcceptanceGates.cs`, requires `UnityEditor`, `NUnit`, and `Unity.TextMeshPro`) covering **7 static `[Test]` gates** out of the box—checks **#6, #12, #16, #17** below plus duplicate sibling action-slot sprite detection and private agent path hygiene (with `BanSpritelessOpaquePlates` and `BanDuplicateSiblingActionSprites` defaulting to `false` for greenfield projects; set `true` for replication projects). Dynamic post-layout checks (**#1–#5, #7–#11, #13–#15**) depend on live `CanvasScaler` resolution and `EventSystem` raycasts and must be executed in the target project's PlayMode test harness after `Canvas.ForceUpdateCanvases()`.

1. **LayoutGroup Collapse (P0)**: `childControlWidth/Height` enabled while child lacks `LayoutElement` or valid `Sprite` -> collapses to `0px`.
2. **Uneven Sibling Spacing (P1)**: Adjacent spacing variance inside a layout group `> 2px`.
3. **Cross-Axis Off-Center (P1)**: Child centerlines deviate `> 2px`.
4. **Inconsistent Button Font Sizes (P1)**: Non-modal font sizes across sibling buttons (`Badge`/`Count` exempted).
5. **Off-Center Button Labels (P1)**: Label center deviates `> 3px` from button visual center.
6. **Invisible Full-Screen Raycast Blocker (P0)**: `alpha < 0.02` + screen coverage `> 80%` + `raycastTarget == true` (excluding intentional modal dimmers).
7. **Unintended Solid Overlap (P2)**: Sibling solid graphics overlap `> 25%`.
8. **Aspect-Ratio Distortion (P1)**: Rect aspect ratio deviates `> 25%` from source sprite without `preserveAspect`.
9. **Unclickable Button (P0)**: Button subtree has zero `raycastTarget` graphics.
10. **Visual-Free Button (P1)**: Both `targetGraphic` and self `Graphic` are null.
11. **Text Exceeding Parent Container (P1)**: Text rect exceeds parent rect `+ 4px`.
12. **Untextured Plate Suspect (P0)**: Opaque `Image` with `sprite == null` in **any color** (not just white) serving as a panel chrome/backdrop/frame above ~200x200px-equivalent (whitelist: intentional modal dimmers, masks, and select state visuals). A black plate passes the old white-block check while still reading as "cheap plastic" against original art.
13. **Panel Bounds Overflow (P0)**: Visible child graphic falls outside owning panel rect `± 2px` (enumerate 2 levels deep: `Canvas -> Layer -> Panel`).
14. **Text Preferred-Size Overflow (P1)**: `preferredWidth / preferredHeight` exceeds text rect in Wrap/Truncate modes.
15. **Co-Screen Available Area & `firstHit` Reachability (P0)**: Under maximum content and compact viewport (`1280x720`), permanent HUD + active menu have `0` unintended overlaps and every interactive control's screen center `firstHit` resolves to itself.
16. **`Sliced` Zero-Border Ban (P0)**: `Image.Type.Sliced` with `sprite == null || sprite.border == Vector4.zero` (causes cyan/solid blocks inside `RectMask2D`).
17. **Particle & CJK Glyph Integrity (P0)**: Every `ParticleSystemRenderer` has non-null `mainTexture` + `ScalingMode.Hierarchy` inside UI; every `TMP_Text` character passes `HasCharacter` (`0` `□□` tofu boxes).

---

## R2 · Runtime Pixel & Dual-Dimension Aesthetic Rules

- **Authentic Runtime Frames Only**: Captures must come from real gameplay/navigation flows. Isolated test-rig instantiations prove asset properties only, never delivery acceptance.
- **3-Piece Transition Bundle**: For modals, fades, or thumbnails, submit **(1) post-transition stable Game View + (2) raw generated texture/crop + (3) quantitative Luma/pixel JSON**.
- **Spatial × Temporal Dual Check**: Static screenshots cannot catch a flag or idle animation running `3x` too fast, nor a single-quad VFX turning edge-on (`dot(normal, view) == 0`) to the camera. Animated views require `t1`/`t2` two-frame diffs (`>= 1.0s` apart for loops, `0.15s–0.25s` peak window on/off RT pixel diff for transient VFX).

---

## R3 · 3×3 Block-Wise Visual Parity (`python uux.py parity`)

Global similarity metrics average away localized bugs. Always gate on **both** `overall.pearson` and `worst_block.pearson`:

```bash
python uux.py parity --ref baseline/lobby-1080p.png --cur evidence/lobby-1080p.png \
  --out-img evidence/lobby-side-by-side.png --out-json evidence/lobby-parity.json
```

> **Replication tasks**: the `--ref` image MUST be the ORIGINAL rendering (live capture or atlas-composited reference), never the new project's own earlier screenshot. If no original reference exists yet, art-fidelity parity is **not runnable** — the verdict must say "structure & numbers aligned; art fidelity pending original reference" instead of passing.

---

## R4 · Real Input & State-Loop Discipline

- **`onClick.Invoke()` is NOT an interaction test**: It only calls listeners and bypasses invisible blockers, disabled CanvasGroups, and camera depth mismatches. Always raycast via `EventSystem.RaycastAll` / real pointer events.
- **Three-Layer State Verification**: Verify **(1) rendered pixels**, **(2) underlying business state**, and **(3) downstream consumer** across `A -> B -> A`, reject/cancel, double-click re-entrancy, and close-reopen cycles.
- **Generation-Token Invalidation**: Async hover tooltips, delayed clicks, and confirmation awaits must bind a display generation ID so `Hide()` / scene reset invalidates stale callbacks immediately.

---

## R5 · Gold-Standard Fault-Injection Lab

> *"All checks green ≠ checks effective. An alarm that has never rung is untested."*

Whenever deploying or modifying a UI audit script, instantiate a temporary in-memory fault lab injecting known defects (0-height child, null-sprite white image, zero-border `Sliced` image, full-screen `alpha=0` raycast blocker, overflowing label), assert **100% recall + 0% false positives**, and destroy the temporary objects cleanly.
