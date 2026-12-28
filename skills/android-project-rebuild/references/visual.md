# 视觉还原与已有项目整改

目标为肉眼近乎一致。功能、策略、执行顺序按确认的 PRD，视觉及入口位置按 B，按功能 ID 对接。已有工程先盘点交付、分支、绑定和缺证状态，保留已验证逻辑及配置。纯视觉整改只改 UI、资源和展示状态。发现功能遗漏或实现偏差时，按[原有逻辑恢复规则](common.md#原有逻辑恢复)直接修复，不因涉及业务代码而等待确认。不得借视觉整改自行改变策略。

1. 每阶段和恢复时先用 Skill 4 的 EX Mini，失败切官方 MCP。两个都不能读取，立即停止包括业务开发的全部工作，记录原因、已完成项及恢复点并通知用户。禁止离线替代。恢复必须复核文件、版本、指纹。P1 提取所有页面、弹窗、状态截图和设计树，公共组件、形状、字体、布局参数、资源与节点索引。每模块开工前实时复核，导出专属资源，设计变化按增量验收处理。
2. 图标优先 SVG 转 VectorDrawable，无法无损表达或导出时尝试透明 PNG、WebP。背景纹理取原图，简单形状、渐变按参数实现。资源按内容去重并重新命名，记录来源和使用者。已存在却导不出的资源阻塞对应页面，不得自画替代。确认 B 确实缺失时才允许复用同类、按风格补齐或生成，登记 ai-supplements.md 的原因、依据、位置、截图。禁止默认控件替代、自行美化简化、文字或系统图标替代、整图贴底、以成本为由降级。
3. 逐模块用 Debug 源码集模拟同状态，临时入口和数据完全隔离。先验静态，再接真实业务，清除临时代码再复验。ADB 截取同状态并生成同宽对比图。独立 Agent 默认同模型、中度推理、独立上下文，允许用户指定。每模块每轮批量提供设计截图、参数、设备图及必要状态，不提供开发自评。只读检查布局、尺寸、层级、文案、色彩、字重、间距、圆角、图标、组件调用和状态，允许系统栏、字体渲染及合理多语言伸缩。调用失败重试，再失败暂停对应验收。每个问题跨会话累计至多三轮修复复截图，仍失败记必须修复并暂停该页，其他独立范围继续。不得自行判过。
4. 独立页面、弹窗、不同状态、大小原生、Banner 各种模板和占位均覆盖。相同视觉仅数据不同可登记代表及理由。组件每种样式完整验一次，调用处检查布局。变更按源码和资源反查所有使用者，组件及不同场景分别抽查。纯业务变化经差异审查记录为无视觉影响，可续用既有截图，保留原提交及复核记录。动画仅检查资源、加载播放、尺寸位置，效果标待用户验收，无需录屏，不阻塞。
5. docs/README.md 链接 docs/visual-review/README.md，按模块列应验、通过、必须修复、待验及模块 MD 链接。问题与建议分开。模块 MD 记录证据、差异、修复轮次、受影响复验及结论。MD 纳入 Git，设计、截图、对比图、APK 和原始索引只放忽略的 docs/visual-review/local/。不在公开文档写设计链接、凭证。

## 校验命令与证据格式

在新工程根目录用含 Pillow 的 Python 运行。S 为 Skill 目录。每次验收保存实际构建 commit、原名 APK 和运行截图。使用以下命令，失败不可标通过。

```sh
python3 "$S/scripts/visual.py" pair B.png device.png comparison.png
python3 "$S/scripts/visual.py" static OWNER --apk STATIC.apk
python3 "$S/scripts/visual.py" live OWNER --apk DEBUG.apk
python3 "$S/scripts/visual.py" final --apk DEBUG.apk --release RELEASE.apk
```

local/index.json 含 mapping（项目相对交接 mapping.json）、mappingSha、baseline（原样复制验收基准）、developer、items。items 以归属 ID 为键，值含 node、fingerprint（模块版本）、design、tree（节点 JSON 含 id）、sources（项目相对 UI 源码与资源路径列表）、static、live（各自记录文件）。图片、树和记录均相对 local。补齐项另填 supplement。重复数据项填 node、fingerprint、sameAs、reason。一个归属含多个不同视觉变体时拆分子样本，登记于索引和模块表，不能当作重复数据跳过。

每条记录含 owner、baseline、fingerprint、stage（static/live）、screen、comparison、commit、apk（工程相对）、sources（路径到 Git blob ID）、sha（design/tree/screen/comparison/apk 的 SHA-256）、reviewer（独立会话 ID）、notes、result（pass 或用户明确接受的 accepted 加 userDecision）、fixes（逐轮记录数组）。绑定以实际验证版本为准，不得伪造身份或更新旧证据摘要冒充复验。

P5 独立复核只看记录及必要抽查。local/final.json 包含 reviewer、notes、samples（抽查 ID 数组）、result、commit、indexSha、debug 和 release（摘要），issues、pendingRechecks、unregisteredSupplements 必须为空数组。核对所有未结问题和补齐登记。脚本验证材料关系，不能替代人工或 Agent 的判断。脚本不会自动发现未登记的源码依赖，须先核对调用关系。

子状态用唯一 ID，带 variantOf（归属 ID）与 variant（状态名），继承归属指纹并提供自己的设计节点和证据。静态和真实 APK 分开保存。归档 manifest 的 visualEvidenceSha256 绑定索引及对应验收记录内容。截图只用于对应状态，重复视觉走 sameAs。静态采用独立 Debug 样本，接入后清理样本并重新构建。
