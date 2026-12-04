// ZSA SPACE · Minimalist Endpoint & Hairline 3D Canvas Renderer
// Zero chunky boxes: luminous precision endpoints, gossamer bezier filaments,
// synaptic traveling light pulses, and progressive optical typography.

function isLightGlassTheme() {
  return document.documentElement.getAttribute("data-theme") === "light";
}

function isNodeRelated(node, hovered) {
  if (!hovered) return true;
  if (node.kind === "ambient") return false;
  if (hovered.uid === node.uid || node.kind === "core" || hovered.kind === "core") return true;
  if (hovered.kind === "hub") return node.hubId === hovered.uid;
  if (hovered.kind === "project") return node.uid === hovered.hubId || node.projId === hovered.uid;
  if (hovered.kind === "leaf") return node.uid === hovered.projId || node.uid === hovered.hubId;
  return false;
}

function drawSpatialOrbitalMesh(ctx, cx, cy, projectFn) {
  const light = isLightGlassTheme();
  const ringRadii = [195, 315, 435];
  ringRadii.forEach((radius, idx) => {
    ctx.save();
    ctx.beginPath();
    let started = false;
    const steps = 84;
    for (let i = 0; i <= steps; i++) {
      const a = (i / steps) * Math.PI * 2;
      const yOff = idx === 1 ? Math.sin(a * 2) * 28 : (idx === 2 ? Math.cos(a * 3) * 34 : 0);
      const p = projectFn(Math.cos(a) * radius, yOff, Math.sin(a) * radius, cx, cy);
      if (!p) continue;
      if (!started) { ctx.moveTo(p.sx, p.sy); started = true; }
      else ctx.lineTo(p.sx, p.sy);
    }
    ctx.strokeStyle = light
      ? `rgba(30, 64, 124, ${idx === 0 ? 0.08 : 0.045})`
      : `rgba(180, 215, 255, ${idx === 0 ? 0.085 : 0.04})`;
    ctx.lineWidth = 0.75;
    if (idx === 2) ctx.setLineDash([3, 10]);
    ctx.stroke();
    ctx.restore();
  });
}

function drawNeuralFilament(ctx, link, nowSec) {
  const a = link.source._proj, b = link.target._proj;
  if (!a || !b) return;
  const hov = MM3D.hoveredNode;
  const light = isLightGlassTheme();
  const isAmbient = link.kind === "ambient";
  const isSynapse = link.kind === "synapse";
  const active = !hov
    ? !isAmbient
    : (isNodeRelated(link.source, hov) && isNodeRelated(link.target, hov));

  const bend = link.kind === "primary" ? 18 : (isSynapse ? 36 : (link.kind === "secondary" ? 10 : 4));
  const mx = (a.sx + b.sx) * 0.5;
  const my = (a.sy + b.sy) * 0.5 - bend * Math.min(a.scale, b.scale);

  ctx.save();
  const depthAlpha = Math.min(a.alpha, b.alpha);
  let alpha = depthAlpha;
  if (isAmbient) alpha *= hov ? 0.06 : 0.16;
  else if (isSynapse) alpha *= active ? (hov ? 0.48 : 0.22) : 0.05;
  else alpha *= active ? (hov ? 0.96 : (link.kind === "leaf" ? 0.44 : 0.78)) : 0.08;

  ctx.globalAlpha = alpha;
  if (isAmbient) {
    ctx.strokeStyle = light ? "rgba(30, 58, 110, 0.36)" : "rgba(186, 218, 255, 0.42)";
    ctx.lineWidth = 0.65;
  } else {
    ctx.strokeStyle = active && hov
      ? (light ? "#0071e3" : link.palette.accent)
      : (light ? "rgba(26, 62, 128, 0.34)" : link.palette.line);
    const baseW = link.kind === "primary" ? 1.15 : (link.kind === "secondary" ? 0.85 : 0.65);
    ctx.lineWidth = baseW * Math.min(1.25, (a.scale + b.scale) * 0.5);
  }

  ctx.beginPath();
  ctx.moveTo(a.sx, a.sy);
  ctx.quadraticCurveTo(mx, my, b.sx, b.sy);
  ctx.stroke();

  // Traveling synaptic light pulse along primary or hovered neural pathways
  if (!isAmbient && active && (link.kind === "primary" || (hov && link.kind !== "synapse"))) {
    const tRaw = (nowSec * (hov ? 0.55 : 0.22) + (link.phase || 0)) % 1;
    const t = tRaw * tRaw * (3 - 2 * tRaw); // smoothstep non-linear pulse speed
    const inv = 1 - t;
    const px = inv * inv * a.sx + 2 * inv * t * mx + t * t * b.sx;
    const py = inv * inv * a.sy + 2 * inv * t * my + t * t * b.sy;
    const pr = (hov ? 2.4 : 1.7) * Math.min(1.2, (a.scale + b.scale) * 0.5);
    ctx.globalAlpha = Math.sin(t * Math.PI) * (hov ? 0.95 : 0.65);
    ctx.fillStyle = light ? "#0071e3" : "#ffffff";
    ctx.beginPath();
    ctx.arc(px, py, pr, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawNeuralEndpoint(ctx, n, nowSec) {
  const p = n._proj;
  if (!p) return;
  const light = isLightGlassTheme();
  const hov = MM3D.hoveredNode;
  const isHover = hov === n;
  const related = isNodeRelated(n, hov);
  const s = Math.max(0.55, Math.min(1.45, p.scale));
  const ht = n._hoverT || 0;

  ctx.save();
  if (n.kind === "ambient") {
    ctx.globalAlpha = p.alpha * (hov ? 0.14 : 0.38);
    ctx.fillStyle = light ? "rgba(37, 74, 138, 0.52)" : "rgba(198, 224, 255, 0.68)";
    ctx.beginPath();
    ctx.arc(p.sx, p.sy, Math.max(1.0, 1.55 * s), 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
    return;
  }

  const baseR = n.kind === "core" ? 8.5 : (n.kind === "hub" ? 5.2 : (n.kind === "project" ? 3.2 : 2.1));
  const r = (baseR + ht * (n.kind === "leaf" ? 2.6 : 3.2)) * s;
  ctx.globalAlpha = related ? Math.min(1, p.alpha + ht * 0.3) : p.alpha * 0.16;

  // Soft outer luminous halo + minimalist glass ring
  const ringR = r + (n.kind === "core" ? 9 + Math.sin(nowSec * 1.8) * 2.2 : (n.kind === "hub" ? 5.5 + ht * 5 : 3.5 + ht * 4)) * s;
  if (n.kind === "core" || n.kind === "hub" || ht > 0.05) {
    const grad = ctx.createRadialGradient(p.sx, p.sy, r * 0.4, p.sx, p.sy, ringR * 1.7);
    grad.addColorStop(0, light ? "rgba(0, 113, 227, 0.28)" : n.palette.glow);
    grad.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(p.sx, p.sy, ringR * 1.7, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = light
      ? (isHover ? "#0071e3" : "rgba(15, 23, 42, 0.24)")
      : (isHover ? "#ffffff" : n.palette.accent);
    ctx.lineWidth = n.kind === "core" ? 1.15 : 0.9;
    ctx.beginPath();
    ctx.arc(p.sx, p.sy, ringR, 0, Math.PI * 2);
    ctx.stroke();
  }

  // Crisp luminous endpoint core
  ctx.fillStyle = n.kind === "core"
    ? (light ? "#0071e3" : "#ffffff")
    : (light ? (n.palette === NEURAL_REDLINE ? "#ff3b30" : "#0f172a") : (isHover ? "#ffffff" : n.palette.accent));
  ctx.beginPath();
  ctx.arc(p.sx, p.sy, r, 0, Math.PI * 2);
  ctx.fill();

  // Store generous ergonomic hit circle & ring radius for label pass
  n._hit = { x: p.sx, y: p.sy, r: Math.max(13, ringR + 6) };
  n._ringR = ringR;
  n._labelBox = null;
  ctx.restore();
}

function drawNeuralLabels(ctx, nodes) {
  const light = isLightGlassTheme();
  const hov = MM3D.hoveredNode;
  const prio = n => (hov === n ? 0 : n.kind === "core" ? 1 : n.kind === "hub" ? 2 : 3);
  const candidates = nodes
    .filter(n => n._proj && n.label && n.kind !== "ambient")
    .sort((a, b) => prio(a) - prio(b) || a._proj.z - b._proj.z);

  const placed = [];
  const collides = b => placed.some(o => !(b.x + b.w < o.x || b.x > o.x + o.w || b.y + b.h < o.y || b.y > o.y + o.h));

  candidates.forEach(n => {
    const p = n._proj;
    const isHover = hov === n;
    const related = isNodeRelated(n, hov);
    const wants = n.kind === "core" || n.kind === "hub"
      || (n.kind === "project" && (p.scale > 0.92 || (related && hov)))
      || (n.kind === "leaf" && isHover);
    if (!wants) return;

    const s = Math.max(0.82, Math.min(1.18, p.scale));
    const fSize = (n.kind === "core" ? 13.5 : (n.kind === "hub" ? 12.2 : 10.8)) * s;
    ctx.save();
    ctx.font = `${n.kind === "core" || isHover ? 600 : 500} ${fSize}px -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif`;
    const lw = ctx.measureText(n.label).width;
    const totalW = lw + (n.count > 1 ? 26 : 8);
    const ringR = n._ringR || 6;
    const tx = p.sx + ringR + 8 * s;
    const box = { x: tx - 4, y: p.sy - 11, w: totalW + 8, h: 22 };

    // De-overlap: defer colliding secondary labels cleanly so typography never clashes
    if (!isHover && n.kind !== "core" && collides(box)) { ctx.restore(); return; }
    placed.push(box);
    n._labelBox = box;

    ctx.globalAlpha = related ? Math.min(1, p.alpha + (n._hoverT || 0) * 0.3) : p.alpha * 0.16;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.fillStyle = light ? "rgba(15, 23, 42, 0.90)" : "rgba(246, 249, 255, 0.94)";
    ctx.fillText(n.label, tx, p.sy);
    if (n.count > 1) {
      ctx.font = `500 ${Math.max(9.5, fSize * 0.84)}px "SF Mono", ui-monospace, Consolas, monospace`;
      ctx.fillStyle = light ? "rgba(71, 85, 105, 0.72)" : "rgba(190, 208, 236, 0.56)";
      ctx.fillText(` ${n.count}`, tx + lw + 3, p.sy + 0.5);
    }
    ctx.restore();
  });
}
