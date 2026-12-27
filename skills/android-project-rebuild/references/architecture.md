# P0 初始化和架构

批准后阅读本机 android-create-project 和 android-config-isolation 的 SKILL.md，检查 android info、SDK、JDK、Git 和隔离脚本运行环境。缺少命名备用依赖时按其说明准备虚拟环境。工具从可信安装位置调用。新工程默认放原工程同级，独立本地 Git。路径冲突时检查是否续作，绝不覆盖已有工程。

1. 重新生成工程目录名和 Gradle rootProject.name。创建器 --name 是模板显示名，-o 给出新路径。用 android-create-project 的创建与精简流程，它内部调用配置隔离生成配置目录、flavor、临时应用 ID 并对齐源码。不要再生成第二套。检查生成名称和源码包与旧工程分离。用户可见名称按配置读取。
2. **在源码对齐结束之后**，按含义把原工程自测配置值与必要文件迁至新生成的目录。仅改运行配置，保留新 rootFolder、flavor、源码包、namespace、工程名，禁止再次按原 applicationId 对齐。Gradle 若通过 properties 取项目名，保留新值。补齐必要参数及第三方插件关联，检查最终合并 Manifest 和变体。绝不直接覆盖整份配置。密钥和配置不入库、不入日志，复制前先验证忽略规则。缺项记录，不猜值，不回退模板签名。
3. 初始 versionName 为 1.0.0，versionCode 为 1。自测使用原包名，Debug 和 Release 都使用隔离配置指定的同一份原签名。核对 APK 实际包名与证书指纹是否匹配，报告仅写符合与否。禁止使用默认调试签名、自建替代签名或修改 AAR 校验。Release 沿用隔离方案混淆、压缩和打包设置。
4. Kotlin、Compose、轻量 MVVM 单向数据流、Coroutines 与 Flow、Navigation Compose。Hilt、Room、DataStore、Retrofit 与 OkHttp、Coil、Lottie 按需。单 app Module 下按功能分包，公共 UI、导航、商业化调用明确分工。特殊能力可独立模块，原生 View 通过兼容层接入。默认单 Activity，特殊权限引导等可独立 Activity，外部入口按原任务栈处理。
5. 优先官方能力或原有成熟库。按需引入稳定版，避免重复、过大的依赖或盲目升级核心库。版本目录 libs.versions.toml 统一管理，内部 Maven 和 AAR 按实际要求。常规技术依赖可自行决定，新增商业 SDK、付费授权或隐私采集依赖先让用户确认。
