# AgentUiUxFramework — 面向 AI 编码智能体的「规格冻结 + 五轮实机视觉验收」UI/UX 工程框架

[English Documentation (README.en.md)](README.en.md) · [社区反哺飞轮 (Community Flywheel)](docs/community-flywheel.md) · [五轮验收体系](framework/acceptance/five-round-system.md) · [11 域 UI/UX 实战手册](framework/domains/11-domain-handbook.md)

> **核心命题**：把「人眼一眼能看出的 UI 丑与坏」（布局塌陷、白块、九宫格拉伸、文字溢出 `□□`、间距失衡、隐形点击拦截器、角落元素缩成一团但全屏相似度高达 `0.85`），全部翻译成**写代码前的量化冻结规格（Stage A）**与**写代码后的五轮机器验收门禁（Stage B）**。

---

## 为什么 AI 写 UI 总是「代码全绿、画面没法看」？

在多模型 / 多智能体协作开发（Unity uGUI、Web/H5、微信/移动端小游戏）中，UI 翻车几乎都集中在两个断裂点：

1. **输入端含糊（审美黑话失真）**：「做得更高级一点」「适当留白」「看着和谐些」交给执行模型后，每次生成的字阶、留白、锚点都会随机漂移。
2. **验收端失明（只验编译或只看全图均值）**：
   - 只跑编译 / Prefab 静态 YAML，抓不到运行时的 `RectTransform` 0 宽高塌陷、未赋贴图大白块、全屏透明 `Image` 吞掉整屏点击；
   - 只算全屏 Pearson / SSIM，背景占 80% 面积就能把分数拉到 `0.82+`，而角落图标缩水 100 倍或按钮文字被截断却完全漏检。

`AgentUiUxFramework` 用 **零第三方依赖（纯 Python 标准库）CLI + 即插即用 Unity EditMode NUnit 门禁模板 + 可移植 Agent Skills** 堵死这两处漏洞。

---

## 与兄弟开源项目的三件套协同（AISmartTree Open-Source Suite）

本仓库与以下两个开源框架组成完整的 AI 工程底座（均可独立零依赖使用，也可组合挂载）：

| 项目 | 解决的核心层 | GitHub 仓库 |
|---|---|---|
| **AiAgentWorkflow** | 跨客户端项目工作流、文件域并发锁、会话交接与证据分级底座 | https://github.com/lxt15226996276/AiAgentWorkflow |
| **NeverTwice** | 跨模型踩坑防复发引擎（一次踩坑 → 确定性 `PreToolUse` / `Stop` 硬拦截，绝不犯第二次） | https://github.com/lxt15226996276/NeverTwice |
| **AgentUiUxFramework** *(本项目)* | UI/UX 量化规格冻结（Stage A）+ 五轮实机结构与 `3x3` 分块像素验收（Stage B） | https://github.com/lxt15226996276/AgentUiUxFramework |

---

## 核心能力一览

### 1. 两阶段权责分离（`UX/UI 审美总监` → `执行智能体`）
- **Stage A — 冻结 7 节量化规格（`uux verify-spec`）**：开工前必须产出覆盖 **画布与安全区、70-20-10 层级与 8px 栅格、色彩与九宫格切片、字体字阶与 CJK 缺字防护、6 态交互矩阵与 Raycast 白名单、动效曲线与双帧节律、必交截图清单** 的冻结文档；任何「更高级一点 / make it pop / 适当留白」等模糊词直接机器拒单。
- **Stage B — 五轮实机验收（`R1 → R5`）**：
  - **R1 引擎/DOM 结构断言**：完整定义 **17 项确定性结构检查规范**（见 [five-round-system.md](framework/acceptance/five-round-system.md)）；随仓附带 Unity EditMode NUnit 预制体/脚本静态门禁模板 [UiAcceptanceGates.cs](adapters/unity-ugui/UiAcceptanceGates.cs)（拷入 `Assets/Tests/Editor/`，依赖 `UnityEditor` / `NUnit` / `Unity.TextMeshPro`，开箱内置 **7 项 `[Test]` 静态检查**——零边框 `Sliced`、UI 粒子主贴图与 `Hierarchy` 缩放、`TMP_Text` 字体与 CJK 缺字框 `□`、隐形全屏 Raycast 拦截器、源码硬编码私有 Agent 目录拦截，以及 2 项默认 `false` 的复刻模式开关 `BanSpritelessOpaquePlates` / `BanDuplicateSiblingActionSprites`）与 [Web/H5/小游戏清单](adapters/web-h5-minigame/checklist.md)；其余运行态 `RectTransform` 塌陷、图标长宽比、`44x44` 热区、同级间距基线与 `firstHit` 可达性在项目 PlayMode 测试中结合 `Canvas.ForceUpdateCanvases()` 执行。
  - **R2 多视口像素与 3D 预检**：覆盖 `1920x1080`、`1280x720`、`2340x1080`（刘海/胶囊安全区）及 3D 预览相机远裁面/场景雾/头脚呼吸留白。
  - **R3 全图 + `3x3` 九宫分块视觉一致性（`uux parity`）**：纯标准库内置 8-bit RGB/RGBA PNG 编解码器（可选自动升级 `Pillow`），同时门控全图 `overall.pearson >= 0.75` 与最差区块 `worst_block.pearson >= 0.60`，任何局部角落崩坏都无处藏身，并自动输出左右同框对比图。
  - **R4 真实入口交互与时间节律取证**：强制走真实启动流（由 `uux resolve-profile` 校验项目指纹与验收 SHA-256），动态/3D 元素必交间隔 `>= 1000ms` 的 `t1/t2` 双帧实锤。
  - **R5 复盘棘轮入档**：人工挑出的任何新视觉毛病，结单前反哺为 R1 断言或 Stage-A 规则。

---

## 30 秒快速上手（零安装、零外部依赖，Python >= 3.10）

```bash
git clone https://github.com/lxt15226996276/AgentUiUxFramework.git
cd AgentUiUxFramework

# 1. 运行故障注入自检（验证模糊词拦截、3x3 局部角落崩坏检出、指纹防串仓、全仓零隐私泄漏）
python uux.py selftest

# 2. 校验 Stage-A 量化冻结 UI 规格书
python uux.py verify-spec framework/templates/frozen-ui-spec.md

# 3. 对比参考图与当前实机截图（输出全图 + 3x3 分块报告与左右对比 PNG）
python uux.py parity --ref baseline.png --cur runtime.png --out-img diff_sbs.png --out-json parity.json

# 4. 校验下游项目的 UI Profile 指纹与验收规范 SHA-256
python uux.py resolve-profile --profile Docs/Current/ui-profile.md --acceptance framework/acceptance/five-round-system.md
```

也可以通过 `pip install -e .` 安装全局命令 `uux`。

---

## 仓库目录结构

```text
AgentUiUxFramework/
├── uux.py                                    # 零安装 CLI 启动入口
├── uiux/                                     # 纯标准库 Python 核心包
│   ├── spec_check.py                         # Stage-A 7 节规格书与模糊审美词门禁
│   ├── visual_parity.py                      # 纯标准库 PNG 编解码 + 全图/3x3 分块视觉对比
│   ├── profile_resolver.py                   # 多工作区项目指纹与验收哈希防篡改校验
│   └── selftest.py                           # 故障注入自检（警报器必先响过才算有效）
├── framework/
│   ├── roles/ux-ui-director.md               # 多智能体协作中的「UX/UI 审美总监」角色契约
│   ├── templates/frozen-ui-spec.md           # Stage-A 量化冻结 UI/UX 规格书模板
│   ├── templates/ui-profile.template.md      # 下游项目 Docs/Current/ui-profile.md 模板
│   ├── acceptance/five-round-system.md       # R1~R5 五轮视觉与交互验收完整标准
│   └── domains/11-domain-handbook.md         # 11 大游戏与交互 UI 领域设计手册（70-20-10/CJK/3D&VFX/合规）
├── adapters/
│   ├── unity-ugui/UiAcceptanceGates.cs       # Unity EditMode NUnit 预制体/脚本静态门禁模板（7 项 [Test]，依赖 TMPro）
│   └── web-h5-minigame/checklist.md          # Web / H5 / Canvas / 小游戏验收清单
├── skills/                                   # 可直接拷入 ~/.agents/skills/ 或 .claude/skills/ 的便携技能包
│   ├── ui-ux-engineering/SKILL.md
│   └── unity-ui-acceptance/SKILL.md
├── docs/
│   ├── community-flywheel.md                 # 社区实战踩坑反哺指南
│   └── ci-workflow.example.yml               # 开箱即用的跨平台 GitHub Actions CI 模板
└── tests/test_uiux.py                        # 标准库 unittest 完整单测套件
```

---

## 挂载到你的 AI 客户端与游戏/前端工程

1. **接入 Claude Code / Codex / Cursor / Gemini / Antigravity / OpenCode**：
   将 `skills/ui-ux-engineering` 与 `skills/unity-ui-acceptance` 复制到 `~/.agents/skills/`（或项目的 `.claude/skills/`），并将 `framework/roles/ux-ui-director.md` 配置为 UI 评审智能体角色。
2. **接入 Unity 工程**：
   将 `adapters/unity-ugui/UiAcceptanceGates.cs` 放入 `Assets/Tests/Editor/UiAcceptanceGates.cs`（Editor 测试程序集需引用 `Unity.TextMeshPro`），按项目目录配置 `PrefabRoots` / `EffectRoots`（复刻项目可将 `BanSpritelessOpaquePlates` 与 `BanDuplicateSiblingActionSprites` 置为 `true`），在 Unity Test Runner（EditMode）中直接执行内置的 7 项 `[Test]` 预制体/脚本静态门禁；运行态布局塌陷、间距与 `EventSystem.RaycastAll` `firstHit` 检查则按 [five-round-system.md](framework/acceptance/five-round-system.md) 在项目 PlayMode 用例中执行。
3. **启用 GitHub Actions CI**：
   将 `docs/ci-workflow.example.yml` 复制为 `.github/workflows/ci.yml`，即可在 Ubuntu / Windows / macOS 三端自动执行规格门禁与故障注入自检。

---

## 集思广益：把你踩过的 UI 坑变成全社区共享的机器门禁

每个团队在 AI 写 UI 时踩到的坑——无论是 Unity `ScrollRect` 漏挂遮罩、小游戏右上角胶囊区遮挡关闭按钮、还是 Unreal/Godot/Flutter 的布局溢出——都可以提交一个 [UI-Pitfall Issue](.github/ISSUE_TEMPLATE/ui-pitfall.yml) 或 PR（详见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [docs/community-flywheel.md](docs/community-flywheel.md)）。**一人踩坑，全网免疫。**

## License

[MIT License](LICENSE)
