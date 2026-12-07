---
name: unity-ui-acceptance
description: Five-round machine-verifiable acceptance system (R1 Engine Assertions -> R2 Pixel Self-Check -> R3 3x3 Baseline Parity -> R4 Real-Input Verification -> R5 Ratchet Archive) for Unity uGUI panels, HUDs, 3D previews, and VFX overlays. Translates "human-obvious" visual defects—collapsed layouts, white blocks, text clipping, misaligned spacing, stretched icons, and invisible raycast blockers—into deterministic gates.
---

# Unity uGUI Five-Round Acceptance Skill

## Core Principle

> **"Looks fine in code" is not evidence.** Every "human-obvious" Unity uGUI defect maps to a deterministic runtime invariant. Run all five rounds (`R1 -> R5`) before signing off any panel or HUD change.

---

## The Five Rounds

### R1 — Engine & Layout Structural Assertions (`UiAcceptanceGates.cs`)
Drop `adapters/unity-ugui/UiAcceptanceGates.cs` into your EditMode/PlayMode test assembly and call `UiAcceptanceGates.ScanHierarchy(panelRoot, viewRect)` **after** `Canvas.ForceUpdateCanvases()`:

1. **Zero Collapsed Rects**: Active visual/interactive nodes must satisfy `rect.width >= 2f && rect.height >= 2f`.
2. **Zero White Untextured Blocks**: Enabled `Image` with `sprite == null` and bright opaque tint (`alpha > 0.05`, luminance `> 0.85`) is flagged unless named `Bg_Dim*` / `Solid_*`.
3. **9-Slice Integrity**: `Image.Type.Sliced` on a sprite whose `border.sqrMagnitude < 0.01f` is flagged immediately.
4. **Aspect Preservation**: Non-sliced icon sprites (`max(w, h) <= 256`) whose rendered aspect diverges `> 18%` from sprite aspect without `preserveAspect` are flagged.
5. **Text Overflow & Missing Glyphs**: `Text` / `TMP_Text` containing `□` / `\uFFFD` or exceeding rect bounds (`preferredWidth > rect.width + 2f`) is flagged.
6. **Minimum Hitbox (`44x44`)**: Every active `Selectable` (`Button`, `Toggle`, `Slider`, `InputField`) meets `44x44` screen units.
7. **Invisible Raycast Blocker Audit**: Non-interactive graphics covering `> 25%` of the viewport with `raycastTarget == true` (outside `Bg_Dim*` / `Blocker*` / `Mask*`) are flagged.
8. **Sibling Grid Rhythm**: Horizontal/vertical sibling rows must align on baseline (`<= 2px` drift) and uniform gaps (`<= 3px` drift).

### R2 — Multi-Viewport Pixel Self-Check
- Capture composited Game View screenshots (`ScreenCapture` or camera stack render, never scene-view gizmos) at `1920x1080`, `1280x720`, and `2340x1080`.
- Verify zero magenta missing-shader pixels (`R > 240, G < 20, B > 240`), zero `□□` boxes, and 70-20-10 visual hierarchy balance.
- **3D Preview & Camera Preflight**: Check `Camera.farClipPlane`, `RenderSettings.fog`, lighting rig, and 10%–15% head/foot framing margin so 3D characters never clip into fog or panel chrome.

### R3 — Full-Frame + 3x3 Block-Wise Visual Parity
Run:
```bash
python uux.py parity --ref <baseline.png> --cur <current.png> --out-img <sbs.png> --out-json <parity.json>
```
- Inspect `worst_block` (`row`, `col`, `pearson`, `mae`). A single failed cell in the `3x3` grid blocks delivery even if `overall.pearson` exceeds `0.85`.

### R4 — Real-Entry Interaction & Temporal Proof
- Boot through the real entry flow defined in `Docs/Current/ui-profile.md` (do not instantiate isolated prefabs without `CanvasScaler` / `EventSystem`).
- Exercise all 6 states (`Normal`, `Hover`, `Pressed`, `Disabled`, `Empty`, `Error`) + click-outside / `ESC` close behavior.
- For rotating 3D models, shaders, or idle animations, capture `t1` and `t2` separated by `>= 1000ms` and verify nonzero pixel delta inside the preview ROI.

### R5 — Post-Mortem Ratchet
- Every visual defect caught by human review must be encoded into `UiAcceptanceGates.cs` or the project's frozen spec template before closing the task.
