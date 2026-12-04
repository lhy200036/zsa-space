# -*- coding: utf-8 -*-
"""知识库标签零误标审查引擎：全库时间校准、系统垃圾清理、按目录分组待审队列与批量审定锁定"""
import json
import os
import kb_store
import kb_scale
from date_audit import is_system_junk, resolve_authentic_date, compute_audit_verdict
from doc_extractor import TEXTURE_DIR_NAMES
from project_tagger import extract_project_name, build_auto_server_rel_dir


def _folder_of(rel_path: str) -> str:
    p = (rel_path or "").replace("\\", "/")
    return p.rsplit("/", 1)[0] if "/" in p else "(根目录)"


def recalibrate_existing_db(force: bool = False) -> dict:
    """无损重校存量数据库：剔除 Windows 系统垃圾，用防误判算法修正历史错标时间与项目名，绝不覆盖已人工审定记录。"""
    kb_store.init_db()
    if not force and int(kb_store.get_meta("date_audit_v", 0) or 0) >= 1:
        return {"ok": True, "skipped": True}

    removed_junk, fixed_dates, fixed_projects, review_cnt = 0, 0, 0, 0
    with kb_store._DB_LOCK, kb_store._conn() as con:
        rows = con.execute("SELECT id, filename, rel_path, audit_status, data_json FROM records").fetchall()
        for r in rows:
            fn = r["filename"] or ""
            rp = r["rel_path"] or ""
            parts = rp.replace("\\", "/").split("/")
            if is_system_junk(fn, False) or any(is_system_junk(seg, True) or seg.strip().lower() in TEXTURE_DIR_NAMES for seg in parts[:-1]):
                con.execute("DELETE FROM records WHERE id=?", (r["id"],))
                con.execute("DELETE FROM records_fts WHERE rec_id=?", (r["id"],))
                removed_junk += 1
                continue

            d = json.loads(r["data_json"])
            if (r["audit_status"] == "verified") or (d.get("audit_status") == "verified"):
                continue

            old_y, old_p = str(d.get("dim5_year", "")), d.get("project_name", "")
            mt_str = d.get("mtime_str") or ""
            mt_year = int(mt_str[:4]) if (len(mt_str) >= 4 and mt_str[:4].isdigit()) else 0
            di = resolve_authentic_date(fn, rp, mt_year, mt_str, d.get("dim4_doctype", ""))
            d.update(di)
            if not (d.get("dim8_security", "").startswith("🔴L4")):
                d["project_name"] = extract_project_name(fn, rp, d.get("dim1_entity", ""), d.get("dim4_doctype", ""))
            status, reasons = compute_audit_verdict(d)
            d["audit_status"], d["audit_reasons"], d["needs_confirm"] = status, reasons, (status == "review")
            d["auto_server_rel_dir"] = build_auto_server_rel_dir(d)

            if str(d["dim5_year"]) != old_y:
                fixed_dates += 1
            if d["project_name"] != old_p:
                fixed_projects += 1
            if status == "review":
                review_cnt += 1

            con.execute(
                "UPDATE records SET dim5_year=?, dim5_month=?, project_name=?, audit_status=?, data_json=? WHERE id=?",
                (d["dim5_year"], d["dim5_month"], d["project_name"], status, json.dumps(d, ensure_ascii=False), r["id"]),
            )
    kb_store.set_meta("date_audit_v", 1)
    return {
        "ok": True, "removed_junk": removed_junk, "fixed_dates": fixed_dates,
        "fixed_projects": fixed_projects, "review_count": review_cnt,
        "summary": kb_scale.get_sql_summary(),
    }


def get_audit_queue(mode: str = "all", limit: int = 60) -> dict:
    """按所在目录聚合返回待审查队列，支持一键查看：全部待审 / 时间存疑 / 仅磁盘时间 / 类别低置信 / 项目主体待定 / 已审定。"""
    kb_store.init_db()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        rows = con.execute("SELECT id, filename, rel_path, dim5_year, project_name, media_category, dim1_entity, dim3_dept, audit_status, data_json FROM records").fetchall()

    counts = {"total": len(rows), "review_total": 0, "date_issue": 0, "mtime_only": 0, "category_low": 0, "project_missing": 0, "verified_total": 0}
    groups = {}

    for r in rows:
        d = json.loads(r["data_json"])
        st = r["audit_status"] or d.get("audit_status") or "auto"
        reasons = d.get("audit_reasons") or []
        ysrc = d.get("year_source") or "文件修改时间"
        is_date_issue = (r["dim5_year"] in ("", "未知", "待核实") or bool(d.get("year_conflict")) or any("时间" in x or "年份" in x for x in reasons))
        is_mtime_only = (ysrc == "文件修改时间" and st != "verified")
        is_cat_low = (int(d.get("category_confidence", 90)) < 85 and st != "verified")
        is_proj_miss = ((r["project_name"] in ("", "待归属项目") or (r["dim1_entity"] or "").startswith("未定主体")) and st != "verified")

        if st == "verified":
            counts["verified_total"] += 1
        elif st == "review":
            counts["review_total"] += 1
        if is_date_issue and st != "verified":
            counts["date_issue"] += 1
        if is_mtime_only:
            counts["mtime_only"] += 1
        if is_cat_low:
            counts["category_low"] += 1
        if is_proj_miss:
            counts["project_missing"] += 1

        hit = (
            (mode == "all" and st == "review")
            or (mode == "date" and is_date_issue and st != "verified")
            or (mode == "mtime" and is_mtime_only)
            or (mode == "category" and is_cat_low)
            or (mode == "project" and is_proj_miss)
            or (mode == "verified" and st == "verified")
        )
        if not hit:
            continue

        fk = _folder_of(r["rel_path"])
        g = groups.get(fk)
        if not g:
            g = {
                "folder_key": fk, "count": 0, "sample_ids": [], "sample_names": [],
                "current_year": r["dim5_year"] or "待核实", "year_source": ysrc,
                "current_project": r["project_name"] or "待归属项目",
                "current_category": r["media_category"] or "文档合同",
                "current_entity": r["dim1_entity"] or "未定主体(待确认)",
                "audit_status": st, "reasons": set(),
            }
            groups[fk] = g
        g["count"] += 1
        if len(g["sample_ids"]) < 5:
            g["sample_ids"].append(r["id"])
        if len(g["sample_names"]) < 3:
            g["sample_names"].append(r["filename"])
        for rs in reasons:
            g["reasons"].add(rs)
        if is_mtime_only and mode == "mtime":
            g["reasons"].add("仅依据磁盘修改时间")

    out = sorted(groups.values(), key=lambda x: (-x["count"], x["folder_key"]))[:limit]
    for g in out:
        g["reasons"] = sorted(g["reasons"])[:4]
    return {"ok": True, "mode": mode, "counts": counts, "groups": out}


def batch_verify_audit(folder_key: str = "", record_ids=None, updates: dict = None) -> dict:
    """按目录或指定ID批量修正标签并设为『已人工审定锁定』，后续重扫绝不覆盖。"""
    kb_store.init_db()
    upd = updates or {}
    updated = 0
    with kb_store._DB_LOCK, kb_store._conn() as con:
        if record_ids:
            ph = ",".join("?" for _ in record_ids)
            rows = con.execute(f"SELECT id, rel_path, data_json FROM records WHERE id IN ({ph})", list(record_ids)).fetchall()
        elif folder_key:
            if folder_key == "(根目录)":
                rows = con.execute("SELECT id, rel_path, data_json FROM records WHERE rel_path NOT LIKE '%/%'").fetchall()
            else:
                rows = con.execute("SELECT id, rel_path, data_json FROM records WHERE rel_path LIKE ?", (folder_key + "/%",)).fetchall()
                rows = [r for r in rows if _folder_of(r["rel_path"]) == folder_key]
        else:
            return {"ok": False, "error": "请指定要审定的目录或文件ID"}

        for r in rows:
            d = json.loads(r["data_json"])
            if upd.get("dim5_year"):
                ny = str(upd["dim5_year"]).strip()
                d["dim5_year"] = ny
                d["dim5_month"] = f"{ny}-{d.get('dim5_month', '01')[-2:]}" if (ny.isdigit() and len(str(d.get("dim5_month", ""))) == 7 and str(d["dim5_month"])[-2:].isdigit()) else (f"{ny}-01" if ny.isdigit() else ny)
                d["year_source"] = "人工审定"
                d["year_confidence"] = 100
                d["year_conflict"] = False
            for k in ("project_name", "media_category", "dim1_entity", "dim3_dept"):
                if upd.get(k):
                    d[k] = str(upd[k]).strip()
            d["audit_status"] = "verified"
            d["audit_reasons"] = []
            d["needs_confirm"] = False
            d["evidence"] = "人工审查已核实锁定"
            d["auto_server_rel_dir"] = build_auto_server_rel_dir(d)
            con.execute(
                "UPDATE records SET dim5_year=?, dim5_month=?, project_name=?, media_category=?, "
                "dim1_entity=?, dim3_dept=?, audit_status='verified', data_json=? WHERE id=?",
                (d.get("dim5_year", ""), d.get("dim5_month", ""), d.get("project_name", ""),
                 d.get("media_category", ""), d.get("dim1_entity", ""), d.get("dim3_dept", ""),
                 json.dumps(d, ensure_ascii=False), r["id"]),
            )
            kb_store._sync_fts(con, r["id"], d)
            updated += 1

    return {"ok": True, "updated_count": updated, "summary": kb_scale.get_sql_summary()}
