# -*- coding: utf-8 -*-
"""中盛建筑（ZSA）智能资料归档与局域网知识库工作台 - 本地服务后端"""

import json
import mimetypes
import os
import socketserver
import subprocess
import sys
import urllib.parse
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from runtime_paths import APP_ROOT as BASE_DIR, STATIC_DIR, OUTPUT_DIR, IS_FROZEN
# 灯箱预览直传原图的上限：超过则退回缩略图，避免几十 MB 的扫描原图把浏览器拖停
MAX_PREVIEW_BYTES = 40 * 1024 * 1024
# 桌面客户端注入的原生置顶文件夹/多文件选择回调（优先于外部子进程）
CUSTOM_FOLDER_PICKER = None
CUSTOM_FILES_PICKER = None

from doc_extractor import scan_directory_files
from classifier_engine import classify_all_files, enhance_item_with_llm
from exporter_archiver import export_excel_index, export_ai_markdown_index, safe_copy_archive
from demo_data_builder import generate_zsa_10yr_demo
from thumbnail_service import get_or_create_thumbnail, IMAGE_EXTS
from remote_connector import (
    connect_remote_source, probe_remote_source, load_saved_profiles, save_connection_profile,
)
import kb_store
import kb_scale
import kb_audit
import activity_log
from project_tagger import build_auto_server_rel_dir
from ingest_service import (
    get_server_kb_root, set_server_kb_root, preview_ingest_batch, commit_ingest_batch,
)
from job_queue import JOB_MANAGER
from atomic_organizer import run_atomic_organize, rollback_latest_organize
from agent_api import handle_agent_get, handle_agent_post

kb_store.init_db()
kb_scale.init_m2_tables()
activity_log.init_activity_table()
kb_audit.recalibrate_existing_db(force=False)
STATE = {
    "current_folder": kb_store.get_meta("current_folder", "") or "",
    "source_type": kb_store.get_meta("source_type", "LOCAL") or "LOCAL",
    "skipped_textures": int(kb_store.get_meta("skipped_textures", 0) or 0),
    "records": kb_store.load_all_records(),
    "lan_config": kb_store.get_meta("lan_config", None),
}


def _persist_workspace(folder: str, source_type: str, skipped_tex: int, records: list, replace_all: bool = True):
    synced = kb_store.upsert_records(records, replace_all=replace_all)
    STATE["current_folder"] = folder
    STATE["source_type"] = source_type
    STATE["skipped_textures"] = skipped_tex
    STATE["records"] = synced
    kb_store.set_meta("current_folder", folder)
    kb_store.set_meta("source_type", source_type)
    kb_store.set_meta("skipped_textures", skipped_tex)
    return synced


def build_summary(records: list, skipped_textures: int) -> dict:
    return {
        "total": len(records),
        "elite_s": sum(1 for r in records if r["dim7_quality"].startswith("⭐S级")),
        "recent_3yr": sum(1 for r in records if r["dim5_era"].startswith("近3年")),
        "redline_l4": sum(1 for r in records if r["dim8_security"].startswith("🔴L4")),
        "unclassified": sum(1 for r in records if r["dim1_entity"].startswith("未定主体")),
        "junk_count": sum(1 for r in records if r["dim7_quality"].startswith("🗑️")),
        "warning_count": sum(1 for r in records if r["warnings"]),
        "review_count": sum(1 for r in records if r.get("audit_status") == "review"),
        "verified_count": sum(1 for r in records if r.get("audit_status") == "verified"),
        "skipped_textures": skipped_textures,
    }


def describe_missing_path(folder: str) -> str:
    """给「目录不存在」一句能照着改的提示：指出盘符是否可用、最近存在的上级目录"""
    raw = (folder or "").strip().strip('"')
    if not raw:
        return "请填写或选择资料文件夹路径（可点「浏览...」按钮选择）"
    try:
        abs_path = os.path.abspath(raw)
    except Exception:
        abs_path = raw

    drive = os.path.splitdrive(abs_path)[0]
    if drive and not os.path.exists(drive + os.sep):
        avail = []
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            try:
                if os.path.exists(letter + ":\\"):
                    avail.append(letter + ":")
            except OSError:
                continue
        return (f"路径不存在：{raw}。{drive} 盘当前不可用（未插盘或网络盘未挂载）。"
                f"当前可用盘符：{'、'.join(avail) or '无'}")

    probe = abs_path
    for _ in range(32):
        parent = os.path.dirname(probe)
        if not parent or parent == probe:
            break
        probe = parent
        if os.path.exists(probe):
            break
    hint = f"。最接近的已存在目录：{probe}" if probe != abs_path and os.path.isdir(probe) else ""
    return f"路径不存在或无权访问：{raw}{hint}"


def pick_windows_folder() -> str:
    """弹出置顶的系统现代文件夹选择框：桌面端优先主窗体模态对话框，网页端优先 tkinter，失败回退 TopMost PowerShell"""
    if callable(CUSTOM_FOLDER_PICKER):
        try:
            return (CUSTOM_FOLDER_PICKER() or "").strip()
        except Exception:
            pass

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if not IS_FROZEN:
        tk_script = (
            "import sys, tkinter as tk; from tkinter import filedialog; "
            "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); r.update(); "
            "p = filedialog.askdirectory(parent=r, title='选择资料文件夹', mustexist=True); "
            "r.destroy(); sys.stdout.buffer.write((p or '').encode('utf-8'))"
        )
        try:
            res = subprocess.run(
                [sys.executable, "-c", tk_script],
                capture_output=True, timeout=300, creationflags=creationflags,
            )
            if res.returncode == 0:
                return res.stdout.decode("utf-8", errors="ignore").strip().replace("/", os.sep)
        except subprocess.TimeoutExpired:
            return ""
        except Exception:
            pass

    if sys.platform == "darwin":
        try:
            res = subprocess.run(
                ["osascript", "-e", 'POSIX path of (choose folder with prompt "选择资料文件夹")'],
                capture_output=True, timeout=300,
            )
            return res.stdout.decode("utf-8", errors="ignore").strip().rstrip("/")
        except Exception:
            return ""
    if sys.platform != "win32":
        return ""

    ps_cmd = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$top = New-Object System.Windows.Forms.Form; $top.TopMost = $true; "
        "$top.StartPosition = 'CenterScreen'; $top.ShowInTaskbar = $false; "
        "$f = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$f.Description = '选择资料文件夹'; "
        "if ($f.ShowDialog($top) -eq 'OK') { Write-Output $f.SelectedPath }; $top.Dispose()"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_cmd],
            capture_output=True, timeout=300, creationflags=creationflags,
        )
        return res.stdout.decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""


def pick_windows_files() -> list:
    """弹出置顶的系统多文件选择器，供员工一键选取要投递入库的成果文件"""
    if callable(CUSTOM_FILES_PICKER):
        try:
            return [str(p).strip() for p in (CUSTOM_FILES_PICKER() or []) if str(p).strip()]
        except Exception:
            pass
    if not IS_FROZEN:
        tk_script = (
            "import sys, json, tkinter as tk; from tkinter import filedialog; "
            "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); r.update(); "
            "ps = filedialog.askopenfilenames(parent=r, title='选择要自动打标入库的文件'); "
            "r.destroy(); sys.stdout.buffer.write(json.dumps(list(ps or []), ensure_ascii=False).encode('utf-8'))"
        )
        try:
            res = subprocess.run(
                [sys.executable, "-c", tk_script],
                capture_output=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if res.returncode == 0:
                return [p.replace("/", os.sep) for p in json.loads(res.stdout.decode("utf-8", errors="ignore") or "[]")]
        except Exception:
            pass
    return []


class ZSAHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, fmt, *args):
        pass

    def _send_json(self, data: dict, status: int = 200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, raw: bytes, content_type: str = "image/jpeg"):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(raw)

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _dev_ctx(self, channel: str = "") -> dict:
        return activity_log.resolve_device_context(self.headers, self.client_address, channel=channel)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/api/ping":
            self._send_json({"ok": True, "app": "zsa-doc-tagger"})
            return

        if parsed.path == "/api/state":
            sql_sum = kb_scale.get_sql_summary(STATE["skipped_textures"])
            self._send_json({
                "ok": True,
                "folder": STATE["current_folder"],
                "source_type": STATE["source_type"],
                "server_kb_root": get_server_kb_root(),
                "summary": sql_sum if sql_sum["total"] > len(STATE["records"]) else build_summary(STATE["records"], STATE["skipped_textures"]),
                "records": STATE["records"],
                "profiles": load_saved_profiles(),
                "lan_config": STATE["lan_config"],
                "job": JOB_MANAGER.get_status(),
            })
            return

        if parsed.path == "/api/jobs/status":
            st = JOB_MANAGER.get_status()
            self._send_json({"ok": True, "job": st, "summary": kb_scale.get_sql_summary(st.get("skipped_textures", 0))})
            return

        if parsed.path.startswith("/api/agent/v1/"):
            status, payload = handle_agent_get(parsed.path)
            self._send_json(payload, status)
            return

        if parsed.path == "/api/kb/mindmap":
            lens = (qs.get("lens") or ["TIME"])[0]
            self._send_json({"ok": True, **kb_scale.get_mindmap_aggregate(lens=lens)})
            return

        if parsed.path == "/api/kb/facets":
            self._send_json({"ok": True, **kb_scale.get_kb_facets()})
            return

        if parsed.path == "/api/audit/queue":
            mode = (qs.get("mode") or ["all"])[0]
            limit = int((qs.get("limit") or ["60"])[0] or 60)
            self._send_json(kb_audit.get_audit_queue(mode=mode, limit=limit))
            return

        if parsed.path == "/api/activity/logs":
            self._send_json(activity_log.query_activity_logs(
                action=(qs.get("action") or [""])[0],
                device=(qs.get("device") or [""])[0],
                q=(qs.get("q") or [""])[0],
                limit=int((qs.get("limit") or ["80"])[0] or 80),
            ))
            return

        if parsed.path == "/api/activity/export-csv":
            raw = activity_log.export_activity_csv()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=ZSA_activity_audit.csv")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if parsed.path == "/api/kb/query":
            res = kb_store.query_records(
                q=(qs.get("q") or [""])[0],
                category=(qs.get("category") or [""])[0],
                project=(qs.get("project") or [""])[0],
                year=(qs.get("year") or [""])[0],
                entity=(qs.get("entity") or [""])[0],
                dept=(qs.get("dept") or [""])[0],
                business=(qs.get("business") or [""])[0],
                doctype=(qs.get("doctype") or [""])[0],
                stage=(qs.get("stage") or [""])[0],
                smart=(qs.get("smart") or [""])[0],
                security=(qs.get("security") or [""])[0],
                page=int((qs.get("page") or ["1"])[0] or 1),
                page_size=min(240, int((qs.get("page_size") or ["80"])[0] or 80)),
            )
            self._send_json({"ok": True, **res})
            return

        if parsed.path == "/api/thumb":
            self._serve_thumb((qs.get("id") or ["0"])[0])
            return

        if parsed.path in ("/api/raw-image", "/api/preview"):
            self._serve_preview((qs.get("id") or ["0"])[0])
            return

        super().do_GET()

    def _serve_thumb(self, raw_id):
        try:
            rec_id = int(raw_id)
        except (TypeError, ValueError):
            self.send_error(400)
            return
        rec = next((r for r in STATE["records"] if r["id"] == rec_id), None) or kb_store.get_record_by_id(rec_id)
        if rec:
            try:
                thumb = get_or_create_thumbnail(rec)
            except Exception:
                thumb = None
            if thumb:
                self._send_bytes(thumb, "image/jpeg")
                return
        self.send_error(404)

    def _serve_preview(self, raw_id):
        """灯箱高清预览：图片返回原图，其余格式回退到封面缩略图；L4 财务红线一律拒绝"""
        try:
            rec_id = int(raw_id)
        except (TypeError, ValueError):
            self.send_error(400)
            return
        rec = next((r for r in STATE["records"] if r["id"] == rec_id), None) or kb_store.get_record_by_id(rec_id)
        if not rec or rec["dim8_security"].startswith("🔴L4"):
            self.send_error(404)
            return
        try:
            ext = rec["ext"].lower()
            if ext in IMAGE_EXTS and os.path.isfile(rec["abs_path"]) \
                    and os.path.getsize(rec["abs_path"]) <= MAX_PREVIEW_BYTES:
                mime = mimetypes.guess_type(rec["abs_path"])[0] or "image/jpeg"
                with open(rec["abs_path"], "rb") as f:
                    self._send_bytes(f.read(), mime)
                return
            thumb = get_or_create_thumbnail(rec)
            if thumb:
                self._send_bytes(thumb, "image/jpeg")
                return
        except OSError:
            pass
        self.send_error(404)

    def do_POST(self):
        try:
            body = self._read_body()
            if self.path.startswith("/api/agent/v1/"):
                status, payload = handle_agent_post(self.path, body, STATE)
                self._send_json(payload, status)

            elif self.path == "/api/pick-folder":
                self._send_json({"ok": True, "folder": pick_windows_folder()})

            elif self.path == "/api/pick-files":
                self._send_json({"ok": True, "files": pick_windows_files()})

            elif self.path == "/api/kb/config":
                root = set_server_kb_root(body.get("server_kb_root", "")) if "server_kb_root" in body else get_server_kb_root()
                self._send_json({"ok": True, "server_kb_root": root})

            elif self.path == "/api/ingest/preview":
                res = preview_ingest_batch(paths=body.get("paths") or [], uploads=body.get("uploads") or [])
                self._send_json(res)

            elif self.path == "/api/activity/device-alias":
                info = activity_log.set_device_alias(body.get("alias") or "")
                self._send_json({"ok": True, "device": info})

            elif self.path == "/api/jobs/scan":
                folder = (body.get("folder") or STATE.get("current_folder") or "").strip().strip('"')
                if not folder or not os.path.isdir(folder):
                    self._send_json({"ok": False, "error": describe_missing_path(folder)}, 400)
                    return
                abs_folder = os.path.abspath(folder) if not folder.startswith("\\\\") else folder
                replace_ws = bool(body.get("replace", False))
                scan_ctx = self._dev_ctx()

                def _sync_live():
                    STATE["current_folder"] = abs_folder
                    STATE["records"] = kb_store.load_all_records()

                def _on_done(st):
                    _sync_live()
                    activity_log.log_activity(
                        "SCAN", f"增量索引建桥完成：扫描 {st.get('scanned', 0)} 份 · 新增/更新 {st.get('new_or_updated', 0)} 份",
                        device_ctx=scan_ctx, target_path=abs_folder, file_count=int(st.get("new_or_updated", 0)),
                    )

                res = JOB_MANAGER.start_incremental_scan(
                    abs_folder, replace_workspace=replace_ws, on_batch_done=_sync_live, on_finish=_on_done
                )
                self._send_json(res, 200 if res.get("ok") else 409)

            elif self.path == "/api/open-file":
                rec_id = int(body.get("id", -1))
                rec = next((r for r in STATE["records"] if r["id"] == rec_id), None) or kb_store.get_record_by_id(rec_id)
                if not rec or not os.path.isfile(rec.get("abs_path", "")):
                    self._send_json({"ok": False, "error": "原文件不存在或路径未挂载"}, 404)
                    return
                if sys.platform == "win32":
                    os.startfile(rec["abs_path"])
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", rec["abs_path"]])
                else:
                    subprocess.Popen(["xdg-open", rec["abs_path"]])
                self._send_json({"ok": True, "path": rec["abs_path"]})

            elif self.path == "/api/reveal-file":
                rec_id = int(body.get("id", -1))
                rec = next((r for r in STATE["records"] if r["id"] == rec_id), None) or kb_store.get_record_by_id(rec_id)
                if not rec or not os.path.exists(rec.get("abs_path", "")):
                    self._send_json({"ok": False, "error": "原文件不存在或路径未挂载"}, 404)
                    return
                if sys.platform == "win32":
                    subprocess.Popen(["explorer", f"/select,{os.path.abspath(rec['abs_path'])}"])
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", "-R", os.path.abspath(rec["abs_path"])])
                else:
                    subprocess.Popen(["xdg-open", os.path.dirname(os.path.abspath(rec["abs_path"]))])
                self._send_json({"ok": True, "path": rec["abs_path"]})

            elif self.path == "/api/jobs/control":
                action = (body.get("action") or "").strip().lower()
                st = JOB_MANAGER.control(action)
                self._send_json({"ok": True, "job": st})

            elif self.path == "/api/organize/atomic":
                if not STATE["records"]:
                    self._send_json({"ok": False, "error": "当前知识库为空"}, 400)
                    return
                target_root = (body.get("target_root") or "").strip().strip('"') or get_server_kb_root()
                mode = body.get("mode", "hardlink")
                res = run_atomic_organize(STATE["records"], target_root, mode=mode, skip_junk=bool(body.get("skip_junk", True)))
                if mode == "move":
                    STATE["records"] = kb_store.load_all_records()
                if res.get("ok"):
                    activity_log.log_activity("ORGANIZE", f"执行零拷贝整理（{mode}）：处理 {res.get('processed', 0)} 份", device_ctx=self._dev_ctx(), target_path=target_root, file_count=int(res.get("processed", 0)))
                res["summary"] = build_summary(STATE["records"], STATE["skipped_textures"])
                res["records"] = STATE["records"]
                self._send_json(res)

            elif self.path == "/api/organize/rollback":
                res = rollback_latest_organize()
                if res.get("ok"):
                    STATE["records"] = kb_store.load_all_records()
                    activity_log.log_activity("ROLLBACK", f"无损撤销整理批次 {res.get('batch_id', '')}（恢复 {res.get('restored', 0)} 份）", device_ctx=self._dev_ctx(), file_count=int(res.get("restored", 0)))
                self._send_json(res, 200 if res.get("ok") else 400)

            elif self.path == "/api/ingest/commit":
                items = body.get("items") or []
                if not items:
                    self._send_json({"ok": False, "error": "没有可入库的文件"}, 400)
                    return
                ch = (body.get("source_channel") or "").strip()
                res = commit_ingest_batch(items, server_root=body.get("server_kb_root") or "", device_ctx=self._dev_ctx(channel=ch))
                STATE["records"] = res["records"]
                if not STATE["current_folder"]:
                    STATE["current_folder"] = res["server_kb_root"]
                    kb_store.set_meta("current_folder", STATE["current_folder"])
                res["folder"] = STATE["current_folder"]
                res["summary"] = build_summary(STATE["records"], STATE["skipped_textures"])
                self._send_json(res)

            elif self.path == "/api/generate-demo":
                demo_dir = os.path.join(BASE_DIR, "demo_国际学校与十年老档样本")
                generate_zsa_10yr_demo(demo_dir)
                raw_files, skipped_tex = scan_directory_files(demo_dir)
                _persist_workspace(demo_dir, "DEMO", skipped_tex, classify_all_files(raw_files), replace_all=True)
                self._send_json({
                    "ok": True,
                    "folder": demo_dir,
                    "server_kb_root": get_server_kb_root(),
                    "summary": build_summary(STATE["records"], skipped_tex),
                    "records": STATE["records"],
                })

            elif self.path == "/api/scan":
                folder = (body.get("folder") or "").strip().strip('"')
                if not folder or not os.path.isdir(folder):
                    self._send_json({"ok": False, "error": describe_missing_path(folder)}, 400)
                    return
                raw_files, skipped_tex = scan_directory_files(folder)
                abs_folder = os.path.abspath(folder) if not folder.startswith("\\\\") else folder
                _persist_workspace(abs_folder, body.get("source_type", "LOCAL"), skipped_tex, classify_all_files(raw_files), replace_all=True)
                activity_log.log_activity("SCAN", f"扫描目录并建库：{len(STATE['records'])} 份文件", device_ctx=self._dev_ctx(), target_path=abs_folder, file_count=len(STATE["records"]))
                self._send_json({
                    "ok": True,
                    "folder": STATE["current_folder"],
                    "server_kb_root": get_server_kb_root(),
                    "summary": build_summary(STATE["records"], skipped_tex),
                    "records": STATE["records"],
                })

            elif self.path == "/api/lan/test":
                res = probe_remote_source(body)
                self._send_json(res, 200 if res.get("ok") else 400)

            elif self.path == "/api/lan/connect":
                res = connect_remote_source(body)
                cfg = {
                    "protocol": (body.get("protocol") or "SMB").upper(),
                    "host": (body.get("host") or "").strip(),
                    "port": body.get("port") or "",
                    "share_path": (body.get("share_path") or "").strip(),
                    "username": (body.get("username") or "").strip(),
                    "has_password": bool((body.get("password") or "").strip()),
                    "connected": bool(res.get("ok")),
                }
                res["config"] = cfg
                STATE["lan_config"] = cfg
                kb_store.set_meta("lan_config", cfg)
                if cfg["host"]:
                    try:
                        res["profiles"] = save_connection_profile(body)
                    except Exception:
                        res["profiles"] = load_saved_profiles()
                if res.get("ok"):
                    mounted = res.get("mounted_path") or ""
                    if mounted and os.path.isdir(mounted):
                        raw_files, skipped_tex = scan_directory_files(mounted)
                        _persist_workspace(mounted, "LAN_" + str(res.get("protocol", "")), skipped_tex, classify_all_files(raw_files), replace_all=True)
                        set_server_kb_root(mounted)
                    else:
                        STATE["skipped_textures"] = 0
                        STATE["records"] = []
                    res["folder"] = mounted
                    res["summary"] = build_summary(STATE["records"], STATE["skipped_textures"])
                    res["records"] = STATE["records"]
                    res.setdefault("message", f"已连接 {cfg['protocol']} 知识库" + (f"：{mounted}" if mounted else ""))
                self._send_json(res, 200 if res.get("ok") else 400)

            elif self.path == "/api/server/connect":
                res = connect_remote_source(body)
                profiles = save_connection_profile(body) if body.get("save_profile", True) and body.get("host") else load_saved_profiles()
                res["profiles"] = profiles
                if res.get("ok") and res.get("protocol") == "SMB" and body.get("auto_scan", True):
                    mounted = res["mounted_path"]
                    raw_files, skipped_tex = scan_directory_files(mounted)
                    STATE["current_folder"] = mounted
                    STATE["source_type"] = "LAN_SMB"
                    STATE["skipped_textures"] = skipped_tex
                    STATE["records"] = classify_all_files(raw_files)
                    res["folder"] = mounted
                    res["summary"] = build_summary(STATE["records"], skipped_tex)
                    res["records"] = STATE["records"]
                self._send_json(res, 200 if res.get("ok") else 400)

            elif self.path == "/api/audit/verify":
                fk = (body.get("folder_key") or "").strip()
                upd = body.get("updates") or {}
                res = kb_audit.batch_verify_audit(folder_key=fk, record_ids=body.get("record_ids"), updates=upd)
                if res.get("ok"):
                    STATE["records"] = kb_store.load_all_records()
                    summary_txt = f"审定锁定目录 [{fk or '选中文件'}] {res.get('updated_count', 0)} 份（年份:{upd.get('dim5_year', '-')} · 项目:{upd.get('project_name', '-')} · 类别:{upd.get('media_category', '-')}）"
                    activity_log.log_activity("AUDIT_VERIFY", summary_txt, device_ctx=self._dev_ctx(), target_path=fk, file_count=int(res.get("updated_count", 0)), details=[upd])
                self._send_json(res, 200 if res.get("ok") else 400)

            elif self.path == "/api/audit/recalibrate":
                res = kb_audit.recalibrate_existing_db(force=True)
                STATE["records"] = kb_store.load_all_records()
                activity_log.log_activity(
                    "RECALIBRATE",
                    f"全库时间重校：修正时间 {res.get('fixed_dates', 0)} 份 · 修正项目 {res.get('fixed_projects', 0)} 份 · 清理垃圾 {res.get('removed_junk', 0)} 份",
                    device_ctx=self._dev_ctx(), file_count=int(res.get("fixed_dates", 0)),
                )
                self._send_json(res)

            elif self.path == "/api/update-record":
                rec_id = int(body.get("id", -1))
                target = next((r for r in STATE["records"] if r["id"] == rec_id), None) or kb_store.get_record_by_id(rec_id)
                if target:
                    for k in ("dim1_entity", "dim2_business", "dim3_dept", "dim5_year", "media_category", "dim7_quality", "suggested_name", "project_name", "stage"):
                        if k in body and body[k] is not None and str(body[k]).strip() != "":
                            target[k] = str(body[k]).strip()
                    if body.get("dim5_year"):
                        target["year_source"] = "人工审定"
                        target["year_confidence"] = 100
                        target["year_conflict"] = False
                    if "dim6_tags_str" in body:
                        target["dim6_tags"] = [t.strip() for t in body["dim6_tags_str"].replace("，", ",").split(",") if t.strip()]
                    target["audit_status"] = "verified"
                    target["audit_reasons"] = []
                    target["needs_confirm"] = False
                    target["auto_server_rel_dir"] = build_auto_server_rel_dir(target)
                    target["evidence"] = "人工已校准确认"
                    STATE["records"] = kb_store.upsert_records([target], replace_all=False)
                    activity_log.log_activity(
                        "TAG_EDIT", f"校准锁定单文件 [{target.get('filename', '')}]（{target.get('dim5_year', '')} · {target.get('project_name', '')} · {target.get('media_category', '')}）",
                        device_ctx=self._dev_ctx(), target_path=target.get("rel_path", ""), file_count=1,
                    )
                self._send_json({"ok": True, "summary": kb_scale.get_sql_summary(STATE["skipped_textures"]), "records": STATE["records"]})

            elif self.path == "/api/export-excel":
                if not STATE["records"]:
                    self._send_json({"ok": False, "error": "请先扫描文件夹后再导出"}, 400)
                    return
                os.makedirs(OUTPUT_DIR, exist_ok=True)
                xlsx_p = export_excel_index(STATE["records"], os.path.join(OUTPUT_DIR, "中盛建筑_十年资料八维总目录索引表.xlsx"))
                md_p = export_ai_markdown_index(STATE["records"], os.path.join(OUTPUT_DIR, "00_AI可读知识库总目录索引.md"))
                activity_log.log_activity("EXPORT", f"导出 Excel 索引总表与 AI 路由表（{len(STATE['records'])} 份）", device_ctx=self._dev_ctx(), target_path=xlsx_p, file_count=len(STATE["records"]))
                self._send_json({"ok": True, "excel_path": xlsx_p, "md_path": md_p})

            elif self.path == "/api/archive":
                if not STATE["records"]:
                    self._send_json({"ok": False, "error": "请先扫描文件夹后再执行归档"}, 400)
                    return
                target_dir = (body.get("target_dir") or "").strip().strip('"') or os.path.join(BASE_DIR, "中盛建筑_标准归档知识库")
                report = safe_copy_archive(STATE["records"], target_dir, skip_junk=bool(body.get("skip_junk", True)))
                activity_log.log_activity("ARCHIVE", f"安全归档拷贝 {report.get('copied_count', 0)} 份（拦截 L4 {report.get('blocked_l4_count', 0)} 份）", device_ctx=self._dev_ctx(), target_path=target_dir, file_count=int(report.get("copied_count", 0)))
                self._send_json({"ok": True, "report": report})

            elif self.path == "/api/ai-enhance":
                api_url = (body.get("api_url") or "").strip()
                api_key = (body.get("api_key") or "").strip()
                model_name = (body.get("model_name") or "gemini-2.5-flash").strip()
                if not api_url or not api_key:
                    self._send_json({"ok": False, "error": "请填写视觉大模型 API 地址与 API Key"}, 400)
                    return
                enhanced = 0
                for r in STATE["records"][:25]:
                    enhance_item_with_llm(r, api_url, api_key, model_name, use_vision=True)
                    enhanced += 1
                self._send_json({"ok": True, "enhanced": enhanced, "summary": build_summary(STATE["records"], STATE["skipped_textures"]), "records": STATE["records"]})

            else:
                self._send_json({"ok": False, "error": "未知接口"}, 404)
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, 500)


def _say(text: str, ascii_fallback: str = "") -> None:
    """控制台输出：中文控制台正常打印，非中文代码页（如 cp437）自动降级为英文，避免启动即崩"""
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        print(ascii_fallback or text.encode("ascii", "replace").decode("ascii"), flush=True)


class ZSAHTTPServer(ThreadingHTTPServer):
    """去掉 HTTPServer.server_bind 里的 socket.getfqdn() 反向 DNS 反查。

    标准库 server_bind 会对绑定地址做一次 gethostbyaddr；在 macOS（尤其是 GitHub Actions
    的 macos runner）上这一步会走 mDNSResponder，DNS 不响应时阻塞 30~40s，表现为
    「服务起来了但第一个请求要等半分钟」甚至 CI 端 urllib 超时。本项目只在本机回环监听，
    server_name 直接用绑定地址即可，无需反查。
    """

    daemon_threads = True

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = host or "127.0.0.1"
        self.server_port = port


def bind_server(port: int):
    """优先使用指定端口，被占用时自动顺延，避免用户看到红色 traceback"""
    last_err = None
    for candidate in [port] + [p for p in range(port + 1, port + 25) if p != port]:
        try:
            return ZSAHTTPServer(("127.0.0.1", candidate), ZSAHandler), candidate
        except OSError as e:
            last_err = e
            continue
    _say(f"端口 {port} 及后续 24 个端口都被占用，请关闭占用程序后重试。（{last_err}）",
         f"Ports {port}..{port + 24} are all busy: {last_err}")
    raise SystemExit(1)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    port = int(args[0]) if args and args[0].isdigit() else 8765
    os.makedirs(STATIC_DIR, exist_ok=True)
    server, real_port = bind_server(port)
    url = f"http://127.0.0.1:{real_port}"
    _say("=" * 62)
    _say(" 中盛建筑（ZSA）智能资料归档工作台 已启动")
    _say(f" 服务地址：{url}    （关闭本窗口即停止服务）")
    _say("=" * 62, "=" * 62)
    if real_port != port:
        _say(f" 提示：{port} 端口已被占用，已自动改用 {real_port}", f" Note: port {port} busy, using {real_port}")
    if "--no-browser" not in sys.argv:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _say("\n服务已停止。", "\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
