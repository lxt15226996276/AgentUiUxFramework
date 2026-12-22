# Changelog

All notable changes to `AgentUiUxFramework` will be documented in this file.

## [0.2.6] - 2026-12-22

### Added
- **紧凑验收摘要输出（`uiux/cli.py`、`tests/test_uiux.py`）**：`uux parity` 新增 `--compact` 开关，终端仅输出包含真实 `locked_spec_sha256`、`critical_passed`、`coverage_mode` 与像素关键指标的精简摘要（配合 `--out-json` 落盘完整证据），并补充正反例回归测试（`selftest` 59/59、`unittest` 20/20）。

## [0.2.5] - 2026-12-22

### Security & Verification Hardening
- **审方独立双锚校验与不可变字节读取（`uiux/visual_parity.py`、`uiux/cli.py`）**：每张对比图仅单次读入不可变字节（`ref_bytes`/`cur_bytes`）消除 `ref_sha256` 哈希与 PNG 解码之间的 TOCTOU 窗口；CLI 新增 `--expect-lock-sha256` 与 `--expect-ref-sha256` 审方独立锚点参数，并将规范化 `locked_spec_sha256` / `ref_sha256` 写入 `locked_meta`。
- **严格锁信封与三档诚实覆盖态**：拒绝缺 `viewport`/`state` 的裸列表、JSON `null` 或非字符串 `state` 伪标 `locked`；仅当双锚均通过核验时报告 `coverage_mode = "locked"`（`anchor_verified = true`），否则如实降为 `locked_unanchored` 或 `invalid_locked`（`passed = false` / `exit = 1`）。`uux selftest` 扩充至 59 项。

## [0.2.4] - 2026-12-22

### Added
- **审方冻结关键区锁（`--locked-regions`）**：支持按 `viewport × state × unique_id × bbox` 冻结 UI 验收关键区清单，拦截删除小元素后传重复区域、空列表或移位框伪造通过的绕过路径。

## [0.2.3] - 2026-12-21

### Fixed
- **跨分辨率（如 `+1px` 尺寸差异）原生 `12×12` 局部前景门禁防降采样绕过（`uiux/visual_parity.py`）**：当候选图与参考图分辨率不一致（例如 `2561×1440` vs `2560×1440`）且参考图 `<=10M` 像素时，改为对齐至参考图原生分辨率执行 `12×12` 滑窗检测，彻底封堵因相差 1 像素退回 `360×204` 缩略图稀释小图标删失的漏洞。

## [0.2.2] - 2026-12-21

### Fixed
- **RGB `tRNS` 透明键双底幕对账（`uiux/visual_parity.py`）**：标准库 PNG 解码器新增 `color_type=2`（8-bit RGB）`tRNS` 透明色键解析；Pillow 分支改为对转换后 `RGBA` 像素无条件扫描透明通道，彻底封堵“黑色元素靠 RGB `tRNS` 变全透明在黑底幕下漏检”的盲区。
- **冻结规格单反作弊加固（`uiux/spec_check.py`）**：7 大必填章节要求由 **7 行互不重叠的独立标题/条目** 分别满足（拦截单行堆砌 7 词伪造）；`NEGATED_CONTEXT` 缩小到分句级（拦截“严禁 A；整体做得更高级一点”同行混带）；`--replicate` 下未决 `MISSING` 改为大小写不敏感匹配。
- **Unity `UiAcceptanceGates.cs` 与 CLI 保护**：`HasCharacter(c, true, false)` 保持回退字库查找同时禁止在只读 EditMode 测试中写脏动态字体资产；隐形全屏拦截器计入父级 `CanvasGroup`（`alpha` 累乘与 `blocksRaycasts` 判断）；`uux parity` 拒绝 `--out-img` / `--out-json` 覆盖输入截图，`uux.py` 默认禁用 `.pyc` 字节码。

## [0.2.1] - 2026-12-20

### Fixed
- **RGBA 双底幕（黑底 `0` + 白底 `255`）透明消失检测（`NEW-04`）**：修复任意颜色 UI 元素因 `alpha=0` 消失时的漏检问题。
- **1920×1080 参考 Canvas 临时实例化投影测量（`W15` / `NEW-09`）**：`UiAcceptanceGates.cs` 在 `try/finally` 内实例化 Prefab 并强制刷新布局，准确测量 Stretch 锚点真实屏幕投影面积。
- **`resolve-profile --strict` 与边界校验（`NEW-03` / `NEW-12` / `NEW-13`）**：拦截空指纹标记、子串伪造、浮点负坐标关键区跳过及复刻规格单裸 `MISSING` 放行。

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
