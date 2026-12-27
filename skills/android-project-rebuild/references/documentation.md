# 文档与续作

计划在原工程已确认交接目录。批准后在独立新工程建立以下结构，按实际进度生成，禁止空白文档冒充完成。所有过程资料归到 docs，只有构建交付实体放根 delivery，隔离文件依原方案。目录以职责命名，不用 Skill 序号。

|路径|内容|
|---|---|
|docs/README.md|唯一阅读入口，当前阶段及完成范围、最新可验 APK 和重点、待决定、遗留问题及下一步，按任务链接，区分开发状态与人工验收|
|docs/baseline/|本地固定副本，计划、必要 PRD、mapping.json、用户决定、交接及验收摘要、版本与摘要。保存引用的必要文件，修正副本相对路径，原始来源和哈希另留，不拷入旧业务源码|
|docs/development/|ROADMAP.md、PROGRESS.md、ISSUES.md、DECISIONS.md、CHANGES.md、按需的 AAR_REQUIREMENTS.md、modules/ 模块记录与有效需求。新需求更新有效版本，不改历史基准|
|docs/testing/ 和 docs/visual-review/|按模块的自测与视觉对比 MD，原始样本、日志、截图独立本地存放|
|docs/delivery/APK.md|各轮 APK、Tag、校验值和验收步骤|
|docs/internal/development-state.json|按模板更新项目、批准计划、原始基准、有效版本、模块、构建、问题及恢复点。仅作索引|

先设置 .gitignore，排除 docs/baseline、docs/internal、测试原始资料、截图、APK、根 delivery、配置与签名。核对 git check-ignore 和 git ls-files，已跟踪的敏感项先处理。其余开发文档与代码一起维护，移除原项目标识、设计链接和配置值。公开进度不能依赖被忽略的资料才能读懂。提交前扫描暂存内容。只分享已授权资料。

每模块和中断前更新入口、状态及本轮证据。恢复时核对状态、最新需求变更、问题、决策、分支、HEAD、Tag、staged/unstaged 和 APK 摘要。区分已交付与未归档。优先保留人工修改，分析影响，无冲突继续，有冲突只确认冲突部分。状态丢失时按文档和 Git 重建，不假设默认已获批准。对齐基准并检查设计变化后从未完成步骤续作。新反馈直接记 CHANGES 并更新受影响模块、约束及回归，不能在后续恢复时退回旧需求。
