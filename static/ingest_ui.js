// ZSA SPACE · Employee Zero-Folder Drop-to-Auto-Tag & Server Ingest Controller
let INGEST_ITEMS = [];
let SERVER_KB_ROOT = "";

function syncServerKbRoot(root) {
  if (!root) return;
  SERVER_KB_ROOT = root;
  const el = document.getElementById("ingestServerRoot");
  if (el) el.value = root;
}

function openIngestDrawer() {
  ["detailDrawer", "aiDrawer", "lanDrawer", "auditDrawer", "activityDrawer"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  });
  document.getElementById("backdrop").classList.add("open");
  document.getElementById("ingestDrawer").classList.add("open");
  if (SERVER_KB_ROOT) syncServerKbRoot(SERVER_KB_ROOT);
  renderIngestPreviewList();
}

async function pickServerKbRoot() {
  try {
    const res = await apiPost("/api/pick-folder");
    if (res.ok && res.folder) {
      const saved = await apiPost("/api/kb/config", { server_kb_root: res.folder });
      if (saved.ok) {
        syncServerKbRoot(saved.server_kb_root);
        notify("主库路径已更新", 2600);
      }
    }
  } catch (e) {
    notify("选择主库目录失败：" + (e.message || e), 7000, "error");
  }
}

async function ingestPickFiles() {
  try {
    const res = await apiPost("/api/pick-files");
    if (res.ok && res.files && res.files.length) {
      await runIngestPreview({ paths: res.files });
    }
  } catch (e) {
    notify("选择文件失败：" + (e.message || e), 7000, "error");
  }
}

async function ingestPickFolder() {
  try {
    const res = await apiPost("/api/pick-folder");
    if (res.ok && res.folder) {
      await runIngestPreview({ paths: [res.folder] });
    }
  } catch (e) {
    notify("选择文件夹失败：" + (e.message || e), 7000, "error");
  }
}

function _readFileB64(file) {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve({ name: file.name, data_b64: fr.result });
    fr.onerror = reject;
    fr.readAsDataURL(file);
  });
}

async function handleIngestDrop(ev) {
  ev.preventDefault();
  const dz = document.getElementById("ingestDropZone");
  if (dz) dz.classList.remove("drag-over");
  const files = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
  if (!files.length) return;
  const tooBig = files.filter(f => f.size > 80 * 1024 * 1024);
  if (tooBig.length) {
    notify("超过 80MB 大文件请点「选文件/选文件夹」直传", 5000, "warn");
  }
  const valid = files.filter(f => f.size <= 80 * 1024 * 1024).slice(0, 30);
  if (!valid.length) return;
  try {
    const uploads = await Promise.all(valid.map(_readFileB64));
    await runIngestPreview({ uploads });
  } catch (e) {
    notify("读取拖入文件失败：" + (e.message || e), 7000, "error");
  }
}

async function runIngestPreview(payload) {
  const btn = document.getElementById("btnIngestCommit");
  if (btn) btn.disabled = true;
  try {
    const res = await apiPost("/api/ingest/preview", payload);
    if (!res.ok) return notify(res.error || "预打标失败", 7000, "error");
    if (res.server_kb_root) syncServerKbRoot(res.server_kb_root);
    const existing = new Set(INGEST_ITEMS.map(x => x.abs_path));
    (res.items || []).forEach(it => { if (!existing.has(it.abs_path)) INGEST_ITEMS.push(it); });
    renderIngestPreviewList();
  } catch (e) {
    notify("自动打标失败：" + (e.message || e), 8000, "error");
  } finally {
    if (btn) btn.disabled = INGEST_ITEMS.length === 0;
  }
}

function updateIngestField(idx, field, val) {
  if (!INGEST_ITEMS[idx]) return;
  INGEST_ITEMS[idx][field] = val.trim();
  const it = INGEST_ITEMS[idx];
  it.audit_status = "verified";
  it.audit_reasons = [];
  if (!String(it.dim8_security || "").includes("L4")) {
    const seg = s => String(s || "未分类").replace(/[<>:"/\\|?*]+/g, "_");
    it.auto_server_rel_dir = `${seg(it.target_dir)}/${seg(it.dim5_year)}/${seg(it.project_name)}/${seg(it.media_category || it.dim4_doctype)}`;
  }
  const pathEl = document.getElementById(`ingestPath_${idx}`);
  if (pathEl) pathEl.innerHTML = `→ <b>${escapeHtml(it.auto_server_rel_dir)}</b> / ${escapeHtml(it.suggested_name)}`;
}

function removeIngestItem(idx) {
  INGEST_ITEMS.splice(idx, 1);
  renderIngestPreviewList();
}

function renderIngestPreviewList() {
  const list = document.getElementById("ingestPreviewList");
  const btn = document.getElementById("btnIngestCommit");
  if (!list) return;
  const safeList = INGEST_ITEMS.filter(x => !String(x.dim8_security || "").includes("L4"));
  const safeCnt = safeList.length;
  const reviewCnt = safeList.filter(x => x.audit_status === "review" || x.needs_confirm).length;
  if (btn) {
    btn.disabled = safeCnt === 0;
    btn.textContent = reviewCnt
      ? `核对并入库 (${safeCnt} · 含${reviewCnt}项待审)`
      : (safeCnt ? `确认审定并入库 (${safeCnt})` : "入库并同步");
  }
  if (!INGEST_ITEMS.length) { list.innerHTML = ""; return; }
  const cats = ["VI平面", "3D空间", "视频成片", "策划PPT", "CAD图纸", "标书造价", "实景图库", "文档合同"];
  list.innerHTML = INGEST_ITEMS.map((it, idx) => {
    const isL4 = String(it.dim8_security || "").includes("L4");
    const isRev = !isL4 && (it.audit_status === "review" || it.needs_confirm);
    const catOpts = cats.map(c => `<option value="${c}" ${it.media_category === c ? "selected" : ""}>${c}</option>`).join("");
    const rsText = (it.audit_reasons || []).join(" · ");
    return `<div class="ingest-card ${isL4 ? "is-blocked" : (isRev ? "is-review" : "")}">
      <div class="ingest-top">
        <span class="ingest-name" title="${escapeHtml(it.filename)}">${escapeHtml(it.filename)}</span>
        <button class="ingest-rm" onclick="removeIngestItem(${idx})" title="移除">✕</button>
      </div>
      ${isRev ? `<div class="audit-meta-row" style="margin:4px 0 6px;"><span class="audit-reason-pill">⚠ 入库质检提醒：${escapeHtml(rsText || "请核对年份/项目/类别")}</span></div>` : ""}
      <div class="ingest-chips">
        <input class="ingest-yr-input" value="${escapeHtml(it.dim5_year || "")}"
          title="年份（来源：${escapeHtml(it.year_source || "自动")}）" onchange="updateIngestField(${idx}, 'dim5_year', this.value)" />
        <input class="ingest-proj-input" value="${escapeHtml(it.project_name || "待归属项目")}"
          title="项目名称（可直接修改）" onchange="updateIngestField(${idx}, 'project_name', this.value)" />
        <select class="ingest-yr-input" style="width:86px;" onchange="updateIngestField(${idx}, 'media_category', this.value)">${catOpts}</select>
        <span class="pill">${escapeHtml(it.dim1_entity)}</span>
      </div>
      <div class="ingest-path" id="ingestPath_${idx}">
        ${isL4 ? "🔴 财务红线已自动拦截 · 禁止写入共享服务器"
               : `→ <b>${escapeHtml(it.auto_server_rel_dir || it.target_dir)}</b> / ${escapeHtml(it.suggested_name)}`}
      </div>
    </div>`;
  }).join("");
}

async function commitIngest() {
  if (!INGEST_ITEMS.length) return;
  const rootEl = document.getElementById("ingestServerRoot");
  const root = rootEl ? rootEl.value.trim() : SERVER_KB_ROOT;
  const btn = document.getElementById("btnIngestCommit");
  if (btn) { btn.disabled = true; btn.innerHTML = `<span class="spin-ring"></span> 入库中`; }
  try {
    const res = await apiPost("/api/ingest/commit", { items: INGEST_ITEMS, server_kb_root: root });
    if (!res.ok) return notify("入库失败：" + (res.error || ""), 8000, "error");
    INGEST_ITEMS = [];
    syncServerKbRoot(res.server_kb_root);
    ALL_RECORDS = res.records || [];
    updateCounts(res.summary);
    showWorkspace(res.folder || res.server_kb_root, res.summary);
    renderTable();
    closeDrawers();
    const l4Note = res.blocked_l4_count ? ` · 拦截L4 ${res.blocked_l4_count}份` : "";
    notify(`已自动归档并同步 · ${res.ingested_count} 份${l4Note}`, 4200);
  } catch (e) {
    notify("入库失败：" + (e.message || e), 9000, "error");
  } finally {
    renderIngestPreviewList();
  }
}
