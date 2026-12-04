// ZSA SPACE · Non-Blocking Fast Index Bridge Progress & Atomic Organize Controller
let JOB_POLL_TIMER = null;
let JOB_LAST_STATUS = "idle";
let JOB_LAST_SYNC_CNT = 0;

function _fmtBytes(b) {
  const n = Number(b || 0);
  if (n >= 1099511627776) return (n / 1099511627776).toFixed(2) + " TB";
  if (n >= 1073741824) return (n / 1073741824).toFixed(1) + " GB";
  if (n >= 1048576) return (n / 1048576).toFixed(0) + " MB";
  return Math.max(1, Math.round(n / 1024)) + " KB";
}

function renderJobPill(job) {
  const pill = document.getElementById("jobPill");
  if (!pill) return;
  const active = job && (job.status === "running" || job.status === "paused" || job.status === "cancelling");
  pill.classList.toggle("show", !!active);
  pill.classList.toggle("paused", job && job.status === "paused");
  if (!active) return;

  const mainEl = document.getElementById("jobPillMain");
  const subEl = document.getElementById("jobPillSub");
  const pauseBtn = document.getElementById("btnJobPause");
  const sizeTxt = job.total_bytes ? ` · ${_fmtBytes(job.total_bytes)}` : "";
  if (mainEl) {
    mainEl.textContent = `${job.status === "paused" ? "已暂停" : "索引建桥"} · ${job.scanned.toLocaleString()} 份${sizeTxt}`;
  }
  if (subEl) {
    const spd = job.speed_fps ? `${job.speed_fps.toLocaleString()}/秒 · ` : "";
    subEl.textContent = `${spd}${job.current_dir || "读取目录索引..."}`;
  }
  if (pauseBtn) {
    pauseBtn.textContent = job.status === "paused" ? "▶" : "⏸";
    pauseBtn.title = job.status === "paused" ? "继续" : "暂停";
  }
}

async function pollJobStatusOnce() {
  try {
    const res = await fetch("/api/jobs/status", { cache: "no-store" });
    const data = await res.json();
    if (!data.ok) return;
    const job = data.job;
    renderJobPill(job);
    if (data.summary) updateCounts(data.summary);

    const isActive = job.status === "running" || job.status === "paused" || job.status === "cancelling";
    // Progressive live refresh of 3D mindmap as batches commit to SQLite
    if (isActive && job.new_or_updated > JOB_LAST_SYNC_CNT && (job.new_or_updated - JOB_LAST_SYNC_CNT >= 400 || JOB_LAST_SYNC_CNT === 0)) {
      JOB_LAST_SYNC_CNT = job.new_or_updated;
      await refreshState();
    }
    if (!isActive && (JOB_LAST_STATUS === "running" || JOB_LAST_STATUS === "paused" || JOB_LAST_STATUS === "cancelling")) {
      stopJobPolling();
      await refreshState();
      if (job.status === "done") {
        notify(`索引桥梁已建立 · ${job.scanned.toLocaleString()} 份 (${_fmtBytes(job.total_bytes)}) · ${job.elapsed_sec}s`, 4800);
      } else if (job.status === "cancelled") {
        notify(`已停止 · 已保留 ${job.new_or_updated.toLocaleString()} 份索引`, 3600, "warn");
      } else if (job.status === "error") {
        notify("索引异常：" + (job.error || "未知错误"), 8000, "error");
      }
    }
    JOB_LAST_STATUS = job.status;
    if (!isActive) stopJobPolling();
  } catch (e) {}
}

function startJobPolling() {
  if (JOB_POLL_TIMER) return;
  JOB_POLL_TIMER = setInterval(pollJobStatusOnce, 750);
  pollJobStatusOnce();
}

function stopJobPolling() {
  if (JOB_POLL_TIMER) { clearInterval(JOB_POLL_TIMER); JOB_POLL_TIMER = null; }
}

async function startAsyncIncrementalScan(folderOverride, replaceWorkspace = false) {
  let folder = folderOverride || CURRENT_FOLDER_RAW || "";
  if (!folder) {
    try {
      const picked = await apiPost("/api/pick-folder");
      if (picked.ok && picked.folder) folder = picked.folder;
      else return;
    } catch (e) {
      return notify("选择目录失败：" + (e.message || e), 7000, "error");
    }
  }
  try {
    const res = await apiPost("/api/jobs/scan", { folder, replace: !!replaceWorkspace });
    if (!res.ok) return notify(res.error || "启动索引失败", 7000, "error");
    JOB_LAST_STATUS = "running";
    JOB_LAST_SYNC_CNT = 0;
    showWorkspace(folder, null);
    setViewMode("MIND");
    renderJobPill(res.job);
    startJobPolling();
    closeDrawers();
  } catch (e) {
    notify("建立索引失败：" + (e.message || e), 8000, "error");
  }
}

async function toggleJobPause() {
  const act = JOB_LAST_STATUS === "paused" ? "resume" : "pause";
  try {
    const res = await apiPost("/api/jobs/control", { action: act });
    if (res.ok && res.job) { JOB_LAST_STATUS = res.job.status; renderJobPill(res.job); }
  } catch (e) {
    notify("控制任务失败：" + (e.message || e), 6000, "error");
  }
}

async function cancelScanJob() {
  try {
    const res = await apiPost("/api/jobs/control", { action: "cancel" });
    if (res.ok && res.job) renderJobPill(res.job);
  } catch (e) {
    notify("停止任务失败：" + (e.message || e), 6000, "error");
  }
}

async function runZeroCopyOrganize() {
  const rootEl = document.getElementById("ingestServerRoot");
  const target = rootEl ? rootEl.value.trim() : "";
  try {
    const res = await apiPost("/api/organize/atomic", { target_root: target, mode: "hardlink", skip_junk: true });
    if (!res.ok) return notify("整理失败：" + (res.error || ""), 8000, "error");
    notify(`零拷贝整理完成 · ${res.processed} 份 (秒级硬链接 ${res.zero_copy}) · 拦截L4 ${res.blocked_l4}`, 5000);
  } catch (e) {
    notify("整理失败：" + (e.message || e), 8000, "error");
  }
}

async function rollbackLastOrganize() {
  try {
    const res = await apiPost("/api/organize/rollback", {});
    if (!res.ok) return notify(res.error || "没有可撤销记录", 5000, "warn");
    await refreshState();
    notify(`已无损撤销 ${res.batch_id} · 还原 ${res.restored_count} 份`, 4500);
  } catch (e) {
    notify("撤销失败：" + (e.message || e), 8000, "error");
  }
}

async function openOriginalFile() {
  const id = Number(document.getElementById("editId").value);
  try {
    const res = await apiPost("/api/open-file", { id });
    if (!res.ok) notify(res.error || "无法打开原文件", 5000, "error");
  } catch (e) {
    notify("打开失败：" + (e.message || e), 6000, "error");
  }
}

async function revealOriginalFile() {
  const id = Number(document.getElementById("editId").value);
  try {
    const res = await apiPost("/api/reveal-file", { id });
    if (!res.ok) notify(res.error || "无法定位原文件", 5000, "error");
  } catch (e) {
    notify("定位失败：" + (e.message || e), 6000, "error");
  }
}
