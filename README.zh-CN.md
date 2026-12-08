# MCP Slim

[![CI](https://github.com/LeeJUNhao791/mcp-slim/actions/workflows/ci.yml/badge.svg)](https://github.com/LeeJUNhao791/mcp-slim/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/mcp-slim?include_prereleases)](https://github.com/LeeJUNhao791/mcp-slim/releases)
[![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[English](README.md) · [测量方法](docs/measurements.md) · [兼容性记录](docs/compatibility.md)

预览版 [**0.1.0-preview.1**](https://github.com/LeeJUNhao791/mcp-slim/releases/tag/v0.1.0-preview.1)，参见 [更新说明](CHANGELOG.md)。

审计保存下来的 MCP `tools/list` 工具目录，也可以把可信本地 stdio 服务接到
两个固定工具后面：**`discover_tools`** 和 **`call_tool`**。
Python 3.11+，仅使用标准库，不需要安装依赖、模型账号或 API Key。

这是一个便于检查的小型网关，重点是离线目录测量和明确的调用允许名单。
[Anthropic Tool Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool)
和 [MCPProxy](https://github.com/smart-mcp-proxy/mcpproxy-go) 已有动态工具发现能力。
本项目不宣称首创、通用兼容、节省 95% 账单或零重启；已有工具延迟加载能力的
客户端可能不需要再加网关。

## 从真实流程开始

[五分钟源码上手](docs/five-minute-guide.zh-CN.md) · [首次使用反馈](docs/feedback-template.md)

![真实 Codex 业务调用的剪辑转录渲染，不是现场录屏](docs/assets/business-demo.gif)

通过 Slim 完成真实 WebRTC 归档比较和打包 Skill 审计。15 秒是剪辑转录动画长度；实际任务耗时 52.34 秒、56.75 秒。[输入、源码版本和证据边界](docs/five-minute-guide.zh-CN.md#本次真实运行证明了什么)。

## 下载并运行

[下载源码 ZIP](https://github.com/LeeJUNhao791/mcp-slim/archive/refs/heads/main.zip)，
解压后在该目录打开终端。也可以：

```sh
git clone https://github.com/LeeJUNhao791/mcp-slim.git
cd mcp-slim
python -m mcp_slim --version
python -m mcp_slim audit examples/catalog200.json --out audit.json
python -m mcp_slim compare examples/catalog200.json --query "sum numbers" --call demo/sum_numbers --out comparison.json
```

`audit.json` 区分原文件字节和紧凑 JSON 的估算值；`comparison.json` 包含完整的
测量数据与发现额外开销。`compare` 是离线分析，`--call` 只指定用于测量的调用
封装，不会执行工具。可加 `--arguments-json '{"a":2,"b":5}'` 测量这些参数
（POSIX shell 或 PowerShell 7）；提交的示例测量数字使用了这组参数。
`--out` 只能创建新文件，已有同名文件返回退出码 2 并保留原文件。
不传 `--out` 时输出 JSON 到标准输出。200 工具目录明确属于合成测试数据。

## 接入客户端

**2026-12-06**，Windows 上实际 Codex CLI 已完成 `discover_tools` → `call_tool`，
调用随附示例的 `2 + 5` 返回 **7**，进程退出码为 0。此次使用
`--approve-for-me`，临时采用 workspace-write 自动审阅和单次 MCP 配置，
没有修改全局设置。该结果仅覆盖这次客户端、示例及审批配置，不代表任意
客户端或审批模式都兼容。首次启动失败及可选首页游标修复见
[兼容性记录](docs/compatibility.md#codex-cli-startup-regression)。

参考 [examples/client-config.json](examples/client-config.json)，替换两个占位路径。
Windows JSON 路径可以使用 `/`。如果客户端找不到 `python`，把 `command`
改为 Python 3.11+ 解释器的完整路径：

```json
{
  "mcpServers": {
    "mcp-slim": {
      "command": "python",
      "args": ["/path/to/mcp-slim/server.py", "--config", "/path/to/mcp-slim/examples/gateway.json"]
    }
  }
}
```

`server.py` 可以从任意工作目录启动，通过标准输入输出收发 MCP 协议。
在源码目录内，也可以运行：
`python -m mcp_slim wrap --config examples/gateway.json`。

让客户端先发现工具，再按返回的 ID 调用：

```json
{"name":"discover_tools","arguments":{"query":"sum","limit":5}}
{"name":"call_tool","arguments":{"tool":"demo/sum_numbers","arguments":{"a":2,"b":5}}}
```

上面是 `tools/call` 的参数对象，不是完整 JSON-RPC 请求。示例会返回
`structuredContent: {"sum":7}`。发现采用不区分大小写的名称/描述子串匹配，
所有查询词都必须匹配；空查询按稳定 ID 顺序列出允许的工具。
`limit` 为 1–20，默认 5；`matched_count` 大于 `returned_count` 时请缩小查询范围。

## 配置后端

示例 [examples/gateway.json](examples/gateway.json) 运行随附的分页服务：

```json
{
  "timeout_seconds": 10,
  "servers": [
    {
      "id": "demo",
      "command": ["python", "-u", "demo_server.py"],
      "allow": ["sum_numbers", "echo"]
    }
  ]
}
```

`command` 必须是固定 argv 数组，以 `shell=False` 启动。可选 `cwd` 默认是
配置文件所在目录；相对 `cwd` 也以此目录解析。继承当前环境变量和后端错误
输出。后端命令是拥有当前用户权限的可信可执行代码，网关不是隔离环境。

服务 ID 为 1–64 个 ASCII 字母、数字、`_` 或 `-`，必须唯一。工具 ID 使用
`服务ID/原工具名`，不同后端可以有同名工具。
`allow` 只能填写**精确的原工具名**，不支持通配符。省略或空数组表示默认禁止，
发现结果也不会列出未允许的工具。名单里出现未知工具会在启动时报告错误。
配置和目录在当前进程中固定，变更后需要重启。

每个后端使用一个持久进程，先完成初始化并发送 `notifications/initialized`，
再读取全部 `tools/list` 分页。任一后端启动失败会让整个网关启动失败，
不会悄悄省略某个服务。

## 范围与限制

- 支持 MCP `2024-11-05`、`2025-03-26`、`2025-06-18`、`2025-11-25` 的常见
  stdio 工具子集及版本协商。对客户端的工具目录只有一页，固定两个工具；
  省略游标、`null` 或空字符串都读取该页，非空游标会被拒绝。
  后端目录最多读取 1,000 页。
- 后端工具结果对象原样返回，保留 `isError`、文本/媒体、`structuredContent`
  和 `_meta`。后端 JSON-RPC 错误的原对象保留在 `error.data.backend_error` 中。
- 检查配置、工具元信息结构和网关自己的参数类型，**不是完整 JSON Schema
  验证器**。后端 `inputSchema`/`outputSchema` 原样返回，由后端验证自身参数
  和输出。工具被发现不代表它可以安全执行。
- 请求串行处理，每条 JSON 行最多 8 MiB，读取和写入有超时限制。超时或协议
  错误会关闭该后端直接进程，不自动重试或重新启动；其他后端仍可使用。
  超时前调用可能已经产生副作用。
- 不支持 HTTP/OAuth、监听热更新、资源、提示词、任务、采样、elicitation、
  roots、进度转发或取消转发。后端 ping 会收到响应，其他服务端请求会被
  明确拒绝，通知会被忽略。前端请求 `_meta` 不透传到后端。直接进程退出
  等待有上限；后代进程清理由后端负责。

退出码：**0** 报告成功或正常 stdio EOF；**2** 输入、配置或输出文件错误；
**3** 后端启动/协议失败或前端消息过大；**130** 中断。
已经处理的工具错误不会让服务进程退出，请检查 JSON-RPC 错误或 `isError`。
调用中的传输故障返回错误结果，该后端在当前会话内保持关闭。

## 验证

```sh
python -m unittest discover -s tests -v
python -m compileall -q mcp_slim server.py examples/demo_server.py
```

测试使用真实子进程，覆盖初始化顺序、分页、同名隔离、允许名单、结构化与
错误结果保留、非法消息、退出、阻塞写入及继承管道清理。
CI 配置了 Windows/Linux/macOS、Python 3.11–3.13。
[兼容性记录](docs/compatibility.md) 区分实际本机测试和仅配置的 CI，记录了
两个现有 SDK 服务的真实调用；CI 配置存在并不等于所有平台已通过。

MIT 许可。参见 [贡献说明](CONTRIBUTING.md)、[安全范围](SECURITY.md) 和
[社区行为规范](CODE_OF_CONDUCT.md)。
