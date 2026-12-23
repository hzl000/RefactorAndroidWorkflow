# 动画契约 v1

在仓库根目录运行 `python3 <技能目录>/scripts/scan_motion.py app/src/main > docs/analysis/motion-candidates.json`。其他源集、模块、动态路径、RemoteViews 和 SDK 逐项补查。候选不等于实际使用。追踪 Lottie、GIF、序列帧、ViewFlipper 和自绘等。区分有设计意义的独立动效与普通系统转场，后者按需写入 PRD。

开发侧 ANIMATION_MAP.json 为数组，每项含 id、format（json/gif/code）、title、play、uses（归属名数组），另存 source（path 与 line 对象数组）、asset（项目相对路径，代码动效为 null）、sha256（原件摘要）。多处复用同一资源只建一项。逐调用点在 PRD 记录播放开始、结束、循环、速度、镜像、交互、透明度、尺寸、依赖、状态及完成回调，不把视觉进度当成任务进度。

1. INDEX 的 androidUI 共享数据 motions 存 JSON 数组，只发送 id、format、title、play、uses。无动画写空数组。示例：
   `[{"id":"ANIM_Load","title":"加载","format":"json","play":"等待时循环 · 80 dp","uses":["STATE_Load"]}]`
2. 在设计页新增 ANIMATIONS 分区。每个动画一个 Frame，名称为 ANIM_ 开头的稳定 ID，androidUI.motion 值为同一 ID。卡片包含用途、播放约束、交付格式、文件名和指向各归属的节点链接。创建名为 Preview 的图片层，填充原 GIF 或本地渲染的多帧预览。代码动效标明示意。检查导出截图与动图数据，未确认播放时如实说明。禁止将项目资源发送给外部转换网站。
3. 页面保留原尺寸静帧，层名 USE_ 加动画 ID，androidUI.motion 写动画 ID。如同层还承担 ACTION，添加内部视觉子层保存动画标识，不覆盖 ACTION。共享组件只在定义处标记。同一归属重复使用时为各使用点设置稳定子归属并独立登记，禁止使用坐标推断。不得删除原功能标记或为通过检查重建基准。
4. 执行 action_audit.js，保存到 action-readback.json，再运行 check_actions.py。按相同顺序核对私有清单与公开字段，打印实际覆盖范围。设计交付 animations/ANIM_名称.json 或 .gif，代码动效提供说明。开发验收另核对是否重新设计、真机兼容、依赖和播放效果。
