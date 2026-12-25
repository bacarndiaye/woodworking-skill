# Interactive 3D model — coordinate frame, engine, and fallback template

Generates a **standalone HTML 3D viewer** with orbit, pan, zoom, preset views (Iso/Front/Side/Top),
exploded view, X-Ray transparency, part hide/show, dimensions toggle, and grouped legend.

## Preferred path: generate from `project.json`

Whenever shell execution is available, **do not hand-copy the HTML template**: run the bundled
engine so the 3D model, 2D SVG plans, cut list, and cutting diagrams come from the exact same JSON
and are checked for 3D collisions:

```bash
python3 scripts/woodwork_engine.py build project.json --out ./build --strict
```

This writes `build/model-3d.html` directly. Present or save it according to the active environment
(e.g., workspace file, link, or artifact — never assume a platform-specific path).

## Coordinate frame (right-handed, Three.js native)

Origin `(0, 0, 0)` sits at the **back – bottom – left** exterior corner of the piece:

- **+X** = width (to the right)
- **+Y** = height (upward)
- **+Z** = depth (**toward the FRONT / viewer**)

Each part is an axis-aligned box defined by its minimum corner `(x, y, z)` and extents `(w, h, d)`
in mm:

```js
{ ref:"A", name:"Left side", x:0, y:0, z:8, w:18, h:1800, d:292,
  cut_l:1800, cut_w:292, t:18, mat:"melamine", edge_banding:"L1", notes:"Front edge banded" }
```

Placement rules (preventing Z-fighting and physical collisions):
- **Back panel**: surface-mounted at `z = 0, d = t_back` (with sides starting at `z = t_back`,
  depth `D - t_back`), or grooved inside the sides (e.g. `z = 10, d = t_back` with matching groove
  clearance; mark `allow_overlap: true` in `project.json` if modeling groove penetration).
- **Adjustable shelves**: recessed from the back panel (`z = t_back + 10`) and flush with the front
  edge (`d = D - t_back - 10`), width `inside_w - 2` (`x = side_t + 1`).
- **Doors / drawer fronts**: overlay fronts sit in front of the carcass at `z = carcass_d + 2`
  (2 mm bumper gap); inset fronts sit inside the opening at `z = carcass_d - front_t`. Give fronts
  a distinct `col: "#rrggbb"` when helpful.
- **Materials (`mat`)**: `"melamine"`, `"mdf"`, `"plywood"`, `"osb"`, `"particleboard"`,
  `"solidwood"`, `"oak"`, `"beech"`, `"ash"`, `"pine"`, `"walnut"`. Optional `col: "#rrggbb"`
  overrides the default color.

## Quality checks

- One object in `PARTS` per physical piece (two sides = two objects sharing `ref: "A"`). The legend
  automatically groups repeated `ref` codes and cycles through matching pieces on click.
- Zero unintentional overlap between parts.
- The auto-computed `"W × H × D"` banner in the top-left panel must equal the declared overall
  envelope in the build package.

## Manual fallback template (no-shell environments only)

If no shell is available to run `scripts/woodwork_engine.py`, create a standalone `.html` file from
the template below, replacing only `TITLE` and `PARTS`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>3D Model — Bookcase 800 × 1800 × 300</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  html,body{width:100%;height:100%;overflow:hidden;background:#0f1422;
    font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#e8ecf4}
  #app{position:fixed;inset:0}
  canvas{display:block;touch-action:none}
  .panel{position:absolute;background:rgba(18,24,40,.92);backdrop-filter:blur(8px);
    border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:13px 15px;z-index:10}
  #ctrl{top:14px;left:14px;width:252px}
  #ctrl h1{font-size:15px;font-weight:700;margin-bottom:2px}
  #ctrl .sub{font-size:11px;opacity:.65;margin-bottom:10px;font-variant-numeric:tabular-nums}
  .row{display:flex;gap:6px;margin-bottom:7px}
  button{flex:1;cursor:pointer;border:1px solid rgba(255,255,255,.12);
    background:rgba(255,255,255,.06);color:#e8ecf4;border-radius:8px;
    padding:7px 6px;font-size:11.5px;font-weight:600;transition:.15s}
  button:hover{background:rgba(255,255,255,.15)}
  button.on{background:#3b82f6;border-color:#3b82f6;color:#fff}
  button:disabled{opacity:.38;cursor:default}
  .slabel{display:flex;justify-content:space-between;font-size:11px;opacity:.75;margin:6px 0 3px}
  input[type=range]{width:100%;accent-color:#3b82f6}
  #info{bottom:14px;left:14px;width:252px;font-size:12px;line-height:1.45}
  #info .pick{opacity:.62}
  #info b{color:#7dd3fc}
  #info .dim{font-variant-numeric:tabular-nums;font-weight:700;color:#fff;font-size:13px}
  #info .meta{font-size:11px;opacity:.75;margin-top:3px}
  #info .act{display:flex;gap:6px;margin-top:8px}
  #legend{top:14px;right:14px;width:236px;max-height:74vh;overflow:auto;font-size:11.5px}
  #legend h2{font-size:12px;margin-bottom:8px;opacity:.85;display:flex;justify-content:space-between;align-items:center}
  #legend .it{display:flex;align-items:center;gap:8px;padding:5px 6px;border-radius:7px;cursor:pointer}
  #legend .it:hover{background:rgba(255,255,255,.08)}
  #legend .it.active{background:rgba(59,130,246,.28);outline:1px solid rgba(96,165,250,.5)}
  #legend .it.dimmed{opacity:.4;text-decoration:line-through}
  #legend .sw{width:13px;height:13px;border-radius:3px;flex:none;border:1px solid rgba(0,0,0,.35)}
  #legend .nm{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #legend .q{opacity:.65;font-variant-numeric:tabular-nums;font-size:10.5px}
  #legToggle{display:none;position:absolute;top:14px;right:14px;z-index:12;width:auto;padding:8px 12px}
  .hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);
    font-size:11px;opacity:.48;text-align:center;pointer-events:none;white-space:nowrap}
  #err{display:none;position:fixed;inset:0;place-items:center;padding:24px;text-align:center;z-index:20}
  @media(max-width:720px){
    #ctrl,#info{width:205px}
    #legend{display:none;top:54px;max-height:60vh}
    #legend.open{display:block}
    #legToggle{display:block}
    .hint{display:none}
  }
</style>
</head>
<body>
<div id="app"></div>
<div id="err"><div class="panel" style="max-width:420px"><b>3D viewer unavailable</b><br><br>Three.js could not load (offline or CDN blocked) or WebGL is disabled in this browser.</div></div>

<div class="panel" id="ctrl">
  <h1 id="title">Bookcase</h1>
  <div class="sub" id="overall">— mm W × — mm H × — mm D</div>
  <div class="row">
    <button id="vIso" class="on">Iso</button>
    <button id="vFront">Front</button>
    <button id="vSide">Side</button>
    <button id="vTop">Top</button>
  </div>
  <div class="row">
    <button id="dims" class="on">Dimensions</button>
    <button id="xray">X-Ray</button>
    <button id="showAll" disabled>Show all</button>
  </div>
  <div class="slabel"><span>Exploded view</span><span id="expVal">0%</span></div>
  <input type="range" id="explode" min="0" max="100" value="0">
</div>

<div class="panel" id="info"><span class="pick">Click a part to inspect dimensions, edge banding, and notes.</span></div>
<button id="legToggle">Parts</button>
<div class="panel" id="legend"><h2><span>Parts (grouped)</span><span id="partCount" style="opacity:.6"></span></h2><div id="leglist"></div></div>
<div class="hint">Drag to rotate · Right-drag / Shift+drag to pan · Scroll / pinch to zoom · Click a part</div>

<script src="https://cdn.jsdelivr.net/npm/three@0.147.0/build/three.min.js"></script>
<script>
(function boot(){
  if (typeof THREE !== 'undefined') { initViewer(); return; }
  const fb = document.createElement('script');
  fb.src = 'https://cdnjs.cloudflare.com/ajax/libs/three.js/0.147.0/three.min.js';
  fb.onload = () => typeof THREE !== 'undefined' ? initViewer() : showErr();
  fb.onerror = showErr;
  document.head.appendChild(fb);
})();
function showErr(){ document.getElementById('err').style.display = 'grid'; }

function initViewer(){
/* ================= 1. FURNITURE DATA (replace per project) =================
   Origin = back-bottom-left; +X right, +Y up, +Z toward FRONT viewer. */
const TITLE = "Bookcase 800 × 1800 × 300";
const E = 18, B = 8;
const W = 800, H = 1800, D = 300;
const inW = W - 2*E, carD = D - B;
const PARTS = [
  { ref:"F", name:"Back panel",        x:0,   y:0,    z:0,  w:W,     h:H,  d:B,      cut_l:1800, cut_w:800, t:8,  mat:"plywood",  edge_banding:"—",  notes:"Surface-mounted rear" },
  { ref:"A", name:"Left side",         x:0,   y:0,    z:B,  w:E,     h:H,  d:carD,   cut_l:1800, cut_w:292, t:18, mat:"melamine", edge_banding:"L1", notes:"Front edge banded" },
  { ref:"A", name:"Right side",        x:W-E, y:0,    z:B,  w:E,     h:H,  d:carD,   cut_l:1800, cut_w:292, t:18, mat:"melamine", edge_banding:"L1", notes:"Front edge banded" },
  { ref:"B", name:"Bottom",            x:E,   y:0,    z:B,  w:inW,   h:E,  d:carD,   cut_l:764,  cut_w:292, t:18, mat:"melamine", edge_banding:"L1", notes:"Captured between sides" },
  { ref:"B", name:"Top",               x:E,   y:H-E,  z:B,  w:inW,   h:E,  d:carD,   cut_l:764,  cut_w:292, t:18, mat:"melamine", edge_banding:"L1", notes:"Captured between sides" },
  { ref:"C", name:"Fixed shelf",       x:E,   y:891,  z:B,  w:inW,   h:E,  d:carD-2, cut_l:764,  cut_w:290, t:18, mat:"melamine", edge_banding:"L1", notes:"Mid-height brace" },
  { ref:"D", name:"Adjustable shelf 1",x:E+1, y:300,  z:18, w:inW-2, h:E,  d:280,    cut_l:762,  cut_w:280, t:18, mat:"melamine", edge_banding:"L1", notes:"On 5 mm shelf pins" },
  { ref:"D", name:"Adjustable shelf 2",x:E+1, y:595,  z:18, w:inW-2, h:E,  d:280,    cut_l:762,  cut_w:280, t:18, mat:"melamine", edge_banding:"L1", notes:"On 5 mm shelf pins" },
  { ref:"D", name:"Adjustable shelf 3",x:E+1, y:1190, z:18, w:inW-2, h:E,  d:280,    cut_l:762,  cut_w:280, t:18, mat:"melamine", edge_banding:"L1", notes:"On 5 mm shelf pins" },
  { ref:"D", name:"Adjustable shelf 4",x:E+1, y:1485, z:18, w:inW-2, h:E,  d:280,    cut_l:762,  cut_w:280, t:18, mat:"melamine", edge_banding:"L1", notes:"On 5 mm shelf pins" }
];

const MAT = {
  melamine:0xe9e2d4, mdf:0xc9a36a, plywood:0xe3c089, osb:0xd8b779,
  solidwood:0xcaa472, oak:0xc8a36b, beech:0xe2c79b, ash:0xdcc9a8,
  pine:0xe6cf9e, walnut:0x6b4a32, particleboard:0xd6cbb8
};
const colorOf = p => p.col ? new THREE.Color(p.col) : new THREE.Color(MAT[p.mat] ?? 0xcccccc);

const app = document.getElementById('app');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0f1422);
const camera = new THREE.PerspectiveCamera(40, innerWidth/innerHeight, 1, 100000);
let renderer;
try { renderer = new THREE.WebGLRenderer({antialias:true}); } catch (e) { showErr(); throw e; }
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
app.appendChild(renderer.domElement);

scene.add(new THREE.HemisphereLight(0xffffff, 0x33384a, 0.9));
const key = new THREE.DirectionalLight(0xffffff, 0.8); key.position.set(1.1, 1.7, 1.3); scene.add(key);
const fill = new THREE.DirectionalLight(0xffffff, 0.35); fill.position.set(-1.1, 0.5, -0.9); scene.add(fill);
scene.add(new THREE.AmbientLight(0xffffff, 0.18));

let minX=1e9, minY=1e9, minZ=1e9, maxX=-1e9, maxY=-1e9, maxZ=-1e9;
PARTS.forEach(p=>{
  minX=Math.min(minX,p.x); minY=Math.min(minY,p.y); minZ=Math.min(minZ,p.z);
  maxX=Math.max(maxX,p.x+p.w); maxY=Math.max(maxY,p.y+p.h); maxZ=Math.max(maxZ,p.z+p.d);
});
const center = new THREE.Vector3((minX+maxX)/2, (minY+maxY)/2, (minZ+maxZ)/2);
const span = Math.max(maxX-minX, maxY-minY, maxZ-minZ, 200);

const meshes = [];
PARTS.forEach((p, idx)=>{
  const g = new THREE.BoxGeometry(p.w, p.h, p.d);
  const col = colorOf(p);
  const m = new THREE.MeshStandardMaterial({color:col, roughness:0.72, metalness:0.0});
  const mesh = new THREE.Mesh(g, m);
  const base = new THREE.Vector3(p.x+p.w/2, p.y+p.h/2, p.z+p.d/2);
  mesh.position.copy(base);
  const edgeMat = new THREE.LineBasicMaterial({color:0x1e2433, transparent:true, opacity:0.55});
  mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(g), edgeMat));
  mesh.userData = {p, idx, base, baseColor:col.clone(), edgeMat};
  scene.add(mesh); meshes.push(mesh);
});

const grid = new THREE.GridHelper(Math.max(span*3, 1500), 24, 0x2a3146, 0x1b2030);
grid.position.set(center.x, minY-0.5, center.z); scene.add(grid);

function textSprite(txt, worldW){
  const pad=10, fs=40; const c=document.createElement('canvas'); const x=c.getContext('2d');
  x.font=`bold ${fs}px sans-serif`; const tw=x.measureText(txt).width;
  c.width=tw+pad*2; c.height=fs+pad*2;
  x.font=`bold ${fs}px sans-serif`; x.fillStyle='rgba(15,20,34,.92)';
  const r=12; x.beginPath();
  x.moveTo(r,0);x.arcTo(c.width,0,c.width,c.height,r);x.arcTo(c.width,c.height,0,c.height,r);
  x.arcTo(0,c.height,0,0,r);x.arcTo(0,0,c.width,0,r);x.closePath();x.fill();
  x.fillStyle='#bfe3ff';x.textAlign='center';x.textBaseline='middle';
  x.fillText(txt,c.width/2,c.height/2);
  const tex=new THREE.CanvasTexture(c); tex.minFilter=THREE.LinearFilter;
  const s=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,depthTest:false,transparent:true}));
  s.scale.set(worldW, worldW*c.height/c.width, 1); s.renderOrder=999; return s;
}
const dimGroup = new THREE.Group(); scene.add(dimGroup);
function dimLine(a, b, label){
  const mat=new THREE.LineBasicMaterial({color:0x5b9cff, depthTest:false, transparent:true});
  const ln=new THREE.Line(new THREE.BufferGeometry().setFromPoints([a,b]), mat);
  ln.renderOrder=998; dimGroup.add(ln);
  const dir=new THREE.Vector3().subVectors(b,a).normalize();
  const up=Math.abs(dir.y)>0.9 ? new THREE.Vector3(1,0,0) : new THREE.Vector3(0,1,0);
  const t=new THREE.Vector3().crossVectors(dir,up).normalize().multiplyScalar(span*0.02);
  [a,b].forEach(pt=>{
    const tl=new THREE.Line(new THREE.BufferGeometry().setFromPoints([pt.clone().add(t), pt.clone().sub(t)]), mat);
    tl.renderOrder=998; dimGroup.add(tl);
  });
  const mid=new THREE.Vector3().addVectors(a,b).multiplyScalar(0.5);
  const sp=textSprite(label+" mm", span*0.16);
  sp.position.copy(mid).add(t.clone().normalize().multiplyScalar(span*0.05));
  dimGroup.add(sp);
}
const off = span * 0.10;
dimLine(new THREE.Vector3(minX, minY-off, maxZ+off), new THREE.Vector3(maxX, minY-off, maxZ+off), (maxX-minX).toFixed(0));
dimLine(new THREE.Vector3(minX-off, minY, maxZ+off), new THREE.Vector3(minX-off, maxY, maxZ+off), (maxY-minY).toFixed(0));
dimLine(new THREE.Vector3(minX-off, minY-off, minZ), new THREE.Vector3(minX-off, minY-off, maxZ), (maxZ-minZ).toFixed(0));

let theta=0.55, phi=1.18, radius=span*1.9;
const target = center.clone();
function updateCam(){
  camera.position.set(
    target.x + radius*Math.sin(phi)*Math.sin(theta),
    target.y + radius*Math.cos(phi),
    target.z + radius*Math.sin(phi)*Math.cos(theta)
  );
  camera.lookAt(target);
}
updateCam();

const cv = renderer.domElement;
cv.addEventListener('contextmenu', e => e.preventDefault());
const pointers = new Map();
let dragMode = null, px = 0, py = 0, moved = false, pinchDist = 0;

cv.addEventListener('pointerdown', e=>{
  pointers.set(e.pointerId, {x:e.clientX, y:e.clientY});
  cv.setPointerCapture(e.pointerId);
  if (pointers.size === 1) {
    dragMode = (e.button === 2 || e.shiftKey) ? 'pan' : 'orbit';
    px = e.clientX; py = e.clientY; moved = false;
  } else if (pointers.size === 2) {
    dragMode = 'pinch';
    const [a, b] = [...pointers.values()];
    pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
    moved = true;
  }
});
cv.addEventListener('pointermove', e=>{
  if (!pointers.has(e.pointerId)) return;
  pointers.set(e.pointerId, {x:e.clientX, y:e.clientY});
  if (dragMode === 'pinch' && pointers.size === 2) {
    const [a, b] = [...pointers.values()];
    const d = Math.hypot(a.x - b.x, a.y - b.y);
    if (pinchDist > 0 && d > 0) {
      radius = Math.max(span*0.35, Math.min(span*6, radius * (pinchDist / d)));
      updateCam();
    }
    pinchDist = d; return;
  }
  if (!dragMode || pointers.size !== 1) return;
  const dx = e.clientX - px, dy = e.clientY - py;
  px = e.clientX; py = e.clientY;
  if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
  if (dragMode === 'orbit') {
    theta -= dx * 0.008; phi = Math.max(0.08, Math.min(Math.PI-0.08, phi - dy * 0.008));
  } else if (dragMode === 'pan') {
    const scale = radius * 0.0014;
    const fwd = new THREE.Vector3().subVectors(target, camera.position).normalize();
    const right = new THREE.Vector3().crossVectors(fwd, new THREE.Vector3(0,1,0)).normalize();
    const up = new THREE.Vector3().crossVectors(right, fwd).normalize();
    target.addScaledVector(right, -dx*scale).addScaledVector(up, dy*scale);
  }
  updateCam();
});
function endPointer(e){
  const wasSingle = pointers.size === 1 && dragMode === 'orbit';
  pointers.delete(e.pointerId);
  if (pointers.size === 0) { if (wasSingle && !moved) pick(e); dragMode = null; pinchDist = 0; }
}
cv.addEventListener('pointerup', endPointer);
cv.addEventListener('pointercancel', endPointer);
cv.addEventListener('wheel', e=>{
  e.preventDefault();
  radius = Math.max(span*0.35, Math.min(span*6, radius * (1 + Math.sign(e.deltaY)*0.12)));
  updateCam();
}, {passive:false});

const ray = new THREE.Raycaster(), m2 = new THREE.Vector2();
let selected = null, xrayOn = false;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function applyMaterialState(mesh){
  const isSel = mesh === selected;
  mesh.material.emissive.setHex(isSel ? 0x1e40af : 0x000000);
  mesh.material.transparent = xrayOn && !isSel;
  mesh.material.opacity = (xrayOn && !isSel) ? 0.22 : 1.0;
  mesh.material.depthWrite = !(xrayOn && !isSel);
  mesh.userData.edgeMat.color.setHex(isSel ? 0x60a5fa : 0x1e2433);
  mesh.userData.edgeMat.opacity = isSel ? 1.0 : (xrayOn ? 0.35 : 0.55);
}
function refreshShowAllBtn(){
  const n = meshes.filter(m => !m.visible).length;
  const btn = document.getElementById('showAll');
  btn.disabled = n === 0; btn.textContent = n ? `Show (${n})` : 'Show all';
  updateLegendState();
}
function selectMesh(mesh){
  const prev = selected; selected = mesh;
  if (prev) applyMaterialState(prev);
  if (mesh) {
    applyMaterialState(mesh);
    const p = mesh.userData.p;
    const cutDim = (p.cut_l && p.cut_w && p.t)
      ? `${p.cut_l} × ${p.cut_w} × ${p.t} mm (L × W × T)`
      : `${p.w} × ${p.h} × ${p.d} mm (W × H × D)`;
    const eb = p.edge_banding && p.edge_banding !== '—' ? ` · Edge: ${esc(p.edge_banding)}` : '';
    const note = p.notes ? `<div class="meta">${esc(p.notes)}</div>` : '';
    document.getElementById('info').innerHTML =
      `<b>${esc(p.ref)} — ${esc(p.name)}</b><br><span class="dim">${esc(cutDim)}</span>`+
      `<div class="meta">Material: ${esc(p.mat)}${eb}</div>${note}`+
      `<div class="act"><button id="hideSel">Hide part</button><button id="clearSel">Deselect</button></div>`;
    document.getElementById('hideSel').onclick = () => { mesh.visible = false; selectMesh(null); refreshShowAllBtn(); };
    document.getElementById('clearSel').onclick = () => selectMesh(null);
  } else {
    document.getElementById('info').innerHTML = '<span class="pick">Click a part to inspect dimensions, edge banding, and notes.</span>';
  }
  updateLegendState();
}
function pick(e){
  const r = cv.getBoundingClientRect();
  m2.x = ((e.clientX-r.left)/r.width)*2-1; m2.y = -((e.clientY-r.top)/r.height)*2+1;
  ray.setFromCamera(m2, camera);
  const hit = ray.intersectObjects(meshes.filter(m => m.visible), false);
  selectMesh(hit.length ? hit[0].object : null);
}

document.getElementById('title').textContent = TITLE;
document.getElementById('overall').textContent =
  `${(maxX-minX).toFixed(0)} mm W × ${(maxY-minY).toFixed(0)} mm H × ${(maxZ-minZ).toFixed(0)} mm D`;
document.getElementById('partCount').textContent = `${PARTS.length} pcs`;

const viewBtns = ['vIso','vFront','vSide','vTop'];
function setView(id, t, p){
  theta=t; phi=p; radius=span*1.9; target.copy(center); updateCam();
  viewBtns.forEach(b => document.getElementById(b).classList.toggle('on', b === id));
}
document.getElementById('vIso').onclick   = () => setView('vIso', 0.55, 1.18);
document.getElementById('vFront').onclick = () => setView('vFront', 0, Math.PI/2);
document.getElementById('vSide').onclick  = () => setView('vSide', Math.PI/2, Math.PI/2);
document.getElementById('vTop').onclick   = () => setView('vTop', 0, 0.08);
const dbtn = document.getElementById('dims');
dbtn.onclick = () => { dimGroup.visible = !dimGroup.visible; dbtn.classList.toggle('on', dimGroup.visible); };
const xbtn = document.getElementById('xray');
xbtn.onclick = () => { xrayOn = !xrayOn; xbtn.classList.toggle('on', xrayOn); meshes.forEach(applyMaterialState); };
document.getElementById('showAll').onclick = () => { meshes.forEach(m => { m.visible = true; }); refreshShowAllBtn(); };
document.getElementById('explode').oninput = e => {
  const val = Number(e.target.value); document.getElementById('expVal').textContent = `${val}%`;
  const k = val / 100 * 0.9;
  meshes.forEach(mh => { const b = mh.userData.base;
    mh.position.set(b.x+(b.x-center.x)*k, b.y+(b.y-center.y)*k, b.z+(b.z-center.z)*k); });
};

const groups = new Map();
PARTS.forEach((p, i) => { if (!groups.has(p.ref)) groups.set(p.ref, {p, indices: []}); groups.get(p.ref).indices.push(i); });
const leg = document.getElementById('leglist'), legRows = [];
groups.forEach(({p, indices}, ref) => {
  const it = document.createElement('div'); it.className = 'it';
  const dimLabel = (p.cut_l && p.cut_w) ? `${p.cut_l}×${p.cut_w}` : `${p.w}×${p.h}`;
  const qtyBadge = indices.length > 1 ? ` ×${indices.length}` : '';
  it.innerHTML = `<span class="sw" style="background:#${colorOf(p).getHexString()}"></span>`+
    `<span class="nm">${esc(ref)} ${esc(p.name)}${qtyBadge}</span><span class="q">${esc(dimLabel)}</span>`;
  let cycle = 0;
  it.onclick = () => { const mh = meshes[indices[cycle++ % indices.length]]; mh.visible = true; selectMesh(mh); refreshShowAllBtn(); };
  leg.appendChild(it); legRows.push({el: it, indices});
});
function updateLegendState(){
  legRows.forEach(({el, indices}) => {
    el.classList.toggle('active', Boolean(selected && indices.includes(selected.userData.idx)));
    el.classList.toggle('dimmed', indices.every(i => !meshes[i].visible));
  });
}
document.getElementById('legToggle').onclick = () => document.getElementById('legend').classList.toggle('open');

addEventListener('resize', () => { camera.aspect=innerWidth/innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });
(function loop(){ requestAnimationFrame(loop); renderer.render(scene, camera); })();
}
</script>
</body>
</html>
```
