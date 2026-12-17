# CrashLens · 命令行软件动态测试平台

给出待测软件目录，CrashLens 会为每份输入启动一个独立进程，记录退出状态、耗时和错误现场。一次崩溃不会打断后续用例。运行后可以打开 HTML 报告，或用 JSON 继续分析。

[观看 22 秒终端录像](video/demo.mp4) · [终端回放源文件](video/demo.cast) · [项目对话与调试记录](prompt/conversation.md)

## 运行示例

在 macOS 或 Linux 上使用 Python 3.9 及以上版本，无需安装第三方包。进入仓库根目录，运行以下命令。

```sh
python3 code/crashlens.py code/demo
```

终端最后会打印本次报告的路径。用浏览器打开对应的 `reports/run-…/index.html`，展开用例可查看标准输出、错误栈和原始输入。同目录的 `report.json` 记录每个用例的返回值、耗时、分组和输入文件名。每次运行单独建目录，保留之前的结果。

演示程序从标准输入读取成绩，计算平均值。它特意保留了两个输入处理缺陷。运行结果为 **5 个用例，2 次正常退出，3 次崩溃，2 组崩溃特征**。

| 用例 | 实际行为 | 原因与建议 |
| --- | --- | --- |
| 01-normal、02-single | 分别输出 80.0、100.0 | 正常完成 |
| 03-empty、05-spaces | #1 ZeroDivisionError | 分割后没有成绩，分母为 0。计算前应检查列表是否为空 |
| 04-text | #2 ValueError | 直接将 absent 转为浮点数失败。应提示无效字段并有序退出 |

在仓库根目录分别复现两类错误，可看到对应的源代码行和异常消息。

```sh
python3 code/demo/main.py < code/demo/cases/03-empty.txt
python3 code/demo/main.py < code/demo/cases/04-text.txt
```

## 测试自己的程序

1. 将已能独立运行的命令行程序放在待测目录。平台依次寻找 `main.py`、`main`、`run`，也可以用 `--entry` 指定目录内的入口。Python 文件由当前解释器运行，其他入口需具有执行权限。
2. 在待测目录下建立 `cases/`，每个普通文件代表一次标准输入。平台按文件名排序，跳过隐藏文件，不递归。没有该目录时默认运行一次空输入。指定的用例目录为空或不存在时会报错。
3. 按需修改以下示例中的路径。入口相对于待测目录，其他命令行路径相对于调用时的工作目录。

```sh
python3 code/crashlens.py ./myapp --entry bin/main --cases ./samples --timeout 3 --out ./reports
```

| 状态 | 判断依据 |
| --- | --- |
| PASS | 正常退出，未检查计算结果是否符合预期 |
| CRASH | 收到 SIGSEGV、SIGABRT、SIGBUS、SIGILL、SIGFPE 或 SIGTRAP，或 Python 非零退出且标准错误含未捕获异常回溯标记 |
| EXIT | 其他非零退出，例如程序主动拒绝非法参数 |
| SIGNAL | 被其他信号终止，例如 SIGTERM |
| TIMEOUT | 超过每例时限，默认 2 秒，平台终止该进程组 |

平台退出码为 0 表示全部通过，1 表示存在未通过的用例，2 表示配置或执行出错。演示预期返回 1。用 `python3 code/test_crashlens.py -v` 运行平台自身的 7 项回归测试。

## 适用范围

仅测试可信、获授权、读取标准输入的本地程序。平台会在目标目录直接运行入口，没有沙箱，目标程序可以修改文件。请控制输入和输出规模，报告对每个输出流仅保留末尾 16 KiB，原始输入按字节保存。分享报告前请检查路径和数据。

Python 异常按异常类型和最后一个栈帧分组，原生崩溃通常按信号分组。分组用于辅助排查，同一组可能包含不同原因。自行捕获的异常、缺少标准回溯的错误或只产生错误结果的程序需要人工核对。

录像由真实终端会话转制，省略了终端启动提示和本机目录前缀。可用 `asciinema play video/demo.cast` 回放。

## 许可

[MIT License](LICENSE)
