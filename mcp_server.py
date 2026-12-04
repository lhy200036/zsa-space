# -*- coding: utf-8 -*-
"""ZSA Space 标准 MCP Server (JSON-RPC 2.0 over stdio)：可直接接入反重力 / WorkBuddy / Claude / Cursor"""
import json
import sys
import kb_store
import kb_scale
from agent_api import handle_agent_post

TOOLS = [
    {
        "name": "zsa_search_files",
        "description": "按专业类别(VI平面/3D空间/视频成片/策划PPT/CAD图纸/标书造价/实景图库/文档合同)、年份、项目名与关键词检索 ZSA 知识库（自动屏蔽 L4 财务红线）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "q": {"type": "string", "description": "全文检索关键词"},
                "category": {"type": "string", "description": "专业类别：VI平面/3D空间/视频成片/策划PPT/CAD图纸/标书造价/实景图库/文档合同"},
                "year": {"type": "string", "description": "年份，如 2025"},
                "project": {"type": "string", "description": "项目名称"},
                "page_size": {"type": "integer", "default": 30},
            },
        },
    },
    {
        "name": "zsa_list_facets",
        "description": "获取 ZSA 知识库全库统计分面（专业类别、年份、项目分布与总容量）",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "zsa_classify_and_ingest",
        "description": "分析本地文件或目录类目并按置信度门控自动归档入库服务器（低置信进待复核区，L4 财务强制拦截）",
        "inputSchema": {
            "type": "object",
            "required": ["paths"],
            "properties": {
                "paths": {"type": "array", "items": {"type": "string"}},
                "server_kb_root": {"type": "string"},
                "confidence_threshold": {"type": "integer", "default": 85},
                "dry_run": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "zsa_update_tags",
        "description": "精准修改指定档案的所属项目名、专业类别、归属主体与标签",
        "inputSchema": {
            "type": "object",
            "required": ["id"],
            "properties": {
                "id": {"type": "integer"},
                "project_name": {"type": "string"},
                "media_category": {"type": "string"},
                "dim1_entity": {"type": "string"},
                "stage": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    {
        "name": "zsa_get_mindmap",
        "description": "获取按年份(TIME)、类别(CATEGORY)或项目(PROJECT)聚合的全库知识结构",
        "inputSchema": {
            "type": "object",
            "properties": {"lens": {"type": "string", "enum": ["TIME", "CATEGORY", "PROJECT", "ENTITY"], "default": "TIME"}},
        },
    },
]


def _reply(msg: dict):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _call_tool(name: str, args: dict) -> dict:
    dummy_state = {"records": []}
    if name == "zsa_search_files":
        _, res = handle_agent_post("/api/agent/v1/search", args or {}, dummy_state)
        return res
    if name == "zsa_list_facets":
        return {"ok": True, **kb_scale.get_kb_facets()}
    if name == "zsa_classify_and_ingest":
        _, res = handle_agent_post("/api/agent/v1/ingest", args or {}, dummy_state)
        return res
    if name == "zsa_update_tags":
        _, res = handle_agent_post("/api/agent/v1/tag", args or {}, dummy_state)
        return res
    if name == "zsa_get_mindmap":
        return {"ok": True, **kb_scale.get_mindmap_aggregate((args or {}).get("lens", "TIME"))}
    return {"ok": False, "error": f"Unknown tool: {name}"}


def main():
    kb_store.init_db()
    kb_scale.init_m2_tables()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}
        if method == "initialize":
            _reply({"jsonrpc": "2.0", "id": req_id, "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "zsa-space-kb", "version": "1.0.0"},
                "capabilities": {"tools": {}},
            }})
        elif method == "tools/list":
            _reply({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            out = _call_tool(params.get("name", ""), params.get("arguments") or {})
            _reply({"jsonrpc": "2.0", "id": req_id, "result": {
                "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}],
            }})
        elif req_id is not None:
            _reply({"jsonrpc": "2.0", "id": req_id, "result": {}})


if __name__ == "__main__":
    main()
