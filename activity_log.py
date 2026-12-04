# -*- coding: utf-8 -*-
"""企业级操作留痕与设备溯源审计引擎（记录设备名/主机/账号/局域网IP/渠道/时间/文件明细）"""
import csv
import getpass
import io
import json
import platform
import socket
import sys
from datetime import datetime
import kb_store

_LAN_IP_CACHE = ""

ACTION_LABELS = {
    "INGEST": "文件入库",
    "AUDIT_VERIFY": "批量审定",
    "TAG_EDIT": "标签微调",
    "RECALIBRATE": "时间重校",
    "SCAN": "目录扫描",
    "ORGANIZE": "零拷贝整理",
    "ROLLBACK": "撤销整理",
    "ARCHIVE": "安全归档",
    "EXPORT": "导出总表",
    "LAN_CONNECT": "局域网连接",
}


def init_activity_table():
    kb_store.init_db()
    with kb_store._DB_LOCK, kb_store._conn() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            action TEXT NOT NULL,
            action_label TEXT NOT NULL,
            device_name TEXT NOT NULL,
            hostname TEXT NOT NULL,
            os_user TEXT NOT NULL,
            client_ip TEXT NOT NULL,
            source_channel TEXT NOT NULL,
            summary TEXT NOT NULL,
            target_path TEXT DEFAULT '',
            file_count INTEGER DEFAULT 0,
            details_json TEXT DEFAULT '[]'
        );
        CREATE INDEX IF NOT EXISTS idx_act_time ON activity_logs(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_act_type ON activity_logs(action);
        CREATE INDEX IF NOT EXISTS idx_act_dev  ON activity_logs(device_name);
        """)


def _get_lan_ip() -> str:
    global _LAN_IP_CACHE
    if _LAN_IP_CACHE:
        return _LAN_IP_CACHE
    ip = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        ip = ""
    # 仅在 Windows 且拿到虚拟网段(172.*)时尝试筛选 192.168/10 办公网段；macOS 严禁调用 getaddrinfo(.local) 避免 mDNS 阻塞
    if sys.platform == "win32" and (not ip or ip.startswith(("127.", "172."))):
        try:
            ips = [info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
            for pref in ("192.168.", "10."):
                for cand in ips:
                    if cand.startswith(pref):
                        ip = cand
                        break
                if ip.startswith(pref):
                    break
        except Exception:
            pass
    _LAN_IP_CACHE = ip if (ip and not ip.startswith("127.")) else "127.0.0.1"
    return _LAN_IP_CACHE


def get_local_device_info() -> dict:
    host = socket.gethostname() or "UNKNOWN-PC"
    user = getpass.getuser() or "user"
    alias = (kb_store.get_meta("device_alias", "") or "").strip()
    return {
        "device_name": alias or host,
        "alias": alias,
        "hostname": host,
        "os_user": user,
        "lan_ip": _get_lan_ip(),
        "os_info": f"{platform.system()} {platform.release()}",
    }


def set_device_alias(alias: str) -> dict:
    clean = (alias or "").strip()[:40]
    kb_store.set_meta("device_alias", clean)
    return get_local_device_info()


def resolve_device_context(headers=None, client_addr=None, channel: str = "") -> dict:
    local = get_local_device_info()
    req_ip = ""
    if headers:
        xff = (headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        req_ip = xff or req_ip
    if not req_ip and client_addr:
        req_ip = str(client_addr[0] or "")
    is_local = req_ip in ("", "127.0.0.1", "::1", "localhost")
    ip = local["lan_ip"] if is_local else req_ip

    hdr_dev = (headers.get("X-ZSA-Device") or "").strip() if headers else ""
    hdr_ch = (headers.get("X-ZSA-Channel") or "").strip() if headers else ""
    dev_name = hdr_dev or (local["device_name"] if is_local else f"远程终端({ip})")
    ch = channel or hdr_ch or ("桌面主端" if is_local else "局域网网页端")
    return {
        "device_name": dev_name,
        "hostname": local["hostname"] if is_local else ip,
        "os_user": local["os_user"] if is_local else "局域网访客",
        "client_ip": ip,
        "source_channel": ch,
    }


def log_activity(action: str, summary: str, device_ctx: dict = None,
                 target_path: str = "", file_count: int = 0, details=None) -> int:
    init_activity_table()
    ctx = device_ctx or resolve_device_context()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    label = ACTION_LABELS.get(action, action)
    det_json = json.dumps(details or [], ensure_ascii=False)[:16000]
    with kb_store._DB_LOCK, kb_store._conn() as con:
        cur = con.execute(
            "INSERT INTO activity_logs(created_at, action, action_label, device_name, hostname, "
            "os_user, client_ip, source_channel, summary, target_path, file_count, details_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now, action, label, ctx["device_name"], ctx["hostname"], ctx["os_user"],
             ctx["client_ip"], ctx["source_channel"], summary, target_path or "", int(file_count or 0), det_json),
        )
        return cur.lastrowid


def query_activity_logs(action: str = "", device: str = "", q: str = "", limit: int = 80) -> dict:
    init_activity_table()
    clauses, params = [], []
    if action and action != "ALL":
        clauses.append("action = ?"); params.append(action)
    if device and device != "ALL":
        clauses.append("device_name = ?"); params.append(device)
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(summary LIKE ? OR device_name LIKE ? OR os_user LIKE ? OR client_ip LIKE ? OR target_path LIKE ? OR details_json LIKE ?)")
        params.extend([like] * 6)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with kb_store._DB_LOCK, kb_store._conn() as con:
        total_logs = con.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0]
        ingested_files = con.execute("SELECT COALESCE(SUM(file_count), 0) FROM activity_logs WHERE action='INGEST'").fetchone()[0]
        dev_rows = con.execute("SELECT device_name, COUNT(*) AS cnt FROM activity_logs GROUP BY device_name ORDER BY cnt DESC").fetchall()
        rows = con.execute(
            f"SELECT * FROM activity_logs {where} ORDER BY id DESC LIMIT ?", params + [min(300, max(10, limit))]
        ).fetchall()
    items = []
    for r in rows:
        it = dict(r)
        try:
            it["details"] = json.loads(it.pop("details_json", "[]") or "[]")
        except Exception:
            it["details"] = []
        items.append(it)
    return {
        "ok": True,
        "current_device": get_local_device_info(),
        "stats": {"total_logs": total_logs, "ingested_files": int(ingested_files or 0), "device_count": len(dev_rows)},
        "devices": [{"name": d["device_name"], "count": d["cnt"]} for d in dev_rows],
        "items": items,
    }


def export_activity_csv() -> bytes:
    res = query_activity_logs(limit=300)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["序号", "操作时间", "操作类型", "设备名称", "主机名", "操作账号", "来源IP", "入口渠道", "涉及文件数", "操作摘要", "目标路径"])
    for it in res["items"]:
        w.writerow([
            it["id"], it["created_at"], it["action_label"], it["device_name"], it["hostname"],
            it["os_user"], it["client_ip"], it["source_channel"], it["file_count"], it["summary"], it["target_path"],
        ])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
