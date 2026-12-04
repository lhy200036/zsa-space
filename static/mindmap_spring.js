// ZSA SPACE · Non-Linear Spring Physics, Liquid Glass Specular & Sliding Pill Controller

function stepSpring(val, vel, target, stiffness, damping, dt) {
  const force = (target - val) * stiffness;
  const nextVel = (vel + force * dt) * Math.exp(-damping * dt);
  return { val: val + nextVel * dt, vel: nextVel };
}

function syncSlidePill(containerSelector, activeSelector) {
  const container = document.querySelector(containerSelector);
  if (!container) return;
  const pill = container.querySelector(".slide-pill");
  const active = container.querySelector(activeSelector);
  if (!pill || !active || active.offsetWidth === 0) return;
  pill.style.width = `${active.offsetWidth}px`;
  pill.style.transform = `translate3d(${active.offsetLeft}px, 0, 0)`;
}

function syncAllSlidePills() {
  syncSlidePill("#topViewSwitch", ".view-btn.active");
  syncSlidePill("#lensDockGroup", ".dock-btn.active");
}

function initLiquidGlassInteractions() {
  // Subtle cursor-following specular refraction on glass cards
  document.addEventListener("pointermove", e => {
    const target = e.target.closest(".onboarding-card, .g-card");
    if (!target) return;
    const rect = target.getBoundingClientRect();
    const mx = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 100;
    const my = ((e.clientY - rect.top) / Math.max(1, rect.height)) * 100;
    target.style.setProperty("--mx", `${mx.toFixed(1)}%`);
    target.style.setProperty("--my", `${my.toFixed(1)}%`);
  }, { passive: true });

  window.addEventListener("resize", () => requestAnimationFrame(syncAllSlidePills));
}

function updateMindMapTooltip(node, canvasRect) {
  const tip = document.getElementById("mmTooltip");
  if (!tip) return;
  if (!node || !node._proj || node.kind === "ambient") {
    tip.classList.remove("visible");
    return;
  }
  const titleEl = tip.querySelector(".mm-tooltip-title");
  const subEl = tip.querySelector(".mm-tooltip-sub");
  if (titleEl) titleEl.textContent = node.fullLabel || node.label;
  if (subEl) {
    subEl.textContent = node.kind === "leaf"
      ? `${node.subMeta || "文件"} · 点击校准详情`
      : `共 ${node.count} 份资料 · 点击进入图库`;
  }
  const x = Math.max(16, Math.min((canvasRect.width || window.innerWidth) - 290, node._proj.sx + 20));
  const y = Math.max(82, Math.min((canvasRect.height || window.innerHeight) - 110, node._proj.sy - 26));
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
  tip.classList.add("visible");
}

function applySavedGlassTheme() {
  try {
    const saved = localStorage.getItem("zsa_glass_theme");
    if (saved === "light" || saved === "dark") {
      document.documentElement.setAttribute("data-theme", saved);
    }
  } catch (e) {}
  updateThemeToggleButton();
}

function toggleGlassTheme() {
  const cur = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", cur);
  try { localStorage.setItem("zsa_glass_theme", cur); } catch (e) {}
  updateThemeToggleButton();
}

function updateThemeToggleButton() {
  const btn = document.getElementById("btnThemeToggle");
  if (!btn) return;
  const light = document.documentElement.getAttribute("data-theme") === "light";
  btn.textContent = light ? "暗玻" : "浅玻";
  btn.title = light ? "切换深空液态玻璃" : "切换浅色液态玻璃";
}
