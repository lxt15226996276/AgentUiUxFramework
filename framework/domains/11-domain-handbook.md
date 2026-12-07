# 11-Domain Constrained UI Presentation Engineering Handbook

> **Evolution Philosophy — "Constraint First, Freedom Second"**:
> - **Phase 1 (Constrained Replication / Standardization)**: Ban freehand AI improvisation. Build visual tokens, atomic components, deterministic coordinate/shader mappings, and R1–R5 automated gates against real reference baselines.
> - **Phase 2 (Autonomous Original Design)**: Once tokens, component libraries, and machine gates catch regressions automatically, unleash original design exploration on top of a rock-solid engineering floor.

---

## The 11 Presentation Domains

### 1. Visual Token System
Centralize all visual constants into a single theme asset (`ScriptableObject` in Unity / CSS custom properties in Web) — never scatter hardcoded `new Color(...)` or magic pixel literals:
- **Color Semantics**: `Surface.{Backdrop, Card, InputWell, ModalDim}`, `Accent.{Primary, Secondary, Highlight}`, `State.{Success, Warning, Danger, Disabled}`, `Faction.{Ally, Enemy, Neutral}`.
- **Typography Scale (1080p base)**: `Display 34px`, `H1 28px`, `H2 22px`, `Body 18–20px`, `Caption 14–16px`, `Badge 12–14px`.
- **Spacing & Grid**: `4px / 8px` step grid (`4, 8, 12, 16, 24, 32px`).
- **9-Slice Borders**: Explicit `(left, bottom, right, top)` insets; zero-border sprites default to `Simple`.
- **Material States**: `Default`, `Grayscale` (disabled), `Additive` (glow), `CircleMask` (avatars).

### 2. Atomic Component Hierarchy (`Atoms -> Molecules -> Organisms`)
- **Atoms**: `UiButton` (Primary/Secondary/Danger/Icon + `0.95x` press feedback + click SFX), `UiInputField`, `UiToggle`, `UiSlider`, `UiBadge`, `UiCooldownMask` (`Radial360`), `UiAvatar`.
- **Molecules**: `TopCurrencyBar`, `ListRowItem`, `HeroCard`, `SkillSlot`, `FloatingCombatText`, `UnitHealthBar`.
- **Organisms (Panels)**: Full-screen root stretch `(0,0)->(1,1)`; deterministic prefix naming (`Btn_`, `Txt_`, `Img_`, `Input_`, `Tog_`, `Scroll_`, `Grid_`, `Root_`, `Fx_`).

### 3. Multi-Resolution & Safe-Area Adaptation
- **Deterministic Legacy Scaling Formula**: When migrating legacy `768p` (`manualHeight = 768`) layouts to `1920x1080` (`ScaleWithScreenSize`, `match = 0.5`), multiply coordinates and dimensions by **`1080 / 768 = 1.40625`** — never copy raw `768p` pixels into `1080p` canvases.
- **4 Mandatory Viewport Classes**: `1920x1080` (16:9), `1280x720` (compact), `2340x1080` (ultrawide notch safe-area + `EnvelopeParent` backdrop), `1024x768` (4:3 tablet edge-HUD collision check).
- **Scroll Masking**: Standardize on `RectMask2D` rather than legacy stencil `Mask + Sliced Image`.

### 4. Interaction & Raycast Whitelist
- Single global `EventSystem`; **whitelist `RaycastTarget = true` strictly on interactive controls and intentional modal dimmers**.
- Encapsulate compound gestures once: Long-Press tooltip, Double-Tap action, Drag-and-Drop slot, Async Re-Entrancy Lock, and Keyboard/Gamepad action bindings.

### 5. Motion, Particles, Shaders & Audio
- **UI + 3D Particle Interleaving**: Never cram 3D `ParticleSystem`s into `ScreenSpaceOverlay`. Use `ScreenSpaceCamera` (`DepthOnly`) + `ParticleSystemScalingMode.Hierarchy` + explicit `sortingOrder`.
- **3D Character + 2D UI Mixed Composition**: Keep 10%–15% top/bottom breathing room (never crop head/feet), slight `15°` three-quarter angle, warm-key / cool-rim / soft-fill 3-point lighting, and hide 2D fallback portraits while the 3D rig is active.
- **Axisymmetric 3D Transient VFX**: Never parent a single flat quad vertical beam under a yaw-rotating entity (becomes invisible at `90°` grazing camera angles); use axisymmetric cylinders/rings or camera-facing billboards.

### 6. 6-State Coverage Matrix
Every interactive control and data panel must explicitly account for: `Normal`, `Hover/Focused`, `Pressed`, `Disabled`, `Empty`, `Loading/Error` (mark `N/A` where inapplicable; single-state happy-path delivery is rejected).

### 7. Localization & Glyph Safety
Dynamic CJK SDF fallback font wired globally; automated per-character glyph check prevents `□□` missing-character boxes; single-owner text binding prevents template static keys from overwriting runtime values on `OnEnable`.

### 8. Performance & Pooling
Async asset loading with cancellation/deduplication on rapid tab switches; `GameObject` pooling for list cells, damage floaters, and health bars (zero per-frame GC allocations); UI atlases enforce `mipmapEnabled = false`.

### 9. Camera & Fog Preflight (3D Stages)
Before freezing a 3D stage or battle camera, preflight target bounding boxes for **viewport projection (`x, y in [0.05, 0.95]`)** AND **fog depth (`distance < fogEnd`)** so distant landmarks aren't swallowed by near fog.

### 10. Foolproof 8-Step Execution SOP (For Lower-Tier / Fast Models)
`Step 0` Preflight environment -> `Step 1` Capture live reference truth (frames + render/camera/material JSON) -> `Step 2` Extract structural hierarchy & 9-slice borders -> `Step 3` Place assets into strict typed folders with enforced importer settings -> `Step 4` Apply deterministic conversion tables -> `Step 5` Build via repeatable code/editor builder (never unrepeatable manual Inspector clicks) -> `Step 6` Run R1 automated gates -> `Step 7` Capture `1080p` + `720p` + `t1/t2` screenshots, run `uux parity`, and visually inspect before reporting done.

### 11. Post-Milestone Flywheel
At the end of every UI milestone, record **(a) reusable aesthetic patterns**, **(b) legacy anti-patterns intentionally corrected** (e.g., over-saturated fog or cramped hitboxes), and **(c) at least one new automated assertion** promoted from real review rejections.
