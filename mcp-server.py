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
import re
import sys
from pathlib import Path

# ==================== 可定制区域 ====================

SERVER_INFO = {
    "name": "mcpChores",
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

                # 技能目录下除正文外的其它文件 = 附件（references/ scripts/ templates/ …），
                # 通过 tools/call 的 file 参数读取、list 参数枚举。
                files = sorted(
                    str(p.relative_to(sub))
                    for p in sub.rglob("*")
                    if p.is_file() and p != desc_file and ".git" not in p.parts
                )

                entries.append({
                    "name": sub.name,
                    "description": desc or f"条目: {sub.name}",
                    "path": str(desc_file),
                    "tags": tags,
                    "files": files,
                })
            else:
                # 没有 SKILL.md 则继续递归扫描子目录（支持分类目录）
                _scan(sub, depth + 1)

    _scan(base)
    return entries


def _tool_schema(files: list[str]) -> dict:
    """构造工具 inputSchema。

    出处：MCP 规范 2025-11-25 «Tools» — `inputSchema` 是 "JSON Schema defining expected
    parameters"，工具通过 tools/call 的 `arguments` 对象传参；无参数工具推荐写
    `{"type": "object", "additionalProperties": false}`。
    https://modelcontextprotocol.io/specification/2025-11-25/server/tools
    """
    if not files:
        return {"type": "object", "additionalProperties": False}
    # 工具列表每轮都进模型上下文，附件名只列前几个，控制在百字符级；
    # 完整清单靠 list 参数自取，传错名字时也会返回。
    shown = "、".join(files[:4]) + (f" 等 {len(files)} 个" if len(files) > 4 else "")
    return {
        "type": "object",
        "properties": {
            "file": {
                "type": "string",
                "description": f"读取本技能目录下的附件（如 {shown}）；留空返回 SKILL.md 正文。",
            },
            "list": {
                "type": "boolean",
                "description": "true = 只返回本技能全部附件清单（路径 + 字节数），不返回正文。",
            },
            "grep": {
                "type": "string",
                "description": "正则搜索本技能全部附件内容，返回「路径:行号: 内容」（最多 60 行）。",
            },
        },
        "additionalProperties": False,
    }


def handle_list_tools() -> dict:
    """返回工具列表（每个技能目录对应一个工具）"""
    entries = load_entries(CONTENT_DIR)
    tools = []
    for e in entries:
        tools.append({
            "name": e["name"],
            "description": e["description"],
            # 出处同上：schema 必须携带 name/description/inputSchema 三字段
            "inputSchema": _tool_schema(e.get("files") or []),
        })
    return {"tools": tools}


def _grep(skill_dir: Path, files: list[str], pattern: str, limit: int = 60) -> dict:
    """在附件里按正则搜行，返回「路径:行号: 内容」。

    输入校验与错误回传按 MCP 规范 2025-11-25 «Tools» 的 Tool Execution Errors（isError: true）。
    """
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        return {"content": [{"type": "text", "text": f"正则无效：{exc}"}], "isError": True}
    hits, scanned = [], 0
    for rel in files:
        try:
            lines = (skill_dir / rel).read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        for i, line in enumerate(lines, 1):
            if rx.search(line):
                hits.append(f"{rel}:{i}: {line.strip()[:200]}")
                if len(hits) >= limit:
                    break
        if len(hits) >= limit:
            break
    if not hits:
        return {"content": [{"type": "text", "text": f"未命中（grep={pattern}，扫描 {scanned} 个文本附件）"}]}
    tail = "（已达上限，缩小正则再看）" if len(hits) >= limit else ""
    return {"content": [{"type": "text", "text": f"命中 {len(hits)} 行{tail}\n" + "\n".join(hits)}]}


def handle_call_tool(name: str, arguments: dict) -> dict:
    """调用指定工具，返回技能内容。

    arguments 来自 tools/call 的 `arguments` 对象（MCP 规范 2025-11-25 «Tools» —
    "Calling Tools"）；无参数时为空对象。

    - 无参数        → SKILL.md 正文
    - `{"list": true}` → 本技能全部附件清单（路径 + 字节数）
    - `{"file": "x"}`  → 附件正文，路径限制在本技能目录内
    """
    entries = load_entries(CONTENT_DIR)
    matched = None
    for e in entries:
        if e["name"] == name:
            matched = e
            break
    if not matched:
        return {"content": [{"type": "text", "text": f"技能 '{name}' 未找到"}], "isError": True}

    path = Path(matched["path"])
    skill_dir = path.parent.resolve()
    files = matched.get("files") or []

    if isinstance(arguments, dict) and arguments.get("list"):
        if not files:
            return {"content": [{"type": "text", "text": "本技能没有附件，正文即 SKILL.md。"}]}
        lines = [f"{f}\t{(skill_dir / f).stat().st_size} B" for f in files]
        head = f"本技能附件共 {len(files)} 个（用 {{\"file\": \"<路径>\"}} 读取）："
        return {"content": [{"type": "text", "text": head + "\n" + "\n".join(lines)}]}

    pattern = str(arguments.get("grep") or "").strip() if isinstance(arguments, dict) else ""
    if pattern:
        return _grep(skill_dir, files, pattern)

    wanted = str(arguments.get("file") or "").strip() if isinstance(arguments, dict) else ""
    if wanted:
        target = (skill_dir / wanted).resolve()
        # 阻止 ../ 或符号链接把读取范围带出技能目录（规范 "Security Considerations: Validate all tool inputs"）
        ok = target.is_relative_to(skill_dir) and target.is_file()
        if not ok:
            # 允许只给 basename：附件清单里后缀唯一的那个当作目标
            hits = [f for f in files if f == wanted or f.endswith("/" + wanted)]
            if len(hits) == 1:
                target = (skill_dir / hits[0]).resolve()
                ok = target.is_file()
        if not ok:
            avail = "、".join(files) or "（无附件）"
            return {
                "content": [{"type": "text", "text": f"附件 '{wanted}' 不存在。可用：{avail}"}],
                "isError": True,
            }
        try:
            return {"content": [{"type": "text", "text": target.read_text(encoding="utf-8")}]}
        except UnicodeDecodeError:
            return {
                "content": [{"type": "text", "text": f"'{wanted}' 不是文本文件（{target.stat().st_size} B）。"}],
                "isError": True,
            }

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
