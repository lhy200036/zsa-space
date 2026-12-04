# -*- coding: utf-8 -*-
"""百TB级同卷零拷贝原子整理器（硬链接 / 秒级原子移动）+ 全量操作回滚日志（严格跳过 L4 财务红线）"""
import os
import re
import shutil
import uuid
import kb_store
import kb_scale
from project_tagger import build_auto_server_rel_dir
from exporter_archiver import export_ai_markdown_index

SAFE_NAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def _same_volume(p1: str, p2: str) -> bool:
    try:
        return os.stat(p1).st_dev == os.stat(p2).st_dev
    except OSError:
        return False


def _unique_path(dest_dir: str, filename: str) -> str:
    safe = SAFE_NAME_RE.sub("_", filename).strip(" .") or "unnamed"
    stem, ext = os.path.splitext(safe)
    cand = os.path.join(dest_dir, safe)
    n = 2
    while os.path.exists(cand):
        cand = os.path.join(dest_dir, f"{stem}_{n:02d}{ext}")
        n += 1
    return cand


def run_atomic_organize(records: list, target_root: str, mode: str = "hardlink", skip_junk: bool = True) -> dict:
    """
    mode = 'hardlink' : 同卷 0 字节秒级硬链接（原目录丝毫不改，且不占额外 TB 空间，跨卷自动安全回退 copy2）
    mode = 'move'     : 同卷 os.rename 秒级原地重整目录（全程写入 move_journal，可一键无损撤销回滚）
    """
    os.makedirs(target_root, exist_ok=True)
    batch_id = f"ORG_{uuid.uuid4().hex[:8]}"
    journal_entries = []
    updated_records = []
    stats = {"processed": 0, "zero_copy": 0, "copied_fallback": 0, "blocked_l4": 0, "skipped_junk": 0, "errors": []}

    for r in records:
        if r.get("dim8_security", "").startswith("🔴L4"):
            stats["blocked_l4"] += 1
            continue
        if skip_junk and r.get("dim7_quality", "").startswith("🗑️"):
            stats["skipped_junk"] += 1
            continue
        src = r.get("abs_path", "")
        if not src or not os.path.isfile(src):
            continue

        rel_dir = (r.get("auto_server_rel_dir") or build_auto_server_rel_dir(r)).replace("/", os.sep)
        dest_dir = os.path.join(target_root, rel_dir)
        os.makedirs(dest_dir, exist_ok=True)
        dest_path = _unique_path(dest_dir, r.get("suggested_name") or r.get("filename") or os.path.basename(src))

        if os.path.abspath(src) == os.path.abspath(dest_path):
            continue

        same_vol = _same_volume(src, dest_dir)
        try:
            op = mode
            if mode == "hardlink" and same_vol:
                os.link(src, dest_path)
                stats["zero_copy"] += 1
            elif mode == "move" and same_vol:
                os.replace(src, dest_path)
                stats["zero_copy"] += 1
            elif mode == "move":
                shutil.move(src, dest_path)
                op = "move"
                stats["copied_fallback"] += 1
            else:
                shutil.copy2(src, dest_path)
                op = "copy"
                stats["copied_fallback"] += 1

            journal_entries.append((os.path.abspath(src), os.path.abspath(dest_path), op))
            stats["processed"] += 1

            if mode == "move":
                nr = dict(r)
                nr["abs_path"] = os.path.abspath(dest_path)
                nr["filename"] = os.path.basename(dest_path)
                nr["rel_path"] = os.path.relpath(dest_path, target_root).replace("\\", "/")
                updated_records.append(nr)
        except OSError as e:
            stats["errors"].append(f"{r.get('filename', '')}: {e}")

    kb_scale.log_move_journal(batch_id, journal_entries)
    if updated_records:
        kb_store.upsert_records(updated_records, replace_all=False)

    idx_dir = os.path.join(target_root, "00_总目录索引与AI路由表")
    os.makedirs(idx_dir, exist_ok=True)
    export_ai_markdown_index(records, os.path.join(idx_dir, "00_AI可读知识库总目录索引.md"))

    return {"ok": True, "batch_id": batch_id, "mode": mode, "target_root": target_root, **stats}


def rollback_latest_organize() -> dict:
    """一键无损撤销最近一次同卷原子整理批次（move 还原原路径；hardlink/copy 删除目标副本，原文件不动）"""
    batch_id, entries = kb_scale.get_latest_journal_batch()
    if not batch_id or not entries:
        return {"ok": False, "error": "没有可撤销的整理记录"}

    restored, failed = 0, []
    for row in entries:
        src, dst, op = row["src_path"], row["dst_path"], row["op"]
        try:
            if op == "move":
                if os.path.exists(dst):
                    os.makedirs(os.path.dirname(src), exist_ok=True)
                    shutil.move(dst, src)
                    restored += 1
            else:
                # hardlink or copy: simply unlink destination; original src was never touched
                if os.path.isfile(dst):
                    os.remove(dst)
                    restored += 1
        except OSError as e:
            failed.append(f"{os.path.basename(dst)}: {e}")

    kb_scale.mark_journal_rolled_back(batch_id)
    return {"ok": True, "batch_id": batch_id, "restored_count": restored, "failed": failed}
