# Changelog

All notable changes to `AgentUiUxFramework` will be documented in this file.

## [0.1.0] - 2026-12-07

### Added
- **Zero-Dependency Python CLI (`uux.py` / `uiux`)**:
  - `uux verify-spec`: Enforces 7 mandatory frozen UI/UX spec sections, blocks vague aesthetic phrases (Chinese & English), and requires concrete numeric tokens (`WxH`, `#RRGGBB`, `px`, `ms/s`).
  - `uux parity`: Pure-stdlib 8-bit RGB/RGBA PNG reader/writer + optional Pillow upgrade + full-frame & `3x3` block-wise Pearson/MAE visual parity gate + side-by-side comparison generator.
  - `uux resolve-profile`: Verifies project `Docs/Current/ui-profile.md` against `project-fingerprint.md`, `acceptance_sha256`, and in-project relative paths.
  - `uux selftest`: Fault-injection self-tests + repository-wide zero-PII hygiene scanner.
- **Framework Methodology & Templates**:
  - `framework/roles/ux-ui-director.md`: Two-stage UX/UI Aesthetic Director role specification (`Stage A` frozen spec -> `Stage B` runtime visual acceptance).
  - `framework/templates/frozen-ui-spec.md` & `framework/templates/ui-profile.template.md`.
  - `framework/acceptance/five-round-system.md`: Five-round acceptance methodology (`R1 -> R5`).
  - `framework/domains/11-domain-handbook.md`: 11-domain game & interactive UI/UX handbook (70-20-10 hierarchy, CJK typography, 6-state matrix, 3D/VFX layering, platform compliance).
- **Drop-In Runtime Adapters & Agent Skills**:
  - `adapters/unity-ugui/UiAcceptanceGates.cs`: Pure Unity uGUI C# runtime/EditMode layout & visual defect scanner (reflection-compatible with TextMeshPro).
  - `adapters/web-h5-minigame/checklist.md`: Web / H5 / Canvas / MiniGame structural & safe-area checklist.
  - Portable `SKILL.md` bundles under `skills/ui-ux-engineering/` and `skills/unity-ui-acceptance/`.
