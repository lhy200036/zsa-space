// ZSA SPACE · Clean Hierarchical 3D Neural Mind Map Layout
// Driven directly by full-database SQLite aggregates (TIME: Year->Project, CATEGORY: VI/3D/Video/PPT->Year, PROJECT->Category)
// Ordered radial sectors eliminate messy folder clutter & cross-branch spaghetti.

const CAT_COLORS = {
  "VI平面":   { accent: "#f0abfc", glow: "rgba(240, 171, 252, 0.42)", line: "rgba(240, 186, 252, 0.28)" },
  "3D空间":   { accent: "#64d2ff", glow: "rgba(100, 210, 255, 0.44)", line: "rgba(120, 215, 255, 0.30)" },
  "视频成片": { accent: "#fb923c", glow: "rgba(251, 146, 60, 0.42)",  line: "rgba(251, 165, 92, 0.28)"  },
  "策划PPT":  { accent: "#a78bfa", glow: "rgba(167, 139, 250, 0.44)", line: "rgba(178, 155, 255, 0.30)" },
  "CAD图纸":  { accent: "#5eead4", glow: "rgba(94, 234, 212, 0.42)",  line: "rgba(110, 236, 218, 0.28)" },
  "标书造价": { accent: "#ffd60a", glow: "rgba(255, 214, 10, 0.38)",  line: "rgba(255, 218, 60, 0.26)"  },
  "实景图库": { accent: "#93c5fd", glow: "rgba(147, 197, 253, 0.40)", line: "rgba(160, 204, 255, 0.28)" },
  "文档合同": { accent: "#cbd5e1", glow: "rgba(203, 213, 225, 0.36)", line: "rgba(203, 213, 225, 0.24)" },
  "财务红线": { accent: "#ff6961", glow: "rgba(255, 69, 58, 0.48)",   line: "rgba(255, 105, 97, 0.34)"  },
  "设计部":   { accent: "#64d2ff", glow: "rgba(100, 210, 255, 0.46)", line: "rgba(120, 215, 255, 0.32)" },
  "工程部":   { accent: "#5eead4", glow: "rgba(94, 234, 212, 0.42)",  line: "rgba(110, 236, 218, 0.28)" },
  "业务部":   { accent: "#a78bfa", glow: "rgba(167, 139, 250, 0.44)", line: "rgba(178, 155, 255, 0.30)" },
  "自媒体":   { accent: "#fb923c", glow: "rgba(251, 146, 60, 0.42)",  line: "rgba(251, 165, 92, 0.28)"  },
  "行政部":   { accent: "#93c5fd", glow: "rgba(147, 197, 253, 0.40)", line: "rgba(160, 204, 255, 0.28)" },
  "财务部":   { accent: "#ff6961", glow: "rgba(255, 69, 58, 0.48)",   line: "rgba(255, 105, 97, 0.34)"  },
  "中盛建筑": { accent: "#64d2ff", glow: "rgba(100, 210, 255, 0.46)", line: "rgba(120, 215, 255, 0.32)" },
  "维创文化": { accent: "#f0abfc", glow: "rgba(240, 171, 252, 0.44)", line: "rgba(240, 186, 252, 0.30)" },
  "海芯科技": { accent: "#5eead4", glow: "rgba(94, 234, 212, 0.44)",  line: "rgba(110, 236, 218, 0.30)" },
};
const NEURAL_PALETTE = [
  CAT_COLORS["3D空间"], CAT_COLORS["策划PPT"], CAT_COLORS["CAD图纸"],
  CAT_COLORS["VI平面"], CAT_COLORS["视频成片"], CAT_COLORS["实景图库"],
  CAT_COLORS["标书造价"], CAT_COLORS["文档合同"],
];
const NEURAL_REDLINE = CAT_COLORS["财务红线"];

function seededRand(seed) {
  let s = (seed * 9301 + 49297) % 233280;
  return () => { s = (s * 9301 + 49297) % 233280; return s / 233280; };
}

function pickPalette(label, idx) {
  if (label && label.includes("红线")) return NEURAL_REDLINE;
  if (CAT_COLORS[label]) return CAT_COLORS[label];
  return NEURAL_PALETTE[idx % NEURAL_PALETTE.length];
}

function build3DMindMapFromAggregate(agg, rootName) {
  const shortRoot = (rootName || "知识空间").split(/[\\/]/).filter(Boolean).pop() || "知识空间";
  const cleanCore = shortRoot.replace(/^demo_/, "").slice(0, 12);
  const nodes = [], links = [];
  const rand = seededRand((agg.total || 1) + (agg.lens || "").length * 31);

  const coreNode = {
    uid: "CORE", kind: "core", label: cleanCore, fullLabel: `${shortRoot} · 全部资料`,
    count: agg.total || 0, filter: {}, x: 0, y: 0, z: 0,
    palette: { accent: "#ffffff", glow: "rgba(180, 225, 255, 0.58)", line: "rgba(255, 255, 255, 0.30)" },
  };
  nodes.push(coreNode);

  const hubs = agg.hubs || [];
  const M = Math.max(1, hubs.length);
  const hubRadius = M <= 4 ? 230 : 268;
  const hubNodes = [];

  hubs.forEach((h, idx) => {
    // Clean ordered ring (latest year at top-front, clockwise by order — zero tangled randomness)
    const angle = (idx / M) * Math.PI * 2 - Math.PI / 2;
    const elev = Math.sin(idx * 1.45) * 58;
    const hx = Math.cos(angle) * hubRadius;
    const hz = Math.sin(angle) * hubRadius;
    const hy = elev;
    const pal = pickPalette(h.label, idx);

    const hub = {
      uid: `HUB_${agg.lens}_${h.rawKey || h.label}`, kind: "hub",
      label: h.label, fullLabel: h.label, count: h.count, filter: h.filter || {},
      x: hx, y: hy, z: hz, palette: pal,
    };
    nodes.push(hub); hubNodes.push(hub);
    links.push({ source: coreNode, target: hub, kind: "primary", palette: pal, phase: rand() });

    // Radiate sub-nodes cleanly outward inside this hub's own angular sector
    const subs = h.subs || [];
    const S = subs.length;
    const sectorSpan = Math.min(0.88, (Math.PI * 1.65) / M);
    subs.forEach((sub, j) => {
      const t = S <= 1 ? 0 : (j / (S - 1)) - 0.5;
      const subAngle = angle + t * sectorSpan;
      const subDist = 128 + (j % 2) * 28;
      const subElev = hy + (j - (S - 1) / 2) * 34;
      const px = hx + Math.cos(subAngle) * subDist;
      const pz = hz + Math.sin(subAngle) * subDist;
      const subPal = CAT_COLORS[sub.label] || pal;

      const proj = {
        uid: `SUB_${hub.uid}_${j}`, kind: "project", hubId: hub.uid,
        label: String(sub.label || "").slice(0, 14),
        fullLabel: `${h.label} / ${sub.label}`,
        count: sub.count, filter: sub.filter || {},
        x: px, y: subElev, z: pz, palette: subPal,
      };
      nodes.push(proj);
      links.push({ source: hub, target: proj, kind: "secondary", palette: subPal, phase: rand() });

      // Delicate pinpoint real file endpoints orbiting each project/category node
      (sub.leaves || []).forEach((lf, k) => {
        const la = subAngle + ((k - 1.5) * 0.42);
        const lr = 44 + (k % 2) * 18;
        const leaf = {
          uid: `LEAF_${lf.id}`, kind: "leaf", recordId: lf.id, hubId: hub.uid, projId: proj.uid,
          label: String(lf.filename || "").replace(/\.[^.]+$/, "").slice(0, 16),
          fullLabel: lf.filename, subMeta: `${lf.category || ""} · ${lf.entity || ""} · ${lf.year || ""}`,
          count: 1, x: px + Math.cos(la) * lr, y: subElev + ((k % 2 ? 1 : -1) * 18), z: pz + Math.sin(la) * lr,
          palette: subPal,
        };
        nodes.push(leaf);
        links.push({ source: proj, target: leaf, kind: "leaf", palette: subPal, phase: rand() });
      });
    });
  });

  // Clean subtle orbital backbone linking sequential hubs (e.g. 2026 -> 2025 -> 2024 timeline ring!)
  for (let i = 0; i < hubNodes.length - 1; i++) {
    links.push({ source: hubNodes[i], target: hubNodes[i + 1], kind: "synapse", palette: hubNodes[i].palette, phase: rand() });
  }

  // Subtle wide architectural depth star-lattice (low-key so real hierarchy stays 100% dominant)
  const stars = [];
  for (let c = 0; c < 110; c++) {
    const u = rand() * 2 - 1, a = rand() * Math.PI * 2;
    const rad = 290 + rand() * 260;
    const sq = Math.sqrt(1 - u * u);
    const cn = {
      uid: `STAR_${c}`, kind: "ambient", label: "", count: 0,
      x: sq * Math.cos(a) * rad * 1.24, y: u * rad * 0.72, z: sq * Math.sin(a) * rad * 1.05,
      palette: NEURAL_PALETTE[c % NEURAL_PALETTE.length],
    };
    nodes.push(cn); stars.push(cn);
  }
  for (let c = 0; c < stars.length; c++) {
    let deg = 0;
    for (let k = c + 1; k < stars.length && deg < 2; k++) {
      if (Math.hypot(stars[c].x - stars[k].x, stars[c].y - stars[k].y, stars[c].z - stars[k].z) < 155) {
        links.push({ source: stars[c], target: stars[k], kind: "ambient", palette: stars[c].palette, phase: rand() });
        deg++;
      }
    }
  }
  return { nodes, links };
}

// Local fallback when server aggregate hasn't arrived yet
function build3DMindMapGraph(records, rootName, lens = "TIME") {
  const hubMap = new Map();
  (records || []).forEach(r => {
    const hk = lens === "CATEGORY" ? (r.media_category || "文档合同")
      : lens === "PROJECT" ? (r.project_name || "待归属项目")
      : lens === "ENTITY" ? (r.dim1_entity || "待定归属")
      : lens === "SECURITY" ? (r.dim8_security || "L1")
      : String(r.dim5_year || "2026");
    if (!hubMap.has(hk)) hubMap.set(hk, []);
    hubMap.get(hk).push(r);
  });
  const sorted = Array.from(hubMap.entries()).sort((a, b) =>
    lens === "TIME" ? Number(b[0]) - Number(a[0]) : b[1].length - a[1].length
  ).slice(0, 9);
  const hubs = sorted.map(([hk, items]) => {
    const subMap = new Map();
    items.forEach(r => {
      const sk = lens === "TIME" ? (r.project_name || r.media_category || "其他")
        : lens === "CATEGORY" ? String(r.dim5_year || "2026")
        : (r.media_category || "文档合同");
      if (!subMap.has(sk)) subMap.set(sk, []);
      subMap.get(sk).push(r);
    });
    const hubFk = lens === "TIME" ? "year" : lens === "CATEGORY" ? "category" : lens === "PROJECT" ? "project" : lens === "ENTITY" ? "entity" : "security";
    const subFk = lens === "TIME" ? "project" : lens === "CATEGORY" ? "year" : "category";
    return {
      label: lens === "TIME" && /^\d{4}$/.test(hk) ? `${hk}年` : hk,
      rawKey: hk, count: items.length, filter: { [hubFk]: hk },
      subs: Array.from(subMap.entries()).sort((a, b) => b[1].length - a[1].length).slice(0, 6).map(([sk, list]) => ({
        label: subFk === "year" && /^\d{4}$/.test(sk) ? `${sk}年` : sk,
        rawKey: sk, count: list.length, filter: { [hubFk]: hk, [subFk]: sk },
        leaves: list.slice(0, 4).map(r => ({ id: r.id, filename: r.filename, entity: r.dim1_entity, year: r.dim5_year, category: r.media_category })),
      })),
    };
  });
  return build3DMindMapFromAggregate({ total: (records || []).length, lens, hubs }, rootName);
}
