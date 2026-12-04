// ZSA SPACE · 标签零误标审查台控制器（按目录聚合批量核对 + 审定锁定 + 一键重校时间）
let AUDIT_MODE = "all";
let AUDIT_GROUPS = [];
const AUDIT_CATS = ["VI平面", "3D空间", "视频成片", "策划PPT", "CAD图纸", "标书造价", "实景图库", "文档合同"];
const AUDIT_ENTS = ["中盛建筑", "维创文化", "海芯科技", "集团通用", "未定主体(待确认)"];

function updateAuditBadge(summary) {
  const b = document.getElementById("auditBadge");
  if (!b || !summary) return;
  const n = Number(summary.review_count || 0);
  if (n > 0) {
    b.textContent = n > 999 ? "999+" : String(n);
    b.classList.remove("is-clean");
  } else {
    b.textContent = "✓";
    b.classList.add("is-clean");
  }
}

function switchGovTab(tab) {
  const isAct = tab === "activity";
  const tA = document.getElementById("govTabAudit");
  const tB = document.getElementById("govTabActivity");
  const pA = document.getElementById("govPaneAudit");
  const pB = document.getElementById("govPaneActivity");
  const bRec = document.getElementById("btnRecalibrate");
  const bCsv = document.getElementById("btnExportCsv");
  const hint = document.getElementById("govFootHint");
  if (tA) tA.classList.toggle("active", !isAct);
  if (tB) tB.classList.toggle("active", isAct);
  if (pA) pA.style.display = isAct ? "none" : "flex";
  if (pB) pB.style.display = isAct ? "flex" : "none";
  if (bRec) bRec.style.display = isAct ? "none" : "";
  if (bCsv) bCsv.style.display = isAct ? "" : "none";
  if (hint) hint.textContent = isAct ? "记录所有入库、审定、扫描与归档的设备、账号与时间" : "已审定锁定的标签，后续重扫绝不覆盖";
  if (isAct && typeof loadActivityLogs === "function") loadActivityLogs();
  else if (!isAct) loadAuditQueue(AUDIT_MODE);
}

function openAuditDrawer(mode = "all") {
  if (typeof closeMoreMenu === "function") closeMoreMenu();
  ["detailDrawer", "aiDrawer", "lanDrawer", "ingestDrawer"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  });
  document.getElementById("backdrop").classList.add("open");
  const dr = document.getElementById("auditDrawer");
  if (dr) dr.classList.add("open");
  AUDIT_MODE = mode;
  switchGovTab("audit");
}

async function loadAuditQueue(mode = AUDIT_MODE) {
  AUDIT_MODE = mode;
  const list = document.getElementById("auditGroupList");
  if (list) list.innerHTML = `<div class="audit-empty">正在读取待审查目录…</div>`;
  try {
    const res = await fetch(`/api/audit/queue?mode=${encodeURIComponent(mode)}&limit=50`).then(r => r.json());
    if (!res.ok) return notify(res.error || "加载审查队列失败", 6000, "error");
    AUDIT_GROUPS = res.groups || [];
    _renderAuditTabs(res.counts || {});
    _renderAuditList();
  } catch (e) {
    notify("读取标签审查台失败：" + (e.message || e), 7000, "error");
  }
}

function _renderAuditTabs(c) {
  const wrap = document.getElementById("auditTabs");
  if (!wrap) return;
  const defs = [
    ["all", `全部待审 (${c.review_total || 0})`],
    ["date", `时间存疑 (${c.date_issue || 0})`],
    ["mtime", `仅磁盘时间 (${c.mtime_only || 0})`],
    ["category", `类别待确认 (${c.category_low || 0})`],
    ["verified", `已审定锁定 (${c.verified_total || 0})`],
  ];
  wrap.innerHTML = defs.map(([k, lbl]) =>
    `<button class="audit-tab ${AUDIT_MODE === k ? "active" : ""}" onclick="loadAuditQueue('${k}')">${lbl}</button>`
  ).join("");
}

function _renderAuditList() {
  const list = document.getElementById("auditGroupList");
  if (!list) return;
  if (!AUDIT_GROUPS.length) {
    list.innerHTML = `<div class="audit-empty">✓ 当前筛选项下全部标签已通过审查</div>`;
    return;
  }
  list.innerHTML = AUDIT_GROUPS.map((g, idx) => {
    const catOpts = AUDIT_CATS.map(c => `<option value="${c}" ${g.current_category === c ? "selected" : ""}>${c}</option>`).join("");
    const entOpts = AUDIT_ENTS.map(e => `<option value="${e}" ${g.current_entity === e ? "selected" : ""}>${e.replace("(待确认)", "")}</option>`).join("");
    const rsHtml = (g.reasons || []).map(r => `<span class="audit-reason-pill">${escapeHtml(r)}</span>`).join("");
    const isVer = g.audit_status === "verified";
    return `<div class="audit-card" id="auditCard_${idx}">
      <div class="audit-card-head">
        <div class="audit-folder" title="${escapeHtml(g.folder_key)}">📁 ${escapeHtml(g.folder_key)}</div>
        <span class="audit-cnt">${g.count} 份</span>
      </div>
      <div class="audit-meta-row">
        <span class="audit-src-pill">时间依据：${escapeHtml(g.year_source || "未知")}</span>
        ${rsHtml || (isVer ? `<span class="audit-src-pill" style="color:#6ee7b7;">✓ 已审定锁定</span>` : "")}
      </div>
      <div class="audit-samples" title="${escapeHtml((g.sample_names || []).join(" · "))}">样本：${escapeHtml((g.sample_names || []).join(" · "))}</div>
      <div class="audit-edit-grid">
        <input class="audit-in" id="auYr_${idx}" value="${escapeHtml(g.current_year || "")}" placeholder="年份" title="真实年份（如 2025）" />
        <input class="audit-in" id="auPrj_${idx}" value="${escapeHtml(g.current_project || "")}" placeholder="项目名称" title="所属项目名称" />
        <select class="audit-sel" id="auCat_${idx}" title="专业类别">${catOpts}</select>
        <select class="audit-sel" id="auEnt_${idx}" title="公司主体">${entOpts}</select>
      </div>
      <div class="audit-card-foot">
        <button class="btn btn-ghost" style="height:28px;font-size:11.5px;padding:0 8px;" onclick="inspectAuditFolder(${idx})">看图核对</button>
        <button class="btn btn-primary" style="height:28px;font-size:11.5px;padding:0 12px;" onclick="verifyAuditGroup(${idx})">${isVer ? "更新锁定" : "✓ 批量审定并锁定"}</button>
      </div>
    </div>`;
  }).join("");
}

async function verifyAuditGroup(idx) {
  const g = AUDIT_GROUPS[idx];
  if (!g) return;
  const yr = (document.getElementById(`auYr_${idx}`)?.value || "").trim();
  if (yr && yr !== "待核实" && !/^20\d{2}$/.test(yr)) {
    return notify("年份请填写 4 位真实年份（例如 2024 或 2025）", 5000, "warn");
  }
  const updates = {
    dim5_year: yr,
    project_name: (document.getElementById(`auPrj_${idx}`)?.value || "").trim(),
    media_category: document.getElementById(`auCat_${idx}`)?.value || "",
    dim1_entity: document.getElementById(`auEnt_${idx}`)?.value || "",
  };
  try {
    const res = await apiPost("/api/audit/verify", { folder_key: g.folder_key, updates });
    if (!res.ok) return notify(res.error || "审定失败", 6000, "error");
    if (res.summary) { updateCounts(res.summary); updateAuditBadge(res.summary); }
    if (typeof loadMindMapFromServer === "function") loadMindMapFromServer();
    if (VIEW_MODE === "GRID" && typeof fetchGalleryPage === "function") fetchGalleryPage(1);
    notify(`已审定并锁定 ${res.updated_count} 份文件（后续重扫不再覆盖）`, 3200);
    loadAuditQueue(AUDIT_MODE);
  } catch (e) {
    notify("批量审定失败：" + (e.message || e), 7000, "error");
  }
}

function inspectAuditFolder(idx) {
  const g = AUDIT_GROUPS[idx];
  if (!g) return;
  closeDrawers();
  if (typeof resetGalleryFilters === "function") resetGalleryFilters(true);
  if (typeof GALLERY_FILTER !== "undefined") {
    if (g.current_project && g.current_project !== "待归属项目") GALLERY_FILTER.project = g.current_project;
    else if (g.current_year) GALLERY_FILTER.year = g.current_year;
  }
  FOCUSED_TITLE = `审查核对 · ${g.folder_key}`;
  setViewMode("GRID");
}

async function runFullRecalibrate() {
  const btn = document.getElementById("btnRecalibrate");
  if (btn) { btn.disabled = true; btn.textContent = "校准中…"; }
  try {
    const res = await apiPost("/api/audit/recalibrate", {});
    if (!res.ok) return notify(res.error || "重校失败", 6000, "error");
    if (res.summary) { updateCounts(res.summary); updateAuditBadge(res.summary); }
    if (typeof loadMindMapFromServer === "function") loadMindMapFromServer();
    notify(`全库校准完成：修正时间 ${res.fixed_dates} 份 · 修正项目 ${res.fixed_projects} 份 · 清理系统/贴图垃圾 ${res.removed_junk} 份`, 5500);
    loadAuditQueue(AUDIT_MODE);
  } catch (e) {
    notify("全库时间校准失败：" + (e.message || e), 7000, "error");
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "↻ 重校时间"; }
  }
}
