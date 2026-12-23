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

1. 把以下请求发送给 Codex，安装后在下一轮使用 [Skill 2 figma-ai-redesign](skills/figma-ai-redesign)。

   > 请使用 $skill-installer 从 https://github.com/hzl000/RefactorAndroidWorkflow/tree/main/skills/figma-ai-redesign 安装 figma-ai-redesign。若已安装，请先检查本地修改，再更新已有副本，避免重复安装。

2. 准备 Python 3.9+，在 EX Mini 开启本地 MCP（127.0.0.1 端口 3846）。打开有复制权限的 A，切到含 INDEX 的设计页。
3. 把下面的提示词和链接发给 Codex。若客户端菜单无法自动操作，手动创建一次文件副本并提供 A、B 两个链接。

> 使用 $figma-ai-redesign，以这个 Figma A 为基准创建独立副本，先按参考图重设计首页。保留原稿和全部功能映射，完成后给我 B 链接及检查结果。

后续只需提供 B 链接和下一批设计要求。增量检查不能代替交付前全量自检。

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
