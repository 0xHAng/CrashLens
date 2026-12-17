# CrashLens · Android 软件自动化测试平台

输入包含 Android 安装包的目录，平台自动识别包名和启动页，在模拟器中安装、启动应用，执行界面操作，记录截图并从 Android 崩溃日志中提取目标应用的异常栈。提供本地图形界面和命令行两种入口。

[查看 Android 实测录像](video/android.mp4) · [示例 APK](code/android/sample/SplitBill.apk) · [操作脚本](code/android/sample/steps.json) · [开发对话](prompt/conversation.md)

## 快速运行

需要 Python 3.9+、Android SDK Platform-Tools（adb）、Build-Tools（aapt）和一台已解锁的 Android 模拟器。已在 Apple Silicon、Android 11 API 30、720 × 1280 环境中测试。平台使用 Python 标准库，无需 pip 安装依赖。

1. macOS 上可双击仓库根目录的 `Start.command` 或运行 `bash Start.command`。如果没有已连接的模拟器，启动器会尝试打开本机名为 `CrashLens_API30` 的虚拟设备。其他电脑请先通过 Android Studio 的 Device Manager 启动专用模拟器，并配置 `ANDROID_HOME` 或将 adb、aapt 加入 PATH。
2. 浏览器打开后，保留默认目录 `code/android/sample`，点击「开始测试」。如果没有自动打开，请访问终端打印的本地地址。
3. 约 20 秒后点击「打开图文报告」。查看最后一次点击、异常栈和操作前后的截图。按 Ctrl+C 关闭本地服务。

也可在仓库根目录使用命令行。

```sh
python3 code/android/dashboard.py
# 或直接执行一次测试
python3 code/android/runner.py code/android/sample
```

## 实测案例 · SplitBill 分账器

[SplitBill](code/android/sample/MainActivity.java) 是独立的 Android 教学应用，故意保留人数下限检查缺失的缺陷。测试由平台操作真实的 Android 界面，应用本身没有嵌入测试逻辑。

| 操作 | 观察结果 |
| --- | --- |
| 保持金额 84.00 和人数 2，点击 Split bill | 每人 42.00 美元，界面断言通过 |
| 连续点击两次减号 | 人数显示为 0，应用允许了无效输入 |
| 再次点击 Split bill | 应用退出，捕获到 java.lang.ArithmeticException，详情为 divide by zero |

[MainActivity.java 第 58 行](code/android/sample/MainActivity.java#L58) 用总金额的美分数直接除以人数。修复时应在人数为 1 时禁用减号，并在计算前拒绝非正人数。可保留正常计算步骤，增加「人数下限保持为 1」的断言验证修复。

## 更换待测软件

准备一个目录，只放一份可独立安装且带启动页的 `.apk`。可选的 `steps.json` 与 APK 同级。将目录路径填入页面，或执行以下命令。多个模拟器同时连接时需指定序列号。

```sh
python3 code/android/runner.py ./myapp --serial emulator-5554 --out ./reports
```

没有脚本时只检查安装和启动。脚本为 JSON 数组，例如以下两步可单独验证分账的正常路径。

```json
[{"tap":"Split bill"}, {"expect":"$ 42.00"}]
```

| 动作 | 参数与用途 |
| --- | --- |
| tap | 按界面文字、完整资源 ID 或内容描述匹配首个控件，点击中心 |
| expect | 检查上述标识是否出现在当前应用的 UI 层级中 |
| text | 向已聚焦的输入框输入英文字母、数字或小数点，最多 80 个字符 |
| key | BACK、ENTER 或 DEL |
| swipe | up 或 down |

每次运行生成独立的 `reports/android-…/`，内含 index.html、report.json 和每步 PNG 截图。脚本按顺序执行，首次发现崩溃或操作错误时停止。用例开始时读取设备时间，仅匹配该时间之后且属于目标包或其子进程的 crash 缓冲区日志。

| 状态 | 含义 |
| --- | --- |
| PASS | 执行完成，在观察时间内未检测到崩溃 |
| CRASH | 捕获到目标进程的 Java 异常或带包名的原生崩溃记录 |
| EXIT | 目标主进程已退出，未匹配到崩溃栈 |
| FAILED | 控件找不到、断言失败、失去焦点或设备命令失败 |

命令行退出码 0 表示通过，1 表示测试未通过，2 表示准备或运行环境出错。示例触发崩溃时预期返回 1。平台不会自动发现所有缺陷，暂不判定 ANR，无法直接定位不暴露 UI 层级的自绘控件。

## 开发与复测

- 运行 `python3 -B code/android/test_runner.py -v` 检查包名过滤、子进程、原生日志、控件匹配与输入限制。
- 示例已附签名 APK。如需重新构建，准备 JDK、Android SDK Platform 35 和 Build-Tools 35.0.0，设置 JAVA_HOME 和 ANDROID_HOME 后运行 `bash code/android/sample/build.sh`。每次构建使用新的临时演示签名，请使用干净的测试模拟器以免签名冲突。
- 仅在专用模拟器中测试获授权的应用。平台使用 adb install -r 安装或更新应用并重启目标进程，不会主动清除应用数据。测试操作可能改变应用数据，报告可能含屏幕上的个人信息。
- 初版命令行测试工具、样例和历史录像保留在 code/crashlens.py、code/demo 与 video/demo.mp4 中。Android 版入口位于 code/android。

[MIT License](LICENSE)
