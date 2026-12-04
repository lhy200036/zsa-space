// ZSA SPACE · 企业级操作留痕与设备溯源审计抽屉控制器
let ACT_ACTION = "ALL";
let ACT_DEVICE = "ALL";
let ACT_QUERY = "";
let ACT_TIMER = null;

function openActivityDrawer() {
  if (typeof closeMoreMenu === "function") closeMoreMenu();
  ["detailDrawer", "aiDrawer", "lanDrawer", "ingestDrawer"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  });
  document.getElementById("backdrop").classList.add("open");
  const dr = document.getElementById("auditDrawer");
  if (dr) dr.classList.add("open");
  if (typeof switchGovTab === "function") switchGovTab("activity");
  else loadActivityLogs();
}

async function loadActivityLogs() {
  const list = document.getElementById("activityTimeline");
  if (list && !list.innerHTML) list.innerHTML = `<div class="audit-empty">正在读取操作留痕…</div>`;
  try {
    const qs = new URLSearchParams({ action: ACT_ACTION, device: ACT_DEVICE, q: ACT_QUERY, limit: "80" });
    const res = await fetch(`/api/activity/logs?${qs.toString()}`).then(r => r.json());
    if (!res.ok) return notify(res.error || "加载留痕失败", 6000, "error");
    _renderActivityDevice(res.current_device || {});
    _renderActivityStats(res.stats || {});
    _renderActivityDevicesFilter(res.devices || []);
    _renderActivityItems(res.items || []);
  } catch (e) {
    notify("读取操作留痕失败：" + (e.message || e), 7000, "error");
  }
}

function _renderActivityDevice(dev) {
  const info = document.getElementById("actLocalDevInfo");
  const inp = document.getElementById("actAliasInput");
  if (info) {
    info.innerHTML = `本机标识：<b>${escapeHtml(dev.device_name || "")}</b> · ${escapeHtml(dev.os_user || "")} · <code>${escapeHtml(dev.lan_ip || "")}</code>`;
  }
  if (inp && document.activeElement !== inp) inp.value = dev.alias || "";
}

function _renderActivityStats(st) {
  const el = document.getElementById("actStatsRow");
  if (!el) return;
  el.innerHTML = `
    <div class="act-stat-box"><div class="act-stat-v">${st.total_logs || 0}</div><div class="act-stat-k">总操作留痕</div></div>
    <div class="act-stat-box"><div class="act-stat-v">${st.ingested_files || 0}</div><div class="act-stat-k">累计投入文件</div></div>
    <div class="act-stat-box"><div class="act-stat-v">${st.device_count || 0}</div><div class="act-stat-k">参与设备数</div></div>`;
}

function _renderActivityDevicesFilter(devs) {
  const sel = document.getElementById("actDeviceSelect");
  if (!sel) return;
  const opts = [`<option value="ALL">全部设备</option>`].concat(
    devs.map(d => `<option value="${escapeHtml(d.name)}" ${ACT_DEVICE === d.name ? "selected" : ""}>${escapeHtml(d.name)} (${d.count})</option>`)
  );
  sel.innerHTML = opts.join("");
}

function _renderActivityItems(items) {
  const list = document.getElementById("activityTimeline");
  if (!list) return;
  if (!items.length) {
    list.innerHTML = `<div class="audit-empty">暂无符合条件的操作留痕记录</div>`;
    return;
  }
  list.innerHTML = items.map(it => {
    const dets = Array.isArray(it.details) ? it.details.filter(d => d && (d.filename || d.dim5_year || d.project_name)) : [];
    const detHtml = dets.length ? `<div class="act-details">${dets.slice(0, 5).map(d =>
      d.filename
        ? `<div class="act-det-row">📄 ${escapeHtml(d.filename)} → <b>${escapeHtml(d.year || "")} · ${escapeHtml(d.project || "")} · ${escapeHtml(d.category || "")}</b></div>`
        : `<div class="act-det-row">✓ 设定：年份=${escapeHtml(d.dim5_year || "-")} · 项目=${escapeHtml(d.project_name || "-")} · 类别=${escapeHtml(d.media_category || "-")}</div>`
    ).join("")}${dets.length > 5 ? `<div class="act-det-row">… 等共 ${dets.length} 条明细</div>` : ""}</div>` : "";
    return `<div class="act-item">
      <div class="act-top">
        <span class="act-tag t-${escapeHtml(it.action)}">${escapeHtml(it.action_label)}</span>
        <span class="act-time">${escapeHtml(it.created_at)}</span>
      </div>
      <div class="act-sum">${escapeHtml(it.summary)}</div>
      <div class="act-who">
        <span class="act-chip">💻 ${escapeHtml(it.device_name)}</span>
        <span class="act-chip">👤 ${escapeHtml(it.os_user)}</span>
        <span class="act-chip">🌐 ${escapeHtml(it.client_ip)}</span>
        <span class="act-chip">${escapeHtml(it.source_channel)}</span>
      </div>
      ${detHtml}
    </div>`;
  }).join("");
}

function setActivityAction(act) {
  ACT_ACTION = act;
  document.querySelectorAll(".act-tab-btn").forEach(b => b.classList.toggle("active", b.dataset.act === act));
  loadActivityLogs();
}

function onActivitySearch(val) {
  ACT_QUERY = val || "";
  clearTimeout(ACT_TIMER);
  ACT_TIMER = setTimeout(loadActivityLogs, 180);
}

async function saveDeviceAlias() {
  const inp = document.getElementById("actAliasInput");
  if (!inp) return;
  try {
    const res = await apiPost("/api/activity/device-alias", { alias: inp.value.trim() });
    if (res.ok) {
      _renderActivityDevice(res.device);
      notify(`本机工位名称已设为「${res.device.device_name}」`, 2800);
    }
  } catch (e) {
    notify("保存设备别名失败：" + (e.message || e), 6000, "error");
  }
}

function exportActivityCsv() {
  window.location.href = "/api/activity/export-csv";
}
