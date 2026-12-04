// ZSA SPACE · Apple macOS Finder 3-Mode Renderers (Icons / List / Gallery)
let FINDER_VIEW = "ICONS"; // ICONS | LIST | GALLERY
let FINDER_SELECTED_ID = null;

function setFinderView(mode) {
  FINDER_VIEW = mode;
  document.querySelectorAll(".finder-mode-btn").forEach(b => b.classList.toggle("active", b.dataset.fmode === mode));
  if (typeof paintGalleryDom === "function") {
    const kwEl = document.getElementById("kwFilter");
    paintGalleryDom(kwEl ? kwEl.value.trim() : "");
  }
}

function selectFinderItem(id, openDrawer = false) {
  FINDER_SELECTED_ID = id;
  if (FINDER_VIEW === "GALLERY") {
    const kwEl = document.getElementById("kwFilter");
    paintGalleryDom(kwEl ? kwEl.value.trim() : "");
  } else {
    document.querySelectorAll(".fi-item, .fl-row").forEach(el => {
      el.classList.toggle("selected", Number(el.dataset.recId) === id);
    });
  }
  if (openDrawer) openInspector(id);
}

function _fmtSize(kb) {
  const n = Number(kb || 0);
  if (n >= 1048576) return (n / 1048576).toFixed(2) + " GB";
  if (n >= 1024) return (n / 1024).toFixed(1) + " MB";
  return Math.max(1, Math.round(n)) + " KB";
}

function renderFinderIconsHtml(items) {
  return `<div class="finder-icons-grid">${items.map(r => {
    const ext = (r.ext || "").replace(".", "").toUpperCase().slice(0, 4) || "FILE";
    const isL4 = (r.dim8_security || "").includes("L4");
    const sel = FINDER_SELECTED_ID === r.id ? "selected" : "";
    const thumb = r.has_thumb
      ? `<img src="/api/thumb?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}" loading="lazy" alt="${escapeHtml(r.filename)}" />`
      : `<div class="fi-doc-icon ${isL4 ? "is-danger" : ""}">${escapeHtml(ext)}</div>`;
    return `<div class="fi-item ${sel}" data-rec-id="${r.id}" onclick="selectFinderItem(${r.id}, false)" ondblclick="event.stopPropagation();${r.has_thumb ? `openLightbox(${r.id})` : `quickOpenById(${r.id})`}">
      <div class="fi-thumb">
        ${thumb}
        <div class="fi-hover-acts">
          <button class="g-act-btn" style="width:26px;height:26px;" title="打开原文件" onclick="event.stopPropagation();quickOpenById(${r.id})">${ICON_OPEN}</button>
          <button class="g-act-btn" style="width:26px;height:26px;" title="定位目录" onclick="event.stopPropagation();quickRevealById(${r.id})">${ICON_FIND}</button>
          <button class="g-act-btn" style="width:26px;height:26px;" title="详情校准" onclick="event.stopPropagation();openInspector(${r.id})">i</button>
        </div>
      </div>
      <div class="fi-name" title="${escapeHtml(r.filename)}">${escapeHtml(r.filename)}</div>
      <div class="fi-sub">${escapeHtml(r.dim5_month || r.dim5_year)} · ${escapeHtml(ext)}</div>
    </div>`;
  }).join("")}</div>`;
}

function renderFinderListHtml(items) {
  const rows = items.map(r => {
    const ext = (r.ext || "").replace(".", "").toUpperCase().slice(0, 4) || "FILE";
    const sel = FINDER_SELECTED_ID === r.id ? "selected" : "";
    const col = RAIL_CAT_DOTS[r.media_category] || "#93c5fd";
    const mini = r.has_thumb
      ? `<img src="/api/thumb?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}" loading="lazy" alt="" />`
      : escapeHtml(ext);
    return `<div class="fl-row ${sel}" data-rec-id="${r.id}" onclick="selectFinderItem(${r.id}, false)" ondblclick="event.stopPropagation();${r.has_thumb ? `openLightbox(${r.id})` : `quickOpenById(${r.id})`}">
      <div class="fl-name-cell"><div class="fl-mini-thumb">${mini}</div><span class="fl-ellipsis" title="${escapeHtml(r.filename)}">${escapeHtml(r.filename)}</span></div>
      <div class="fl-ellipsis"><i class="rail-dot" style="background:${col};display:inline-block;margin-right:6px;"></i>${escapeHtml(r.media_category || "")}</div>
      <div class="fl-ellipsis fl-hide-sm">${escapeHtml(r.project_name || "-")}</div>
      <div class="fl-hide-sm">${escapeHtml(r.dim5_month || r.dim5_year)}</div>
      <div>${_fmtSize(r.size_kb)}</div>
      <div class="fl-acts">
        <button class="g-act-btn" style="width:25px;height:25px;" title="打开" onclick="event.stopPropagation();quickOpenById(${r.id})">${ICON_OPEN}</button>
        <button class="g-act-btn" style="width:25px;height:25px;" title="定位" onclick="event.stopPropagation();quickRevealById(${r.id})">${ICON_FIND}</button>
        <button class="g-act-btn" style="width:25px;height:25px;" title="校准" onclick="event.stopPropagation();openInspector(${r.id})">i</button>
      </div>
    </div>`;
  }).join("");
  return `<div class="finder-list-wrap">
    <div class="fl-head"><span>名称</span><span>专业类别</span><span class="fl-hide-sm">所属项目</span><span class="fl-hide-sm">日期</span><span>大小</span><span style="text-align:right;">操作</span></div>
    ${rows}
  </div>`;
}

function renderFinderGalleryHtml(items) {
  const cur = items.find(x => x.id === FINDER_SELECTED_ID) || items[0];
  if (!cur) return "";
  FINDER_SELECTED_ID = cur.id;
  const ext = (cur.ext || "").replace(".", "").toUpperCase().slice(0, 4) || "FILE";
  const previewInner = cur.has_thumb
    ? `<img src="/api/preview?id=${cur.id}&fp=${encodeURIComponent(cur.fingerprint || cur.id)}" alt="${escapeHtml(cur.filename)}" />`
    : `<div class="fi-doc-icon" style="width:92px;height:110px;font-size:16px;">${escapeHtml(ext)}</div>`;
  const strip = items.map(r => {
    const e2 = (r.ext || "").replace(".", "").toUpperCase().slice(0, 4);
    const inner = r.has_thumb
      ? `<img src="/api/thumb?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}" loading="lazy" alt="" />`
      : `<span style="font-family:var(--font-mono);font-size:10px;color:var(--accent-2);">${escapeHtml(e2)}</span>`;
    return `<div class="fg-strip-item ${r.id === cur.id ? "active" : ""}" onclick="selectFinderItem(${r.id}, false)">${inner}</div>`;
  }).join("");
  return `<div class="finder-gallery-shell">
    <div class="fg-stage-grid">
      <div class="fg-preview" onclick="${cur.has_thumb ? `openLightbox(${cur.id})` : `quickOpenById(${cur.id})`}">${previewInner}</div>
      <div class="fg-info">
        <h3>${escapeHtml(cur.filename)}</h3>
        <div class="fg-kv"><span>专业类别</span><span>${escapeHtml(cur.media_category || "-")}</span></div>
        <div class="fg-kv"><span>所属项目</span><span>${escapeHtml(cur.project_name || "-")}</span></div>
        <div class="fg-kv"><span>归属主体</span><span>${escapeHtml(cur.dim1_entity || "-")}</span></div>
        <div class="fg-kv"><span>日期 / 大小</span><span>${escapeHtml(cur.dim5_month || cur.dim5_year)} · ${_fmtSize(cur.size_kb)}</span></div>
        <div class="fg-kv"><span>识别置信度</span><span>${cur.category_confidence || cur.confidence || 85}%</span></div>
        <div style="margin-top:auto;display:flex;flex-direction:column;gap:8px;">
          <div class="bridge-actions">
            <button class="btn btn-primary" onclick="quickOpenById(${cur.id})">↗ 打开</button>
            <button class="btn btn-secondary" onclick="quickRevealById(${cur.id})">⌕ 定位</button>
          </div>
          <button class="btn btn-secondary" style="width:100%;" onclick="openInspector(${cur.id})">校准标签</button>
        </div>
      </div>
    </div>
    <div class="fg-strip">${strip}</div>
  </div>`;
}
