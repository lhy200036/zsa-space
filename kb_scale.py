# -*- coding: utf-8 -*-
"""SQLite 扩展能力：增量扫描状态缓存、同卷原子整理回滚日志、百万级服务端 3D 脑图聚合"""
import json
import os
from datetime import datetime
import kb_store


def init_m2_tables():
    kb_store.init_db()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS file_index_state (
            abs_path TEXT PRIMARY KEY,
            mtime REAL NOT NULL,
            size_bytes INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS move_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id TEXT NOT NULL,
            src_path TEXT NOT NULL,
            dst_path TEXT NOT NULL,
            op TEXT NOT NULL,
            created_at TEXT NOT NULL,
            rolled_back INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_mj_batch ON move_journal(batch_id);
        """)


def load_stat_cache() -> dict:
    init_m2_tables()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        rows = con.execute("SELECT abs_path, mtime, size_bytes FROM file_index_state").fetchall()
        return {r["abs_path"]: (r["mtime"], r["size_bytes"]) for r in rows}


def clear_stat_cache():
    init_m2_tables()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        con.execute("DELETE FROM file_index_state")


def save_stat_batch(entries: list):
    """entries: [(abs_path, mtime, size_bytes), ...]"""
    if not entries:
        return
    init_m2_tables()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        con.executemany(
            "INSERT OR REPLACE INTO file_index_state(abs_path, mtime, size_bytes) VALUES (?, ?, ?)",
            entries,
        )


def log_move_journal(batch_id: str, moves: list):
    """moves: [(src_path, dst_path, op), ...]"""
    if not moves:
        return
    init_m2_tables()
    now = datetime.now().isoformat(timespec="seconds")
    with kb_store._DB_LOCK, kb_store._conn() as con:
        con.executemany(
            "INSERT INTO move_journal(batch_id, src_path, dst_path, op, created_at, rolled_back) VALUES (?, ?, ?, ?, ?, 0)",
            [(batch_id, s, d, op, now) for s, d, op in moves],
        )


def get_latest_journal_batch() -> tuple:
    init_m2_tables()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        row = con.execute(
            "SELECT batch_id FROM move_journal WHERE rolled_back=0 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None, []
        bid = row["batch_id"]
        rows = con.execute(
            "SELECT id, src_path, dst_path, op FROM move_journal WHERE batch_id=? AND rolled_back=0 ORDER BY id DESC",
            (bid,),
        ).fetchall()
        return bid, [dict(r) for r in rows]


def mark_journal_rolled_back(batch_id: str):
    with kb_store._DB_LOCK, kb_store._conn() as con:
        con.execute("UPDATE move_journal SET rolled_back=1 WHERE batch_id=?", (batch_id,))


def get_sql_summary(skipped_textures: int = 0) -> dict:
    kb_store.init_db()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        total = con.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        elite = con.execute("SELECT COUNT(*) FROM records WHERE dim7_quality LIKE '⭐S级%'").fetchone()[0]
        red = con.execute("SELECT COUNT(*) FROM records WHERE dim8_security LIKE '🔴L4%'").fetchone()[0]
        junk = con.execute("SELECT COUNT(*) FROM records WHERE dim7_quality LIKE '🗑️%'").fetchone()[0]
        recent = con.execute("SELECT COUNT(*) FROM records WHERE CAST(dim5_year AS INTEGER) >= 2024").fetchone()[0]
        uncls = con.execute("SELECT COUNT(*) FROM records WHERE dim1_entity LIKE '未定主体%'").fetchone()[0]
        warn = con.execute("SELECT COUNT(*) FROM records WHERE data_json LIKE '%\"warnings\": [\"%'").fetchone()[0]
        rev = con.execute("SELECT COUNT(*) FROM records WHERE audit_status = 'review'").fetchone()[0]
        ver = con.execute("SELECT COUNT(*) FROM records WHERE audit_status = 'verified'").fetchone()[0]
        sum_kb = con.execute("SELECT COALESCE(SUM(size_kb), 0) FROM records").fetchone()[0] or 0
    return {
        "total": total, "elite_s": elite, "recent_3yr": recent,
        "redline_l4": red, "unclassified": uncls, "junk_count": junk,
        "warning_count": warn, "skipped_textures": skipped_textures,
        "review_count": rev, "verified_count": ver,
        "total_gb": round(float(sum_kb) / 1048576.0, 2),
    }


def get_kb_facets() -> dict:
    """一次 SQLite 聚合返回全库精确分面计数（专业类别 / 年份 / 项目 / 快捷视图），支撑 50 万文件秒级检索"""
    kb_store.init_db()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        cats = con.execute(
            "SELECT COALESCE(NULLIF(media_category, ''), '文档合同') AS k, COUNT(*) AS cnt "
            "FROM records GROUP BY k ORDER BY cnt DESC"
        ).fetchall()
        years = con.execute(
            "SELECT COALESCE(NULLIF(dim5_year, ''), '待核实') AS k, COUNT(*) AS cnt "
            "FROM records GROUP BY k ORDER BY CASE WHEN k='待核实' THEN 0 ELSE CAST(k AS INTEGER) END DESC"
        ).fetchall()
        projs = con.execute(
            "SELECT COALESCE(NULLIF(project_name, ''), '待归属项目') AS k, COUNT(*) AS cnt "
            "FROM records GROUP BY k ORDER BY cnt DESC LIMIT 18"
        ).fetchall()
        depts = con.execute(
            "SELECT CASE WHEN INSTR(dim3_dept, '-') > 0 THEN SUBSTR(dim3_dept, 1, INSTR(dim3_dept, '-') - 1) "
            "ELSE COALESCE(NULLIF(dim3_dept, ''), '待分配部门') END AS k, COUNT(*) AS cnt "
            "FROM records GROUP BY k ORDER BY cnt DESC"
        ).fetchall()
        ents = con.execute(
            "SELECT COALESCE(NULLIF(dim1_entity, ''), '待定归属') AS k, COUNT(*) AS cnt "
            "FROM records GROUP BY k ORDER BY cnt DESC"
        ).fetchall()
    sm = get_sql_summary()
    return {
        "summary": sm,
        "categories": [{"label": r["k"], "count": r["cnt"]} for r in cats],
        "years": [{"label": r["k"], "count": r["cnt"]} for r in years],
        "projects": [{"label": r["k"], "count": r["cnt"]} for r in projs],
        "departments": [{"label": r["k"], "count": r["cnt"]} for r in depts],
        "entities": [{"label": r["k"], "count": r["cnt"]} for r in ents],
    }


def get_mindmap_aggregate(lens: str = "TIME", max_hubs: int = 9) -> dict:
    """清晰层级全库脑图聚合：TIME(年份→项目), DEPT(六大职能部门→专业组), CATEGORY(八大类别→年份), ENTITY(三大主体→业务线), PROJECT(项目→类别)"""
    kb_store.init_db()
    dept_expr = "CASE WHEN INSTR(dim3_dept, '-') > 0 THEN SUBSTR(dim3_dept, 1, INSTR(dim3_dept, '-') - 1) ELSE COALESCE(NULLIF(dim3_dept, ''), '待分配部门') END"
    specs = {
        "TIME":     ("COALESCE(NULLIF(dim5_year, ''), '待核实')",     "COALESCE(NULLIF(project_name, ''), '待归属项目')", "year",     "project",  "CASE WHEN k='待核实' THEN 0 ELSE CAST(k AS INTEGER) END DESC"),
        "DEPT":     (dept_expr,                                       "COALESCE(NULLIF(dim3_dept, ''), '待分配')",        "dept",     "dept",     "cnt DESC"),
        "CATEGORY": ("COALESCE(NULLIF(media_category, ''), '文档合同')", "COALESCE(NULLIF(dim5_year, ''), '待核实')",     "category", "year",     "cnt DESC"),
        "ENTITY":   ("COALESCE(NULLIF(dim1_entity, ''), '待定归属')", "COALESCE(NULLIF(dim2_business, ''), '常规业务')",  "entity",   "business", "cnt DESC"),
        "PROJECT":  ("COALESCE(NULLIF(project_name, ''), '待归属项目')", "COALESCE(NULLIF(media_category, ''), '文档合同')", "project", "category", "cnt DESC"),
    }
    hub_expr, sub_expr, hub_fk, sub_fk, order_sql = specs.get(lens, specs["TIME"])
    with kb_store._DB_LOCK, kb_store._conn() as con:
        total = con.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        hubs = con.execute(
            f"SELECT {hub_expr} AS k, COUNT(*) AS cnt FROM records GROUP BY k ORDER BY {order_sql} LIMIT ?",
            (max_hubs,),
        ).fetchall()
        out_hubs = []
        for h in hubs:
            hk = h["k"]
            h_label = f"{hk}年" if (lens == "TIME" and hk.isdigit()) else hk
            subs = con.execute(
                f"SELECT {sub_expr} AS s, COUNT(*) AS cnt FROM records WHERE {hub_expr}=? GROUP BY s ORDER BY cnt DESC LIMIT 6",
                (hk,),
            ).fetchall()
            sub_list = []
            for s in subs:
                sk = s["s"]
                s_label = f"{sk}年" if (sub_fk == "year" and sk.isdigit()) else (
                    sk.split("-", 1)[1] if (lens in ("DEPT", "ENTITY") and "-" in sk) else sk
                )
                leaves = con.execute(
                    f"SELECT id, filename, dim1_entity, dim5_year, media_category FROM records "
                    f"WHERE {hub_expr}=? AND {sub_expr}=? ORDER BY has_thumb DESC, id DESC LIMIT 4",
                    (hk, sk),
                ).fetchall()
                flt = {hub_fk: hk}
                flt[sub_fk] = sk
                sub_list.append({
                    "label": s_label, "rawKey": sk, "count": s["cnt"],
                    "filter": flt,
                    "leaves": [{"id": l["id"], "filename": l["filename"], "entity": l["dim1_entity"], "year": l["dim5_year"], "category": l["media_category"]} for l in leaves],
                })
            out_hubs.append({"label": h_label, "rawKey": hk, "count": h["cnt"], "filter": {hub_fk: hk}, "subs": sub_list})
    return {"total": total, "lens": lens, "hubs": out_hubs}
