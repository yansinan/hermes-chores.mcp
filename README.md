# hermes-chores.mcp

Hermes 日常运维 — 通过 MCP 协议暴露为可调用的工具。

Fork 自 [template.mcp](https://github.com/yansinan/template.mcp)。

## 目录结构

```
hermes-chores.mcp/
├── mcp-server.py      # Stdio MCP 服务器
├── skills/            # ← git submodule → yansinan/mcp.skills
├── scripts/           # 辅助脚本
├── configs/           # 参考配置
├── docs/              # 文档与笔记
├── PRINCIPLES.md
├── AGENTS.md
└── README.md
```

MCP 工具暴露的内容存储在 `skills/`（`yansinan/mcp.skills` 子模块）。

## 更新 skills

```bash
git submodule update --remote skills
```

## tools/call 参数（附件通道）

无参数返回 SKILL.md 正文；技能目录下的其它文件（references/ scripts/ templates/）都算附件：

| 参数 | 返回 |
|---|---|
| `{"list": true}` | 附件清单（相对路径 + 字节数） |
| `{"file": "references/x.md"}` | 附件正文（可只写文件名；`../` 越界会被拦） |
| `{"grep": "正则"}` | 附件内容检索，返回「路径:行号: 内容」（最多 60 行） |

## 快速开始

### 注册到 LiteLLM

```yaml
mcp_servers:
  hermes-chores:
    transport: stdio
    command: python3
    args: [/mcps/hermes-chores.mcp/mcp-server.py]
    allow_all_keys: true
```

### 验证

```bash
printf '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}\n' | python3 mcp-server.py
```
