# hermes-chores.mcp

Fork 自 [template.mcp](https://github.com/yansinan/template.mcp)。

## 目录结构

```
hermes-chores.mcp/
├── mcp-server.py      # Stdio MCP 服务器骨架
├── PRINCIPLES.md      # 仓库基本原则
├── AGENTS.md          # AI Agent 工作指南
├── skills/            # MCP 工具暴露的内容目录
├── scripts/           # 辅助脚本
├── configs/           # 参考配置
├── docs/              # 文档与笔记
└── README.md
```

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
