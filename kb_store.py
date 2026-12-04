# -*- coding: utf-8 -*-
"""持久化 SQLite (WAL + FTS5) 知识库索引引擎：支撑海量文件增量同步与毫秒多维检索"""
import json
import os
import sqlite3
import threading
from runtime_paths import KB_DB_PATH

_DB_LOCK = threading.Lock()


def _conn():
    os.makedirs(os.path.dirname(os.path.abspath(KB_DB_PATH)), exist_ok=True)
    con = sqlite3.connect(KB_DB_PATH, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL;")
    con.execute("PRAGMA synchronous=NORMAL;")
    con.execute("PRAGMA temp_store=MEMORY;")
    return con


def init_db():
    with _DB_LOCK, _conn() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS kb_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            abs_path TEXT UNIQUE NOT NULL,
            rel_path TEXT,
            filename TEXT,
            ext TEXT,
            fingerprint TEXT,
            project_name TEXT,
            dim1_entity TEXT,
            dim2_business TEXT,
            dim3_dept TEXT,
            dim4_doctype TEXT,
            dim5_year TEXT,
            dim5_month TEXT,
            stage TEXT,
            media_category TEXT DEFAULT '',
            audit_status TEXT DEFAULT 'auto',
            dim7_quality TEXT,
            dim8_security TEXT,
            target_dir TEXT,
            size_kb REAL,
            has_thumb INTEGER DEFAULT 0,
            data_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_rec_proj ON records(project_name);
        CREATE INDEX IF NOT EXISTS idx_rec_year ON records(dim5_year);
        CREATE INDEX IF NOT EXISTS idx_rec_ent  ON records(dim1_entity);
        CREATE INDEX IF NOT EXISTS idx_rec_doc  ON records(dim4_doctype);
        CREATE INDEX IF NOT EXISTS idx_rec_stg  ON records(stage);
        CREATE INDEX IF NOT EXISTS idx_rec_sec  ON records(dim8_security);
        CREATE VIRTUAL TABLE IF NOT EXISTS records_fts USING fts5(
            rec_id UNINDEXED,
            filename, project_name, dim1_entity, dim2_business,
            dim3_dept, dim4_doctype, stage, dim6_tags, snippet
        );
        """)
        cols = {r[1] for r in con.execute("PRAGMA table_info(records)").fetchall()}
        if "media_category" not in cols:
            con.execute("ALTER TABLE records ADD COLUMN media_category TEXT DEFAULT ''")
        if "audit_status" not in cols:
            con.execute("ALTER TABLE records ADD COLUMN audit_status TEXT DEFAULT 'auto'")
        con.execute("CREATE INDEX IF NOT EXISTS idx_rec_mcat ON records(media_category)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_rec_audit ON records(audit_status)")
        # 对旧库中尚未写入 media_category 的历史记录自动一次性补全（无需重扫几百GB）
        empty_rows = con.execute("SELECT id, filename, rel_path, ext, dim8_security, data_json FROM records WHERE media_category='' OR media_category IS NULL").fetchall()
        if empty_rows:
            from media_taxonomy import classify_media_category
            for er in empty_rows:
                mc = classify_media_category(er["filename"], er["rel_path"], er["ext"], er["dim8_security"])
                d = json.loads(er["data_json"])
                d["media_category"] = mc
                con.execute("UPDATE records SET media_category=?, data_json=? WHERE id=?", (mc, json.dumps(d, ensure_ascii=False), er["id"]))


def get_meta(key: str, default=None):
    with _DB_LOCK, _conn() as con:
        row = con.execute("SELECT value FROM kb_meta WHERE key=?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except Exception:
            return row["value"]


def set_meta(key: str, value):
    raw = json.dumps(value, ensure_ascii=False)
    with _DB_LOCK, _conn() as con:
        con.execute("INSERT OR REPLACE INTO kb_meta(key, value) VALUES (?, ?)", (key, raw))


def _row_to_rec(row) -> dict:
    rec = json.loads(row["data_json"])
    rec["id"] = row["id"]
    return rec


def _sync_fts(con, rec_id: int, rec: dict):
    con.execute("DELETE FROM records_fts WHERE rec_id=?", (rec_id,))
    tags_s = " ".join(rec.get("dim6_tags") or [])
    con.execute(
        "INSERT INTO records_fts(rec_id, filename, project_name, dim1_entity, dim2_business, "
        "dim3_dept, dim4_doctype, stage, dim6_tags, snippet) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (rec_id, rec.get("filename", ""), rec.get("project_name", ""), rec.get("dim1_entity", ""),
         rec.get("dim2_business", ""), rec.get("dim3_dept", ""), rec.get("dim4_doctype", ""),
         rec.get("stage", ""), tags_s, rec.get("snippet", "")),
    )


def upsert_records(records: list, replace_all: bool = False) -> list:
    init_db()
    with _DB_LOCK, _conn() as con:
        if replace_all:
            con.execute("DELETE FROM records")
            con.execute("DELETE FROM records_fts")
        for r in records:
            abs_p = r.get("abs_path", "")
            in_audit = r.get("audit_status") or ("review" if r.get("needs_confirm") else "auto")
            if not replace_all and in_audit != "verified":
                ex = con.execute("SELECT id, audit_status FROM records WHERE abs_path=?", (abs_p,)).fetchone()
                if ex and ex["audit_status"] == "verified":
                    r["id"] = ex["id"]
                    continue
            r["audit_status"] = in_audit
            payload = json.dumps(r, ensure_ascii=False)
            con.execute("""
                INSERT INTO records(abs_path, rel_path, filename, ext, fingerprint, project_name,
                    dim1_entity, dim2_business, dim3_dept, dim4_doctype, dim5_year, dim5_month,
                    stage, media_category, audit_status, dim7_quality, dim8_security, target_dir, size_kb, has_thumb, data_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(abs_path) DO UPDATE SET
                    rel_path=excluded.rel_path, filename=excluded.filename, ext=excluded.ext,
                    fingerprint=excluded.fingerprint, project_name=excluded.project_name,
                    dim1_entity=excluded.dim1_entity, dim2_business=excluded.dim2_business,
                    dim3_dept=excluded.dim3_dept, dim4_doctype=excluded.dim4_doctype,
                    dim5_year=excluded.dim5_year, dim5_month=excluded.dim5_month,
                    stage=excluded.stage, media_category=excluded.media_category,
                    audit_status=excluded.audit_status,
                    dim7_quality=excluded.dim7_quality, dim8_security=excluded.dim8_security,
                    target_dir=excluded.target_dir, size_kb=excluded.size_kb,
                    has_thumb=excluded.has_thumb, data_json=excluded.data_json
            """, (
                abs_p, r.get("rel_path", ""), r.get("filename", ""), r.get("ext", ""),
                r.get("fingerprint", ""), r.get("project_name", "待归属项目"),
                r.get("dim1_entity", ""), r.get("dim2_business", ""), r.get("dim3_dept", ""),
                r.get("dim4_doctype", ""), str(r.get("dim5_year", "")), str(r.get("dim5_month", "")),
                r.get("stage", ""), r.get("media_category", "文档合同"), in_audit,
                r.get("dim7_quality", ""), r.get("dim8_security", ""),
                r.get("target_dir", ""), float(r.get("size_kb", 0) or 0),
                1 if r.get("has_thumb") else 0, payload,
            ))
            row = con.execute("SELECT id FROM records WHERE abs_path=?", (r.get("abs_path", ""),)).fetchone()
            if row:
                r["id"] = row["id"]
                _sync_fts(con, row["id"], r)
    return load_all_records()


def load_all_records(limit: int = 800) -> list:
    init_db()
    with _DB_LOCK, _conn() as con:
        rows = con.execute(
            "SELECT id, data_json FROM records ORDER BY has_thumb DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_row_to_rec(r) for r in rows]


def get_record_by_id(rec_id: int):
    init_db()
    with _DB_LOCK, _conn() as con:
        row = con.execute("SELECT id, data_json FROM records WHERE id=?", (rec_id,)).fetchone()
        return _row_to_rec(row) if row else None


def query_records(q: str = "", category: str = "", project: str = "", year: str = "",
                  entity: str = "", dept: str = "", doctype: str = "", stage: str = "", smart: str = "",
                  security: str = "", business: str = "", page: int = 1, page_size: int = 80) -> dict:
    init_db()
    clauses, params = [], []
    if category:
        clauses.append("r.media_category = ?"); params.append(category)
    if project:
        clauses.append("r.project_name = ?"); params.append(project)
    if year:
        clauses.append("r.dim5_year = ?"); params.append(year)
    if entity:
        clauses.append("r.dim1_entity = ?"); params.append(entity)
    if dept:
        clauses.append("r.dim3_dept LIKE ?"); params.append(f"{dept}%")
    if business:
        clauses.append("r.dim2_business LIKE ?"); params.append(f"{business}%")
    if doctype:
        clauses.append("r.dim4_doctype = ?"); params.append(doctype)
    if stage:
        clauses.append("r.stage = ?"); params.append(stage)
    if security:
        clauses.append("r.dim8_security LIKE ?"); params.append(f"%{security}%")
    if smart == "ELITE":
        clauses.append("r.dim7_quality LIKE '⭐S级%' AND r.dim8_security NOT LIKE '🔴L4%'")
    elif smart == "VISUAL":
        clauses.append("r.has_thumb = 1")
    elif smart == "CAD":
        clauses.append("r.has_thumb = 0")
    elif smart == "WARN":
        clauses.append("r.data_json LIKE '%\"warnings\": [\"%'")
    elif smart == "L4":
        clauses.append("r.dim8_security LIKE '🔴L4%'")
    join_sql = ""
    if q and q.strip():
        toks = [t for t in q.strip().replace('"', " ").split() if t]
        fts_q = " ".join(f'"{t}"*' for t in toks)
        join_sql = "JOIN records_fts f ON f.rec_id = r.id"
        clauses.append("records_fts MATCH ?"); params.append(fts_q)
    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    offset = max(0, (max(1, page) - 1) * page_size)
    with _DB_LOCK, _conn() as con:
        total = con.execute(f"SELECT COUNT(*) FROM records r {join_sql} {where_sql}", params).fetchone()[0]
        rows = con.execute(
            f"SELECT r.id, r.data_json FROM records r {join_sql} {where_sql} "
            f"ORDER BY r.has_thumb DESC, CAST(r.dim5_year AS INTEGER) DESC, r.id DESC LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()
    return {"total": total, "page": page, "page_size": page_size, "items": [_row_to_rec(r) for r in rows]}
