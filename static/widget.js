// ZSA 极速投递盒 · 悬浮桌面插件控制器（支持置信度门控：≥85%自动归档，<85%人工1秒确认）
let W_ITEMS = [];
const W_CATS = ["VI平面", "3D空间", "视频成片", "策划PPT", "CAD图纸", "标书造价", "实景图库", "文档合同"];
let W_TOAST_T = null;

function wToast(msg, ms = 3200) {
  const el = document.getElementById("wToast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(W_TOAST_T);
  W_TOAST_T = setTimeout(() => el.classList.remove("show"), ms);
}

function esc(s) {
  return String(s || "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function wPost(url, body = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-ZSA-Channel": "极速投递盒" },
    body: JSON.stringify(body),
  });
  return await res.json();
}

async function wInit() {
  try {
    const cfg = await wPost("/api/kb/config", {});
    if (cfg.ok && cfg.server_kb_root) document.getElementById("wServerRoot").value = cfg.server_kb_root;
  } catch (e) {}
  // 若用户是直接把文件拖到桌面快捷方式上启动的，自动拉取待处理路径
  const qs = new URLSearchParams(window.location.search);
  const initRaw = qs.get("paths");
  if (initRaw) {
    try {
      const paths = JSON.parse(initRaw);
      if (Array.isArray(paths) && paths.length) await wAnalyze({ paths });
    } catch (e) {}
  }
}

async function wPickRoot() {
  const r = await wPost("/api/pick-folder");
  if (r.ok && r.folder) {
    const saved = await wPost("/api/kb/config", { server_kb_root: r.folder });
    if (saved.ok) { document.getElementById("wServerRoot").value = saved.server_kb_root; wToast("主库已更新"); }
  }
}

async function wPickFiles() {
  const r = await wPost("/api/pick-files");
  if (r.ok && r.files && r.files.length) await wAnalyze({ paths: r.files });
}

async function wPickFolder() {
  const r = await wPost("/api/pick-folder");
  if (r.ok && r.folder) await wAnalyze({ paths: [r.folder] });
}

async function wHandleDrop(ev) {
  ev.preventDefault();
  document.getElementById("wDropZone").classList.remove("drag-over");
  const files = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
  if (!files.length) return;
  // 若处于 pywebview 原生桌面，由宿主注入的原生路径事件直接处理大文件；网页降级用 base64
  if (window.__ZSA_NATIVE_DROP_HANDLED) { window.__ZSA_NATIVE_DROP_HANDLED = false; return; }
  const uploads = [];
  for (const f of files.slice(0, 20)) {
    if (f.size > 60 * 1024 * 1024) { wToast("超60MB大文件请点「选文件」直传"); continue; }
    const data_b64 = await new Promise((ok, bad) => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.onerror = bad; fr.readAsDataURL(f); });
    uploads.push({ name: f.name, data_b64 });
  }
  if (uploads.length) await wAnalyze({ uploads });
}

// 供 desktop_app.py 原生拖放钩子直接调用（支持任意几十GB大文件零复制直传路径）
window.onNativeDropPaths = async function (paths) {
  window.__ZSA_NATIVE_DROP_HANDLED = true;
  if (paths && paths.length) await wAnalyze({ paths });
};

async function wAnalyze(payload) {
  wToast("正在识别专业类目与置信度...");
  const res = await wPost("/api/ingest/preview", payload);
  if (!res.ok) return wToast(res.error || "分析失败");
  if (res.server_kb_root) document.getElementById("wServerRoot").value = res.server_kb_root;

  const autoMode = document.getElementById("chkAutoArchive").checked;
  const hiItems = [], holdItems = [];
  (res.items || []).forEach(it => {
    const isL4 = String(it.dim8_security || "").includes("L4");
    const conf = Number(it.category_confidence || it.confidence || 70);
    if (autoMode && !isL4 && conf >= 85 && it.audit_status !== "review") hiItems.push(it);
    else holdItems.push(it);
  });

  if (hiItems.length) {
    const root = document.getElementById("wServerRoot").value.trim();
    const cr = await wPost("/api/ingest/commit", { items: hiItems, server_kb_root: root });
    if (cr.ok) wToast(`高置信自动归档 ${cr.ingested_count} 份${holdItems.length ? ` · ${holdItems.length} 份待核对` : ""}`, 4200);
  }
  W_ITEMS = W_ITEMS.concat(holdItems);
  wRender();
}

function wUpdate(idx, k, v) {
  if (!W_ITEMS[idx]) return;
  W_ITEMS[idx][k] = v;
  W_ITEMS[idx].category_confidence = 100;
  wRender();
}

function wRender() {
  const list = document.getElementById("wList");
  const btn = document.getElementById("wCommitBtn");
  const valid = W_ITEMS.filter(x => !String(x.dim8_security || "").includes("L4"));
  btn.disabled = valid.length === 0;
  btn.textContent = valid.length ? `确认归档 (${valid.length})` : "确认归档入库";
  if (!W_ITEMS.length) { list.innerHTML = ""; return; }
  list.innerHTML = W_ITEMS.map((it, i) => {
    const isL4 = String(it.dim8_security || "").includes("L4");
    const conf = Number(it.category_confidence || it.confidence || 70);
    const catOpts = W_CATS.map(c => `<option ${it.media_category === c ? "selected" : ""}>${c}</option>`).join("");
    return `<div class="ingest-card ${isL4 ? "is-blocked" : ""}">
      <div class="ingest-top">
        <span class="ingest-name" title="${esc(it.filename)}">${esc(it.filename)}</span>
        <span class="w-conf ${conf >= 85 ? "hi" : "lo"}">${isL4 ? "L4拦截" : `${conf}%`}</span>
      </div>
      ${isL4 ? `<div class="ingest-path">🔴 财务红线已拦截，禁止写入共享知识库</div>` : `
      <div class="ingest-chips">
        <select class="w-select" onchange="wUpdate(${i},'media_category',this.value)">${catOpts}</select>
        <input class="ingest-proj-input" style="width:128px;" value="${esc(it.project_name || "待归属项目")}" onchange="wUpdate(${i},'project_name',this.value)" />
        <span class="pill">${esc(it.dim5_month || it.dim5_year)}</span>
      </div>
      <div class="ingest-path">${esc(it.category_reason || "")}</div>`}
    </div>`;
  }).join("");
}

async function wCommitAll() {
  const root = document.getElementById("wServerRoot").value.trim();
  const res = await wPost("/api/ingest/commit", { items: W_ITEMS, server_kb_root: root });
  if (res.ok) {
    W_ITEMS = [];
    wRender();
    wToast(`已精准归档 ${res.ingested_count} 份并同步至知识库`, 3800);
  } else {
    wToast(res.error || "归档失败", 4500);
  }
}

window.addEventListener("DOMContentLoaded", wInit);
