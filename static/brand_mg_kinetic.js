// ZSA × Vchoice × Haixin · 专属 2.45 秒快节奏动能开机 MG 引擎（独立卡点编排，绝非慢动作倍速）
const KINETIC_DURATION = 2.45;

function _kSpringSnap(t) {
  const x = MGEase.clamp(t);
  if (x === 0 || x === 1) return x;
  return 1 - Math.pow(2, -11 * x) * Math.cos(x * Math.PI * 3.0);
}

function drawKineticCanvas(ctx, w, h, t) {
  const isLight = document.documentElement.getAttribute("data-theme") === "light";
  const cx = w * 0.5, cy = h * 0.5;
  const R = Math.min(w, h) * 0.42;

  ctx.fillStyle = isLight ? "#edf1f8" : "#04060c";
  ctx.fillRect(0, 0, w, h);

  // Beat-synced dynamic ambient flash (0.34 ZSA cyan / 0.58 Vchoice violet / 0.82 Haixin emerald / 1.06 Trinity)
  let accent = [100, 210, 255], flash = 0;
  if (t < 0.34) {
    flash = Math.pow(MGEase.norm(t, 0.16, 0.32), 2) * 0.28;
  } else if (t < 0.58) {
    accent = [86, 204, 255]; flash = (1 - MGEase.outExpo(MGEase.norm(t, 0.34, 0.54))) * 0.34;
  } else if (t < 0.82) {
    accent = [210, 120, 255]; flash = (1 - MGEase.outExpo(MGEase.norm(t, 0.58, 0.78))) * 0.34;
  } else if (t < 1.06) {
    accent = [52, 226, 178]; flash = (1 - MGEase.outExpo(MGEase.norm(t, 0.82, 1.02))) * 0.34;
  } else {
    accent = [110, 205, 255]; flash = (1 - MGEase.outExpo(MGEase.norm(t, 1.06, 1.48))) * 0.26 + 0.08;
  }
  const bgG = ctx.createRadialGradient(cx, cy, 8, cx, cy, Math.max(w, h) * 0.65);
  bgG.addColorStop(0, `rgba(${accent[0]},${accent[1]},${accent[2]},${(isLight ? flash * 0.55 : flash).toFixed(3)})`);
  bgG.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = bgG;
  ctx.fillRect(0, 0, w, h);

  // BEAT 1 (0.00 - 0.34): Three high-velocity light beams converge & collide into shockwave
  if (t < 0.50) {
    const pIn = MGEase.outExpo(MGEase.norm(t, 0.0, 0.28));
    const cols = ["#64d2ff", "#d946ef", "#34d399"];
    for (let i = 0; i < 3; i++) {
      const ang = -Math.PI / 2 + i * (Math.PI * 2 / 3) + (1 - pIn) * 0.55;
      const d0 = R * 1.45 * (1 - pIn);
      const d1 = R * 1.45 * Math.max(0, 1 - pIn * 1.25) + 18 * (1 - pIn);
      ctx.save();
      ctx.strokeStyle = cols[i];
      ctx.globalAlpha = MGEase.clamp((1 - MGEase.norm(t, 0.26, 0.38)) * 0.95);
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(ang) * d0, cy + Math.sin(ang) * d0);
      ctx.lineTo(cx + Math.cos(ang) * (d0 + d1 * 0.45), cy + Math.sin(ang) * (d0 + d1 * 0.45));
      ctx.stroke();
      ctx.restore();
    }
    if (t >= 0.22) {
      const sw = MGEase.outExpo(MGEase.norm(t, 0.22, 0.48));
      const a = 1 - sw;
      ctx.save();
      ctx.strokeStyle = isLight ? `rgba(14,165,233,${a * 0.65})` : `rgba(180,235,255,${a * 0.85})`;
      ctx.lineWidth = 2.5 * a + 0.5;
      ctx.beginPath(); ctx.arc(cx, cy, 12 + sw * R * 1.1, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
  }

  // BEAT 2 (0.34 - 1.06): High-energy directional kinetic slash blades synchronized to hard cuts
  if (t >= 0.34 && t < 1.06) {
    const segIdx = t < 0.58 ? 0 : (t < 0.82 ? 1 : 2);
    const localP = MGEase.outExpo((t - (0.34 + segIdx * 0.24)) / 0.24);
    const fade = 1 - MGEase.norm(localP, 0.55, 1.0);
    const bladeCols = ["rgba(100,210,255,", "rgba(217,118,255,", "rgba(52,211,153,"];
    ctx.save();
    ctx.strokeStyle = bladeCols[segIdx] + (fade * 0.7).toFixed(3) + ")";
    ctx.lineWidth = 1.6;
    if (segIdx === 0) {
      const yOff = 78;
      const xEnd = w * localP;
      ctx.beginPath(); ctx.moveTo(0, cy - yOff); ctx.lineTo(xEnd, cy - yOff); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(w, cy + yOff); ctx.lineTo(w - xEnd, cy + yOff); ctx.stroke();
    } else if (segIdx === 1) {
      for (let i = -1; i <= 1; i++) {
        ctx.beginPath();
        ctx.moveTo(w * (1 - localP) - 180, cy + i * 54 + 40);
        ctx.lineTo(w * (1 - localP) + 220, cy + i * 54 - 40);
        ctx.stroke();
      }
    } else {
      const scanY = cy - 130 + 260 * localP;
      const sg = ctx.createLinearGradient(0, scanY - 36, 0, scanY + 36);
      sg.addColorStop(0, "rgba(52,211,153,0)");
      sg.addColorStop(0.5, `rgba(52,211,153,${(fade * 0.32).toFixed(3)})`);
      sg.addColorStop(1, "rgba(52,211,153,0)");
      ctx.fillStyle = sg;
      ctx.fillRect(cx - w * 0.36, scanY - 36, w * 0.72, 72);
    }
    ctx.restore();
  }

  // BEAT 3 & 4 (1.06 - 2.45): Magnetic lock shock ring + crisp tri-color orbital sparks + warp lines
  if (t >= 1.04) {
    const pLock = MGEase.outExpo(MGEase.norm(t, 1.04, 1.48));
    const pWarp = MGEase.inOutExpo(MGEase.norm(t, 2.16, 2.45));
    ctx.save();
    if (pLock < 1) {
      ctx.strokeStyle = isLight ? `rgba(14,165,233,${(1 - pLock) * 0.45})` : `rgba(140,220,255,${(1 - pLock) * 0.65})`;
      ctx.lineWidth = 2 * (1 - pLock) + 0.5;
      ctx.beginPath();
      ctx.ellipse(cx, cy, 80 + pLock * R * 1.45, 36 + pLock * R * 0.68, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
    const cols = isLight ? ["#0284c7", "#9333ea", "#059669"] : ["#64d2ff", "#e879f9", "#34d399"];
    for (let i = 0; i < 24; i++) {
      const ang = (i / 24) * Math.PI * 2 + t * 0.35;
      const r0 = R * (0.68 + (i % 4) * 0.19) * (1 + pWarp * 0.65);
      const px = cx + Math.cos(ang) * r0 * 1.32;
      const py = cy + Math.sin(ang) * r0 * 0.72;
      ctx.fillStyle = cols[i % 3];
      ctx.globalAlpha = (0.35 + (i % 3) * 0.18) * (1 - pWarp);
      ctx.beginPath(); ctx.arc(px, py, 1.6 + (i % 2) * 0.8, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }
}

function applyKineticDOM(t) {
  const hide = id => { const e = document.getElementById(id); if (e) e.style.opacity = "0"; };
  const snapSolo = (id, sheenId, s, e, dir) => {
    const el = document.getElementById(id);
    if (!el) return;
    if (t < s || t >= e) { el.style.opacity = "0"; return; }
    const p = MGEase.norm(t, s, e);
    const slam = MGEase.outExpo(Math.min(1, p * 2.6));
    const exit = MGEase.norm(p, 0.84, 1.0);
    const sc = (1.26 - 0.26 * slam) * (1 - exit * 0.08);
    const tx = (1 - slam) * 56 * dir - exit * 38 * dir;
    const clip = Math.max(0, (1 - slam) * 42);
    el.style.opacity = (1 - exit * 0.7).toFixed(3);
    el.style.transform = `translate3d(${tx.toFixed(1)}px, 0, 0) scale(${sc.toFixed(4)})`;
    el.style.filter = slam < 0.7 ? `blur(${((1 - slam) * 7).toFixed(1)}px)` : "none";
    el.style.clipPath = clip > 0.3 ? `inset(0 ${clip.toFixed(1)}% 0 ${clip.toFixed(1)}%)` : "none";
    const sh = document.getElementById(sheenId);
    if (sh) sh.style.transform = `translateX(${(-110 + MGEase.outExpo(p) * 230).toFixed(1)}%)`;
  };

  snapSolo("actZsa", "sheenZsa", 0.34, 0.58, 1);
  snapSolo("actVchoice", "sheenVchoice", 0.58, 0.82, -1);
  snapSolo("actHaixin", "sheenHaixin", 0.82, 1.06, 1);

  const fin = document.getElementById("actFinale");
  if (!fin) return;
  if (t < 1.04) { hide("actFinale"); return; }

  const pIn = MGEase.norm(t, 1.04, 1.48);
  const snap = _kSpringSnap(pIn);
  const pWarp = MGEase.inOutExpo(MGEase.norm(t, 2.18, 2.45));
  fin.style.opacity = (MGEase.outExpo(pIn) * (1 - pWarp)).toFixed(3);
  fin.style.transform = `scale(${(0.86 + 0.14 * snap + pWarp * 0.08).toFixed(4)})`;
  fin.style.filter = pWarp > 0.05 ? `blur(${(pWarp * 10).toFixed(1)}px)` : "none";

  // Tri-directional magnetic snap-in: ZSA from left, Vchoice from top, Haixin from right
  const dirs = [[-130, 0], [0, -36], [130, 0]];
  ["triZsa", "triVchoice", "triHaixin"].forEach((id, i) => {
    const it = document.getElementById(id);
    if (!it) return;
    const ip = _kSpringSnap(MGEase.norm(t, 1.06 + i * 0.03, 1.46 + i * 0.03));
    it.style.opacity = MGEase.outExpo(MGEase.norm(t, 1.06, 1.24)).toFixed(3);
    it.style.transform = `translate3d(${((1 - ip) * dirs[i][0]).toFixed(1)}px, ${((1 - ip) * dirs[i][1]).toFixed(1)}px, 0)`;
  });
  ["triSep1", "triSep2"].forEach(id => {
    const s = document.getElementById(id);
    if (s) s.style.transform = `scaleY(${MGEase.outExpo(MGEase.norm(t, 1.18, 1.42)).toFixed(3)})`;
  });
  const sh = document.getElementById("sheenFinale");
  if (sh) sh.style.transform = `translateX(${(-130 + MGEase.inOutExpo(MGEase.norm(t, 1.32, 1.98)) * 260).toFixed(1)}%)`;
  const sub = document.getElementById("finaleSub");
  if (sub) {
    const sp = MGEase.outQuart(MGEase.norm(t, 1.32, 1.66));
    sub.style.opacity = (sp * (1 - pWarp)).toFixed(3);
    sub.style.transform = `translate3d(0, ${((1 - sp) * 8).toFixed(1)}px, 0)`;
  }
}
