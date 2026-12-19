# Frozen UI/UX Specification — <Module / Panel Name>

> Validate before handing off to implementation: `python uux.py verify-spec <this-file.md>`

## 0. Replication Source Baseline (replication tasks only)
- **Mandatory visual baseline**: attach the ORIGINAL rendered reference image(s) (live capture, or a 1:1 atlas-composited reconstruction) of every replicated panel/HUD as `ref/*.png`. Coordinate/JSON truth alone supports structural checks — it is **not** an acceptance baseline for art fidelity.
- **Art sourcing**: all base plates, frames, icons, bars and badges MUST come from the source project's atlas slices or original assets. Procedural solid-color `Paint + Edges()` plates standing in for original chrome are a **P0 rejection** (full-screen modal dimmers and masks exempt).
- **Parity reference**: the R3 `--ref` image MUST be the original rendering (or atlas composite), never the new project's own earlier screenshot.
- **Compromise disclosure = escalation**: any deviation (reused icons, simplified plates, code-drawn placeholders) is frozen into this spec with an explicit reviewer ruling **before** construction; undisclosed deviations found at review are automatic rejections.

## 1. Canvas & Safe-Area Adaptation
- **Reference Resolution**: `1920x1080` (`ScaleWithScreenSize`, `matchWidthOrHeight = 0.5`)
- **Required Test Viewports**: `1920x1080` (16:9 baseline), `1280x720` (compact), `2340x1080` (ultrawide safe-area)
- **Safe-Area Insets**: Left/Right notch inset `>= 48px`, bottom home-bar inset `>= 34px`, top-right platform capsule reserve `120x44px`
- **Root Anchors**: Modal dimmer full-stretch `(0,0)->(1,1)`; dialog card center-anchored `(0.5, 0.5)` size `960x620px`

## 2. Visual Hierarchy & 70-20-10 Layout Grid
- **70-20-10 Ratio**: 70% dark low-saturation surface, 20% secondary frame & dividers, 10% gold primary CTA
- **Grid & Spacing**: `8px` base grid; card outer padding `24px`, list row gap `12px`, icon-to-label gap `8px`
- **Baseline Split**:
  - *This Task P0 Redlines*: Zero new aspect stretching, zero text clipping, zero raycast leaks
  - *Inherited Asset Baselines*: Keep legacy icon native `64x64px` ratio (`preserveAspect = true`)

## 3. Color, Material & 9-Slice Borders
- **Surface Tokens**: Modal dimmer `#080C14E0` (`Alpha = 0.88`), Card body `#161E2EFF`, Input well `#0F1420FF`
- **Accent & Semantic Tokens**: Primary CTA `#E6A13CFF`, Secondary `#3A4A6BFF`, Danger `#D94848FF`, Disabled `#5A6270FF`
- **9-Slice Rules**: Card frame border `(20, 20, 20, 20)px`; any `Image` without a valid nonzero border MUST use `Image.Type.Simple`

## 4. Typography & CJK Glyph Coverage
- **Font Asset**: Dynamic CJK SDF font with fallback enabled (zero `□□` missing-glyph boxes)
- **Type Scale (max 3 tiers)**: Title `28px` Bold (`#FFF6E0FF`), Body `18px` Regular (`#D8E0F0FF`), Caption/Badge `14px` (`#9AA6BFFF`)
- **Readability**: Contrast `>= 4.5:1`; text over textured artwork carries `1px` drop shadow `#000000BF`
- **Overflow Policy**: Single-line names truncate with ellipsis at `180px`; currency values abbreviate (`1.2K` / `3.5M`)

## 5. Interaction, 6-State Matrix & Raycast Whitelist
- **Control 6-State Coverage**:
  - `Normal`: base token color, scale `1.0`
  - `Hover`: brightness `+8%`
  - `Pressed`: scale `0.95` over `80ms`
  - `Disabled`: grayscale material + `#5A6270FF`, blocks action with toast reason
  - `Empty`: centered empty-state illustration + `18px` guidance label
  - `Error`: `#D94848FF` inline border + retry button
- **Raycast Whitelist**: Only `Btn_*`, `Tog_*`, `Input_*`, `Scroll_*`, and modal `Bg_Dim` enable `RaycastTarget`; all decorative frames/icons/labels MUST set `RaycastTarget = false`
- **Minimum Hitbox**: `44x44px` on all tappable controls

## 6. Motion, 3D/VFX & Temporal Rhythm
- **Modal Transition**: Open `180ms` ease-out cubic (`scale 0.92 -> 1.0`, `alpha 0 -> 1`); close `140ms` ease-in
- **3D / Particle Layering (if present)**: Render via `ScreenSpaceCamera` + `ParticleSystemScalingMode.Hierarchy`; 3D character idle rotation `12 deg/s` with 10%–15% head/foot breathing margin

## 7. Mandatory Acceptance Screenshots & Parity Checklist
- [ ] `1920x1080` runtime composited screenshot (`Normal`, `Empty`, `Disabled` states)
- [ ] `1280x720` runtime composited screenshot verifying zero text clipping or overlap
- [ ] Animated / 3D elements: two-frame `t1` and `t2` (`delta >= 1000ms`) proving real motion
- [ ] Visual parity report (`python uux.py parity --ref <ref.png> --cur <cur.png>`) with `overall >= 0.75` and `worst_block >= 0.60`
