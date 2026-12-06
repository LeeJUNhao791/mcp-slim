# 五分钟拿到首份 MCP Slim 报告

[English](five-minute-guide.md) · [15 秒业务回放](assets/business-demo.gif) · [反馈模板](feedback-template.md)

准备好 Git 和 Python 3.11+ 后，先生成离线报告，再接入客户端。“五分钟”是已有前置条件后的上手目标，不是安装或业务任务耗时承诺。CLI 不需要依赖、模型账号或 API Key；模型客户端沿用你已有的配置。

## 1. 获取固定源码基线

使用新的较短父目录。下面从获取源码到首份报告的命令可用于 PowerShell，也适用于 POSIX shell。固定的是 2026-12-06 业务验收所用的可执行源码；本指南和回放在之后加入，旧预览包不包含它们。

```sh
git clone https://github.com/LeeJUNhao791/mcp-slim.git
cd mcp-slim
git checkout ec7be8985349a23360a9b1eb7972231f1119a5dd
python -m mcp_slim --version
python -m mcp_slim audit examples/catalog200.json --out audit.json
python -m mcp_slim compare examples/catalog200.json --query "sum numbers" --call demo/sum_numbers --out comparison.json
```

Windows、Python 3.11.4 实测：三个 Python 命令均退出 0；版本为 `0.1.0-preview.1`。`audit.json` 包含 200 个工具、102,586 原文件字节、70,347 紧凑目录字节。该目录明确是**合成数据**。`comparison.json` 包含发现、调用封装和测量假设；比较不会执行后端工具，字节及 token 估算也不是账单测量。

每个 `--out` 都要求新文件。重试请换文件名；同名输出会被保留，命令退出 2。检查自己的 `tools/list` JSON 时，把 `examples/catalog200.json` 换成本地路径。较小的工具目录可能无需网关。

## 2. 接入随附示例

使用[客户端配置](../examples/client-config.json)，将 Python 和源码位置替换为实际绝对路径。[README 接入步骤](../README.zh-CN.md#接入客户端)展示了同一配置。网关会以你的用户权限运行可信本地代码。

让客户端先用 `{"query":"sum"}` 调用 `discover_tools`，再用以下参数调用 `call_tool`：

```json
{"tool":"demo/sum_numbers","arguments":{"a":2,"b":5}}
```

预期得到 `structuredContent: {"sum":7}`。这一步真正执行了随附的确定性示例；发现工具本身不等于调用，也不等于安全审查。

## 3. 复现真实业务回放（可选）

这部分不属于五分钟首份报告。下载、后端准备和已登录模型客户端可能需要更久。在 `mcp-slim` 的同级父目录获取两个后端，并固定到验收版本：

```powershell
Set-Location ..
git clone https://github.com/LeeJUNhao791/aar-diff.git
git -C aar-diff checkout 9ec1d67b25a151e5ad8ce5fcf383d54063435389
git clone https://github.com/LeeJUNhao791/skillgate.git
git -C skillgate checkout cd87a0ac9f92b609520c319fc5097fa5ff880578
python -m venv mcp-backend-env
$backendPython = (Resolve-Path 'mcp-backend-env/Scripts/python.exe').Path
& $backendPython -m pip install 'mcp==2.3.0'
& $backendPython -m pip check
```

MCP Slim 自身仍只依赖标准库。在源码目录之外新建 `gateway-business.json`，写入实际绝对路径。配置只允许两个明确的后端工具：

```json
{
  "timeout_seconds": 20,
  "servers": [
    {"id":"aar","command":["C:/src/mcp-backend-env/Scripts/python.exe","-B","C:/src/aar-diff/server.py"],"allow":["aar_diff_compare"]},
    {"id":"skills","command":["C:/src/mcp-backend-env/Scripts/python.exe","-B","C:/src/skillgate/server.py"],"allow":["skillgate_audit"]}
  ]
}
```

让本地 stdio 客户端使用你的 Python，按绝对路径启动 `mcp-slim/server.py --config gateway-business.json`。套用 [README 客户端 JSON 结构](../README.zh-CN.md#接入客户端)，每个参数分别放入数组。沿用你平时的客户端审批设置，无需修改全局配置。

AAR 任务使用未经重打包的公开 [WebRTC 104.5112.10 AAR](https://repo.maven.apache.org/maven2/io/github/webrtc-sdk/android/104.5112.10/android-104.5112.10.aar) 和 [150.7871.01 AAR](https://repo.maven.apache.org/maven2/io/github/webrtc-sdk/android/150.7871.01/android-150.7871.01.aar)。保存在仓库之外，并与[回放来源记录](assets/business-demo.provenance.json)核对 SHA-256。也可以改用你有权检查的归档，示例计数随之变化。

让客户端先发现 `aar/aar_diff_compare`，用绝对 `old_archive` 和 `new_archive` 路径调用它；再发现 `skills/skillgate_audit`，对你本地 `skillgate/skills/skillgate` 的绝对路径执行 `host: "codex"` 审计。以下是 `call_tool` 参数结构，请替换示例路径：

```json
{"tool":"aar/aar_diff_compare","arguments":{"old_archive":"C:/inputs/android-104.5112.10.aar","new_archive":"C:/inputs/android-150.7871.01.aar"}}
{"tool":"skills/skillgate_audit","arguments":{"skill_dir":"C:/src/skillgate/skills/skillgate","host":"codex"}}
```

可选恢复检查：先对故意不存在的 Skill 目录调用，预期得到 `[E_INPUT_INVALID]`，再在同一会话重试实际目录。输入错误不能作为审计通过。

## 本次真实运行证明了什么

2026-12-06，Windows Codex CLI `0.174.0-alpha.17` 通过 Slim 完成两项任务，使用单次配置和内置自动审阅。完整直接/网关结果一致；实际 Codex 事件里的内容及结构化值也一致。两个 Codex 进程均退出 0。

| 业务报告 | 实测结果 |
| --- | --- |
| WebRTC 104 → 150 | `breaking`，退出 1；87 项破坏性变化、0 警告、307 项新增；JVM/JNI 破坏兼容，16 KB/Manifest 兼容 |
| 打包的 SkillGate Skill，Codex 目标 | `pass`，退出 0；0 错误、0 警告、**58 项 not_checked**；Pack/Poison/Host 通过；Trial/Provenance **not_run** |
| 故意不存在的目录 | 返回工具输入错误，随后恢复成功 |

AAR 结果不支持直接替换升级；这是分析成功、业务结论为不兼容。完整 AAR 工具结果是 466,841 紧凑 UTF-8 JSON 字节，网关原样保留，不压缩业务结果。字节数不代表 token 或账单。两项完整 Codex 任务耗时 52.34 秒、56.75 秒，包含客户端、模型和审阅，不是网关性能基准。

[15 秒动画](assets/business-demo.gif)是**剪辑后的转录渲染，不是现场录屏，也不表示任务只需 15 秒**。[脱敏事件](assets/business-transcript.json)及[输入、源码、媒体哈希](assets/business-demo.provenance.json)记录其依据。归档/Skill 静态检查不证明设备或运行时行为、宿主加载、安全认证或生产可用。

## 遇到问题

发现不到工具：检查 `allow` 是否填写精确原工具名，修改后重启。启动失败：使用后端环境里的 Python，并核对 MCP 2.3.0。工具错误：同时检查 `isError` 和结构化业务状态，不能只看客户端进程退出码。可用[反馈模板](feedback-template.md)提交简短脱敏记录。
