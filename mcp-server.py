#!/usr/bin/env python3
"""
hermes-chores.mcp MCP Server — Hermes 日常运维工具集。

协议：MCP JSON-RPC over stdio（符合 MCP 2025-03-26 规范）
生命周期：
  1. client → initialize → server → InitializeResult
  2. client → initialized (notification, 无需回复)
  3. client → tools/list → server → tools[]
  4. client → tools/call → server → content[]
"""

import json
import sys
from pathlib import Path

# ==================== 可定制区域 ====================

SERVER_INFO = {
    "name": "hermes-chores",
    "version": "1.0.0",
}

CAPABILITIES = {
    "tools": {},
}

HERE = Path(__file__).resolve().parent
CONTENT_DIR = HERE / "skills"

# ==================== 内容加载逻辑 ====================

def load_entries(base: Path) -> list[dict]:
    """递归扫描 skills/ 下的所有子目录，返回条目元信息。"""
    if not base.is_dir():
        return []

    entries = []

    def _scan(dirpath: Path, depth: int = 0):
        for sub in sorted(dirpath.iterdir()):
            if not sub.is_dir():
                continue

            # 如果这个目录本身有 SKILL.md 则作为条目收录
            desc_file = None
            for name in ("SKILL.md", "index.md", "README.md"):
                if (sub / name).is_file():
                    desc_file = sub / name
                    break

            if desc_file:
                text = desc_file.read_text(encoding="utf-8")
                desc = ""
                tags = []
                for line in text.splitlines():
                    if line.startswith("description:"):
                        desc = line.split(":", 1)[1].strip().strip('"').strip("'")
                    if line.startswith("tags:"):
                        raw = line.split(":", 1)[1].strip()
                        if raw.startswith("["):
                            raw = raw.strip("[]")
                        tags = [t.strip().strip('"').strip("'") for t in raw.split(",") if t.strip()]
                    if line.startswith("---") and desc:
                        break

                entries.append({
                    "name": sub.name,
                    "description": desc or f"条目: {sub.name}",
                    "path": str(desc_file),
                    "tags": tags,
                })
            else:
                # 没有 SKILL.md 则继续递归扫描子目录（支持分类目录）
                _scan(sub, depth + 1)

    _scan(base)
    return entries


def handle_list_tools() -> dict:
    """返回工具列表（每个技能目录对应一个工具）"""
    entries = load_entries(CONTENT_DIR)
    tools = []
    for e in entries:
        tools.append({
            "name": e["name"],
            "description": e["description"],
            "inputSchema": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        })
    return {"tools": tools}


def handle_call_tool(name: str, arguments: dict) -> dict:
    """调用指定工具，返回技能内容。"""
    entries = load_entries(CONTENT_DIR)
    matched = None
    for e in entries:
        if e["name"] == name:
            matched = e
            break
    if not matched:
        return {"content": [{"type": "text", "text": f"技能 '{name}' 未找到"}], "isError": True}

    path = Path(matched["path"])
    text = path.read_text(encoding="utf-8")
    return {"content": [{"type": "text", "text": text}]}


# ==================== MCP 协议主循环 ====================

MCP_PROTOCOL_VERSION = "2025-03-26"


def main():
    """MCP stdio 协议主循环：读 stdin JSON-RPC，写 stdout JSON-RPC"""
    initialized = False
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        method = req.get("method", "")
        req_id = req.get("id")

        # MCP 初始化握手
        if method == "initialize":
            params = req.get("params", {})
            client_version = params.get("protocolVersion", MCP_PROTOCOL_VERSION)
            resp = {
                "jsonrpc": "2.0", "id": req_id,
                "result": {
                    "protocolVersion": client_version,
                    "capabilities": CAPABILITIES,
                    "serverInfo": SERVER_INFO,
                },
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        # initialized notification — 无需回复
        if method == "notifications/initialized":
            initialized = True
            continue

        params = req.get("params", {})

        if method == "tools/list":
            result = handle_list_tools()
        elif method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments", {})
            result = handle_call_tool(name, arguments)
        else:
            resp = {
                "jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        resp = {"jsonrpc": "2.0", "id": req_id, "result": result}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
