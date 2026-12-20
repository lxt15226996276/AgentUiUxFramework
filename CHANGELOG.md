# Changelog

All notable changes to `AgentUiUxFramework` will be documented in this file.
## [0.2.0] - 2026-12-20

### Added
- **Replication Source Baseline（复刻可视化基线；由高保真 HUD 复刻纯色底板事故沉淀）**: `frozen-ui-spec.md` 新增 §0——复刻任务必须附原版渲染参照图（坐标/JSON 真值不算美术保真基线）；底板/框体/图标必须取自原版图集切图，程序纯色画框 P0；parity `--ref` 必须为原版参照；妥协披露须冻结前显式裁决。
- **R1 检查 #12 扩展**: 无 Sprite 不透明底板由"仅白色"扩展为**任意颜色**的面板镀铬件（≥200x200 等效；暗幕/遮罩/选中态白名单）——黑框不再漏网。
- **`R1_SpritelessOpaquePlates_BannedAsPanelChrome` 门禁模板**（`UiAcceptanceGates.cs`）: 复刻模式开关 `BanSpritelessOpaquePlates`（置 true 启用），≥40000px² 无 Sprite 不透明镀铬板编译期拦截。
- **R3 复刻参照规则**: 无原版参照图时 parity 不可运行，结论只能写"结构对齐通过，美术保真待参照"，禁止整体放行。
- **局部前景小图标与关键区门禁（`uux parity`）**：在全图 + `3x3` Pearson 基础上新增双向 `±2px` 容差 + 积分图 `12x12` 滑窗失配检测（默认单通道容差 `48`、窗口失配阈值 `72` 点，拦截 `12x12` 小标记丢失同时放行 `1-2px` 抗锯齿抖动），并支持 `--critical-regions` 与覆盖率缺漏强制报红。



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
  - `adapters/unity-ugui/UiAcceptanceGates.cs`: Unity EditMode NUnit prefab & script static gate template (`Assets/Tests/Editor/`, 7 `[Test]` checks, requires `Unity.TextMeshPro`).
  - `adapters/web-h5-minigame/checklist.md`: Web / H5 / Canvas / MiniGame structural & safe-area checklist.
  - Portable `SKILL.md` bundles under `skills/ui-ux-engineering/` and `skills/unity-ui-acceptance/`.
