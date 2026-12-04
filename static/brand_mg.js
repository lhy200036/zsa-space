// ZSA × Vchoice × Haixin · 5-Act Non-Linear Commercial MG Timeline Director
const MG = {
  duration: 8.4,
  t: 0,
  playing: true,
  speed: 1.0,
  cutMode: "cinema", // "kinetic" (2.45s 专属快节奏) | "cinema" (8.4s 影院大片)
  splashMode: false,
  splashClosed: false,
  startTs: 0,
  lastTs: 0,
  canvas: null,
  ctx: null,
};

function _setSoloAct(id, sheenId, t, start, peak, end, enterDir = 1) {
  const el = document.getElementById(id);
  if (!el) return;
  if (t < start - 0.05 || t > end + 0.05) { el.style.opacity = "0"; return; }

  const pIn = MGEase.norm(t, start, peak);
  const pOut = MGEase.norm(t, end - 0.42, end);
  const spr = MGEase.springOut(pIn);
  const outE = MGEase.inOutExpo(pOut);

  const opacity = MGEase.clamp(MGEase.outExpo(pIn) * (1 - outE));
  const tx = (1 - spr) * 44 * enterDir - outE * 68 * enterDir;
  const sc = (1.14 - 0.14 * spr) * (1 - outE * 0.09);
  const blur = (1 - MGEase.outQuart(pIn)) * 10 + outE * 9;
  const clipPct = Math.max(0, (1 - MGEase.outExpo(pIn)) * 50);

  el.style.opacity = opacity.toFixed(3);
  el.style.transform = `translate3d(${tx.toFixed(1)}px, 0, 0) scale(${sc.toFixed(4)})`;
  el.style.filter = blur > 0.2 ? `blur(${blur.toFixed(1)}px)` : "none";
  el.style.clipPath = clipPct > 0.2 ? `inset(0 ${clipPct.toFixed(1)}% 0 ${clipPct.toFixed(1)}%)` : "none";

  const sh = document.getElementById(sheenId);
  if (sh) {
    const sp = MGEase.inOutExpo(MGEase.norm(t, start + 0.18, end - 0.35));
    sh.style.transform = `translateX(${(-120 + sp * 240).toFixed(1)}%)`;
  }
}

function _setFinaleAct(t) {
  const el = document.getElementById("actFinale");
  if (!el) return;
  if (t < 5.15) { el.style.opacity = "0"; return; }

  const p = MGEase.norm(t, 5.2, 6.25);
  const spr = MGEase.springOut(p);
  const fadeOut = 1 - MGEase.inOutExpo(MGEase.norm(t, 7.95, 8.4));
  el.style.opacity = (MGEase.outExpo(p) * fadeOut).toFixed(3);
  el.style.transform = `translate3d(0, ${((1 - spr) * 28).toFixed(1)}px, 0) scale(${(1.16 - 0.16 * spr).toFixed(4)})`;

  // Staggered non-linear entrance for the 3 official logos inside the Liquid Glass monolith
  ["triZsa", "triVchoice", "triHaixin"].forEach((id, idx) => {
    const item = document.getElementById(id);
    if (!item) return;
    const ip = MGEase.norm(t, 5.38 + idx * 0.11, 6.18 + idx * 0.11);
    const ispr = MGEase.springOut(ip);
    item.style.opacity = MGEase.outExpo(ip).toFixed(3);
    item.style.transform = `translate3d(0, ${((1 - ispr) * 20).toFixed(1)}px, 0) scale(${(0.92 + 0.08 * ispr).toFixed(4)})`;
  });

  ["triSep1", "triSep2"].forEach((id, idx) => {
    const sep = document.getElementById(id);
    if (!sep) return;
    const sp = MGEase.outExpo(MGEase.norm(t, 5.55 + idx * 0.1, 6.25 + idx * 0.1));
    sep.style.transform = `scaleY(${sp.toFixed(3)})`;
  });

  const sheen = document.getElementById("sheenFinale");
  if (sheen) {
    const sp = MGEase.inOutExpo(MGEase.norm(t, 6.0, 7.3));
    sheen.style.transform = `translateX(${(-130 + sp * 260).toFixed(1)}%)`;
  }

  const sub = document.getElementById("finaleSub");
  if (sub) {
    const sp = MGEase.outQuart(MGEase.norm(t, 6.05, 6.75));
    sub.style.opacity = (sp * fadeOut).toFixed(3);
    sub.style.transform = `translate3d(0, ${((1 - sp) * 10).toFixed(1)}px, 0)`;
  }
}

function mgTick(ts) {
  if (!MG.lastTs) MG.lastTs = ts;
  if (!MG.startTs) MG.startTs = ts;
  const dt = Math.min(0.12, Math.max(0, (ts - MG.lastTs) * 0.001));
  MG.lastTs = ts;
  const dur = MG.cutMode === "kinetic" ? KINETIC_DURATION : MG.duration;
  if (MG.playing) {
    if (MG.splashMode) {
      MG.t = Math.max(0, (ts - MG.startTs) * 0.001);
      if (MG.t >= dur && !MG.splashClosed) {
        MG.splashClosed = true;
        mgCloseOverlay();
        return;
      }
    } else {
      MG.t += dt * MG.speed;
      if (MG.t >= dur) MG.t = 0;
    }
  }

  const cvs = MG.canvas, ctx = MG.ctx;
  const dpr = window.devicePixelRatio || 1;
  const cw = window.innerWidth, ch = window.innerHeight;
  if (cvs.width !== Math.round(cw * dpr) || cvs.height !== Math.round(ch * dpr)) {
    cvs.width = Math.round(cw * dpr); cvs.height = Math.round(ch * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  if (MG.cutMode === "kinetic") {
    drawKineticCanvas(ctx, cw, ch, MG.t);
    applyKineticDOM(MG.t);
  } else {
    drawMGCanvas(ctx, cw, ch, MG.t);
    _setSoloAct("actZsa", "sheenZsa", MG.t, 1.15, 1.85, 2.75, 1);
    _setSoloAct("actVchoice", "sheenVchoice", MG.t, 2.55, 3.25, 4.15, -1);
    _setSoloAct("actHaixin", "sheenHaixin", MG.t, 3.95, 4.65, 5.50, 1);
    _setFinaleAct(MG.t);
  }

  const fill = document.getElementById("mgProgFill");
  if (fill) fill.style.width = `${Math.min(100, (MG.t / dur) * 100).toFixed(2)}%`;

  requestAnimationFrame(mgTick);
}

function mgReplay() { MG.t = 0; MG.startTs = performance.now(); MG.playing = true; _syncPlayBtn(); }
function mgTogglePlay() { MG.playing = !MG.playing; _syncPlayBtn(); }
function mgToggleCutMode() {
  MG.cutMode = MG.cutMode === "kinetic" ? "cinema" : "kinetic";
  MG.t = 0; MG.startTs = performance.now(); MG.playing = true;
  _syncCutBtn(); _syncPlayBtn();
}
function _syncCutBtn() {
  const b = document.getElementById("btnCutMode");
  if (b) {
    b.textContent = MG.cutMode === "kinetic" ? "快切 2.5s" : "大片 8.4s";
    b.classList.toggle("active", MG.cutMode === "kinetic");
  }
}
function mgToggleSpeed() {
  MG.speed = MG.speed === 1.0 ? 0.6 : 1.0;
  const b = document.getElementById("btnSpeed");
  if (b) { b.textContent = MG.speed === 1.0 ? "1.0x" : "0.6x"; b.classList.toggle("active", MG.speed < 1.0); }
}
function mgToggleTheme() {
  const cur = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", cur);
}
function mgScrub(ev) {
  const rect = ev.currentTarget.getBoundingClientRect();
  const dur = MG.cutMode === "kinetic" ? KINETIC_DURATION : MG.duration;
  MG.t = MGEase.clamp((ev.clientX - rect.left) / Math.max(1, rect.width)) * dur;
}
function mgSeek(sec) { MG.t = MGEase.clamp(sec, 0, MG.cutMode === "kinetic" ? KINETIC_DURATION : MG.duration); }
function _syncPlayBtn() {
  const b = document.getElementById("btnPlay");
  if (b) b.textContent = MG.playing ? "暂停" : "播放";
}
function mgCloseOverlay() {
  if (window.parent && window.parent !== window && typeof window.parent.closeBrandMG === "function") {
    window.parent.closeBrandMG();
  } else {
    window.location.href = "/";
  }
}

window.addEventListener("keydown", e => {
  if (e.code === "Space") { e.preventDefault(); mgTogglePlay(); }
  if (e.key === "r" || e.key === "R") mgReplay();
  if (e.key === "Escape") mgCloseOverlay();
});

window.addEventListener("DOMContentLoaded", () => {
  MG.canvas = document.getElementById("mgCanvas");
  MG.ctx = MG.canvas.getContext("2d");
  const qs = new URLSearchParams(window.location.search);
  try {
    const saved = localStorage.getItem("zsa_glass_theme");
    if (saved === "light") document.documentElement.setAttribute("data-theme", "light");
  } catch (e) {}
  if (qs.get("cut") === "kinetic") MG.cutMode = "kinetic";
  if (qs.get("mode") === "splash") {
    MG.splashMode = true;
    MG.cutMode = "kinetic"; // 开机专用 2.45s 动能快节奏编排
    const ctrl = document.querySelector(".mg-controls");
    if (ctrl) {
      ctrl.style.left = "auto";
      ctrl.style.right = "22px";
      ctrl.style.transform = "none";
      ctrl.innerHTML = `<button class="mg-btn" onclick="mgCloseOverlay()">跳过 →</button>`;
    }
    document.body.addEventListener("dblclick", mgCloseOverlay);
    setTimeout(() => { if (!MG.splashClosed) { MG.splashClosed = true; mgCloseOverlay(); } }, 2800);
  }
  _syncCutBtn();
  if (qs.get("t")) { MG.t = parseFloat(qs.get("t")) || 0; MG.playing = qs.get("pause") !== "1"; _syncPlayBtn(); }
  requestAnimationFrame(mgTick);
});
