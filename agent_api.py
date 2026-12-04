# -*- coding: utf-8 -*-
"""AI 智能体操控标准接口层 (/api/agent/v1/*)：供 WorkBuddy / 反重力 / Dify / MCP 安全调用"""
import os
import kb_store
import kb_scale
from project_tagger import build_auto_server_rel_dir
from ingest_service import preview_ingest_batch, commit_ingest_batch, get_server_kb_root
from job_queue import JOB_MANAGER
from atomic_organizer import run_atomic_organize, rollback_latest_organize

AGENT_MANIFEST = {
    "service": "ZSA Space Agent Control API",
    "version": "1.0.0",
    "security_policy": "L4 financial files are strictly blocked from search results and auto-ingest.",
    "tools": [
        {"name": "zsa_search_files", "method": "POST", "path": "/api/agent/v1/search",
         "params": ["q", "category", "year", "project", "entity", "stage", "page", "page_size"]},
        {"name": "zsa_list_facets", "method": "GET", "path": "/api/agent/v1/facets", "params": []},
        {"name": "zsa_classify_and_ingest", "method": "POST", "path": "/api/agent/v1/ingest",
         "params": ["paths", "server_kb_root", "confidence_threshold", "dry_run"]},
        {"name": "zsa_update_tags", "method": "POST", "path": "/api/agent/v1/tag",
         "params": ["updates: [{id, project_name, media_category, dim1_entity, stage, dim7_quality, tags}]"]},
        {"name": "zsa_scan_folder", "method": "POST", "path": "/api/agent/v1/scan", "params": ["folder", "replace"]},
        {"name": "zsa_job_status", "method": "GET", "path": "/api/agent/v1/status", "params": []},
        {"name": "zsa_organize", "method": "POST", "path": "/api/agent/v1/organize", "params": ["target_root", "mode"]},
        {"name": "zsa_rollback", "method": "POST", "path": "/api/agent/v1/rollback", "params": []},
    ],
}


def handle_agent_get(path: str) -> tuple:
    if path == "/api/agent/v1/manifest":
        return 200, {"ok": True, **AGENT_MANIFEST}
    if path == "/api/agent/v1/facets":
        return 200, {"ok": True, **kb_scale.get_kb_facets()}
    if path == "/api/agent/v1/status":
        st = JOB_MANAGER.get_status()
        return 200, {"ok": True, "job": st, "summary": kb_scale.get_sql_summary(st.get("skipped_textures", 0))}
    return 404, {"ok": False, "error": "Unknown agent GET endpoint"}


def _safe_agent_item(r: dict) -> dict:
    return {
        "id": r.get("id"), "filename": r.get("filename"), "abs_path": r.get("abs_path"),
        "rel_path": r.get("rel_path"), "media_category": r.get("media_category"),
        "category_confidence": r.get("category_confidence", r.get("confidence", 85)),
        "project_name": r.get("project_name"), "dim1_entity": r.get("dim1_entity"),
        "dim5_year": r.get("dim5_year"), "dim5_month": r.get("dim5_month"),
        "stage": r.get("stage"), "dim7_quality": r.get("dim7_quality"),
        "dim8_security": r.get("dim8_security"), "size_kb": r.get("size_kb"),
        "auto_server_rel_dir": r.get("auto_server_rel_dir"),
    }


def handle_agent_post(path: str, body: dict, state_ref: dict) -> tuple:
    if path == "/api/agent/v1/search":
        res = kb_store.query_records(
            q=body.get("q", ""), category=body.get("category", ""),
            project=body.get("project", ""), year=str(body.get("year", "") or ""),
            entity=body.get("entity", ""), stage=body.get("stage", ""),
            page=int(body.get("page", 1) or 1), page_size=min(200, int(body.get("page_size", 50) or 50)),
        )
        # 严格过滤 L4 财务红线，绝不向外部 AI 智能体泄露
        safe = [_safe_agent_item(r) for r in res["items"] if not str(r.get("dim8_security", "")).startswith("🔴L4")]
        return 200, {"ok": True, "total": res["total"], "items": safe}

    if path == "/api/agent/v1/ingest":
        paths = body.get("paths") or []
        threshold = int(body.get("confidence_threshold", 85) or 85)
        dry_run = bool(body.get("dry_run", False))
        prev = preview_ingest_batch(paths=paths)
        items = prev.get("items") or []
        quarantined = []
        for it in items:
            if not str(it.get("dim8_security", "")).startswith("🔴L4") and int(it.get("category_confidence", 90)) < threshold:
                it["target_dir"] = "00_待人工确认复核区"
                it["auto_server_rel_dir"] = build_auto_server_rel_dir(it)
                quarantined.append(it.get("filename"))
        if dry_run:
            return 200, {"ok": True, "dry_run": True, "quarantined_low_conf": quarantined, "items": [_safe_agent_item(x) for x in items]}
        res = commit_ingest_batch(items, server_root=body.get("server_kb_root") or "")
        state_ref["records"] = res["records"]
        return 200, {
            "ok": True, "server_kb_root": res["server_kb_root"],
            "ingested_count": res["ingested_count"], "blocked_l4_count": res["blocked_l4_count"],
            "quarantined_low_conf": quarantined, "ai_index_path": res["ai_index_path"],
        }

    if path == "/api/agent/v1/tag":
        updates = body.get("updates") or ([body] if "id" in body else [])
        changed = []
        for u in updates:
            rec = kb_store.get_record_by_id(int(u.get("id", -1)))
            if not rec or str(rec.get("dim8_security", "")).startswith("🔴L4"):
                continue
            for k in ("project_name", "media_category", "dim1_entity", "dim2_business", "dim3_dept", "stage", "dim7_quality"):
                if k in u and u[k]:
                    rec[k] = str(u[k]).strip()
            if isinstance(u.get("tags"), list):
                rec["dim6_tags"] = [str(t).strip() for t in u["tags"] if str(t).strip()]
            rec["category_confidence"] = 100
            rec["needs_confirm"] = False
            rec["auto_server_rel_dir"] = build_auto_server_rel_dir(rec)
            rec["evidence"] = "AI智能体已校准"
            changed.append(rec)
        if changed:
            state_ref["records"] = kb_store.upsert_records(changed, replace_all=False)
        return 200, {"ok": True, "updated_count": len(changed), "items": [_safe_agent_item(c) for c in changed]}

    if path == "/api/agent/v1/scan":
        folder = (body.get("folder") or "").strip().strip('"')
        if not folder or not os.path.isdir(folder):
            return 400, {"ok": False, "error": f"目录不存在: {folder}"}
        res = JOB_MANAGER.start_incremental_scan(
            os.path.abspath(folder), replace_workspace=bool(body.get("replace", False)),
            on_finish=lambda _st: state_ref.__setitem__("records", kb_store.load_all_records()),
        )
        return (200 if res.get("ok") else 409), res

    if path == "/api/agent/v1/organize":
        recs = kb_store.load_all_records(limit=50000)
        res = run_atomic_organize(recs, body.get("target_root") or get_server_kb_root(), mode=body.get("mode", "hardlink"))
        return 200, res

    if path == "/api/agent/v1/rollback":
        res = rollback_latest_organize()
        if res.get("ok"):
            state_ref["records"] = kb_store.load_all_records()
        return (200 if res.get("ok") else 400), res

    return 404, {"ok": False, "error": "Unknown agent POST endpoint"}
