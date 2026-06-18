# AGENTS.md — AI Agent 工作指南

本文档是 AI Agent（Hermes、Claude Code 等）在操作此仓库时的行为准则。

## 仓库范围

Fork 自 template.mcp。用于 Hermes 日常运维相关的内容组织。

**目录结构：**

```
hermes-chores.mcp/
├── mcp-server.py       # Stdio MCP 服务器（主入口）
├── skills/             # 内容目录（MCP 工具暴露的数据）
├── scripts/            # 辅助脚本
├── configs/            # 参考配置
├── docs/               # 文档与笔记
├── PRINCIPLES.md       # 仓库基本原则
├── AGENTS.md           # 本文件
└── README.md
```

## 基本原则

参见 PRINCIPLES.md。

## Agent 操作规范

### 定制 mcp-server.py

- 修改 `可定制区域` 内的常量（SERVER_INFO、CONTENT_DIR）
- 保持 MCP 协议主循环（`main()` 函数）不变
- 按需扩展 `load_entries()`、`handle_list_tools()`、`handle_call_tool()`

### 添加内容

- 每个内容条目一个子目录，内含 SKILL.md / index.md / README.md
- 如需更改文件扫描逻辑，修改 `load_entries()`

### 搜索优先级

1. `man <component>` / `<command> --help`
2. 搜索 `<component> official documentation`
3. 搜索 `<component> site:github.com`
4. 本仓库已有内容
5. 其他网络搜索

---

*本文件需与 PRINCIPLES.md 保持一致。*
