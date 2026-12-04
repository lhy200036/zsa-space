// ZSA SPACE · 3D Neural Mind Map Engine with Non-Linear Spring Morphing & Camera Physics
const MM3D = {
  canvas: null, ctx: null,
  nodes: [], links: [],
  rotX: -0.22, rotY: 0.32,
  targetRotX: null, targetRotY: null,
  velX: 0, velY: 0,
  zoom: 0.92, targetZoom: 1.0, zoomVel: 0,
  parX: 0, parY: 0, targetParX: 0, targetParY: 0,
  autoOrbit: true,
  dragging: false, dragMoved: false, lastX: 0, lastY: 0,
  hoveredNode: null,
  lastTime: 0,
  rafId: null,
};

function setMindMapGraph(newNodes, newLinks) {
  const prevPos = new Map();
  MM3D.nodes.forEach(n => prevPos.set(n.uid, { x: n._ax ?? n.x, y: n._ay ?? n.y, z: n._az ?? n.z }));
  newNodes.forEach(n => {
    const prev = prevPos.get(n.uid);
    // Non-linear spring morph from previous position (or blossom outward from origin on first load)
    n._ax = prev ? prev.x : n.x * 0.18;
    n._ay = prev ? prev.y : n.y * 0.18;
    n._az = prev ? prev.z : n.z * 0.18;
    n._vx = 0; n._vy = 0; n._vz = 0;
    n._hoverT = 0; n._hoverVel = 0;
  });
  MM3D.nodes = newNodes;
  MM3D.links = newLinks;
}

function project3D(px, py, pz, cx, cy) {
  const ry = MM3D.rotY + MM3D.parX;
  const rx = MM3D.rotX + MM3D.parY;
  const cosY = Math.cos(ry), sinY = Math.sin(ry);
  const x1 = px * cosY - pz * sinY;
  const z1 = px * sinY + pz * cosY;
  const cosX = Math.cos(rx), sinX = Math.sin(rx);
  const y2 = py * cosX - z1 * sinX;
  const z2 = py * sinX + z1 * cosX;

  const fov = 920;
  const depth = fov + z2;
  if (depth < 140) return null;
  const scale = (fov / depth) * MM3D.zoom;
  const alpha = Math.max(0.22, Math.min(1, 1.15 - (z2 + 380) / 1050));
  return { sx: cx + x1 * scale, sy: cy + y2 * scale, z: z2, scale, alpha };
}

function renderMindMapFrame(ts) {
  if (!MM3D.canvas) return;
  if (window.__MG_ACTIVE) { MM3D.lastTime = 0; MM3D.rafId = requestAnimationFrame(renderMindMapFrame); return; }
  const nowSec = (ts || performance.now()) * 0.001;
  const dt = Math.min(0.05, Math.max(0.008, MM3D.lastTime ? (nowSec - MM3D.lastTime) : 0.016));
  MM3D.lastTime = nowSec;

  const cvs = MM3D.canvas, ctx = MM3D.ctx;
  const dpr = window.devicePixelRatio || 1;
  const cw = cvs.clientWidth || window.innerWidth;
  const ch = cvs.clientHeight || window.innerHeight;
  if (cvs.width !== Math.round(cw * dpr) || cvs.height !== Math.round(ch * dpr)) {
    cvs.width = Math.round(cw * dpr); cvs.height = Math.round(ch * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cw, ch);

  // Camera non-linear damped spring & inertia
  if (MM3D.targetRotX !== null) {
    MM3D.rotX += (MM3D.targetRotX - MM3D.rotX) * 0.12;
    MM3D.rotY += (MM3D.targetRotY - MM3D.rotY) * 0.12;
    if (Math.abs(MM3D.targetRotX - MM3D.rotX) < 0.002 && Math.abs(MM3D.targetRotY - MM3D.rotY) < 0.002) {
      MM3D.targetRotX = null; MM3D.targetRotY = null;
    }
  } else if (!MM3D.dragging) {
    if (MM3D.autoOrbit && !MM3D.hoveredNode) MM3D.rotY += 0.0012;
    MM3D.rotY += MM3D.velY;
    MM3D.rotX = Math.max(-1.05, Math.min(1.05, MM3D.rotX + MM3D.velX));
    MM3D.velX *= 0.91; MM3D.velY *= 0.91;
  }
  const zSpr = stepSpring(MM3D.zoom, MM3D.zoomVel, MM3D.targetZoom, 95, 11.5, dt);
  MM3D.zoom = zSpr.val; MM3D.zoomVel = zSpr.vel;
  MM3D.parX += (MM3D.targetParX - MM3D.parX) * 0.07;
  MM3D.parY += (MM3D.targetParY - MM3D.parY) * 0.07;

  const cx = cw * 0.5, cy = ch * 0.50;
  drawSpatialOrbitalMesh(ctx, cx, cy, project3D);

  // Per-node spring morph & elastic hover bloom
  MM3D.nodes.forEach(n => {
    const sx = stepSpring(n._ax ?? n.x, n._vx || 0, n.x, 42, 7.6, dt);
    const sy = stepSpring(n._ay ?? n.y, n._vy || 0, n.y, 42, 7.6, dt);
    const sz = stepSpring(n._az ?? n.z, n._vz || 0, n.z, 42, 7.6, dt);
    n._ax = sx.val; n._vx = sx.vel; n._ay = sy.val; n._vy = sy.vel; n._az = sz.val; n._vz = sz.vel;
    const hs = stepSpring(n._hoverT || 0, n._hoverVel || 0, MM3D.hoveredNode === n ? 1 : 0, 150, 11, dt);
    n._hoverT = Math.max(0, hs.val); n._hoverVel = hs.vel;
    n._proj = project3D(n._ax, n._ay, n._az, cx, cy);
  });

  MM3D.links.forEach(lk => drawNeuralFilament(ctx, lk, nowSec));
  const sorted = MM3D.nodes.filter(n => n._proj).sort((a, b) => b._proj.z - a._proj.z);
  sorted.forEach(n => drawNeuralEndpoint(ctx, n, nowSec));
  drawNeuralLabels(ctx, sorted);

  updateMindMapTooltip(MM3D.hoveredNode, { width: cw, height: ch });
  MM3D.rafId = requestAnimationFrame(renderMindMapFrame);
}

function bind3DMindMapEvents(canvas) {
  if (MM3D.canvas === canvas) return;
  MM3D.canvas = canvas;
  MM3D.ctx = canvas.getContext("2d");

  const pickAt = (mx, my) => {
    const front = MM3D.nodes.filter(n => n._proj && n.kind !== "ambient").sort((a, b) => a._proj.z - b._proj.z);
    return front.find(n => {
      if (n._hit && Math.hypot(mx - n._hit.x, my - n._hit.y) <= n._hit.r) return true;
      const lb = n._labelBox;
      return lb && mx >= lb.x && mx <= lb.x + lb.w && my >= lb.y && my <= lb.y + lb.h;
    }) || null;
  };

  canvas.addEventListener("mousedown", e => {
    MM3D.dragging = true; MM3D.dragMoved = false;
    MM3D.targetRotX = null; MM3D.targetRotY = null;
    MM3D.lastX = e.clientX; MM3D.lastY = e.clientY;
  });
  window.addEventListener("mousemove", e => {
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    if (MM3D.dragging) {
      const dx = e.clientX - MM3D.lastX, dy = e.clientY - MM3D.lastY;
      if (Math.hypot(dx, dy) > 3) MM3D.dragMoved = true;
      MM3D.velY = dx * 0.0046; MM3D.velX = dy * 0.0046;
      MM3D.rotY += MM3D.velY;
      MM3D.rotX = Math.max(-1.05, Math.min(1.05, MM3D.rotX + MM3D.velX));
      MM3D.lastX = e.clientX; MM3D.lastY = e.clientY;
      canvas.style.cursor = "grabbing";
    } else if (mx >= 0 && my >= 0 && mx <= rect.width && my <= rect.height) {
      MM3D.targetParX = ((mx / Math.max(1, rect.width)) - 0.5) * 0.09;
      MM3D.targetParY = ((my / Math.max(1, rect.height)) - 0.5) * 0.07;
      MM3D.hoveredNode = pickAt(mx, my);
      canvas.style.cursor = MM3D.hoveredNode ? "pointer" : "grab";
    }
  });
  window.addEventListener("mouseup", () => { MM3D.dragging = false; });
  canvas.addEventListener("wheel", e => {
    e.preventDefault();
    MM3D.targetZoom = Math.max(0.55, Math.min(2.15, MM3D.targetZoom * (e.deltaY < 0 ? 1.11 : 0.90)));
  }, { passive: false });
  canvas.addEventListener("click", e => {
    if (MM3D.dragMoved) return;
    const rect = canvas.getBoundingClientRect();
    const hit = pickAt(e.clientX - rect.left, e.clientY - rect.top);
    if (hit && typeof enterSpaceFromMindMap === "function") enterSpaceFromMindMap(hit);
  });
  if (!MM3D.rafId) renderMindMapFrame();
}

function reset3DCamera() {
  MM3D.targetRotX = -0.22; MM3D.targetRotY = 0.32;
  MM3D.targetZoom = 1.0; MM3D.velX = 0; MM3D.velY = 0;
}
