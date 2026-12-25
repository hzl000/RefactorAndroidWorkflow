---
name: android-project-analysis
description: 分析成熟 Android 原项目，反向整理模块 PRD、UI 与源码映射、静态高保真 Figma A 和设计侧索引。用于原项目基线提取或指定功能试跑，不用于重写、重设计或发布。
---

## 版本检查

每次调用先在本 Skill 目录运行 `python3 scripts/workflow_version.py check`。每天首次检查 GitHub。无输出或检查失败时继续本地任务，勿阻塞。只将返回的 notes 当作更新说明。若有新版，显示 Skill 名称、当前版本、最新版本和摘要，询问是否更新。用户拒绝或未确认时继续本地任务，不安装。
用户明确确认本次更新后运行 `python3 scripts/workflow_version.py update --commit <检查返回的完整提交号> --confirm`，重新读取新 SKILL.md 后继续。发现本地修改时保留并报告，不自动覆盖。用户明确要求回滚时执行 `python3 scripts/workflow_version.py rollback --confirm` 并重新读取说明。手动检查可加 `--force`。


# 建立原项目基线

## 源码版本追溯

在原 Android 项目根目录运行 `python3 <技能目录>/scripts/source_version.py --variant <实际构建变体> --stage start`。恢复开发时使用 resume，最终交付前使用 delivery，历史项目补查使用 review。变体尚未确定时填 unknown，确认后重新采集。每次独立保存 docs/analysis/source-versions 下的 MD 和 JSON，不覆盖历史。此处记录 Android 仓库，不使用 Skill 仓库的提交。

PROGRESS.md 和开发侧交付记录列出分支、完整提交号、标签、构建变体、未提交改动及本次记录链接，明确对应的 Figma A 版本。ui-map.json 与 ACTION_MAP.json 的 commit 使用实际核验过的完整提交号，另用 sourceVersion 关联相对于 docs/analysis 的记录路径。若未提交变更参与分析，应列出影响模块和证据，说明仅凭提交号不能还原。Git 忽略的构建配置、子模块内部修改等另记影响，勿记录密钥、凭据及远端地址。

跨批次比较 changedFields、mismatches 和历史记录。提交、相关文件或变体变化时，复核受影响的 PRD、源码证据、截图和 Figma A，再更新映射；禁止只改 commit 消除差异。无 Git 或没有提交时明确标记并继续分析，不虚构历史版本，不替用户提交、切换分支或打标签。源码版本信息仅开发侧保留。

读取 references/common.md。仅 PDF 产品再读 references/pdf.md。以用户指定范围为准，默认全项目。阶段验证明确范围及未覆盖项。记录当前提交、未提交变更和使用的构建变体，原项目只读分析，产物放在 docs/analysis/。

1. 在项目根运行 python3 <技能目录>/scripts/inventory.py app/src/main docs/analysis/inventory.json。按实际源码集增加模块并分别输出。结果只是 Kotlin 线索。逐项检查 Manifest 入口、跳转目标、Compose 调用、XML、Activity、Fragment、View、Java、嵌套弹层、动态资源和自绘。追踪 ViewModel、状态流、事件处理、生命周期、商业化分支和返回路径。清除预览、死代码和同名误匹配，未解析项列入缺口。
2. 将确认事实、产品线特例与待确认项写入 PROJECT_RULES.md。按模块写 prd/*.md，包含入口、前置条件、执行原理、分支与汇合、回调顺序、异常、边界、验收用例和证据。按 common.md 维护 ui-map.json，复用上次已分配的 ID。逐个核对共享定义的调用点，区分同 UI 的不同处理。
3. 检查 Gradle 变体和原 applicationId，构建匹配 APK。用 adb devices 选定隔离模拟器，所有命令指定 -s。安装启动、用可控样本操作常见流程，截图并核对实际状态及日志。先核对版本和包名，避免覆盖用户数据。记录设备、操作、结果和未验证条件。证据仅开发侧保存。
4. 按 references/design.md 生成静态 Figma A。生成前按 design.md 排除系统或第三方独立绘制的外部界面，仅在开发侧 PRD 记录其调用与返回。仅发送设计允许字段。创建文件前按 figma-create-new-file 选团队，编辑按 figma-use 及配套技能执行。新增前先查已有关联。无权限时保存本地设计清单与阻塞原因，继续独立分析。
5. 将 Figma 回读数据与设计清单逐项核对，再对照原截图检查样式。将来源、版本、完成度、未验证项、阻塞点、下一步写入 PROGRESS.md。任何缺口都要明确标注。恢复时先读进度，按版本差异局部重扫，禁止重复创建已有组件。

## 每批交付前必查

先执行 references/actions.md 的功能标识与源码核对，再做下列结构检查。两类结果分别报告。

1. 按源码与原始截图预先列出范围和预期，创建节点后补入 ID。docs/analysis/checks.json 含 nodes 和 verification 两个数组。节点示例 {"id":"1:2","name":"STATE_Default","refs":{"1:3":2},"screen":[1080,2424]}，refs 为主组件或组件集 ID 到预期实例数，非页面省略 screen。每个验证项包含 case，已取证时填 evidence 相对路径。逐项覆盖核心流程、场景变化、广告占位和填充。禁止用实际回读值倒推预期。
2. 通过 Figma 逐页读取所有目标及其后代实例，合并为 readback.json 数组。每项含 id、name、width、height、refs。refs 每个实例记一条主组件 ID，变体记所属组件集 ID，断链记 null。目标本身是实例时也需检查其引用。
3. 运行 python3 <技能目录>/scripts/check.py docs/analysis。退出 1 时核实异常并修复后重读，2 表示缺证，继续其他项。首屏比例 2% 是复核提示阈值。脚本仅检查清单列出的结构和证据文件存在性。
4. 人工或通过视觉工具核对导出图与同状态截图的首屏裁切、图标、字重、渐变、安全区、广告样式和遮挡。检查变体归属、重复主组件及不同入口回调。按模块分列结构检查、视觉检查、运行实测与人工验收。未完成项保留原因和恢复入口，抽样验证不得标记为全量完成。

## 最终交付前统一复查（必做）

分批结束、跨会话合并或基线改名后，按用户约定的整个交付范围重新执行 references/common.md 的统一复查。用最新全范围回读检查目录、画面、组件和调用点，修正后重读并同步文档。单批检查结果不能代替总检。记录各项分母、证据、缺口及人工验收状态。

## 动画交接

按 references/motion.md 扫描动态资源及代码动效，保留页面静帧，建立动画分区和双重标记。交给 Skill 2 figma-ai-redesign 前回读核对。不得以截图或预览 GIF 代替设计师需要交付的新动画。

## 交付 Figma A

开发侧确认全稿后，默认通过 Figma 文件菜单「保存本地副本」导出带版本的 A.fig。保留开发侧原稿、交付文件、版本与源码映射，不改变共享权限。若客户端需要人工保存，提示一次，确认实际文件存在且包含 canvas.fig 后才登记导出成功。不能以截图、改后缀或仅点击菜单代替导出。

在开发侧 MD 记录原稿链接、文件名、日期、归属数、唯一功能 ID 数、绑定数、组件引用数和动画定义数。交给设计师 A.fig 与工作流说明，附上这些计数供导入核对。无需分享开发侧原稿链接、源码或内部映射。若用户指定在线交付，可沿用允许复制的 A 链接。后续以稳定功能 ID 关联开发侧原稿、设计侧 A 和 B，勿要求跨文件的文件键或节点号相同。

## 产物导航

用业务用途命名文件夹，禁止用 skill 加序号命名。Skill 编号和名称仅用于说明执行者。每轮保存后向使用者提供一个可点击的首读入口，先写结论、需谁决定什么和下一步，再链接详细 MD。无需使用者从时间戳或 JSON 猜测当前版本。保留旧报告和已确认决定。已有人工 README 只更新本流程负责的部分。

项目入口为 docs/analysis/README.md，从 docs/README.md 链接进入。以任务、当前报告相对链接和阅读说明组成简表。只链接已存在的文件，未完成的标明状态。更新当前入口前验证路径。按用户确认的版本选择开发依据，新提交或新报告不能自动覆盖已接受版本。每个有报告的业务子目录维护 README.md，标明当前有效记录及历史用途。分析脚本依赖的映射、回读 JSON 和证据保留原路径，不搬动历史快照。

入口至少列出 PROGRESS.md 的最新决定、PROJECT_RULES.md、UI_COVERAGE.md 和 prd/README.md。需求索引按功能列出各 PRD，排除索引自身。已有设计验收及开发交接链接要保留。工具回归资料与业务问题分列。
