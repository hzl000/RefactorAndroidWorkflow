---
name: android-project-rebuild
description: Skill 5 android-project-rebuild。将已验收的 Figma B、PRD 和功能映射转成 Android 独立新工程的开发计划，确认后按模块重写、ADB 对照自测、交付 APK。也用于恢复同一重构、处理验收反馈及维护。初次设计验收交给 figma-design-acceptance。
---

# Android 新项目重构

先判断请求是计划、实施、续作还是验收修复。首次计划只读取开发侧原项目和已确认交接，在原交接目录保存计划。用户确认的是具体项目的具体计划，编写或安装本 Skill、认可工作流、收到设计稿均不等同于批准计划。确认前不创建目标目录，不运行脚手架，不复制配置，不写业务代码，不创建项目 Git 提交或 Tag。开发授权不包含远端推送、发布、还原白包或更改设计稿。

## 所有实施入口的强制视觉流程

新建、续作、整改均先读 [视觉验收](references/visual.md)。执行时此流程优先于沿用离线证据、局部继续和旧版交付说明。双通道无法读取 B 时停止整个开发。P1 全局提取，按模块实时复核、静态还原、独立验收、接入业务、独立复验。未通过的范围只能交付候选包。已开发项目不重新建工程，缺证据一律待验，保留业务实现。

## 恢复既有功能

在已批准的实施、续作和整改范围内，按[原有逻辑恢复规则](references/common.md#原有逻辑恢复)直接补齐遗漏、纠正实现偏差，无需再确认。不得据此改变已确认的业务策略。

## 环境与入口

以本技能目录为 S。调用时在 S 下执行 `python3 -B scripts/workflow_version.py check`，离线继续。发现新版本时展示名称、版本、摘要，仅在用户确认更新后执行 `python3 -B scripts/workflow_version.py update --commit <返回的完整提交号> --confirm` 并重读说明。本地修改保留。手动检查加 --force，明确要求回滚才执行 rollback --confirm。该检查只针对工作流仓库。未经要求不检查原产品远端。

- **计划**。先读 [通用边界](references/common.md)、[重写规则](references/rewrite.md)。从原工程 docs/analysis/README.md 定位已确认的 development-handoff 目录及验收报告，核对原始 A、B 实际副本、源 B、修订、源码版本、用户决定和遗留风险。优先读取明确指定的版本，不能按时间戳猜测。PDF 产品再读 [PDF 专项](references/pdf.md)。在原工程执行下列只读核验。使用 Python 3.10+。默认在同级技能目录或 ~/.agents/skills 查找，必要时两个命令均可加 --skills 指向同一可信安装根。参数均指实际路径，输出目录只能是已存在的交接目录。首轮核对后在 H 生成 acceptance-proof.json，已有索引时跳过 evidence.py。证据改变时禁止自动刷新索引，回到 Skill 4 复核并另建交接轮次。无 ZIP 可省略 --archive，缺失项如实标注。

```sh
# 仅首次建立本地证据索引时，先核实同轮目录 A 的验收报告和设计身份
python3 -B "$S/scripts/evidence.py" --handoff "$H" --acceptance "$A"
python3 -B "$S/scripts/preflight.py" --handoff "$H" --archive "$ZIP"
python3 -B "$S/scripts/plan.py" --handoff "$H" --brief "$BRIEF" --archive "$ZIP"
```

先按照 [计划模板](templates/brief.md) 在 H 内填写独立的规划稿 BRIEF，实际读 PRD、映射、项目规则和依赖后定模块顺序。plan.py 重做检查，合并规划稿与核验清单为 PLAN.md，重拟用 --output PLAN-r2.md 等新名称。在 docs/analysis/README.md 与交接导航增加待确认计划入口，不改变历史结论或将计划标为已批准。摘要只给首读链接、范围、风险和要确认的决定。**到此停止，等明确确认。** 缺交接或证据冲突时说明受影响范围，返回 Skill 4 核实，不自行补造批准记录。

- **实施**。再次运行 preflight.py，逐项核对已批准计划和本地交接、附件摘要。记录用户确认的计划文件及 SHA-256，内容发生实质变更先确认差异。按 [架构与初始化](references/architecture.md) 调用现有两个 Skill。按 [文档及恢复](references/documentation.md) 固定基准并建立入口。遵守 [编码](references/coding.md)、[设计与资源](references/ui.md)；涉及系统设置读 [授权流程](references/permissions.md)，从 P1 预留到 P4 接入均读 [商业化](references/commercial.md)。其他产品线按实际 PRD 增补专项约束，不套用 PDF 规则。
- **逐模块**。编码前用 [模块模板](templates/module.md) 写约束。按 [自测](references/testing.md) 及重写审查验证，按 [阶段与交付](references/delivery.md) 持续交付。确认计划后不要求逐阶段批准。人工未验收可继续。阻塞只暂停受影响部分。记录未完成项，不能在还有可执行工作时仅更新计划。
- **续作与维护**。从新工程 docs/README.md 开始，按文档恢复规则核对本地修改和上次中断点。明确的反馈直接按范围修复，无需重走首次规划。新设计版本走增量验收。维护延用本 Skill，人工验收完成必须有用户明确确认。
