// ZSA SPACE · Full-Database SQLite Multi-Facet Curated Gallery (Category + Year + Project + FTS5)
let GALLERY_FILTER = { category: "", year: "", project: "", entity: "", dept: "", business: "", security: "", smart: "" };
let GALLERY_PAGE = 1;
let GALLERY_ITEMS = [];
let GALLERY_TOTAL = 0;
let GALLERY_FACETS = null;
let GALLERY_SEARCH_TIMER = null;

const ICON_ZOOM = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3M11 8v6M8 11h6"/></svg>`;
const ICON_OPEN = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 3h7v7M10 14 21 3M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5"/></svg>`;
const ICON_FIND = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/></svg>`;
const RAIL_CAT_DOTS = {
  "VI平面": "#f0abfc", "3D空间": "#64d2ff", "视频成片": "#fb923c", "策划PPT": "#a78bfa",
  "CAD图纸": "#5eead4", "标书造价": "#ffd60a", "实景图库": "#93c5fd", "文档合同": "#cbd5e1", "财务红线": "#ff453a",
  "设计部": "#64d2ff", "工程部": "#5eead4", "业务部": "#a78bfa", "自媒体": "#fb923c", "行政部": "#93c5fd", "财务部": "#ff453a",
};

function resetGalleryFilters(silent = false) {
  GALLERY_FILTER = { category: "", year: "", project: "", entity: "", dept: "", business: "", security: "", smart: "" };
  GALLERY_PAGE = 1;
  const kw = document.getElementById("kwFilter");
  if (kw) kw.value = "";
  if (!silent) queryAndRenderGallery(false);
}

function toggleGalleryFacet(key, val) {
  GALLERY_FILTER[key] = (GALLERY_FILTER[key] === val) ? "" : val;
  if (key !== "smart") GALLERY_FILTER.smart = "";
  GALLERY_PAGE = 1;
  queryAndRenderGallery(false);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function onGalleryKeywordInput() {
  clearTimeout(GALLERY_SEARCH_TIMER);
  GALLERY_PAGE = 1;
  GALLERY_SEARCH_TIMER = setTimeout(() => queryAndRenderGallery(false), 160);
}

async function quickOpenById(id) {
  try {
    const r = await apiPost("/api/open-file", { id });
    if (!r.ok) notify(r.error || "无法打开原文件", 4500, "error");
  } catch (e) { notify("打开失败：" + (e.message || e), 5000, "error"); }
}

async function quickRevealById(id) {
  try {
    const r = await apiPost("/api/reveal-file", { id });
    if (!r.ok) notify(r.error || "无法定位原目录", 4500, "error");
  } catch (e) { notify("定位失败：" + (e.message || e), 5000, "error"); }
}

function renderGallerySidebar(facets) {
  const rail = document.getElementById("galleryRail");
  if (!rail || !facets) return;
  const sm = facets.summary || {};
  const cats = facets.categories || [];
  const depts = facets.departments || [];
  const years = (facets.years || []).slice(0, 8);
  const projs = (facets.projects || []).slice(0, 10);
  const f = GALLERY_FILTER;
  const noFilter = !f.category && !f.year && !f.project && !f.entity && !f.dept && !f.business && !f.security && !f.smart;

  const brandStrip = `<div class="rail-brands">
    <button class="rail-brand-btn ${f.entity === "中盛建筑" ? "active" : ""}" onclick="toggleGalleryFacet('entity','中盛建筑')" title="中盛建筑 (ZSA)">
      <img class="logo-white-src" src="assets/logos/zsa.png" alt="ZSA" />
    </button>
    <button class="rail-brand-btn ${f.entity === "维创文化" ? "active" : ""}" onclick="toggleGalleryFacet('entity','维创文化')" title="维创品牌 (Vchoice)">
      <img class="logo-white-src" src="assets/logos/vchoice.png" alt="Vchoice" />
    </button>
    <button class="rail-brand-btn ${f.entity === "海芯科技" ? "active" : ""}" onclick="toggleGalleryFacet('entity','海芯科技')" title="海芯新场景">
      <img class="logo-navy-src" src="assets/logos/haixin.png" alt="海芯新场景" />
    </button>
  </div>`;

  rail.innerHTML = brandStrip
    + `<button class="rail-item ${noFilter ? "active" : ""}" onclick="resetGalleryFilters()">
         <span class="rail-item-l"><i class="rail-dot" style="background:#ffffff"></i><span>全部资料</span></span>
         <span class="rail-cnt">${(sm.total || 0).toLocaleString()}</span>
       </button>`
    + `<div class="rail-sep"></div><div class="rail-section">专业类别</div>`
    + cats.map(c =>
      `<button class="rail-item ${f.category === c.label ? "active" : ""}" onclick="toggleGalleryFacet('category','${escapeHtml(c.label).replace(/'/g, "\\'")}')">
         <span class="rail-item-l"><i class="rail-dot" style="background:${RAIL_CAT_DOTS[c.label] || "#93c5fd"}"></i><span>${escapeHtml(c.label)}</span></span>
         <span class="rail-cnt">${c.count.toLocaleString()}</span>
       </button>`
    ).join("")
    + (depts.length ? `<div class="rail-sep"></div><div class="rail-section">职能部门</div>`
      + depts.map(d =>
        `<button class="rail-item ${f.dept && f.dept.startsWith(d.label) ? "active" : ""}" onclick="toggleGalleryFacet('dept','${escapeHtml(d.label).replace(/'/g, "\\'")}')">
           <span class="rail-item-l"><i class="rail-dot" style="background:${RAIL_CAT_DOTS[d.label] || "#93c5fd"}"></i><span>${escapeHtml(d.label)}</span></span>
           <span class="rail-cnt">${d.count.toLocaleString()}</span>
         </button>`
      ).join("") : "")
    + (years.length ? `<div class="rail-sep"></div><div class="rail-section">年份</div>`
      + years.map(y =>
        `<button class="rail-item ${f.year === y.label ? "active" : ""}" onclick="toggleGalleryFacet('year','${escapeHtml(y.label)}')">
           <span class="rail-item-l"><i class="rail-dot" style="background:#64d2ff"></i><span>${escapeHtml(y.label)} 年</span></span>
           <span class="rail-cnt">${y.count.toLocaleString()}</span>
         </button>`
      ).join("") : "")
    + (projs.length ? `<div class="rail-sep"></div><div class="rail-section">项目</div>`
      + projs.map(p =>
        `<button class="rail-item ${f.project === p.label ? "active" : ""}" onclick="toggleGalleryFacet('project','${escapeHtml(p.label).replace(/'/g, "\\'")}')">
           <span class="rail-item-l"><i class="rail-dot" style="background:#a78bfa"></i><span title="${escapeHtml(p.label)}">${escapeHtml(p.label)}</span></span>
           <span class="rail-cnt">${p.count.toLocaleString()}</span>
         </button>`
      ).join("") : "");
}

function renderMediaCardHtml(r, idx) {
  const ext = (r.ext || "").replace(".", "").toUpperCase().slice(0, 4) || "FILE";
  const cat = r.media_category || "文档合同";
  const thumbUrl = `/api/thumb?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}`;
  return `<div class="g-card" style="--i:${idx}" onclick="openInspector(${r.id})" ondblclick="event.stopPropagation();openLightbox(${r.id})">
    <div class="g-cover">
      <span class="g-ext-tag">${escapeHtml(ext)}</span>
      <img src="${thumbUrl}" loading="lazy" alt="${escapeHtml(r.filename)}" />
      <div class="g-actions">
        <button class="g-act-btn" title="放大预览" onclick="event.stopPropagation();openLightbox(${r.id})">${ICON_ZOOM}</button>
        <button class="g-act-btn" title="打开原文件" onclick="event.stopPropagation();quickOpenById(${r.id})">${ICON_OPEN}</button>
        <button class="g-act-btn" title="定位原目录" onclick="event.stopPropagation();quickRevealById(${r.id})">${ICON_FIND}</button>
      </div>
    </div>
    <div class="g-body">
      <div class="g-title" title="${escapeHtml(r.filename)}">${escapeHtml(r.filename)}</div>
      <div class="g-meta"><span>${escapeHtml(r.dim5_month || r.dim5_year)}</span><span>·</span><span>${escapeHtml(r.project_name || r.dim1_entity)}</span></div>
      <div class="g-tags"><span class="pill">${escapeHtml(cat)}</span><span class="pill">${escapeHtml(r.dim1_entity)}</span></div>
    </div>
  </div>`;
}

function renderCompactRowHtml(r) {
  const ext = (r.ext || "").replace(".", "").toUpperCase().slice(0, 4) || "FILE";
  const isL4 = r.dim8_security && r.dim8_security.includes("L4");
  return `<div class="f-row" onclick="openInspector(${r.id})">
    <div class="f-badge ${isL4 ? "is-danger" : ""}">${escapeHtml(ext)}</div>
    <div class="f-info">
      <div class="f-name" title="${escapeHtml(r.filename)}">${escapeHtml(r.filename)}</div>
      <div class="f-sub">${escapeHtml(r.media_category || "")} · ${escapeHtml(r.project_name || r.dim1_entity)} · ${escapeHtml(r.dim5_month || r.dim5_year)} · ${r.size_kb} KB</div>
    </div>
    <button class="g-act-btn" style="width:28px;height:28px;" title="定位原目录" onclick="event.stopPropagation();quickRevealById(${r.id})">${ICON_FIND}</button>
  </div>`;
}

function renderBentoSpotlightHtml(visualItems) {
  const hero = visualItems[0], s1 = visualItems[1], s2 = visualItems[2];
  const url = r => `/api/thumb?id=${r.id}&fp=${encodeURIComponent(r.fingerprint || r.id)}`;
  const mini = r => r ? `<div class="bento-mini" onclick="openInspector(${r.id})" ondblclick="event.stopPropagation();openLightbox(${r.id})">
    <div class="bento-mini-thumb"><img src="${url(r)}" loading="lazy" alt="${escapeHtml(r.filename)}" /></div>
    <div class="bento-mini-body">
      <div class="bento-mini-title" title="${escapeHtml(r.filename)}">${escapeHtml(r.filename)}</div>
      <div class="g-meta"><span>${escapeHtml(r.media_category || "")}</span><span>·</span><span>${escapeHtml(r.dim5_year)}</span></div>
    </div>
  </div>` : "";
  return `<section>
    <div class="shelf-head"><i class="shelf-dot" style="background:#ffd60a"></i><span class="shelf-title">精选聚焦</span><div class="shelf-line"></div></div>
    <div class="bento-hero">
      <div class="bento-feature" onclick="openInspector(${hero.id})" ondblclick="event.stopPropagation();openLightbox(${hero.id})">
        <img src="${url(hero)}" alt="${escapeHtml(hero.filename)}" />
        <div class="bento-overlay">
          <span class="bento-kicker">★ ${escapeHtml(hero.media_category || "精选")}</span>
          <h3 title="${escapeHtml(hero.filename)}">${escapeHtml(hero.filename)}</h3>
          <div class="bento-meta">${escapeHtml(hero.project_name || hero.dim1_entity)} · ${escapeHtml(hero.dim5_month || hero.dim5_year)}</div>
        </div>
        <div class="g-actions">
          <button class="g-act-btn" title="放大预览" onclick="event.stopPropagation();openLightbox(${hero.id})">${ICON_ZOOM}</button>
          <button class="g-act-btn" title="打开原文件" onclick="event.stopPropagation();quickOpenById(${hero.id})">${ICON_OPEN}</button>
        </div>
      </div>
      <div class="bento-stack">${mini(s1)}${mini(s2)}</div>
    </div>
  </section>`;
}

async function queryAndRenderGallery(append = false) {
  const kwEl = document.getElementById("kwFilter");
  const q = kwEl ? kwEl.value.trim() : "";
  const f = GALLERY_FILTER;
  const qs = new URLSearchParams({
    q, category: f.category, year: f.year, project: f.project,
    entity: f.entity, dept: f.dept, business: f.business, security: f.security, smart: f.smart,
    page: String(GALLERY_PAGE), page_size: "80",
  });
  try {
    const [fRes, qRes] = await Promise.all([
      append && GALLERY_FACETS ? Promise.resolve({ ok: true, ...GALLERY_FACETS }) : fetch("/api/kb/facets", { cache: "no-store" }).then(r => r.json()),
      fetch(`/api/kb/query?${qs.toString()}`, { cache: "no-store" }).then(r => r.json()),
    ]);
    if (fRes && fRes.ok) { GALLERY_FACETS = fRes; renderGallerySidebar(fRes); }
    if (!qRes || !qRes.ok) return;
    GALLERY_TOTAL = qRes.total || 0;
    GALLERY_ITEMS = append ? GALLERY_ITEMS.concat(qRes.items || []) : (qRes.items || []);
    // Cache fetched records so openInspector & openLightbox work on ANY of 100,000+ DB items!
    const byId = new Map(ALL_RECORDS.map(x => [x.id, x]));
    GALLERY_ITEMS.forEach(x => byId.set(x.id, x));
    ALL_RECORDS = Array.from(byId.values());
    paintGalleryDom(q);
  } catch (e) {}
}

function paintGalleryDom(q) {
  const f = GALLERY_FILTER;
  const activeEntries = [
    f.entity ? ["entity", f.entity] : null,
    f.dept ? ["dept", f.dept] : null,
    f.business ? ["business", f.business] : null,
    f.year ? ["year", `${f.year}年`] : null,
    f.category ? ["category", f.category] : null,
    f.project ? ["project", f.project] : null,
  ].filter(Boolean);
  document.getElementById("galleryHeading").textContent = activeEntries.length ? "" : "全部资料";
  const chipsEl = document.getElementById("activeFilterChips");
  if (chipsEl) {
    chipsEl.innerHTML = activeEntries.map(([k, lbl]) =>
      `<button class="f-chip" onclick="toggleGalleryFacet('${k}','${escapeHtml(f[k]).replace(/'/g, "\\'")}')" title="移除筛选">${escapeHtml(lbl)} <i>✕</i></button>`
    ).join("");
  }
  const cntBadge = document.getElementById("galleryCountChip");
  if (cntBadge) cntBadge.textContent = GALLERY_TOTAL.toLocaleString();
  document.getElementById("btnClearFocus").style.display = (activeEntries.length || q || f.smart) ? "inline-flex" : "none";

  const container = document.getElementById("galleryGrid");
  if (!GALLERY_ITEMS.length) {
    container.innerHTML = `<div class="gallery-empty">暂无匹配档案</div>`;
    return;
  }

  let html = "";
  if (typeof FINDER_VIEW !== "undefined" && FINDER_VIEW === "GALLERY") {
    html = renderFinderGalleryHtml(GALLERY_ITEMS);
  } else if (typeof FINDER_VIEW !== "undefined" && FINDER_VIEW === "LIST") {
    html = renderFinderListHtml(GALLERY_ITEMS);
  } else {
    // Default Apple macOS Finder Icon View grouped cleanly by Category (when in Year/Project) or Year·Project
    const groupByCat = Boolean(f.project || f.year);
    const shelves = new Map();
    GALLERY_ITEMS.forEach(r => {
      const key = groupByCat ? (r.media_category || "文档合同") : `${r.dim5_year || "未知"}年`;
      if (!shelves.has(key)) shelves.set(key, []);
      shelves.get(key).push(r);
    });
    Array.from(shelves.entries()).forEach(([title, items]) => {
      const dotCol = RAIL_CAT_DOTS[title] || "#64d2ff";
      html += `<section>
        <div class="shelf-head">
          <i class="shelf-dot" style="background:${dotCol}"></i>
          <span class="shelf-title">${escapeHtml(title)}</span>
          <span class="shelf-count">${items.length}</span>
          <div class="shelf-line"></div>
        </div>
        ${renderFinderIconsHtml(items)}
      </section>`;
    });
  }

  if (GALLERY_ITEMS.length < GALLERY_TOTAL) {
    html += `<div style="text-align:center;padding:12px 0;">
      <button class="btn btn-secondary" onclick="GALLERY_PAGE++;queryAndRenderGallery(true);">
        加载更多 (${GALLERY_ITEMS.length} / ${GALLERY_TOTAL.toLocaleString()})
      </button>
    </div>`;
  }
  container.innerHTML = html;
}

function renderCuratedGallery() {
  queryAndRenderGallery(false);
}
