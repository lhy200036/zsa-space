# -*- coding: utf-8 -*-
"""员工零手动建文件夹投递引擎：拖入文件 -> 自动超精细打标预览 -> 自动建目录落盘服务器并实时入库同步"""
import base64
import os
import re
import shutil
import uuid
from doc_extractor import extract_file_info, scan_directory_files
from classifier_engine import classify_all_files
from project_tagger import build_auto_server_rel_dir, enrich_record_fine_tags
from exporter_archiver import export_ai_markdown_index
from datetime import datetime
from runtime_paths import INGEST_STAGING_DIR, DEFAULT_SERVER_KB_ROOT
import kb_store
import activity_log

SAFE_NAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def get_server_kb_root() -> str:
    saved = kb_store.get_meta("server_kb_root")
    return (saved or DEFAULT_SERVER_KB_ROOT).strip()


def set_server_kb_root(path: str) -> str:
    clean = (path or "").strip().strip('"') or DEFAULT_SERVER_KB_ROOT
    kb_store.set_meta("server_kb_root", clean)
    return clean


def _stage_uploaded_files(uploads: list) -> list:
    """支持前端拖拽上传（base64）暂存到本地临时投递区，便于桌面端与浏览器端统一走提取器"""
    os.makedirs(INGEST_STAGING_DIR, exist_ok=True)
    batch_dir = os.path.join(INGEST_STAGING_DIR, uuid.uuid4().hex[:10])
    os.makedirs(batch_dir, exist_ok=True)
    paths = []
    for u in uploads:
        raw_name = os.path.basename(u.get("name") or "file.bin")
        safe_name = SAFE_NAME_RE.sub("_", raw_name) or "file.bin"
        dst = os.path.join(batch_dir, safe_name)
        b64 = u.get("data_b64") or ""
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        with open(dst, "wb") as f:
            f.write(base64.b64decode(b64))
        paths.append(dst)
    return paths


def preview_ingest_batch(paths: list = None, uploads: list = None) -> dict:
    """对员工拖入的任意文件/文件夹做精细打标与目标服务器路径推演（不修改原文件）"""
    all_paths = list(paths or [])
    if uploads:
        all_paths.extend(_stage_uploaded_files(uploads))

    extracted = []
    for raw in all_paths:
        p = (raw or "").strip().strip('"')
        if not p or not os.path.exists(p):
            continue
        if os.path.isdir(p):
            files, _ = scan_directory_files(p)
            extracted.extend(files)
        elif os.path.isfile(p):
            parent = os.path.dirname(os.path.abspath(p))
            sibling_exts = {os.path.splitext(fn)[1].lower() for fn in os.listdir(parent)} if os.path.isdir(parent) else set()
            extracted.append(extract_file_info(os.path.abspath(p), parent, sibling_exts))

    classified = classify_all_files(extracted) if extracted else []
    return {
        "ok": True,
        "server_kb_root": get_server_kb_root(),
        "items": classified,
    }


def _unique_dest(dest_dir: str, filename: str) -> str:
    safe = SAFE_NAME_RE.sub("_", filename).strip(" .") or "unnamed"
    stem, ext = os.path.splitext(safe)
    candidate = os.path.join(dest_dir, safe)
    n = 2
    while os.path.exists(candidate):
        candidate = os.path.join(dest_dir, f"{stem}_{n:02d}{ext}")
        n += 1
    return candidate


def commit_ingest_batch(items: list, server_root: str = "", device_ctx: dict = None) -> dict:
    """按精细标签全自动在服务器建立多级目录、安全落盘、实时写入 SQLite 索引并完整留痕设备溯源"""
    root = set_server_kb_root(server_root) if server_root else get_server_kb_root()
    os.makedirs(root, exist_ok=True)
    ctx = device_ctx or activity_log.resolve_device_context()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ingested_records = []
    blocked_l4 = []
    errors = []
    log_details = []

    for item in items:
        sec = item.get("dim8_security", "")
        if sec.startswith("🔴L4"):
            blocked_l4.append(item.get("filename", ""))
            continue
        src = item.get("abs_path", "")
        if not src or not os.path.isfile(src):
            errors.append(f"源文件不存在: {item.get('filename', src)}")
            continue

        # 按用户审核微调后的年份/项目名/主体/类别重算目标服务器路径并标记为已审定锁定
        item["audit_status"] = "verified"
        item["audit_reasons"] = []
        item["needs_confirm"] = False
        if item.get("dim5_year"):
            item["year_source"] = item.get("year_source") or "入库审核确认"
        item["auto_server_rel_dir"] = build_auto_server_rel_dir(item)
        rel_dir = item["auto_server_rel_dir"].replace("/", os.sep)
        dest_dir = os.path.join(root, rel_dir)
        os.makedirs(dest_dir, exist_ok=True)
        dest_path = _unique_dest(dest_dir, item.get("suggested_name") or item.get("filename") or os.path.basename(src))

        try:
            shutil.copy2(src, dest_path)
            saved = dict(item)
            saved["abs_path"] = os.path.abspath(dest_path)
            saved["filename"] = os.path.basename(dest_path)
            saved["rel_path"] = os.path.relpath(dest_path, root).replace("\\", "/")
            saved["ingested_from"] = src
            saved["ingested_at"] = now_str
            saved["ingested_by_device"] = ctx["device_name"]
            saved["ingested_by_user"] = ctx["os_user"]
            saved["ingested_by_ip"] = ctx["client_ip"]
            saved["ingested_channel"] = ctx["source_channel"]
            ingested_records.append(saved)
            log_details.append({
                "filename": saved["filename"],
                "year": saved.get("dim5_year", ""),
                "project": saved.get("project_name", ""),
                "category": saved.get("media_category", ""),
                "dest": saved["rel_path"],
            })
        except OSError as e:
            errors.append(f"{item.get('filename', '')}: {e}")

    all_records = kb_store.upsert_records(ingested_records, replace_all=False) if ingested_records else kb_store.load_all_records()

    if ingested_records or blocked_l4:
        l4_txt = f"（拦截 L4 财务红线 {len(blocked_l4)} 份）" if blocked_l4 else ""
        activity_log.log_activity(
            "INGEST",
            f"投入 {len(ingested_records)} 份文件并自动归档至知识库{l4_txt}",
            device_ctx=ctx, target_path=root, file_count=len(ingested_records), details=log_details[:40],
        )

    # 同步刷新服务器内的 AI 可读目录路由表（自动剔除 L3/L4）
    index_dir = os.path.join(root, "00_总目录索引与AI路由表")
    os.makedirs(index_dir, exist_ok=True)
    md_path = export_ai_markdown_index(all_records, os.path.join(index_dir, "00_AI可读知识库总目录索引.md"))

    return {
        "ok": True,
        "server_kb_root": root,
        "ingested_count": len(ingested_records),
        "blocked_l4_count": len(blocked_l4),
        "blocked_l4_files": blocked_l4,
        "errors": errors,
        "ai_index_path": md_path,
        "records": all_records,
    }
