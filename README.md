# RefactorAndroidWorkflow

## 工作流介绍

用 Codex 把成熟 Android 产品的现有界面整理为可编辑的 Figma A，设计师在副本 B 上改版。开发侧通过稳定的功能 ID 找回原有业务流程，按新设计独立实现并分阶段交付。

[查看完整工作流与交付规则](docs/workflow.md)

| 阶段 | 执行方 | 产物 | 状态 |
| --- | --- | --- | --- |
| [Skill 1 android-project-analysis](skills/android-project-analysis) | 开发 | 原始 PRD、源码映射、Figma A | 已实现 |
| [Skill 2 figma-ai-redesign](skills/figma-ai-redesign) | 设计 | Figma B、增量检查和续作进度 | 已实现 |
| [Skill 3 figma-design-self-check](skills/figma-design-self-check) | 设计 | 阶段自检、交付前全量自检和 MD 报告 | 已实现 |
| [Skill 4 figma-design-acceptance](skills/figma-design-acceptance) | 开发 | 设计验收、源码更新决策和开发交接 | 已实现 |
| [Skill 5 android-project-rebuild](skills/android-project-rebuild) | 开发 | 确认开发计划后分阶段重写、交付 APK 和维护 | 已实现 |

Skill 1–5 均需显式调用。启动阶段时输入 `$` 选择对应技能，或写出完整名称，例如 `$figma-design-self-check`。切换阶段或在新会话恢复时，请再次明确指定技能。

## 生成的文件从哪里看

开发侧先打开项目的 `docs/analysis/README.md`。这里按用途列出当前报告和待决定事项。设计师独立使用时直接打开会话返回的自检 MD，在 `~/FigmaChecks/<文件标识>/README.md` 查看最近的交付和阶段报告。指定输出路径时以该路径为准。

|需要了解什么|开发侧 docs/analysis/ 下的入口|
|---|---|
|进度和业务需求|PROGRESS.md、prd/README.md|
|原稿覆盖范围|UI_COVERAGE.md|
|设计改版和设计师自检归档|design-redesign/、design-self-check/|
|是否需要返工|design-acceptance/README.md|
|采用哪版需求、开发还要验证什么|development-handoff/README.md|

目录按实际完成的阶段生成。历史验收中的映射仅用于追溯。请按当前入口选用已确认的开发交接记录。JSON 用于自动核对，保留在原位置。

## 如何看报告

- **必须修改** 是已确认且影响验收的问题。先看整改要求和复验标准。
- **待核实** 先补证据。未核实的 P0、P1 会阻塞验收，无需直接改稿。
- **优化建议** 可自行选择，不影响通过。开发待办和历史记录单独列出。

## 版本更新

已安装旧版的同事请先执行下方对应角色的安装提示词一次。旧版没有检查入口，无法主动提醒。

Skill 1–5 独立管理版本。每天首次调用时检查 GitHub main，有新版时由 Codex 展示更新内容并询问。确认后备份、安装并重新读取说明。未确认、网络不可用或发现本地修改时保留本地版。需安装 Git 并能访问仓库。

随时可以告诉 Codex「使用 $figma-ai-redesign 立即检查更新」或「使用 $figma-design-self-check 回滚到上次备份」。检查记录和备份在 `~/.local/share/RefactorAndroidWorkflow/`，按技能和安装路径隔离。

## 开发侧使用指南

在 Codex 打开原 Android 项目，先完成原稿交付，收到设计稿后执行第 3、4 步，交接就绪后执行第 5 步。

**1. 安装或更新 Skill 1 `android-project-analysis`**

```text
请使用 $skill-installer 安装以下 Skill。如果已安装，请保留本地修改并更新现有副本。
https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/android-project-analysis
```

**2. 生成 Figma A**

```text
使用 $android-project-analysis 分析当前项目，按模块整理 PRD 和源码映射，
生成包含页面、弹窗、状态及动画引用的 Figma A。完成后给我原稿链接、检查结果和待确认项。
```

Skill 1 在分析开始、续作和交付时记录 Android 仓库的 Git 版本、构建变体及未提交改动。开发侧版本记录保存在 `docs/analysis/source-versions/`，由 `PROGRESS.md` 关联到 Figma A。

人工确认后，在 Figma 文件菜单选择「保存本地副本」。把 **A.fig 和本页链接** 发给设计师，附上 Skill 1 的映射计数。开发侧保留原稿、版本和源码映射，无需开放原稿编辑权限。也可沿用允许复制的在线 A 链接。

**3. 收到设计稿后安装或更新 Skill 4 `figma-design-acceptance`**

```text
请使用 $skill-installer 安装以下 Skill。若已有本地修改，保留修改并告知我。
https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/figma-design-acceptance
```

保留 Skill 1 及其原始项目记录。准备 Git、Python 3.10 及以上版本，检查 GIF 或嵌入图片时需要 Pillow。优先使用 EX Mini，官方 Figma MCP 可作备用。验收 .fig 时先导入为独立文件。

**4. 在原 Android 项目验收 Figma B**

```text
使用 $figma-design-acceptance 验收【导入后的 B 链接】，以开发侧留存的原始 A 为基准。
附上【动画包和自检报告，如有】。分别列出必须修改、待核实、优化建议和开发待办。
对比源码版本，按模块列出需要我决定的更新。先给我验收摘要和报告链接，不修改设计稿或合并代码。
```

在线交付时直接提供源 B 链接并注明无需导入。先看 `docs/analysis/README.md`，按编号确认返修范围和版本选择。设计师只接收你确认的返修清单。

**5. 安装 Skill 5 `android-project-rebuild` 并生成待确认计划**

实施与已有项目整改需 Pillow、可用的 Figma 连接及独立视觉验收 Agent。详见[视觉验收规则](skills/android-project-rebuild/references/visual.md)。在新项目查看 `docs/visual-review/README.md`。研发候选包和正式视觉验收分开，缺证据的候选包不能标为完整交付。

开发机需 Python 3.10+、Git、Android 工具链、本仓库的 Skill 1 和 4，以及团队另行提供的 `android-create-project` 与 `android-config-isolation`。后两项不随本仓库分发。四个依赖放在同一可信的技能安装根目录，设置方法见 [Skill 5](skills/android-project-rebuild/SKILL.md)。

```text
请使用 $skill-installer 安装以下 Skill。保留已有本地修改。
https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/android-project-rebuild
```

在原工程中使用下面的提示词，可附上动画 ZIP。Skill 5 v1.2 首次使用会依据 [验收凭据规则](skills/android-project-rebuild/references/common.md#验收凭据) 核对同轮报告和独立映射，保存本地 acceptance-proof.json。旧交接缺少证据时先回到 Skill 4 核实。计划列出每个阶段对应的需求文档。APK 归档需要 Android SDK Build Tools 中的 aapt2 和 apksigner。

```text
使用 $android-project-rebuild，根据 docs/analysis/README.md 中的当前开发交接生成完整计划。
先给我计划链接和待确认事项，等我批准再创建工程。
```

先看原项目导航指向的 PLAN.md 或最新待确认修订版。批准后，在新项目从 `docs/README.md` 看进度、最新可安装 APK、验收重点和未解决问题。恢复时可说「使用 $android-project-rebuild 继续当前工程，保留手工改动」。阶段间无需重复批准。仅本地提交和打 Tag，不自动上传发布。验收反馈仍由 Skill 5 处理。

## 设计侧使用指南

可使用开启本地 MCP 的 EX Mini，或连接官方 Figma 插件的 Codex。然后将下面四段提示词依次发给 Codex，替换【】中的内容。

**1. 一次安装或更新 Skill 2 `figma-ai-redesign` 和 Skill 3 `figma-design-self-check`**

```text
请使用 $skill-installer 安装以下两个独立 Skill。如果已安装，请保留本地修改并更新现有副本。
https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/figma-ai-redesign
https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/figma-design-self-check
请检查运行环境和可用的 Figma 连接，需要我协助时告诉我。
```

**2. 导入并创建独立副本**

在自己的 Figma 草稿区导入 A.fig，打开导入稿并复制链接。保留这份设计侧 A，供自检对照。已收到可复制的在线 A 链接时跳过导入。

```text
使用 $figma-ai-redesign，设计侧 A 链接为【导入稿链接或可复制的在线 A 链接】。
保留原稿，创建独立副本 Figma B，核对功能、状态、共享组件和动画映射。
把设计侧 A、B 链接和检查结果发给我，等我提供设计要求后再开始改版。
```

**3. 开始或继续设计**

```text
使用 $figma-ai-redesign 继续设计【Figma B 链接】。
读取已有进度，按【参考图或风格要求】重设计【页面或模块】。
完成后检查映射，保存设计进度、待处理项和下一步。
```

换会话后重复第 3 步即可。

**4. 交付前自检**

```text
使用 $figma-design-self-check 对【Figma B 链接】进行交付自检。
请自动定位原稿，核对全部映射和我提供的交付资源。
不要修改设计稿。请给我会话摘要和独立 MD 报告，列出需要确认的问题。
```

设计过程中可将“交付自检”换成“阶段自检”，指定本次模块。设计师确认后，再请 Skill 2 `figma-ai-redesign` 按报告中的指定编号修复，完成后重复第 4 步。

**交付给开发侧**

- 交付自检通过后，保存同一版 B.fig 并附自检 MD、源 B 标识和修订号。B 链接可选。改动后重新自检并导出。保留设计侧 A、B 和检查历史供返修。
- 图标和图片可独立导出，可翻译文案保持可编辑。
- 涉及动画时，按动画 ID 交付包含新 Lottie JSON 和 GIF 的资源包，代码动效附说明。
- 明确指定自定义字体时，提供对应字体文件。

## 维护者发布

修改某个 Skill 后，在仓库根目录运行以下命令，替换名称、递增版本号和更新说明。将变更和生成的 version.json 一起提交到 main。

```sh
python3 -B tools/release.py figma-ai-redesign 1.4.1 '填写本次更新说明'
python3 -B tests/version.py
```
