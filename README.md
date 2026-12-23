# RefactorAndroidWorkflow

用 Codex 把成熟 Android 产品的现有界面整理为可编辑的 Figma A，设计师在副本 B 上改版。开发侧通过稳定的功能 ID 找回原有业务流程，按新设计独立实现并分阶段交付。

[五阶段工作流](docs/workflow.md) · [公共规则](skills/android-project-analysis/references/common.md) · [功能 ID 契约](skills/android-project-analysis/references/actions.md) · [PDF 产品线规则](skills/android-project-analysis/references/pdf.md)

| 阶段 | 执行方 | 产物 | 状态 |
| --- | --- | --- | --- |
| [Skill 1 android-project-analysis](skills/android-project-analysis) | 开发 | 原始 PRD、源码映射、Figma A | 已实现 |
| [Skill 2 figma-ai-redesign](skills/figma-ai-redesign) | 设计 | Figma B、增量检查和续作进度 | 已实现 |
| [Skill 3 figma-design-self-check](docs/workflow.md#skill-3--figma-design-self-check) | 设计 | 交付前全量自检报告 | 方案阶段 |
| [Skill 4 figma-design-acceptance](docs/workflow.md#skill-4--figma-design-acceptance) | 开发 | 对照原 PRD 和映射的验收报告 | 方案阶段 |
| [Skill 5 android-project-rebuild](docs/workflow.md#skill-5--android-project-rebuild) | 开发 | 新项目、阶段 APK 和自测记录 | 方案阶段 |

## 设计师快速开始

开发侧提供 Figma A 原稿链接和本页即可。设计师只需 [Skill 2 figma-ai-redesign](skills/figma-ai-redesign)，无需源码、PRD 或其他开发侧 Skill。以下三段分轮发给 Codex。

**连接方式**　EX Mini 是第三方 Figma 增强客户端。本工作流优先使用它提供的本地接口，减少对 Figma 官方 MCP 的调用。当前自动检查、进度保存和动画包核对脚本依赖 EX Mini。请先启动客户端并开启本地 MCP。仅使用官方 MCP 的完整流程尚未验证，不能直接把官方端口填给这些脚本。

### 第一步 · 安装并检查环境

```text
请用 $skill-installer 从以下 GitHub 目录安装 figma-ai-redesign。
https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/figma-ai-redesign
如果已安装，请先检查本地修改，再更新已有副本，避免重复安装。
请检查 Python 3.9+、Pillow 和 EX Mini 本地连接，在技能目录运行 python3 scripts/ex_guard.py doctor。
如果端口不一致，请根据 EX Mini 显示的实际 MCP 地址配置并重试。无法确定时请向我询问端口号。
```

### 第二步 · 复制原稿并核对映射

在 EX Mini 打开有复制权限的原稿，切到包含 INDEX 的设计页。把提示词里的占位内容换成原稿链接。

```text
使用 $figma-ai-redesign，Figma A 原稿链接为【粘贴 A 链接】。
保持原稿只读，创建独立的 Figma B。核对页面、状态、功能 ID、共享组件和动画引用。
告诉我 B 的链接、检查结果及待处理项。先不要改版，等我提供参考图和设计要求。
```

若 Codex 无法操作文件菜单，在 Figma 文件菜单点一次「创建副本」，将 A、B 两个链接发给 Codex，继续初始化已有副本。不要重复复制。

### 第三步 · 分模块设计和续作

```text
使用 $figma-ai-redesign 继续设计 Figma B【粘贴 B 链接】。
先读取已有进度，按【参考图或风格描述】重设计【页面或模块】。
保留功能、状态、共享组件和动画映射。每批检查后把进度、待处理项及下一步保存到 B。
```

后续换会话时重复第三步即可。交付 B 链接、按 ID 命名的动画资源包和代码动效说明。仅明确指定自定义字体时提供对应字体文件。增量检查不能代替交付前的全量自检。

### EX Mini 端口不一致怎么办

请以设计师电脑上 EX Mini 显示的本地 MCP 地址为准，提供端口号即可。脚本使用本机回环地址的 HTTP API，不能把整个 MCP URL 填入端口配置。

| 优先级 | 来源 | 适用情况 |
| --- | --- | --- |
| 1 | 环境变量 `EX_MINI_PORT` | 临时指定，需传给运行脚本的进程 |
| 2 | 用户目录下的 `.config/figma-ai-redesign/port` | 跨会话使用，文件只写实际端口数字 |
| 3 | `3846` | 未配置时的回退值 |

更改后在 Skill 目录运行 `python3 scripts/ex_guard.py doctor`。该命令只读检查连接，不探测其他端口，不代表已经拥有文件写入权限。若仍不通，检查 EX Mini 是否启动、MCP 是否开启，以及环境变量是否覆盖了配置文件。

## 开发侧快速开始

克隆仓库，将 `skills/android-project-analysis` 复制到用户目录的 `.agents/skills/`。准备 Android 工程、匹配的构建环境、ADB 模拟器、Python 3 和可读写 Figma 的 Codex 环境。在目标工程运行：

> 使用 $android-project-analysis 分析当前工程，建立原始 PRD 和功能映射，生成 Figma A，列出已有证据和未覆盖项。

人工验收 A 后只向设计师提供 A 链接与 Skill 2 figma-ai-redesign 的 GitHub 目录链接。源码、项目 PRD、私有映射、Figma 链接、签名、商业化配置和验收截图保存在项目私有空间。此仓库仅托管可复用规则与工具。

## 维护和更新

直接维护 `skills/` 下的源文件。GitHub 安装使用当时的版本，已安装的副本不会自动更新。更新前检查用户目录的 `.agents/skills/` 和 `.codex/skills/` 中是否有同名技能，保留本地改动。视觉规范见[工作流](docs/workflow.md)和[设计侧规则](skills/figma-ai-redesign/SKILL.md)。

## 动画资源交接

[动画映射规范](skills/android-project-analysis/references/motion.md) · [交付包检查脚本](skills/figma-ai-redesign/scripts/check_delivery.py)

Skill 1 android-project-analysis 保留页面静帧，在 ANIMATIONS 分区集中预览并标记引用。Skill 2 figma-ai-redesign 保护动画 ID，交付 B 链接和包含 animations/ 的 ZIP。Lottie 使用新 JSON，通知 GIF 使用新多帧 GIF，代码动效附说明。GIF 和含内嵌图片的 Lottie 交付检查需 Pillow。仅格式检查不能替代 Android 实际播放验收。

## Skill 2 figma-ai-redesign 旧副本迁移

首次打开提示 `needsMigration` 时，在 EX Mini 同时打开原始 A 和旧 B。请 Codex 在 Skill 目录运行 `python3 scripts/ex_guard.py migrate "B链接" --original "A链接"`，再运行 check。核对通过才会建立独立功能基准，保留已有进度。新副本首次初始化时自动建立。

维护者可在仓库根目录运行 `node tests/guard.cjs` 和 `python3 tests/delivery.py` 做离线回归。
