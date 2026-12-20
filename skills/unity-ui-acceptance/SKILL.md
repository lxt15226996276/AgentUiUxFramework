---
name: unity-ui-acceptance
description: Five-round machine-verifiable acceptance system (R1 Engine Assertions -> R2 Pixel Self-Check -> R3 3x3 Baseline Parity -> R4 Real-Input Verification -> R5 Ratchet Archive) for Unity uGUI panels, HUDs, 3D previews, and VFX overlays. Translates "human-obvious" visual defects—collapsed layouts, white blocks, text clipping, misaligned spacing, stretched icons, and invisible raycast blockers—into deterministic gates.
---

# Unity uGUI Five-Round Acceptance Skill

## Core Principle

> **"Looks fine in code" is not evidence.** Every "human-obvious" Unity uGUI defect maps to a deterministic runtime invariant. Run all five rounds (`R1 -> R5`) before signing off any panel or HUD change.

---

## The Five Rounds

### R1 — Engine & Layout Structural Assertions (`UiAcceptanceGates.cs` + PlayMode Layout Audit)
1. **Shipped Static EditMode Prefab/Script Gates (`adapters/unity-ugui/UiAcceptanceGates.cs`)**:
   Copy `UiAcceptanceGates.cs` into `Assets/Tests/Editor/UiAcceptanceGates.cs` (Editor NUnit assembly referencing `Unity.TextMeshPro`), configure `PrefabRoots` / `EffectRoots` (and set `BanSpritelessOpaquePlates = true` / `BanDuplicateSiblingActionSprites = true` for replication projects), and run its **7 NUnit `[Test]` gates** in Unity Test Runner:
   - `R1_SlicedImages_MustHaveNonZeroBorder`: `Image.Type.Sliced` must have a non-null `Sprite` with nonzero 9-slice `border`.
   - `R1_SpritelessOpaquePlates_BannedAsPanelChrome` *(opt-in replication flag)*: Opaque sprite-less plates `>= 40,000 px²` (`~200x200`) banned as panel chrome.
   - `R1_SiblingActionSlots_MustNotShareDuplicatePlaceholderSprite` *(opt-in replication flag)*: Sibling `Skill*`/`Action*` slots must not reuse duplicate placeholder `Icon*` sprites.
   - `R1_UiParticles_MustHaveMainTexture_AndHierarchyScaling`: Non-null particle material/`mainTexture` and `ParticleSystemScalingMode.Hierarchy` on UI prefabs.
   - `R1_TmpTexts_MustHaveFontAndAllGlyphs`: Every `TMP_Text` has a non-null `font` and `HasCharacter(c, true, true)` coverage (`0` `□□` tofu boxes).
   - `R1_NoInvisibleFullStretchRaycastBlockers`: Blocks `alpha < 0.02` graphics with `>= 80% x 80%` anchor stretch and `raycastTarget == true` (outside `Selectable` / `Dim*` / `Blocker*`).
   - `R1_Scripts_NoPrivateAgentDirectoryPaths`: Blocks hardcoded `.gemini` / `.codex` / `.claude` / `antigravity/brain` strings in `Assets/Scripts/**/*.cs`.
2. **Project PlayMode Post-Layout & `firstHit` Assertions** (run in live PlayMode after `Canvas.ForceUpdateCanvases()` per the 17-check R1 spec in `five-round-system.md`):
   - **Zero Collapsed Rects**: Active visual/interactive nodes satisfy `rect.width >= 2f && rect.height >= 2f`.
   - **Aspect Preservation**: Non-sliced icons preserve source sprite aspect without `> 25%` distortion.
   - **Text Container & Preferred-Size Bounds**: Rendered `Text` / `TMP_Text` neither overflows parent bounds (`+ 4px`) nor clips `preferredWidth / preferredHeight`.
   - **Minimum Hitbox (`44x44`) & `firstHit` Reachability**: Every active `Selectable` meets `44x44` screen units and `EventSystem.RaycastAll` at its center resolves to itself.
   - **Sibling Grid Rhythm**: Sibling rows align on centerline (`<= 2px` drift) and uniform gaps (`<= 2px` variance).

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
