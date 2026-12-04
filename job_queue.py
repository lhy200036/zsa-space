# -*- coding: utf-8 -*-
"""百GB/百TB级极速索引桥梁引擎：os.scandir 零内容读取建桥 + 后台分批落盘 SQLite + 实时进度/速率/暂停/续扫"""
import os
import threading
import time
import uuid
from doc_extractor import fast_bridge_entry, TEXTURE_DIR_NAMES
from date_audit import is_system_junk
from classifier_engine import classify_all_files
import kb_store
import kb_scale

BATCH_SIZE = 400
PREVIEW_IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


class ScanJobManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._pause_ev = threading.Event()
        self._pause_ev.set()
        self._cancel_flag = False
        self._thread = None
        self.state = self._idle_state()

    def _idle_state(self) -> dict:
        return {
            "job_id": "", "status": "idle", "folder": "",
            "scanned": 0, "skipped_unchanged": 0, "skipped_textures": 0,
            "new_or_updated": 0, "total_bytes": 0, "dirs_visited": 0,
            "speed_fps": 0, "current_dir": "", "elapsed_sec": 0.0,
            "error": "", "finished_at": 0.0,
        }

    def get_status(self) -> dict:
        with self._lock:
            return dict(self.state)

    def control(self, action: str) -> dict:
        with self._lock:
            if action == "pause" and self.state["status"] == "running":
                self._pause_ev.clear()
                self.state["status"] = "paused"
            elif action == "resume" and self.state["status"] == "paused":
                self._pause_ev.set()
                self.state["status"] = "running"
            elif action == "cancel" and self.state["status"] in ("running", "paused"):
                self._cancel_flag = True
                self._pause_ev.set()
                self.state["status"] = "cancelling"
            return dict(self.state)

    def start_incremental_scan(self, folder: str, replace_workspace: bool = False,
                               on_batch_done=None, on_finish=None) -> dict:
        with self._lock:
            if self.state["status"] in ("running", "paused"):
                return {"ok": False, "error": "已有索引建桥任务运行中，请先暂停或停止"}
            job_id = uuid.uuid4().hex[:10]
            self._cancel_flag = False
            self._pause_ev.set()
            self.state = {**self._idle_state(), "job_id": job_id, "status": "running", "folder": folder}
        self._thread = threading.Thread(
            target=self._run_scan, args=(folder, replace_workspace, on_batch_done, on_finish), daemon=True
        )
        self._thread.start()
        return {"ok": True, "job": self.get_status()}

    def _run_scan(self, folder: str, replace_workspace: bool, on_batch_done, on_finish):
        t0 = time.monotonic()
        root_name = os.path.basename(os.path.abspath(folder)) or folder
        prev_folder = kb_store.get_meta("current_folder", "")
        if replace_workspace and prev_folder != folder:
            kb_store.upsert_records([], replace_all=True)
            kb_scale.clear_stat_cache()
        stat_cache = kb_scale.load_stat_cache()
        kb_store.set_meta("current_folder", folder)

        batch_raw, batch_stats = [], []
        stack = [folder]

        def _flush():
            if not batch_raw:
                return
            classified = classify_all_files(batch_raw)
            kb_store.upsert_records(classified, replace_all=False)
            kb_scale.save_stat_batch(batch_stats)
            elapsed = max(0.05, time.monotonic() - t0)
            with self._lock:
                self.state["new_or_updated"] += len(classified)
                self.state["elapsed_sec"] = round(elapsed, 1)
                self.state["speed_fps"] = int(self.state["scanned"] / elapsed)
            batch_raw.clear()
            batch_stats.clear()
            if callable(on_batch_done):
                on_batch_done()

        try:
            while stack:
                self._pause_ev.wait()
                if self._cancel_flag:
                    break
                cur = stack.pop()
                try:
                    entries = list(os.scandir(cur))
                except OSError:
                    continue
                with self._lock:
                    self.state["dirs_visited"] += 1
                    self.state["current_dir"] = os.path.basename(cur) or cur

                file_entries, sibling_exts, preview_stems = [], set(), set()
                for e in entries:
                    name = e.name
                    if name.startswith(".") or name.startswith("~$"):
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if is_system_junk(name, is_dir=True):
                                continue
                            if name.lower() in TEXTURE_DIR_NAMES:
                                with self._lock:
                                    self.state["skipped_textures"] += 1
                            else:
                                stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            if is_system_junk(name, is_dir=False):
                                continue
                            st = e.stat(follow_symlinks=False)
                            stem, ex = os.path.splitext(name)
                            exl = ex.lower()
                            sibling_exts.add(exl)
                            if exl in PREVIEW_IMG_EXTS:
                                preview_stems.add(stem.lower())
                            file_entries.append((e.path, st))
                    except OSError:
                        continue

                for fpath, st in file_entries:
                    self._pause_ev.wait()
                    if self._cancel_flag:
                        break
                    abs_p = os.path.abspath(fpath)
                    elapsed = max(0.05, time.monotonic() - t0)
                    with self._lock:
                        self.state["scanned"] += 1
                        self.state["total_bytes"] += st.st_size
                        self.state["elapsed_sec"] = round(elapsed, 1)
                        self.state["speed_fps"] = int(self.state["scanned"] / elapsed)
                    cached = stat_cache.get(abs_p)
                    if cached and abs(cached[0] - st.st_mtime) < 1.0 and cached[1] == st.st_size:
                        with self._lock:
                            self.state["skipped_unchanged"] += 1
                        continue
                    batch_raw.append(fast_bridge_entry(abs_p, st, folder, root_name, sibling_exts, preview_stems))
                    batch_stats.append((abs_p, st.st_mtime, st.st_size))
                    if len(batch_raw) >= BATCH_SIZE:
                        _flush()

            _flush()
            with self._lock:
                self.state["status"] = "cancelled" if self._cancel_flag else "done"
                self.state["elapsed_sec"] = round(time.monotonic() - t0, 1)
                self.state["finished_at"] = time.time()
            if callable(on_finish):
                on_finish(self.get_status())
        except Exception as e:
            with self._lock:
                self.state["status"] = "error"
                self.state["error"] = str(e)
                self.state["elapsed_sec"] = round(time.monotonic() - t0, 1)


JOB_MANAGER = ScanJobManager()
