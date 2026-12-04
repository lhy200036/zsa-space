// ZSA × Vchoice × Haixin · 60fps Kinetic Motion Graphics Canvas Engine
// Non-linear spring curves, architectural drafting meridians, silk aurora ribbons, neural grid & trinity convergence

const MGEase = {
  clamp: (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)),
  norm: (t, s, e) => Math.max(0, Math.min(1, (t - s) / Math.max(0.0001, e - s))),
  outExpo: x => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
  inOutExpo: x => (x <= 0 ? 0 : x >= 1 ? 1 : x < 0.5 ? Math.pow(2, 20 * x - 10) / 2 : (2 - Math.pow(2, -20 * x + 10)) / 2),
  outQuart: x => 1 - Math.pow(1 - x, 4),
  springOut: x => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    return 1 - Math.exp(-7.5 * x) * Math.cos(10.5 * x);
  },
};

function drawMGCanvas(ctx, w, h, t) {
  const light = document.documentElement.getAttribute("data-theme") === "light";
  const cx = w * 0.5, cy = h * 0.5;
  ctx.clearRect(0, 0, w, h);

  // Ambient shifting commercial studio lighting keyed to each brand's DNA
  const a1 = MGEase.norm(t, 0.8, 2.5) * (1 - MGEase.norm(t, 2.5, 3.2)); // ZSA Ice-Blue
  const a2 = MGEase.norm(t, 2.4, 3.8) * (1 - MGEase.norm(t, 3.9, 4.6)); // Vchoice Orchid-Magenta
  const a3 = MGEase.norm(t, 3.8, 5.2) * (1 - MGEase.norm(t, 5.3, 6.0)); // Haixin Electric-Cyan
  const a4 = MGEase.outExpo(MGEase.norm(t, 5.2, 6.6));                  // Trinity Harmony

  const drawGlow = (x, y, rad, col, alpha) => {
    if (alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    const g = ctx.createRadialGradient(x, y, 0, x, y, rad);
    g.addColorStop(0, col);
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  };

  const R = Math.max(w, h) * 0.52;
  drawGlow(cx - w * 0.14 * Math.cos(t * 0.7), cy - h * 0.12, R, "rgba(56, 163, 255, 0.28)", (a1 * 0.9 + a4 * 0.55));
  drawGlow(cx + w * 0.16 * Math.sin(t * 0.6), cy + h * 0.08, R, "rgba(217, 70, 239, 0.24)", (a2 * 0.95 + a4 * 0.45));
  drawGlow(cx, cy - h * 0.06, R * 0.95, "rgba(45, 212, 191, 0.24)", (a3 * 0.95 + a4 * 0.5));

  // ACT 1 (0.0s - 1.35s): Architectural Optical Singularity & Precision Reticle
  if (t < 1.55) {
    const pIn = MGEase.springOut(MGEase.norm(t, 0.05, 0.95));
    const pOut = 1 - MGEase.outExpo(MGEase.norm(t, 1.05, 1.5));
    const ringR = (38 + pIn * Math.min(w, h) * 0.24);
    ctx.save();
    ctx.globalAlpha = pOut;
    ctx.strokeStyle = light ? "rgba(15,23,42,0.22)" : "rgba(180,220,255,0.30)";
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(cx, cy, ringR, 0, Math.PI * 2); ctx.stroke();

    // Kinetic architectural drafting crosshairs & degree ticks
    const crossLen = MGEase.outExpo(MGEase.norm(t, 0.15, 0.85)) * Math.max(w, h) * 0.44;
    ctx.strokeStyle = light ? "rgba(0,113,227,0.24)" : "rgba(100,210,255,0.28)";
    ctx.beginPath();
    ctx.moveTo(cx - crossLen, cy); ctx.lineTo(cx + crossLen, cy);
    ctx.moveTo(cx, cy - crossLen * 0.55); ctx.lineTo(cx, cy + crossLen * 0.55);
    ctx.stroke();

    for (let i = 0; i < 36; i++) {
      const ang = (i / 36) * Math.PI * 2 + t * 0.35;
      const tick = i % 3 === 0 ? 12 : 5;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(ang) * (ringR - tick), cy + Math.sin(ang) * (ringR - tick));
      ctx.lineTo(cx + Math.cos(ang) * ringR, cy + Math.sin(ang) * ringR);
      ctx.stroke();
    }
    // Glowing ZSA "+" optical spark at origin
    const plusR = (1 - MGEase.norm(t, 0.95, 1.35)) * 18 * pIn;
    ctx.strokeStyle = light ? "#0071e3" : "#ffffff";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx - plusR, cy); ctx.lineTo(cx + plusR, cy);
    ctx.moveTo(cx, cy - plusR); ctx.lineTo(cx, cy + plusR);
    ctx.stroke();
    ctx.restore();
  }

  // ACT 2 (1.1s - 2.8s): ZSA Architectural 3D Perspective Rings & Elevation Lines
  if (t > 1.0 && t < 3.0) {
    const env = MGEase.outExpo(MGEase.norm(t, 1.05, 1.6)) * (1 - MGEase.outQuart(MGEase.norm(t, 2.45, 2.95)));
    ctx.save();
    ctx.globalAlpha = env * 0.72;
    for (let k = 0; k < 3; k++) {
      const rx = (210 + k * 92) * (0.85 + env * 0.15);
      const ry = rx * (0.28 + k * 0.08);
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(-0.18 + k * 0.16 + t * (0.14 - k * 0.04));
      ctx.strokeStyle = k === 0 ? "rgba(100,210,255,0.48)" : "rgba(180,218,255,0.20)";
      ctx.lineWidth = k === 0 ? 1.2 : 0.75;
      if (k === 2) ctx.setLineDash([4, 9]);
      ctx.beginPath(); ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2); ctx.stroke();
      // Traveling architectural node on orbit
      const pa = t * (1.8 - k * 0.35) + k * 2.1;
      ctx.fillStyle = "#64d2ff";
      ctx.beginPath(); ctx.arc(Math.cos(pa) * rx, Math.sin(pa) * ry, 3.2 - k * 0.5, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }
    ctx.restore();
  }

  // ACT 3 (2.45s - 4.3s): Vchoice Flowing Silk Aurora Waves & Iridescent Glass Ribbons
  if (t > 2.45 && t < 4.4) {
    const env = MGEase.outExpo(MGEase.norm(t, 2.5, 3.1)) * (1 - MGEase.outQuart(MGEase.norm(t, 3.85, 4.35)));
    ctx.save();
    ctx.globalAlpha = env * 0.78;
    for (let s = 0; s < 5; s++) {
      ctx.beginPath();
      for (let x = -40; x <= w + 40; x += 28) {
        const nx = x / w;
        const y = cy + Math.sin(nx * 5.2 + t * 2.4 + s * 0.55) * (62 + s * 16) * Math.sin(nx * Math.PI);
        if (x === -40) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = s % 2 === 0 ? "rgba(240, 171, 252, 0.38)" : "rgba(167, 139, 250, 0.24)";
      ctx.lineWidth = 1.4 - s * 0.16;
      ctx.stroke();
    }
    ctx.restore();
  }

  // ACT 4 (3.85s - 5.65s): Haixin Holographic Isometric Tech Matrix & Synaptic Pulses
  if (t > 3.85 && t < 5.75) {
    const env = MGEase.outExpo(MGEase.norm(t, 3.9, 4.45)) * (1 - MGEase.outQuart(MGEase.norm(t, 5.2, 5.7)));
    ctx.save();
    ctx.globalAlpha = env * 0.65;
    const step = 54;
    ctx.strokeStyle = light ? "rgba(0,113,227,0.16)" : "rgba(94, 234, 212, 0.20)";
    ctx.lineWidth = 0.7;
    for (let gx = -5; gx <= 5; gx++) {
      const ox = cx + gx * step * 1.4;
      ctx.beginPath(); ctx.moveTo(ox, cy - 160); ctx.lineTo(ox + 90, cy + 160); ctx.stroke();
    }
    for (let gy = -3; gy <= 3; gy++) {
      const oy = cy + gy * step;
      ctx.beginPath(); ctx.moveTo(cx - 380, oy); ctx.lineTo(cx + 380, oy); ctx.stroke();
    }
    // Scanning horizontal laser beam
    const scanX = cx + (MGEase.inOutExpo(MGEase.norm(t, 4.0, 5.2)) * 2 - 1) * 340;
    const lg = ctx.createLinearGradient(scanX - 60, 0, scanX + 60, 0);
    lg.addColorStop(0, "rgba(94,234,212,0)"); lg.addColorStop(0.5, "rgba(100,210,255,0.45)"); lg.addColorStop(1, "rgba(94,234,212,0)");
    ctx.fillStyle = lg; ctx.fillRect(scanX - 60, cy - 170, 120, 340);
    ctx.restore();
  }

  // ACT 5 (5.15s+): Grand Trinity Constellation Orbiting the Central Liquid Glass Monolith
  if (t > 5.15) {
    const env = MGEase.outExpo(MGEase.norm(t, 5.2, 6.2));
    ctx.save();
    ctx.globalAlpha = env * 0.75;
    const pts = [];
    for (let i = 0; i < 44; i++) {
      const ang = (i / 44) * Math.PI * 2 + t * 0.14 * (i % 2 ? 1 : -1);
      const rad = 240 + (i % 5) * 58;
      const px = cx + Math.cos(ang) * rad * 1.35;
      const py = cy + Math.sin(ang) * rad * 0.62;
      pts.push([px, py, i]);
    }
    ctx.lineWidth = 0.6;
    ctx.strokeStyle = light ? "rgba(30,64,124,0.16)" : "rgba(190,220,255,0.18)";
    for (let i = 0; i < pts.length; i++) {
      for (let j = i + 1; j < pts.length; j++) {
        if (Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]) < 125) {
          ctx.beginPath(); ctx.moveTo(pts[i][0], pts[i][1]); ctx.lineTo(pts[j][0], pts[j][1]); ctx.stroke();
        }
      }
    }
    const cols = ["#64d2ff", "#f0abfc", "#5eead4"];
    pts.forEach(([px, py, i]) => {
      ctx.fillStyle = cols[i % 3];
      ctx.beginPath(); ctx.arc(px, py, i % 4 === 0 ? 2.6 : 1.5, 0, Math.PI * 2); ctx.fill();
    });
    ctx.restore();
  }
}
