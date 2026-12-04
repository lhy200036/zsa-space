let ALL_RECORDS = [];
let CURRENT_TAB = "ALL";
let VIEW_MODE = "MIND";
let CURRENT_LENS = "TIME";
let CURRENT_FOLDER_RAW = "";
let SELECTED_ID = null;
let TOAST_TIMER = null;
let SCANNING = false;
let SCAN_BTN_HTML = null;
let OFFLINE = false;

function notify(msg, duration = 4200, kind = "") {
  const el = document.getElementById("toast");
  el.className = "toast" + (kind ? " " + kind : "");
  el.innerHTML = msg;
  el.classList.add("show");
  clearTimeout(TOAST_TIMER);
  TOAST_TIMER = setTimeout(() => el.classList.remove("show"), duration);
}

/* ---------- 本地服务在线状态 ---------- */
function setOffline(isOffline, detail) {
  OFFLINE = isOffline;
  const bar = document.getElementById("offlineBar");
  if (!bar) return;
  if (isOffline) {
    const txt = document.getElementById("offlineText");
    if (txt) txt.textContent = detail || "服务未连接 · 请启动本地服务后重试";
    bar.classList.add("show");
  } else {
    bar.classList.remove("show");
  }
}

async function checkServer() {
  try {
    const res = await fetch("/api/ping", { cache: "no-store" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    setOffline(false);
    return true;
  } catch (e) {
    setOffline(true);
    return false;
  }
}

async function retryServer() {
  const ok = await checkServer();
  if (ok) {
    notify("服务已恢复", 2600);
    if (!ALL_RECORDS.length) await refreshState();
  } else {
    notify("服务仍未启动，请双击启动脚本", 6000, "error");
  }
}

async function refreshState() {
  try {
    const res = await fetch("/api/state", { cache: "no-store" });
    const data = await res.json();
    setOffline(false);
    if (data.lan_config) syncLanBadge(data.lan_config);
    if (data.server_kb_root && typeof syncServerKbRoot === "function") syncServerKbRoot(data.server_kb_root);
    if (data.job && (data.job.status === "running" || data.job.status === "paused") && typeof startJobPolling === "function") {
      JOB_LAST_STATUS = data.job.status;
      renderJobPill(data.job);
      startJobPolling();
    }
    if (data.ok && data.records && data.records.length) {
      ALL_RECORDS = data.records;
      updateCounts(data.summary);
      showWorkspace(data.folder, data.summary);
      renderTable();
    } else {
      setStepper(1);
    }
  } catch (e) {
    setOffline(true);
  }
}

function setStepper(stage) {
  ["step1", "step2", "step3"].forEach((id, idx) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.remove("active", "done");
    if (idx + 1 < stage) el.classList.add("done");
    if (idx + 1 === stage) el.classList.add("active");
  });
}

function showWorkspace(folder, summary) {
  CURRENT_FOLDER_RAW = folder || "知识星云";
  document.getElementById("onboardingView").style.display = "none";
  document.getElementById("workspaceView").style.display = "block";
  document.getElementById("topViewSwitch").style.display = "inline-flex";
  const shortName = CURRENT_FOLDER_RAW.split(/[\\/]/).filter(Boolean).pop() || CURRENT_FOLDER_RAW;
  const fp = document.getElementById("currentFolderText");
  fp.textContent = shortName;
  fp.title = CURRENT_FOLDER_RAW;
  document.getElementById("heroFolderInput").value = folder || "";
  bind3DMindMapEvents(document.getElementById("mindmapCanvas"));
  setStepper(2);
  if (typeof syncAllSlidePills === "function") requestAnimationFrame(syncAllSlidePills);
}

function switchFolderView() {
  closeDrawers();
  document.getElementById("workspaceView").style.display = "none";
  document.getElementById("topViewSwitch").style.display = "none";
  document.getElementById("onboardingView").style.display = "flex";
  setStepper(1);
  setTimeout(() => document.getElementById("heroFolderInput").focus(), 60);
}

function updateCounts(sum) {
  if (!sum) return;
  const setTxt = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
  setTxt("cntAll", sum.total || 0);
  setTxt("cntElite", sum.elite_s || 0);
  setTxt("cntRecent", sum.recent_3yr || 0);
  setTxt("cntWarn", sum.warning_count || 0);
  setTxt("cntRed", sum.redline_l4 || 0);
  setTxt("cntJunk", sum.junk_count || 0);

  const safeCount = ALL_RECORDS.filter(
    r => !r.dim8_security.includes("L4") && !r.dim7_quality.includes("建议清理")
  ).length;
  setTxt("safeArchiveCount", safeCount);
  if (typeof updateAuditBadge === "function") updateAuditBadge(sum);
}

function toggleMoreMenu(ev) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById("morePopover");
  if (pop) pop.classList.toggle("open");
}

function closeMoreMenu() {
  const pop = document.getElementById("morePopover");
  if (pop) pop.classList.remove("open");
}
document.addEventListener("click", e => {
  const pop = document.getElementById("morePopover");
  const btn = document.getElementById("moreMenuBtn");
  if (pop && pop.classList.contains("open") && !pop.contains(e.target) && (!btn || !btn.contains(e.target))) {
    pop.classList.remove("open");
  }
});

async function apiPost(url, payload = {}) {
  let res;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch (e) {
    // 后台进程没了：明确告诉用户，而不是让 Promise 静默失败
    setOffline(true);
    throw new Error("连不上本地服务：黑色启动窗口可能已被关闭，请重新双击「一键启动_中盛资料分类打标工具.bat」");
  }
  const ctype = (res.headers.get("content-type") || "").toLowerCase();
  if (!ctype.includes("application/json")) {
    setOffline(true);
    throw new Error(`本地服务返回异常（HTTP ${res.status}），请重启启动脚本`);
  }
  setOffline(false);
  return await res.json();
}

function setScanBusy(busy, label) {
  SCANNING = busy;
  const btn = document.getElementById("heroScanBtn");
  const pick = document.getElementById("heroPickBtn");
  if (pick) pick.disabled = busy;
  if (!btn) return;
  if (SCAN_BTN_HTML === null) SCAN_BTN_HTML = btn.innerHTML;
  btn.disabled = busy;
  btn.style.opacity = busy ? "0.55" : "";
  btn.innerHTML = busy ? escapeHtml(label || "扫描中…") : SCAN_BTN_HTML;
}

async function pickFolder() {
  if (SCANNING) return;
  const pickBtn = document.getElementById("heroPickBtn");
  const prevHtml = pickBtn ? pickBtn.innerHTML : "";
  if (pickBtn) {
    pickBtn.disabled = true;
    pickBtn.innerHTML = `<span class="spin-ring"></span>`;
  }
  try {
    const data = await apiPost("/api/pick-folder");
    if (data.ok && data.folder) {
      document.getElementById("heroFolderInput").value = data.folder;
      await runScan(data.folder);
    }
  } catch (e) {
    notify("目录选择失败：" + (e.message || e), 7000, "error");
  } finally {
    if (pickBtn) {
      pickBtn.disabled = false;
      pickBtn.innerHTML = prevHtml;
    }
  }
}

async function scanFromInput(inputId) {
  const folder = document.getElementById(inputId).value.trim();
  if (!folder) return notify("请输入或选择目录", 4000, "warn");
  await runScan(folder);
}

async function runScan(folder) {
  if (SCANNING) return;
  if (typeof startAsyncIncrementalScan === "function") {
    FOCUSED_IDS = null;
    await startAsyncIncrementalScan(folder, true);
    return;
  }
  setScanBusy(true, "索引中…");
  try {
    const data = await apiPost("/api/scan", { folder });
    if (!data.ok) {
      setScanBusy(false);
      notify("扫描失败：" + (data.error || "目录无效"), 9000, "error");
      return;
    }
    ALL_RECORDS = data.records || [];
    FOCUSED_IDS = null;
    updateCounts(data.summary);
    showWorkspace(data.folder, data.summary);
    setViewMode("MIND");
    renderTable();
    notify(`已载入 · ${data.summary.total} 份`, 3000);
  } catch (e) {
    notify("扫描失败：" + (e.message || e), 9000, "error");
  } finally {
    setScanBusy(false);
  }
}

async function loadDemoData() {
  if (SCANNING) return;
  setScanBusy(true, "载入中…");
  try {
    const data = await apiPost("/api/generate-demo");
    if (!data.ok) {
      notify("示例加载失败：" + (data.error || ""), 8000, "error");
      return;
    }
    ALL_RECORDS = data.records || [];
    FOCUSED_IDS = null;
    updateCounts(data.summary);
    showWorkspace(data.folder, data.summary);
    setViewMode("MIND");
    renderTable();
    notify(`示例空间 · ${data.summary.total} 份`, 2800);
  } catch (e) {
    notify("示例加载失败：" + (e.message || e), 8000, "error");
  } finally {
    setScanBusy(false);
  }
}

function setTab(tab) {
  CURRENT_TAB = tab;
  syncTabUI();
  renderTable();
}

function syncTabUI() {
  document.querySelectorAll(".orb-chip").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.tab === CURRENT_TAB);
  });
}

function escapeHtml(s) {
  return String(s || "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function formatSecurity(sec) {
  if (sec.includes("L4")) return { dot: "dot-danger", text: "L4 财务隔离", danger: true };
  if (sec.includes("L3")) return { dot: "dot-amber", text: "L3 行政高敏", danger: false };
  if (sec.includes("L2")) return { dot: "dot-amber", text: "L2 内控保密", danger: false };
  return { dot: "dot-safe", text: "L1 共享可调", danger: false };
}

function shortTargetDir(dir) {
  return String(dir || "").replace(/_首批优先|_严禁上传网盘|_模型与视觉资产库|_客户案例与文化策划库|_标书造价与工艺标准库|_资质制度与合同范本库|_实景成片与宣发素材库|待人工复核与疑似重复/g, "");
}

function extBadgeClass(ext) {
  const e = String(ext || "").toLowerCase();
  if (e === ".ppt" || e === ".pptx") return "ext-ppt";
  if (e === ".pdf") return "ext-pdf";
  if (e === ".doc" || e === ".docx") return "ext-doc";
  if (e === ".xls" || e === ".xlsx") return "ext-xls";
  if ([".max", ".skp", ".dwg", ".dxf", ".rvt"].includes(e)) return "ext-3d";
  if ([".png", ".jpg", ".jpeg", ".webp", ".gif"].includes(e)) return "ext-img";
  return "";
}

function entityPillClass(ent) {
  if (ent === "维创文化") return "pill-coral";
  if (ent === "海芯科技") return "pill-teal";
  if (ent === "中盛建筑") return "pill-indigo";
  return "";
}

let FOCUSED_IDS = null;
let FOCUSED_TITLE = "全部项目资料";

function setViewMode(mode) {
  VIEW_MODE = mode;
  document.getElementById("btnViewMind").classList.toggle("active", mode === "MIND");
  document.getElementById("btnViewGrid").classList.toggle("active", mode === "GRID");
  document.getElementById("mindmapStage").style.display = mode === "MIND" ? "block" : "none";
  document.getElementById("galleryWrap").style.display = mode === "GRID" ? "block" : "none";
  if (mode === "GRID") renderGalleryOnly();
  if (typeof syncAllSlidePills === "function") requestAnimationFrame(syncAllSlidePills);
}

function backToMindMap() {
  closeDrawers();
  setViewMode("MIND");
}

function openAllGallery() {
  FOCUSED_IDS = null;
  FOCUSED_TITLE = "全部资料";
  if (typeof resetGalleryFilters === "function") resetGalleryFilters(true);
  setViewMode("GRID");
}

function enterSpaceFromMindMap(node) {
  if (!node) return;
  if (node.kind === "leaf" && node.recordId != null) {
    openInspector(node.recordId);
    return;
  }
  if (node.kind === "core") {
    openAllGallery();
    return;
  }
  if (typeof resetGalleryFilters === "function") resetGalleryFilters(true);
  if (node.filter && typeof GALLERY_FILTER !== "undefined") {
    Object.assign(GALLERY_FILTER, node.filter);
  }
  FOCUSED_TITLE = node.fullLabel || node.label;
  setViewMode("GRID");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

const LENS_CRUMBS = {
  TIME: "年份 → 项目",
  DEPT: "六大职能部门 → 专业组",
  CATEGORY: "八大专业类别 → 年份",
  ENTITY: "三大品牌主体 → 核心业务",
  PROJECT: "项目空间 → 专业类别",
};

function setMindLens(lens) {
  CURRENT_LENS = lens;
  document.querySelectorAll(".dock-btn").forEach(b => b.classList.toggle("active", b.dataset.lens === lens));
  const crumb = document.getElementById("lensCrumb");
  if (crumb) crumb.textContent = LENS_CRUMBS[lens] || lens;
  if (typeof syncAllSlidePills === "function") requestAnimationFrame(syncAllSlidePills);
  renderTable();
}

function toggleAutoOrbit() {
  MM3D.autoOrbit = !MM3D.autoOrbit;
  document.getElementById("btnOrbitToggle").classList.toggle("active", MM3D.autoOrbit);
}

function renderGalleryOnly() {
  if (typeof renderCuratedGallery === "function") {
    renderCuratedGallery();
    return;
  }
}

async function renderTable() {
  // 优先从 SQLite 服务端全库聚合拉取 3D 脑图，确保几百GB/十万文件按 年份->项目 / 专业类别 精准呈现
  try {
    const res = await fetch(`/api/kb/mindmap?lens=${encodeURIComponent(CURRENT_LENS)}`, { cache: "no-store" });
    const agg = await res.json();
    if (agg && agg.ok && typeof build3DMindMapFromAggregate === "function") {
      const g3d = build3DMindMapFromAggregate(agg, CURRENT_FOLDER_RAW);
      if (typeof setMindMapGraph === "function") setMindMapGraph(g3d.nodes, g3d.links);
      else { MM3D.nodes = g3d.nodes; MM3D.links = g3d.links; }
      if (VIEW_MODE === "GRID") renderGalleryOnly();
      return;
    }
  } catch (e) {}
  const g3d = build3DMindMapGraph(ALL_RECORDS, CURRENT_FOLDER_RAW, CURRENT_LENS);
  if (typeof setMindMapGraph === "function") setMindMapGraph(g3d.nodes, g3d.links);
  else { MM3D.nodes = g3d.nodes; MM3D.links = g3d.links; }
  if (VIEW_MODE === "GRID") renderGalleryOnly();
}

function openInspector(id) {
  const r = ALL_RECORDS.find(x => x.id === id);
  if (!r) return;
  SELECTED_ID = id;
  renderTable();

  document.getElementById("editId").value = r.id;
  document.getElementById("editSugName").value = r.suggested_name;
  const ey = document.getElementById("editYear");
  const eys = document.getElementById("editYearSrc");
  const emc = document.getElementById("editMediaCat");
  if (ey) ey.value = r.dim5_year || "";
  if (eys) eys.textContent = r.year_source ? `· ${r.year_source}` : "";
  if (emc && r.media_category) emc.value = r.media_category;
  const ep = document.getElementById("editProject");
  const es = document.getElementById("editStage");
  if (ep) ep.value = r.project_name || "";
  if (es) es.value = r.stage || "";
  document.getElementById("editEntity").value = r.dim1_entity;
  document.getElementById("editBusiness").value = r.dim2_business;
  document.getElementById("editDept").value = r.dim3_dept;
  document.getElementById("editQuality").value = r.dim7_quality;
  document.getElementById("editTags").value = (r.dim6_tags || []).join(", ");

  const coverBox = document.getElementById("drawerCoverBox");
  const coverImg = document.getElementById("drawerCoverImg");
  if (r.has_thumb) {
    coverImg.src = `/api/thumb?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}`;
    coverBox.style.display = "flex";
    coverBox.onclick = () => openLightbox(r.id);
  } else {
    coverBox.style.display = "none";
  }

  document.getElementById("drawerReason").textContent =
    (r.match_reason || "本地八维词库规则识别") + `（置信度 ${r.confidence || 80}%）`;

  const warnEl = document.getElementById("drawerWarnings");
  warnEl.innerHTML = (r.warnings || []).length
    ? `<div class="alert-note">${r.warnings.map(w => `<div>· ${escapeHtml(w)}</div>`).join("")}</div>`
    : "";

  const prov = r.ingested_by_device
    ? `<div><b>投递留痕：</b>💻 ${escapeHtml(r.ingested_by_device)} · 👤 ${escapeHtml(r.ingested_by_user || "")} · ${escapeHtml(r.ingested_by_ip || "")} · ${escapeHtml(r.ingested_at || "")}（${escapeHtml(r.ingested_channel || "入库")}）</div>`
    : "";
  document.getElementById("drawerMeta").innerHTML =
    `<div><b>原相对路径：</b>${escapeHtml(r.rel_path)} (${r.size_kb} KB)</div>` +
    `<div><b>资料形态：</b>${escapeHtml(r.dim4_doctype)} · ${escapeHtml(r.dim5_era)} · 时间依据：${escapeHtml(r.year_source || "自动")}</div>` +
    prov +
    (r.snippet ? `<div style="margin-top:6px;"><b>内容摘录：</b>${escapeHtml(r.snippet)}</div>` : "");

  ["aiDrawer", "lanDrawer", "ingestDrawer", "auditDrawer", "activityDrawer"].forEach(d => { const e = document.getElementById(d); if (e) e.classList.remove("open"); });
  document.getElementById("backdrop").classList.add("open");
  document.getElementById("detailDrawer").classList.add("open");
}

function openAiDrawer() {
  ["detailDrawer", "lanDrawer", "ingestDrawer", "auditDrawer", "activityDrawer"].forEach(d => { const e = document.getElementById(d); if (e) e.classList.remove("open"); });
  document.getElementById("backdrop").classList.add("open");
  document.getElementById("aiDrawer").classList.add("open");
}

function openLanDrawer() {
  ["detailDrawer", "aiDrawer", "ingestDrawer", "auditDrawer", "activityDrawer"].forEach(d => { const e = document.getElementById(d); if (e) e.classList.remove("open"); });
  document.getElementById("backdrop").classList.add("open");
  document.getElementById("lanDrawer").classList.add("open");
}

function closeDrawers() {
  SELECTED_ID = null;
  if (typeof MM3D !== "undefined") MM3D.selectedRecId = null;
  document.getElementById("backdrop").classList.remove("open");
  ["detailDrawer", "aiDrawer", "lanDrawer", "ingestDrawer", "auditDrawer", "activityDrawer"].forEach(d => { const e = document.getElementById(d); if (e) e.classList.remove("open"); });
  renderTable();
}

function openLightbox(id) {
  const r = ALL_RECORDS.find(x => x.id === id);
  if (!r) return;
  document.getElementById("lightboxImg").src = `/api/preview?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}`;
  document.getElementById("lightboxCap").textContent = `${r.filename} · ${r.dim4_doctype} · 按 Esc 或点击背景关闭`;
  document.getElementById("lightboxModal").classList.add("open");
}

function closeLightbox() {
  document.getElementById("lightboxModal").classList.remove("open");
  document.getElementById("lightboxImg").src = "";
}

async function saveEdit() {
  const ep = document.getElementById("editProject");
  const es = document.getElementById("editStage");
  const ey = document.getElementById("editYear");
  const emc = document.getElementById("editMediaCat");
  const payload = {
    id: Number(document.getElementById("editId").value),
    suggested_name: document.getElementById("editSugName").value.trim(),
    dim5_year: ey ? ey.value.trim() : undefined,
    media_category: emc ? emc.value : undefined,
    project_name: ep ? ep.value.trim() : undefined,
    stage: es ? es.value.trim() : undefined,
    dim1_entity: document.getElementById("editEntity").value,
    dim2_business: document.getElementById("editBusiness").value.trim(),
    dim3_dept: document.getElementById("editDept").value.trim(),
    dim7_quality: document.getElementById("editQuality").value,
    dim6_tags_str: document.getElementById("editTags").value,
  };
  try {
    const data = await apiPost("/api/update-record", payload);
    if (data.ok) {
      ALL_RECORDS = data.records;
      updateCounts(data.summary);
      if (typeof loadMindMapFromServer === "function") loadMindMapFromServer();
      closeDrawers();
      notify("已保存并锁定为人工审定标签");
    } else {
      notify("保存失败：" + (data.error || "未知原因"), 9000, "error");
    }
  } catch (e) {
    notify("保存失败：" + (e.message || e), 9000, "error");
  }
}

async function exportExcelAndMd() {
  notify("正在生成 Excel 总表与 AI 可读索引...", 30000);
  try {
    const data = await apiPost("/api/export-excel");
    if (!data.ok) return notify("导出失败：" + (data.error || "未知原因"), 10000, "error");
    setStepper(3);
    notify(`已导出 Excel 总表与 AI 路由表至 output_exports 目录`, 5200);
  } catch (e) {
    notify("导出失败：" + (e.message || e), 10000, "error");
  }
}

async function archiveSafeCopy() {
  notify("正在按标准目录安全复制归档...", 60000);
  try {
    const data = await apiPost("/api/archive", { skip_junk: true });
    if (!data.ok) return notify("归档失败：" + (data.error || "未知原因"), 10000, "error");
    setStepper(3);
    const rp = data.report;
    notify(`归档完成：入库 ${rp.copied_count} 份 · 隔离财务红线 ${rp.blocked_l4_count} 份 · 跳过废稿 ${rp.skipped_junk_count} 份`, 5600);
  } catch (e) {
    notify("归档失败：" + (e.message || e), 10000, "error");
  }
}

async function runAiEnhance() {
  const api_url = document.getElementById("apiUrl").value.trim();
  const api_key = document.getElementById("apiKey").value.trim();
  const model_name = document.getElementById("modelName").value.trim();
  if (!api_key) return notify("请先填入有效的 API Key", 6000, "warn");
  closeDrawers();
  notify("正在调用大模型补充摘要（高敏与财务文件自动跳过）...", 60000);
  try {
    const data = await apiPost("/api/ai-enhance", { api_url, api_key, model_name });
    if (!data.ok) return notify("调用失败：" + (data.error || "未知原因"), 12000, "error");
    ALL_RECORDS = data.records;
    renderTable();
    notify(`已完成 ${data.enhanced} 份文档的语义补标`);
  } catch (e) {
    notify("调用失败：" + (e.message || e), 12000, "error");
  }
}

function onLanProtoChange() {
  const proto = document.getElementById("lanProto").value;
  const portEl = document.getElementById("lanPort");
  const labelEl = document.getElementById("lanShareLabel");
  const shareEl = document.getElementById("lanShare");
  if (proto === "smb") {
    portEl.value = "445";
    labelEl.textContent = "共享知识库目录名 / 路径";
    shareEl.placeholder = "如 ZSA_KB\\国际学校项目库";
  } else if (proto === "webdav") {
    portEl.value = "5005";
    labelEl.textContent = "WebDAV 路径";
    shareEl.placeholder = "如 /kb_archive 或 /remote.php/dav/files/admin";
  } else {
    portEl.value = "8000";
    labelEl.textContent = "知识库 API 路径";
    shareEl.placeholder = "如 /api/v1/datasets";
  }
}

function collectLanForm() {
  return {
    protocol: document.getElementById("lanProto").value,
    host: document.getElementById("lanHost").value.trim(),
    port: document.getElementById("lanPort").value.trim(),
    share_path: document.getElementById("lanShare").value.trim(),
    username: document.getElementById("lanUser").value.trim(),
    password: document.getElementById("lanPass").value,
  };
}

function syncLanBadge(cfg) {
  if (!cfg) return;
  if (cfg.protocol) document.getElementById("lanProto").value = cfg.protocol;
  if (cfg.host) document.getElementById("lanHost").value = cfg.host;
  if (cfg.port) document.getElementById("lanPort").value = cfg.port;
  if (cfg.share_path) document.getElementById("lanShare").value = cfg.share_path;
  if (cfg.username) document.getElementById("lanUser").value = cfg.username;
  if (cfg.has_password) document.getElementById("lanPass").value = "********";
  const dot = document.getElementById("lanStatusDot");
  const txt = document.getElementById("lanStatusText");
  if (cfg.connected && cfg.host) {
    dot.className = "dot dot-safe";
    txt.textContent = `已连接 ${cfg.host}`;
  } else {
    dot.className = "dot dot-amber";
    txt.textContent = cfg.host ? `局域网 ${cfg.host}` : "连接局域网服务器";
  }
}

async function testLanServer() {
  const box = document.getElementById("lanTestResult");
  box.style.display = "block";
  box.textContent = "正在探测局域网端口与认证握手...";
  try {
    const res = await apiPost("/api/lan/test", collectLanForm());
    box.innerHTML = res.ok
      ? `<span style="color:#059669;font-weight:600;">✓ ${escapeHtml(res.message || "连通正常")}</span>`
      : `<span style="color:#dc2626;font-weight:600;">✕ ${escapeHtml(res.error || "连接失败")}</span>`;
  } catch (e) {
    box.innerHTML = `<span style="color:#dc2626;font-weight:600;">✕ ${escapeHtml(e.message || "连接失败")}</span>`;
  }
}

async function connectLanServer() {
  notify("正在认证并连接局域网服务器知识库...", 30000);
  try {
    const res = await apiPost("/api/lan/connect", collectLanForm());
    if (!res.ok) return notify("连接服务器失败：" + (res.error || "未知原因"), 12000, "error");
    syncLanBadge(res.config);
    closeDrawers();
    if (res.records && res.records.length) {
      ALL_RECORDS = res.records;
      CURRENT_TAB = "ALL";
      syncTabUI();
      updateCounts(res.summary);
      showWorkspace(res.folder, res.summary);
      renderTable();
    }
    notify(res.message || "服务器知识库连接成功", 5200);
  } catch (e) {
    notify("连接服务器失败：" + (e.message || e), 12000, "error");
  }
}

window.addEventListener("keydown", e => {
  const typing = ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName);
  if (e.key === "Escape") { closeLightbox(); closeDrawers(); return; }
  // Ctrl+K / Cmd+K 或 / ：任意界面一键切到 Finder 秒搜框
  if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (e.key === "/" && !typing)) {
    e.preventDefault();
    if (VIEW_MODE !== "GRID") setViewMode("GRID");
    setTimeout(() => { const s = document.getElementById("kwFilter"); if (s) s.focus(); }, 60);
    return;
  }
  if (typing) return;
  // macOS Quick Look：在图库按空格键即刻放大/关闭选中文件
  if (e.code === "Space" && VIEW_MODE === "GRID" && typeof FINDER_SELECTED_ID !== "undefined" && FINDER_SELECTED_ID) {
    e.preventDefault();
    const lb = document.getElementById("lightboxModal");
    if (lb && lb.classList.contains("open")) closeLightbox();
    else openLightbox(FINDER_SELECTED_ID);
    return;
  }
  // 左右方向键无缝翻阅上/下一份文件（支持画廊视图与灯箱预览）
  if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && VIEW_MODE === "GRID" && typeof GALLERY_ITEMS !== "undefined" && GALLERY_ITEMS.length) {
    const idx = GALLERY_ITEMS.findIndex(x => x.id === FINDER_SELECTED_ID);
    const nextIdx = idx < 0 ? 0 : (idx + (e.key === "ArrowRight" ? 1 : -1) + GALLERY_ITEMS.length) % GALLERY_ITEMS.length;
    const nextItem = GALLERY_ITEMS[nextIdx];
    if (nextItem) {
      selectFinderItem(nextItem.id, false);
      const lb = document.getElementById("lightboxModal");
      if (lb && lb.classList.contains("open") && nextItem.has_thumb) openLightbox(nextItem.id);
    }
  }
});

function openBrandMG(mode = "splash") {
  const ov = document.getElementById("brandMgOverlay");
  const fr = document.getElementById("brandMgFrame");
  if (!ov || !fr) return;
  window.__MG_ACTIVE = true;
  clearTimeout(window.__MG_FAILSAFE);
  fr.src = mode === "splash" ? "brand_mg.html?mode=splash" : "brand_mg.html?mode=cinema";
  ov.classList.add("open");
  ov.setAttribute("aria-hidden", "false");
  if (mode === "splash") {
    window.__MG_FAILSAFE = setTimeout(() => {
      if (ov.classList.contains("open")) closeBrandMG();
    }, 3100);
  }
}

function closeBrandMG() {
  const ov = document.getElementById("brandMgOverlay");
  const fr = document.getElementById("brandMgFrame");
  window.__MG_ACTIVE = false;
  clearTimeout(window.__MG_FAILSAFE);
  if (!ov) return;
  ov.classList.remove("open");
  ov.setAttribute("aria-hidden", "true");
  setTimeout(() => { if (fr && !ov.classList.contains("open")) fr.src = "about:blank"; }, 650);
}

window.addEventListener("DOMContentLoaded", async () => {
  if (typeof applySavedGlassTheme === "function") applySavedGlassTheme();
  if (typeof initLiquidGlassInteractions === "function") initLiquidGlassInteractions();
  // 每次冷启动自动播放 4.5 秒三品牌开机 MG 动画（同会话刷新不重复打扰，点左上角 LOGO 可随时重播）
  try {
    if (!sessionStorage.getItem("zsa_boot_mg_played")) {
      sessionStorage.setItem("zsa_boot_mg_played", "1");
      openBrandMG("splash");
    }
  } catch (e) {}
  const ok = await checkServer();
  if (ok) await refreshState();
  else setStepper(1);
  if (typeof syncAllSlidePills === "function") requestAnimationFrame(syncAllSlidePills);
  // 后台被关掉时，最多 15 秒内会在顶部亮出断线横幅，而不是让人以为按钮坏了
  setInterval(checkServer, 15000);
});
