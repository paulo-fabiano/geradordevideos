// Biblioteca low-poly: cada objeto é uma função que devolve um Group com a base em y=0.
import * as THREE from 'three';

export const mat = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, flatShading: true, roughness: 0.85, ...o });
const mesh = (g, c, x, y, z, o) => {
  const m = new THREE.Mesh(g, c.isMaterial ? c : mat(c, o));
  m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; return m;
};
const box = (w, h, d, c, x = 0, y = 0, z = 0, o) => mesh(new THREE.BoxGeometry(w, h, d), c, x, y, z, o);
const cyl = (rt, rb, h, c, x = 0, y = 0, z = 0, s = 9, o) => mesh(new THREE.CylinderGeometry(rt, rb, h, s), c, x, y, z, o);
const ball = (r, c, x = 0, y = 0, z = 0, d = 1, o) => mesh(new THREE.IcosahedronGeometry(r, d), c, x, y, z, o);
const cone = (r, h, c, x = 0, y = 0, z = 0, s = 8, o) => mesh(new THREE.ConeGeometry(r, h, s), c, x, y, z, o);
const torus = (R, r, c, x = 0, y = 0, z = 0, o) => mesh(new THREE.TorusGeometry(R, r, 6, 18), c, x, y, z, o);
const G = (...k) => { const g = new THREE.Group(); k.flat().forEach((o) => g.add(o)); return g; };
const rot = (m, x = 0, y = 0, z = 0) => { m.rotation.set(x, y, z); return m; };
const range = (n) => [...Array(n).keys()];
const glow = (c) => ({ emissive: c, emissiveIntensity: 0.9 });
// cilindro ligando dois pontos (cabos, cordas)
const link = (a, b, r, c) => {
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A);
  const m = cyl(r, r, d.length(), c, 0, 0, 0, 5);
  m.position.copy(A.add(B).multiplyScalar(0.5));
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return m;
};
const extrude = (pts, depth, c, o) => {
  const s = new THREE.Shape(pts.map((p) => new THREE.Vector2(...p)));
  const g = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: false }); g.translate(0, 0, -depth / 2);
  return mesh(g, c, 0, 0, 0, o);
};
const WOOD = '#8a5a34', DWOOD = '#5f3b22', STONE = '#a9a39a', METAL = '#9aa7b5', DARK = '#2b2f3a', GOLD = '#f0b429', SKIN = '#e8ae86';

function person(c = '#f2762e', look = 'padrao') {
  if (look === 'robo') {
    const g = G(box(0.8, 0.9, 0.5, '#b4c0cc', 0, 1.15, 0), box(0.6, 0.5, 0.5, '#d5dde5', 0, 1.9, 0),
      box(0.12, 0.12, 0.05, '#35e0ff', -0.14, 1.93, 0.26, glow('#35e0ff')), box(0.12, 0.12, 0.05, '#35e0ff', 0.14, 1.93, 0.26, glow('#35e0ff')),
      cyl(0.03, 0.03, 0.25, DARK, 0, 2.27, 0), ball(0.08, '#ff5050', 0, 2.42, 0));
    limbs(g, '#8795a3', '#8795a3'); return g;
  }
  const coat = look === 'cientista' ? '#f4f4f2' : c;
  const g = G(cyl(0.3, 0.42, 0.95, coat, 0, 1.15, 0, 8), ball(0.34, SKIN, 0, 1.95, 0, 2),
    ball(0.045, '#222222', -0.12, 1.98, 0.31), ball(0.045, '#222222', 0.12, 1.98, 0.31), box(0.12, 0.025, 0.03, '#8a3b2e', 0, 1.82, 0.31));
  if (look === 'padrao') g.add(mesh(new THREE.SphereGeometry(0.39, 9, 5, 0, Math.PI * 2, 0, Math.PI / 2), '#ffcf33', 0, 2.05, 0), cyl(0.47, 0.47, 0.05, '#ffcf33', 0, 2.06, 0.04, 10));
  else g.add(mesh(new THREE.SphereGeometry(0.37, 8, 5, 0, Math.PI * 2, 0, Math.PI / 2), look === 'cientista' ? '#e8e8ee' : '#4a3326', 0, 2.0, -0.03));
  if (look === 'cientista') g.add(torus(0.1, 0.018, DARK, -0.12, 1.98, 0.33), torus(0.1, 0.018, DARK, 0.12, 1.98, 0.33));
  limbs(g, coat, '#3a4660'); return g;
}
function limbs(g, arm, leg) {
  const mk = (x, y, len, c, hand) => { const p = G(cyl(0.1, 0.09, len, c, 0, -len / 2, 0, 6)); if (hand) p.add(ball(0.1, SKIN, 0, -len, 0)); p.position.set(x, y, 0); g.add(p); return p; };
  g.userData.limbs = [mk(-0.42, 1.5, 0.6, arm, 1), mk(0.42, 1.5, 0.6, arm, 1), mk(-0.17, 0.72, 0.7, leg), mk(0.17, 0.72, 0.7, leg)];
}
const flame = (s = 1) => { const g = G(cone(0.35 * s, 1.0 * s, '#ff7a1a', 0, 0.5 * s, 0, 6, glow('#ff5a00')), cone(0.2 * s, 0.65 * s, '#ffe066', 0, 0.36 * s, 0.1 * s, 6, glow('#ffd000'))); g.userData.flicker = 1; return g; };
const at = (o, x, y, z, s = 1) => { o.position.set(x, y, z); o.scale.multiplyScalar(s); return o; };
const sc = (o, x, y, z) => { o.scale.set(x, y, z); return o; };
const tree = () => G(cyl(0.16, 0.24, 1.3, WOOD, 0, 0.65, 0, 6), ball(0.9, '#4f9d45', 0, 1.9, 0), ball(0.6, '#5fb252', 0.5, 2.3, 0.2));
const pine = () => G(cyl(0.14, 0.2, 0.6, WOOD, 0, 0.3, 0, 6), cone(0.95, 1.5, '#2f7d4a', 0, 1.2, 0, 7), cone(0.7, 1.3, '#37905a', 0, 2.0, 0, 7), cone(0.42, 1.0, '#43a569', 0, 2.75, 0, 7));
const rock = (c = STONE) => { const r = ball(0.7, c, 0, 0.45, 0, 0); r.scale.set(1.2, 0.8, 1); return G(r, ball(0.35, c, 0.8, 0.22, 0.2, 0)); };
const house = (c = '#f0d9b0') => G(box(2.4, 1.6, 2, c, 0, 0.8, 0), extrude([[-1.5, 1.6], [1.5, 1.6], [0, 2.8]], 2.3, '#c5432e'), box(0.5, 0.95, 0.06, DWOOD, 0, 0.48, 1.02), box(0.45, 0.45, 0.06, '#9fd8f5', -0.75, 0.95, 1.02), box(0.45, 0.45, 0.06, '#9fd8f5', 0.75, 0.95, 1.02));
const wheel = (r, c = DWOOD) => G(rot(torus(r, r * 0.16, c)), range(4).map((i) => rot(box(r * 1.9, r * 0.1, r * 0.1, c), 0, 0, i * Math.PI / 4)), rot(cyl(r * 0.2, r * 0.2, r * 0.3, METAL), Math.PI / 2));
const tires = (xs, z, r = 0.32) => xs.flatMap((x) => [-z, z].map((zz) => rot(cyl(r, r, 0.22, '#22252c', x, r, zz, 12), Math.PI / 2)));
const building = (h, c, w = 1.8) => { const g = G(box(w, h, w, c, 0, h / 2, 0)); for (let y = 0.6; y < h - 0.3; y += 0.7) for (const x of [-0.28, 0.28]) g.add(box(w * 0.2, 0.34, 0.04, '#ffe9a0', x * w, y, w / 2 + 0.01, { emissive: '#ffcf60', emissiveIntensity: 0.25 })); return g; };
const bridge = (g, deck) => { g.userData.deck = deck; g.userData.span = 1; return g; };

// Mechanical props share a side-on +X orientation; dimensions are display scale.
const STEEL = '#b9c8d2', RUBBER = '#19232d', RED = '#ef4b32', BRASS = '#dfae52';
const bolt = (x, y, z, r = 0.055) => rot(cyl(r, r, 0.05, STEEL, x, y, z, 6), Math.PI / 2);
function sparkPlug() {
  return G(cyl(0.26, 0.26, 0.28, STEEL, 0, 1.02, 0, 6), cyl(0.16, 0.16, 0.66, '#eef2e7', 0, 1.48, 0, 12),
    range(5).map(i => cyl(0.21, 0.21, 0.075, '#fff8e6', 0, 1.34 + i * 0.11, 0, 12)),
    cyl(0.09, 0.11, 0.3, STEEL, 0, 1.98, 0, 8), cyl(0.17, 0.17, 0.55, '#8c949b', 0, 0.61, 0, 12),
    range(8).map(i => torus(0.175, 0.018, STEEL, 0, 0.38 + i * 0.065, 0).rotateX(Math.PI / 2)),
    cyl(0.05, 0.08, 0.16, '#eee7d9', 0, 0.26, 0), cyl(0.026, 0.026, 0.12, BRASS, 0, 0.17, 0),
    link([0.15, 0.35, 0], [0.15, 0.06, 0], 0.035, STEEL), link([0.15, 0.06, 0], [0, 0.06, 0], 0.035, STEEL));
}
function engine() {
  const g = G(box(1.35, 0.8, 0.85, '#657782', 0, 0.55, 0),
    rot(cyl(0.48, 0.48, 0.16, '#9eb0bc', -0.23, 0.57, 0.5, 12), Math.PI / 2),
    rot(cyl(0.22, 0.22, 0.18, '#425361', 0.58, 0.5, 0.5, 10), Math.PI / 2),
    box(0.85, 1.05, 0.72, '#43505a', 0, 1.38, 0),
    range(9).map(i => box(1.12, 0.055, 0.96, i % 2 ? STEEL : '#8e9da7', 0, 0.94 + i * 0.105, 0)),
    box(1.18, 0.24, 0.99, '#c5d1d8', 0, 1.97, 0), box(0.8, 0.14, 0.7, '#536575', 0, 2.16, 0),
    [-0.45, 0.45].flatMap(x => [link([x, 0.95, 0.48], [x, 1.98, 0.48], 0.035, RUBBER), bolt(x, 1.99, 0.52)]),
    range(8).map(i => bolt(-0.23 + Math.cos(i * Math.PI / 4) * 0.38, 0.57 + Math.sin(i * Math.PI / 4) * 0.38, 0.6)),
    at(sparkPlug(), 0.26, 1.95, 0.06, 0.27), link([0.26, 2.52, 0.06], [0.75, 2.65, -0.1], 0.045, RUBBER));
  return g;
}
function tank(c = RED) {
  const g = G(sc(ball(0.85, c, 0, 0.85, 0, 1), 1.55, 0.85, 0.8),
    box(1.3, 0.12, 0.75, '#273848', 0, 0.23, 0), cyl(0.18, 0.18, 0.08, STEEL, 0.12, 1.56, 0, 10),
    box(0.9, 0.08, 0.035, '#fff2ce', 0.1, 0.93, 0.66), box(0.38, 0.23, 0.04, '#183b50', -0.45, 0.84, 0.65),
    cyl(0.07, 0.07, 0.21, BRASS, -0.55, 0.12, 0), box(0.22, 0.05, 0.09, RUBBER, -0.55, 0.08, 0.1));
  return g;
}
function carburetor() {
  const throat = G(rot(cyl(0.57, 0.48, 1.25, '#a9b9c4', 0, 1.35, 0, 12), Math.PI / 2),
    rot(cyl(0.43, 0.43, 0.018, '#172631', 0, 1.35, 0.64, 12), Math.PI / 2), torus(0.49, 0.07, STEEL, 0, 1.35, 0.64),
    rot(cyl(0.37, 0.37, 0.035, BRASS, 0, 1.35, 0.67, 12), Math.PI / 2, 0.65),
    link([-0.43, 1.35, 0.7], [0.43, 1.35, 0.7], 0.04, STEEL));
  return G(throat, cyl(0.41, 0.5, 0.55, '#768e9c', 0, 0.55, -0.1, 8), box(1.05, 0.1, 0.8, STEEL, 0, 0.85, -0.1),
    cyl(0.31, 0.34, 0.6, '#c6d0d5', 0, 1.95, -0.12, 10), cyl(0.37, 0.37, 0.1, RUBBER, 0, 2.29, -0.12, 10),
    link([0, 2.34, -0.12], [0.3, 2.65, -0.12], 0.045, RUBBER),
    cyl(0.08, 0.08, 0.4, BRASS, 0.64, 0.94, 0.1, 8), link([0.62, 1, 0], [0.82, 1.5, -0.2], 0.07, RUBBER),
    box(0.16, 0.42, 0.12, '#e44730', -0.65, 1.85, 0.1), bolt(-0.62, 1.55, 0.2, 0.1),
    [-0.38, 0.38].map(x => bolt(x, 0.8, 0.35)), cyl(0.08, 0.08, 0.25, BRASS, 0, 0.2, -0.1));
}
function injector() {
  const g = G(cyl(0.25, 0.2, 0.8, '#cf5036', 0, 1.5, 0, 10), cyl(0.18, 0.18, 0.6, STEEL, 0, 0.8, 0, 10),
    cyl(0.09, 0.17, 0.27, STEEL, 0, 0.38, 0, 10), cyl(0.15, 0.15, 0.4, STEEL, 0, 2.06, 0, 10),
    [0.6, 1.94, 2.17].map(y => torus(0.17, 0.045, '#243c35', 0, y, 0).rotateX(Math.PI / 2)),
    rot(box(0.44, 0.48, 0.38, RUBBER, 0.28, 1.57, 0), 0, 0, -0.35),
    [0.17, 0.32].map(x => box(0.055, 0.22, 0.07, BRASS, x, 1.94, 0.1)));
  return g;
}
function helmet(c = '#f4b83d') {
  return G(sc(ball(0.9, c, 0, 0.97, 0, 2), 0.9, 1.05, 1),
    sc(ball(0.76, '#172e42', 0, 1.08, 0.36, 2), 0.95, 0.46, 0.85),
    box(1.22, 0.12, 0.12, '#7bbbd1', 0, 1.28, 0.88),
    sc(ball(0.6, c, 0, 0.5, 0.55, 1), 1.2, 0.45, 0.7), box(0.52, 0.1, 0.07, RUBBER, 0, 0.53, 0.96),
    [-0.77, 0.77].map(x => rot(cyl(0.11, 0.11, 0.08, STEEL, x, 1.04, 0.2, 8), 0, 0, Math.PI / 2)),
    box(0.15, 0.12, 0.65, '#fff3d2', 0, 1.86, -0.04));
}
function motoWheel() {
  return G(torus(0.63, 0.17, RUBBER), torus(0.47, 0.055, STEEL),
    range(10).map(i => {const a=i*Math.PI/5; return link([0,0,0], [Math.cos(a)*0.47,Math.sin(a)*0.47,0],0.025,STEEL);}),
    rot(cyl(0.29,0.29,0.035,'#82919a',0,0,0.17,14),Math.PI/2),
    range(8).map(i => bolt(Math.cos(i*Math.PI/4)*0.22,Math.sin(i*Math.PI/4)*0.22,0.2,0.035)),
    rot(cyl(0.12,0.12,0.45,STEEL,0,0,0,10),Math.PI/2),
    range(24).map(i => rot(box(0.06,0.025,0.19,'#35414b',Math.cos(i*Math.PI/12)*0.795,Math.sin(i*Math.PI/12)*0.795,0),0,0,i*Math.PI/12-Math.PI/2)));
}
// Articulated host. Each arm pivots at the shoulder; hands and tool follow it.
function mechanic(c = '#237c99') {
  const head = G(ball(0.32, SKIN, 0, 0, 0, 2),
    mesh(new THREE.SphereGeometry(0.34, 10, 6, 0, Math.PI*2, 0, Math.PI/2), '#19384b', 0, 0.07, 0),
    box(0.53, 0.05, 0.35, '#19384b', 0, 0.1, 0.24),
    [-0.11,0.11].map(x => ball(0.043, '#18222a', x, 0.015, 0.3)),
    box(0.19,0.045,0.035,'#614234',0,-0.14,0.3));
  head.position.y = 2.23;
  const arms = [-1,1].map(side => {
    const arm = G(cyl(0.13,0.11,0.46,c,0,-0.23,0,7),
      cyl(0.1,0.08,0.36,SKIN,0,-0.62,0,7),ball(0.11,SKIN,0,-0.84,0,1));
    arm.position.set(side*0.43,1.88,0); return arm;
  });
  const tool = G(box(0.07,0.45,0.065,STEEL,0,-0.93,0.1),
    torus(0.11,0.035,STEEL,0,-1.18,0.1)); arms[1].add(tool);
  const g = G(box(0.76,0.93,0.44,c,0,1.5,0),box(0.08,0.85,0.02,'#d6cfb2',0,1.5,0.23),
    box(0.22,0.18,0.025,'#153d52',0.2,1.64,0.24),box(0.75,0.12,0.48,'#243543',0,1.01,0),
    [-0.2,0.2].flatMap(x => [cyl(0.15,0.12,0.85,'#283e4b',x,0.58,0,7),box(0.3,0.18,0.48,'#182631',x,0.09,0.09)]),head,arms);
  g.userData.mechanic = {head,arms,tool}; return g;
}
function bikeDemonstration() {
  // Explanatory overlays are kept out of the camera's geometry bounds.
  const air = range(12).map(() => cone(0.07,0.19,'#4cd9ef',0,0,0,5,{emissive:'#126579',emissiveIntensity:0.4}).rotateZ(-Math.PI/2));
  const fuel = range(12).map(() => ball(0.06,'#ffc447',0,0,0,1,{emissive:'#aa640c',emissiveIntensity:0.3}));
  const smoke = range(6).map(() => ball(0.12,mat('#cbd7dc',{transparent:true,opacity:0.28,depthWrite:false}),0,0,0,1));
  smoke.forEach(o=>{o.castShadow=false;});
  const frost = G(range(3).map(i => box(0.6,0.025,0.035,'#6fd9f0',0,1.35+i*0.12,0.62)));
  const heat = range(3).map(j => G(range(5).map(i => link([Math.sin(i*1.4)*0.06,i*0.13,0],[Math.sin((i+1)*1.4)*0.06,(i+1)*0.13,0],0.012,'#efa755'))));
  heat.forEach((h,j)=>h.position.set(-0.4+j*0.35,1.95,0.65));
  const spark = G(link([0,0.095,0],[0.018,0.075,0],0.009,'#b9f5ff'),link([0.018,0.075,0],[0,0.052,0],0.009,'#f4ffff'),
    ball(0.027,mat('#b9f5ff',{transparent:true,opacity:0.55,depthWrite:false}),0,0.075,0,1));
  spark.traverse(o=>{if(o.isMesh){o.material.emissive.set('#7cdaff');o.material.emissiveIntensity=1.6;o.castShadow=false;}});
  const plug = at(sparkPlug(),0,1.0,1.25,0.85); spark.position.set(0,1.0,1.28); 
  // The enlargement is connected to the actual cylinder head, not a pedestal.
  const leader = link([0.1,1.96,0.1],[0,1.1,1.25],0.018,'#a6d5e2');
  const electrode = G(plug,spark,leader);
  const blockage = G(ball(0.09,'#854832',-0.3,1.88,1.3,1),ball(0.06,'#b27b38',-0.4,1.81,1.3,0));
  const spray = range(14).map(() => ball(0.035,'#ffc447',0,0,0,0));
  const injected = at(injector(),-0.65,1.25,0.75,0.48);
  const temperature = G(box(0.22,0.85,0.08,'#1e3d50',0.76,1.72,0.8),box(0.11,0.7,0.025,'#d4e6ed',0.76,1.72,0.85));
  const mercury = box(0.09,0.66,0.03,'#f3ad42',0.76,1.7,0.88);
  temperature.add(mercury);
  const g=G(air,fuel,smoke,frost,heat,electrode,spray,injected,blockage,temperature);
  return {g,air,fuel,smoke,frost,heat,electrode,spark,spray,injected,blockage,temperature,mercury};
}

function motorcycle(c = RED) {
  const wheels = [-1.55, 1.55].map(x => at(motoWheel(),x,0.8,0));
  const motor = at(engine(),-0.05,0.64,0,0.57), reservoir = at(tank(c),0.3,1.65,0,0.7);
  const carb = at(carburetor(),-0.65,1.25,-0.05,0.21);
  motor.name='engine'; reservoir.name='fuel_tank'; carb.name='carburetor';
  const g = G(wheels, motor, reservoir,
    box(1.35,0.17,0.65,RUBBER,-0.9,2.02,0), box(1.05,0.18,0.58,c,-1.35,1.83,0),
    [-0.24,0.24].flatMap(z => [link([-1.55,0.8,z],[0.15,0.84,z],0.065,'#324654'), link([-0.85,1.88,z],[0.2,0.7,z],0.06,'#324654'),
      link([0.2,0.7,z],[0.92,2.14,z],0.06,'#324654'), link([-0.85,1.88,z],[0.92,2.14,z],0.06,'#324654'),
      link([1.55,0.8,z],[0.98,2.18,z],0.07,STEEL), link([1.5,0.9,z],[1.25,1.53,z],0.09,'#dba84b'),
      link([-1.48,0.9,z],[-0.98,1.88,z],0.06,STEEL),
      ...range(7).map(i => torus(0.095,0.025,RUBBER,-1.13-i*0.035,1.6-i*0.07,z).rotateX(Math.PI/2))]),
    carb, link([0.4,1.38,0.27],[0.68,0.65,0.4],0.09,'#a0987c'),
    link([0.68,0.65,0.4],[-0.65,0.56,0.46],0.09,'#a0987c'), link([-0.65,0.56,0.46],[-1.65,0.87,0.46],0.15,STEEL),
    link([0.98,2.18,0],[0.8,2.55,0],0.065,STEEL), link([0.8,2.55,-0.55],[0.8,2.55,0.55],0.045,STEEL),
    [-0.55,0.55].flatMap(z=>[link([0.8,2.55,z*0.7],[0.8,2.55,z],0.07,RUBBER),link([0.8,2.5,z],[0.62,2.97,z],0.025,STEEL),sc(ball(0.14,RUBBER,0.61,2.99,z),1.4,0.7,0.6)]),
    rot(cyl(0.25,0.25,0.18,RUBBER,1.15,2.15,0,12),0,0,Math.PI/2),
    rot(cyl(0.21,0.21,0.02,'#fff1bb',1.25,2.15,0,12,{emissive:'#ffe19a',emissiveIntensity:0.4}),0,0,Math.PI/2),
    box(0.1,0.16,0.35,'#d62926',-1.91,1.8,0),[-0.38,0.38].map(z=>ball(0.09,'#ffae31',1.12,1.99,z)),
    link([-0.52,0.65,0.15],[-0.85,0.04,0.55],0.04,RUBBER),box(0.6,0.08,0.12,RUBBER,-0.4,0.68,0.57));
  g.userData.wheels = wheels;
  g.userData.bike = {motor, reservoir, carb};
  // Separate group: bounding boxes exclude explanatory particles/enlargements.
  g.userData.demo = bikeDemonstration();
  return g;
}

export const PROPS = {
  mechanic, motorcycle, engine, carburetor, spark_plug: sparkPlug, fuel_tank: tank, injector, helmet,
  person: (c, o) => person(c, o.look),
  crowd: () => G(range(6).map((i) => at(person(['#3f78c9', '#c94f4f', '#4fa36b', '#8d5fc0', '#d99a2b', '#3aa6a0'][i], 'povo'), (i % 3 - 1) * 1.1 + (i > 2 ? 0.4 : 0), 0, i > 2 ? -1 : 0.2, 0.85))),
  king: (c) => { const g = person(c || '#8e2b8c', 'povo'); g.add(cyl(0.36, 0.3, 0.25, GOLD, 0, 2.38, 0, 6)); return g; },
  tree, pine, rock: (c) => rock(c),
  bush: () => G(ball(0.6, '#4f9d45', 0, 0.4, 0), ball(0.45, '#61b356', 0.55, 0.3, 0.1)),
  flower: (c = '#f25aa0') => G(cyl(0.05, 0.05, 1.2, '#3d8b40', 0, 0.6, 0, 5), range(6).map((i) => ball(0.22, c, Math.cos(i * 1.05) * 0.3, 1.3 + Math.sin(i * 1.05) * 0.3, 0)), ball(0.2, '#ffd94a', 0, 1.3, 0.1)),
  wheat: () => G(range(9).map((i) => at(G(cyl(0.03, 0.03, 1.2, '#c9a13b', 0, 0.6, 0, 4), cone(0.1, 0.45, '#eac14d', 0, 1.35, 0, 5)), (i % 3 - 1) * 0.4, 0, (Math.floor(i / 3) - 1) * 0.4))),
  log: () => bridge(G(rot(cyl(0.42, 0.48, 8, WOOD, 0, 0.35, 0, 9), 0, 0, Math.PI / 2), rot(cyl(0.36, 0.36, 8.04, '#d9a871', 0, 0.35, 0, 9), 0, 0, Math.PI / 2), rot(cyl(0.1, 0.14, 0.7, WOOD, 1.5, 0.9, 0, 6), 0, 0, -0.4)), 0.75),
  wood_bridge: () => bridge(G(range(17).map((i) => box(0.44, 0.14, 1.8, i % 2 ? WOOD : '#9b683f', -4 + i * 0.5, 0.3, 0)), [-0.85, 0.85].flatMap((z) => [box(8.3, 0.1, 0.1, DWOOD, 0, 1.15, z), ...range(5).map((i) => box(0.14, 1, 0.14, DWOOD, -4 + i * 2, 0.75, z))]), [-1.5, 1.5].flatMap((x) => [-0.6, 0.6].map((z) => cyl(0.14, 0.14, 2.2, DWOOD, x, -0.9, z, 6)))), 0.37),
  stone_bridge: () => { const p = [[-4.3, -0.6], [-4.3, 0.5], [-2, 0.95], [0, 1.1], [2, 0.95], [4.3, 0.5], [4.3, -0.6]]; range(11).forEach((i) => { const a = i / 10 * Math.PI; p.push([Math.cos(a) * 2.7, -0.6 + Math.sin(a) * 1.35]); }); return bridge(G(extrude(p, 2, STONE), [-0.95, 0.95].flatMap((z) => range(9).map((i) => { const x = -4 + i; return box(0.7, 0.4, 0.2, i % 2 ? '#bdb7ad' : '#928c84', x, 1.28 - Math.abs(x) * 0.14, z); }))), 1.1); },
  iron_bridge: (c) => bridge(G(box(8.4, 0.18, 2, '#545c68', 0, 0.3, 0), [-0.95, 0.95].flatMap((z) => [box(7.4, 0.14, 0.14, c || '#b8432f', 0, 2, z), ...range(7).flatMap((i) => { const x = -4.1 + i * 1.17; return [link([x, 0.35, z], [x + 0.58, 2, z], 0.07, c || '#b8432f'), link([x + 0.58, 2, z], [x + 1.17, 0.35, z], 0.07, c || '#b8432f')]; })])), 0.39),
  concrete_bridge: () => bridge(G(box(9, 0.35, 2.2, '#c3c7cb', 0, 0.25, 0), box(9, 0.03, 1.7, '#4d525b', 0, 0.44, 0), range(8).map((i) => box(0.5, 0.02, 0.08, '#f4f1e8', -3.9 + i * 1.1, 0.47, 0)), [-1.05, 1.05].map((z) => box(9, 0.35, 0.12, '#dfe2e4', 0, 0.6, z)), [-1.4, 1.4].map((x) => box(0.5, 2.6, 1.6, '#aeb3b8', x, -1.2, 0))), 0.46),
  suspension_bridge: (c) => bridge(G(box(10, 0.18, 2, '#545c68', 0, 0.3, 0), [-2.6, 2.6].flatMap((x) => [...[-0.95, 0.95].map((z) => box(0.28, 5.4, 0.28, c || '#d5492f', x, 1.7, z)), box(0.28, 0.25, 2, c || '#d5492f', x, 4.1, 0)]), [-0.95, 0.95].flatMap((z) => { const y = (x) => Math.abs(x) <= 2.6 ? 1 + 3.3 * (x / 2.6) ** 2 : 4.3 - (Math.abs(x) - 2.6) * 1.65; return range(20).flatMap((i) => { const x = -5 + i * 0.5; return [link([x, y(x), z], [x + 0.5, y(x + 0.5), z], 0.05, '#e9e4da'), link([x, 0.3, z], [x, y(x) + 0.001, z], 0.02, '#e9e4da')]; }); })), 0.39),
  raft: () => { const g = G(range(6).map((i) => rot(cyl(0.2, 0.2, 2.6, i % 2 ? WOOD : '#9b683f', 0, 0.2, -1 + i * 0.4, 7), 0, 0, Math.PI / 2)), box(0.12, 0.08, 2.4, '#d8c9a0', -0.8, 0.42, 0), box(0.12, 0.08, 2.4, '#d8c9a0', 0.8, 0.42, 0)); g.userData.float = 1; return g; },
  boat: (c) => { const g = G(extrude([[-1.8, 0.8], [-1.2, 0], [1.2, 0], [1.9, 0.9], [1.5, 0.75], [-1.5, 0.7]], 1.2, c || WOOD), cyl(0.06, 0.06, 2.8, DWOOD, 0, 1.9, 0, 6), extrude([[0.1, 1], [1.4, 1.1], [0.1, 3.1]], 0.04, '#f5eedc')); g.userData.float = 1; return g; },
  ship: (c) => { const g = G(extrude([[-3, 1.3], [-2.5, 0], [2.4, 0], [3.2, 1.5]], 1.6, c || '#b8432f'), box(2.6, 0.8, 1.2, '#f1efe8', -0.6, 1.8, 0), cyl(0.28, 0.32, 1.1, '#f0b429', -0.6, 2.7, 0)); g.userData.float = 1; return g; },
  house: (c) => house(c), hut: () => G(cyl(1.1, 1.15, 1.3, '#c99f68', 0, 0.65, 0, 9), cone(1.6, 1.4, '#b08a3c', 0, 1.95, 0, 9), box(0.5, 0.9, 0.1, DWOOD, 0, 0.45, 1.12)),
  castle: () => G(box(3, 1.8, 2, STONE, 0, 0.9, 0), [-1.6, 1.6].flatMap((x) => [cyl(0.55, 0.6, 2.8, '#b8b1a6', x, 1.4, 0.8), cone(0.75, 1, '#4c6fb5', x, 3.3, 0.8)]), range(5).map((i) => box(0.35, 0.35, 0.3, STONE, -1.2 + i * 0.6, 1.95, 0.95)), box(0.8, 1.1, 0.1, DWOOD, 0, 0.55, 1.02)),
  church: () => G(house('#ecd2a6'), box(0.9, 3.2, 0.9, '#ecd2a6', -1.7, 1.6, 0), cone(0.8, 1.2, '#c5432e', -1.7, 3.8, 0, 4), box(0.08, 0.6, 0.08, GOLD, -1.7, 4.6, 0), box(0.35, 0.08, 0.08, GOLD, -1.7, 4.7, 0)),
  building: (c) => building(4.5, c || '#7d93ad'), factory: () => G(box(3, 1.5, 2, '#b06b4d', 0, 0.75, 0), [0.6, 1.2].map((x) => cyl(0.2, 0.28, 2.4, '#8c4f38', x, 2.2, 0)), range(3).map((i) => extrude([[-1.5 + i * 0.6, 1.5], [-0.9 + i * 0.6, 1.5], [-0.9 + i * 0.6, 2]], 2, '#8f979f'))),
  wall: () => G(range(4).flatMap((r) => range(6).map((i) => box(0.72, 0.36, 0.5, (i + r) % 2 ? '#b5694b' : '#a45a3e', -1.9 + i * 0.76 + (r % 2) * 0.2, 0.2 + r * 0.4, 0)))),
  pillar: () => G(box(1.1, 0.25, 1.1, STONE, 0, 0.12, 0), cyl(0.4, 0.45, 2.8, '#d7d1c5', 0, 1.6, 0, 10), box(1.1, 0.25, 1.1, STONE, 0, 3.1, 0)),
  pyramid: () => G(range(6).map((i) => box(3.6 - i * 0.6, 0.45, 3.6 - i * 0.6, i % 2 ? '#e0b869' : '#d3a955', 0, 0.22 + i * 0.45, 0))),
  table: () => G(box(2, 0.12, 1.1, WOOD, 0, 0.95, 0), [-0.85, 0.85].flatMap((x) => [-0.4, 0.4].map((z) => box(0.12, 0.9, 0.12, DWOOD, x, 0.45, z)))),
  bed: (c) => G(box(1.3, 0.35, 2.4, DWOOD, 0, 0.3, 0), box(1.25, 0.25, 2.3, '#f3efe6', 0, 0.55, 0), box(1.3, 0.3, 1.5, c || '#4c7fd0', 0, 0.58, 0.4), box(0.8, 0.2, 0.4, '#ffffff', 0, 0.75, -0.85)),
  campfire: () => G(range(5).map((i) => rot(cyl(0.1, 0.1, 1.2, WOOD, 0, 0.15, 0, 6), Math.PI / 2, 0, i * 0.63)), range(8).map((i) => ball(0.17, STONE, Math.cos(i * 0.785) * 0.8, 0.1, Math.sin(i * 0.785) * 0.8, 0)), at(flame(1.3), 0, 0.1, 0)),
  torch: () => G(cyl(0.1, 0.07, 1.6, WOOD, 0, 0.8, 0, 6), cyl(0.16, 0.12, 0.3, DARK, 0, 1.65, 0), at(flame(0.8), 0, 1.75, 0)),
  candle: (c) => G(cyl(0.5, 0.55, 0.12, GOLD, 0, 0.06, 0), cyl(0.2, 0.22, 1.3, c || '#f6efdd', 0, 0.75, 0), at(flame(0.5), 0, 1.42, 0)),
  oil_lamp: () => G(cyl(0.4, 0.5, 0.45, GOLD, 0, 0.22, 0), cyl(0.28, 0.34, 0.9, mat('#cfeaf5', { transparent: true, opacity: 0.35 }), 0, 0.95, 0), at(flame(0.55), 0, 0.5, 0), cone(0.35, 0.3, GOLD, 0, 1.55, 0), torus(0.25, 0.03, DARK, 0, 1.85, 0)),
  light_bulb: () => G(cyl(0.28, 0.2, 0.5, METAL, 0, 0.3, 0), ball(0.7, '#ffe680', 0, 1.15, 0, 2, glow('#ffc93c'))),
  led_lamp: () => G(box(0.9, 0.1, 0.9, DARK, 0, 0.05, 0), cyl(0.06, 0.06, 1.8, METAL, 0, 0.95, 0), box(1.5, 0.14, 0.5, '#e6f6ff', 0, 1.9, 0.2, glow('#bfe9ff'))),
  pot: (c) => G(cyl(0.5, 0.35, 0.9, c || '#b5623c', 0, 0.45, 0, 10), torus(0.48, 0.07, '#8f4a2b', 0, 0.9, 0).rotateX(Math.PI / 2)),
  cauldron: () => G(cyl(0.75, 0.5, 0.9, '#30343d', 0, 0.7, 0, 10), cyl(0.66, 0.66, 0.04, '#5fb8e8', 0, 1.14, 0, 10), [-0.3, 0.3].map((x) => at(flame(0.45), x, 0, 0.2))),
  barrel: () => G(cyl(0.5, 0.5, 1.3, WOOD, 0, 0.65, 0, 10), [0.25, 1.05].map((y) => cyl(0.53, 0.53, 0.1, METAL, 0, y, 0, 10))),
  bucket: () => G(cyl(0.5, 0.36, 0.8, METAL, 0, 0.4, 0, 10), cyl(0.44, 0.44, 0.03, '#58b4e8', 0, 0.78, 0, 10), torus(0.45, 0.03, DARK, 0, 0.8, 0)),
  bottle: (c) => G(cyl(0.35, 0.35, 1.2, c || '#55b7d9', 0, 0.6, 0), cyl(0.13, 0.33, 0.4, c || '#55b7d9', 0, 1.4, 0), cyl(0.15, 0.15, 0.2, '#e5533d', 0, 1.7, 0)),
  well: () => G(cyl(0.9, 0.95, 0.9, STONE, 0, 0.45, 0, 10), cyl(0.72, 0.72, 0.04, '#3f95cf', 0, 0.9, 0, 10), [-0.8, 0.8].map((x) => box(0.14, 1.8, 0.14, DWOOD, x, 1.6, 0)), extrude([[-1.2, 2.4], [1.2, 2.4], [0, 3.1]], 1.4, '#c5432e')),
  crate: () => G(box(1.1, 1.1, 1.1, WOOD, 0, 0.55, 0), [0.08, 1.02].map((y) => box(1.18, 0.14, 1.18, DWOOD, 0, y, 0))),
  chest: () => G(box(1.5, 0.8, 1, WOOD, 0, 0.4, 0), rot(cyl(0.5, 0.5, 1.5, '#9b683f', 0, 0.8, 0, 10), 0, 0, Math.PI / 2), box(0.25, 0.35, 0.1, GOLD, 0, 0.75, 0.52)),
  coins: () => G(range(3).flatMap((s) => range(3 + s * 2).map((i) => cyl(0.35, 0.35, 0.12, i % 2 ? GOLD : '#ffd25e', (s - 1) * 0.8, 0.07 + i * 0.13, (s % 2) * 0.3, 12)))),
  ice: () => G(box(1.2, 1, 1.1, mat('#bfeaff', { transparent: true, opacity: 0.8, roughness: 0.2 }), 0, 0.5, 0), rot(box(0.8, 0.7, 0.8, mat('#d8f4ff', { transparent: true, opacity: 0.85 }), 0.2, 1.35, 0), 0, 0.5, 0)),
  fridge: () => G(box(1.3, 2.6, 1.1, '#eef2f5', 0, 1.3, 0), box(1.22, 0.04, 0.05, '#8b97a3', 0, 1.75, 0.56), box(0.08, 0.5, 0.1, METAL, -0.48, 2.1, 0.6), box(0.08, 0.8, 0.1, METAL, -0.48, 1.2, 0.6)),
  microwave: () => G(box(2.2, 1.25, 1.2, '#e9ecef', 0, 0.63, 0), box(1.45, 0.9, 0.05, DARK, -0.28, 0.63, 0.61), box(1.2, 0.66, 0.03, '#ffcf6b', -0.28, 0.63, 0.64, glow('#ff9d1f')), box(0.07, 0.8, 0.1, METAL, 0.52, 0.63, 0.66), box(0.36, 0.18, 0.04, '#35e0a0', 0.82, 1.0, 0.61, glow('#1fae78')), range(6).map((i) => box(0.13, 0.11, 0.04, '#8b97a3', 0.74 + (i % 2) * 0.17, 0.72 - Math.floor(i / 2) * 0.18, 0.61))),
  stove: () => G(box(1.4, 1.3, 1.1, '#e7e7e4', 0, 0.65, 0), box(1, 0.6, 0.05, DARK, 0, 0.55, 0.56), [-0.35, 0.35].map((x) => cyl(0.22, 0.22, 0.06, DARK, x, 1.33, 0)), at(flame(0.35), 0.35, 1.36, 0)),
  meat: () => G(rot(cyl(0.1, 0.1, 1.5, '#f4ecd9', 0.75, 0.75, 0, 6), 0, 0, Math.PI / 2 - 0.35), ball(0.17, '#f4ecd9', 1.42, 1.07, 0), ball(0.17, '#f4ecd9', 1.5, 0.9, 0), rot(sc(ball(0.7, '#b5443a', -0.25, 0.55, 0, 1), 1.35, 0.8, 0.8), 0, 0, 0.3), rot(sc(ball(0.3, '#e88a7a', -1.0, 0.36, 0.12, 1), 0.5, 1, 1), 0, 0, 0.3)),
  bread: () => G(sc(ball(0.6, '#d0924a', 0, 0.42, 0, 2), 1.7, 0.75, 0.9), range(4).map((i) => rot(box(0.1, 0.08, 0.6, '#f6dcaa', -0.6 + i * 0.4, 0.84 - Math.abs(i - 1.5) * 0.06, 0), 0, 0.5, 0))),
  fish: (c) => G(sc(ball(0.6, c || '#5d93c4', 0, 0.8, 0, 1), 1.6, 0.8, 0.5), rot(sc(cone(0.5, 0.7, c || '#5d93c4', -1.15, 0.8, 0, 4), 1, 1, 0.25), 0, 0, -Math.PI / 2), rot(sc(cone(0.3, 0.5, '#3f6f9d', 0, 1.35, 0, 4), 1, 1, 0.2), 0, 0, 0.5), ball(0.12, '#ffffff', 0.6, 0.92, 0.2), ball(0.06, '#111111', 0.63, 0.92, 0.3)),
  apple: () => G(ball(0.6, '#d8352f', 0, 0.6, 0, 1), cyl(0.04, 0.04, 0.35, WOOD, 0, 1.25, 0, 5), ball(0.15, '#4f9d45', 0.18, 1.3, 0)),
  cow: () => G(box(1.7, 0.9, 0.8, '#f3efe8', 0, 1.1, 0), box(0.6, 0.5, 0.82, '#3a3330', 0.2, 1.2, 0), box(0.6, 0.6, 0.6, '#f3efe8', 1.1, 1.5, 0), box(0.2, 0.3, 0.5, '#f0a9a0', 1.45, 1.4, 0), [-0.6, 0.6].flatMap((x) => [-0.25, 0.25].map((z) => cyl(0.1, 0.1, 0.7, '#f3efe8', x, 0.35, z, 6)))),
  horse: (c) => G(box(1.7, 0.75, 0.6, c || '#8b5a36', 0, 1.3, 0), rot(box(0.4, 1.1, 0.4, c || '#8b5a36', 0.95, 1.85, 0), 0, 0, -0.5), box(0.75, 0.35, 0.36, c || '#8b5a36', 1.35, 2.3, 0), [-0.65, 0.65].flatMap((x) => [-0.2, 0.2].map((z) => cyl(0.09, 0.08, 1, DWOOD, x, 0.5, z, 6)))),
  rat: () => G(sc(ball(0.5, '#7b7573', 0, 0.45, 0, 1), 1.5, 0.85, 0.9), rot(cone(0.3, 0.7, '#8a8482', 0.9, 0.42, 0, 7), 0, 0, -Math.PI / 2), ball(0.07, '#f0a0a0', 1.27, 0.42, 0), [-0.24, 0.24].flatMap((z) => [sc(ball(0.2, '#e2a3a3', 0.55, 0.85, z), 0.4, 1, 1), ball(0.05, '#111111', 0.85, 0.58, z * 0.7)]), link([-0.7, 0.4, 0], [-1.7, 0.75, 0], 0.05, '#e2a3a3')),
  germ: (c) => { const g = G([[0, 1, 0, 0.55], [-1, 0.6, 0.3, 0.35], [0.95, 1.5, 0.1, 0.4]].flatMap(([x, y, z, r]) => [ball(r, c || '#7ac943', x, y, z, 1), ...range(10).map((i) => { const a = i * 2.4, u = -0.9 + i * 0.2, q = Math.sqrt(1 - u * u); return ball(r * 0.2, '#4d8f2a', x + Math.cos(a) * q * r * 1.2, y + u * r * 1.2, z + Math.sin(a) * q * r * 1.2, 0); })])); g.userData.hover = 1; return g; },
  wheel: () => at(wheel(0.9), 0, 1.05, 0) && G(at(wheel(0.9), 0, 1.05, 0)),
  cart: () => G(box(2, 0.6, 1.1, WOOD, 0, 1, 0), [-0.65, 0.65].flatMap((x) => [-0.65, 0.65].map((z) => at(wheel(0.45), x, 0.5, z))), box(1.2, 0.1, 0.1, DWOOD, 1.5, 0.9, 0)),
  car: (c) => G(box(2.6, 0.55, 1.2, c || '#e5533d', 0, 0.6, 0), box(1.4, 0.5, 1.1, '#bfe3f2', -0.1, 1.1, 0), box(1.45, 0.08, 1.15, c || '#e5533d', -0.1, 1.38, 0), tires([-0.8, 0.8], 0.6)),
  truck: (c) => G(box(2.4, 1.5, 1.4, '#e9edf0', -0.5, 1.2, 0), box(0.9, 1.1, 1.3, c || '#3f78c9', 1.25, 1, 0), box(0.05, 0.4, 1.1, '#bfe3f2', 1.71, 1.25, 0), tires([-1.2, -0.3, 1.2], 0.7)),
  train: (c) => G(box(2.6, 0.9, 1.1, c || '#2f5d8c', 0, 1, 0), box(0.9, 1.5, 1.2, '#b8432f', -1, 1.3, 0), cyl(0.2, 0.28, 0.8, DARK, 0.9, 1.8, 0), tires([-1, -0.2, 0.6, 1.2], 0.55), rot(cone(0.5, 0.5, DARK, 1.5, 0.5, 0, 4), 0, 0, -1.2)),
  airplane: (c) => { const g = G(rot(cyl(0.35, 0.35, 3, '#f2f4f6', 0, 1.6, 0), 0, 0, Math.PI / 2), rot(cone(0.35, 0.7, c || '#e5533d', 1.85, 1.6, 0), 0, 0, -Math.PI / 2), box(0.8, 0.08, 4, c || '#e5533d', 0.1, 1.6, 0), box(0.5, 0.9, 0.08, c || '#e5533d', -1.4, 2.1, 0)); g.userData.hover = 1; return g; },
  rocket: () => G(cyl(0.5, 0.5, 2.4, '#f2f4f6', 0, 1.8, 0, 10), cone(0.5, 1, '#e5533d', 0, 3.5, 0, 10), range(3).map((i) => { const b = box(0.1, 0.9, 0.7, '#e5533d', Math.cos(i * 2.1) * 0.65, 0.8, Math.sin(i * 2.1) * 0.65); b.rotation.y = -i * 2.1 + Math.PI / 2; return b; }), ball(0.2, '#5fc3ee', 0, 2.4, 0.42)),
  satellite: () => { const g = G(box(0.8, 0.8, 0.8, GOLD, 0, 1.8, 0), [-1.3, 1.3].map((x) => box(1.5, 0.06, 0.8, '#2d5fb0', x, 1.8, 0)), cone(0.35, 0.3, '#eeeeee', 0, 1.2, 0)); g.userData.hover = 1; return g; },
  planet: (c) => { const g = G(ball(1.2, c || '#3f8fd9', 0, 1.8, 0, 2), ball(0.6, '#58b368', -0.45, 2.2, 0.75, 1), ball(0.5, '#58b368', 0.6, 1.4, 0.75, 1)); g.userData.hover = 1; return g; },
  moon: () => { const g = G(ball(1, '#d9dbe0', 0, 2.6, 0, 2), ball(0.25, '#b3b6bd', 0.3, 2.8, 0.8)); g.userData.hover = 1; return g; },
  sun: () => { const g = G(ball(0.9, '#ffd23f', 0, 3.2, 0, 1, glow('#ffb300')), range(8).map((i) => rot(cone(0.16, 0.5, '#ffb52e', Math.cos(i * 0.785) * 1.35, 3.2 + Math.sin(i * 0.785) * 1.35, 0, 5, glow('#ff9d00')), 0, 0, i * 0.785 - Math.PI / 2))); g.userData.hover = 1; return g; },
  mountain: () => G(cone(2.4, 3.4, '#8a8f98', 0, 1.7, 0, 6), cone(0.86, 1.22, '#ffffff', 0, 2.82, 0, 6)),
  volcano: () => G(cyl(0.7, 2.4, 2.8, '#6e5148', 0, 1.4, 0, 8), cyl(0.6, 0.6, 0.1, '#ff5a1f', 0, 2.82, 0, 8, glow('#ff4000')), at(flame(1.1), 0, 2.8, 0)),
  drop: (c) => { const g = G(ball(0.6, c || '#3fa7e8', 0, 1.2, 0, 2), cone(0.5, 1, c || '#3fa7e8', 0, 1.95, 0, 12)); g.userData.hover = 1; return g; },
  cloud: () => { const g = G(ball(0.7, '#ffffff', 0, 3, 0), ball(0.5, '#f1f4f8', -0.8, 2.9, 0), ball(0.55, '#f1f4f8', 0.8, 2.9, 0)); g.userData.hover = 1; return g; },
  rain: () => { const g = G(ball(0.8, '#75808f', 0, 3.6, 0), ball(0.6, '#8791a0', -0.9, 3.5, 0), ball(0.6, '#8791a0', 0.9, 3.5, 0)); g.userData.rain = range(26).map((i) => { const d = cyl(0.025, 0.025, 0.4, '#5fb8f0', Math.sin(i * 7.3) * 1.3, 0, Math.cos(i * 3.7) * 0.5, 4); g.add(d); return d; }); return g; },
  lightning: () => { const g = G(extrude([[0, 3.6], [-0.7, 1.8], [-0.1, 1.8], [-0.5, 0], [0.8, 2.2], [0.15, 2.2], [0.7, 3.6]], 0.25, '#ffe14a', glow('#ffcc00'))); return g; },
  gear: (c) => { const g = G(); const w = G(rot(cyl(0.8, 0.8, 0.35, c || METAL, 0, 0, 0, 14), Math.PI / 2), range(8).map((i) => rot(box(0.3, 0.35, 0.35, c || METAL, Math.cos(i * 0.785) * 0.9, Math.sin(i * 0.785) * 0.9, 0), 0, 0, i * 0.785)), rot(cyl(0.25, 0.25, 0.4, DARK), Math.PI / 2)); w.position.y = 1.2; g.add(w); g.userData.rotor = w; return g; },
  wind_turbine: () => { const r = G(range(3).map((i) => { const p = G(box(0.2, 1.6, 0.06, '#ffffff', 0, 0.9, 0)); p.rotation.z = i * 2.094; return p; }), ball(0.16, METAL)); r.position.set(0, 3.6, 0.25); const g = G(cyl(0.09, 0.18, 3.6, '#f2f4f6', 0, 1.8, 0), r); g.userData.rotor = r; return g; },
  solar_panel: () => G(cyl(0.08, 0.08, 1.1, METAL, 0, 0.55, 0), rot(G(box(2.2, 0.08, 1.4, '#244f9e', 0, 0, 0), range(3).map((i) => box(0.04, 0.1, 1.4, '#cfd8e2', -0.55 + i * 0.55, 0, 0)), box(2.2, 0.1, 0.04, '#cfd8e2')), 0.7).translateY(1.2)),
  battery: () => G(cyl(0.5, 0.5, 1.5, '#2f3440', 0, 0.75, 0, 12), cyl(0.52, 0.52, 0.5, '#58c26a', 0, 1.25, 0, 12), cyl(0.18, 0.18, 0.2, METAL, 0, 1.6, 0)),
  antenna: () => G([-0.5, 0.5].flatMap((x) => [-0.5, 0.5].map((z) => link([x, 0, z], [0, 3.6, 0], 0.05, '#d5492f'))), [0.8, 1.6, 2.4].map((y) => box(1 - y * 0.28, 0.06, 1 - y * 0.28, '#e9e4da', 0, y, 0)), ball(0.14, '#ff4040', 0, 3.7, 0, 1, glow('#ff0000'))),
  phone: () => G(box(0.9, 1.8, 0.12, DARK, 0, 0.95, 0), box(0.78, 1.5, 0.02, '#4fb7ff', 0, 1, 0.07, glow('#2d8fe0'))),
  computer: () => G(box(1.8, 1.15, 0.12, DARK, 0, 1.2, 0), box(1.65, 1, 0.02, '#58d3a0', 0, 1.2, 0.07, glow('#2aa878')), box(0.15, 0.5, 0.12, METAL, 0, 0.4, -0.05), box(0.8, 0.08, 0.5, METAL, 0, 0.04, 0)),
  telephone: () => G(cyl(0.45, 0.75, 0.6, '#30343d', 0, 0.3, 0, 4), rot(cyl(0.12, 0.12, 1.3, '#b8432f', 0, 0.75, 0), 0, 0, Math.PI / 2), [-0.6, 0.6].map((x) => ball(0.22, '#b8432f', x, 0.65, 0))),
  book: (c) => G(box(1.5, 0.28, 1.1, '#f7f1e1', 0, 0.2, 0), [0.03, 0.37].map((y) => box(1.6, 0.06, 1.2, c || '#b03a3a', 0, y, 0))),
  scroll: () => G(box(1.2, 1.5, 0.05, '#f0dfb4', 0, 1, 0), [0.25, 1.75].map((y) => rot(cyl(0.12, 0.12, 1.5, WOOD, 0, y, 0), 0, 0, Math.PI / 2)), range(5).map((i) => box(0.8, 0.05, 0.02, '#8a744a', 0, 0.6 + i * 0.2, 0.04))),
  letter: () => G(box(1.5, 1, 0.06, '#f7f1e1', 0, 0.8, 0), extrude([[-0.75, 1.3], [0.75, 1.3], [0, 0.7]], 0.1, '#e3d7b8'), ball(0.13, '#c5322e', 0, 0.75, 0.06)),
  clock: () => { const h = G(box(0.07, 0.65, 0.05, DARK, 0, 0.28, 0)); h.position.set(0, 1.3, 0.2); const g = G(rot(cyl(1, 1, 0.25, '#f4f1e8', 0, 1.3, 0, 20), Math.PI / 2), torus(1, 0.1, GOLD, 0, 1.3, 0.05), box(0.4, 0.09, 0.05, DARK, 0.16, 1.3, 0.16), h); g.userData.rotor = h; return g; },
  pipe: () => G(rot(cyl(0.35, 0.35, 3, METAL, 0, 0.8, 0, 10), 0, 0, Math.PI / 2), [-1.5, 0, 1.5].map((x) => rot(cyl(0.45, 0.45, 0.2, '#74818f', x, 0.8, 0, 10), 0, 0, Math.PI / 2))),
  faucet: () => G(cyl(0.12, 0.14, 1.4, METAL, 0, 0.7, 0), rot(cyl(0.12, 0.12, 0.9, METAL, 0.4, 1.4, 0), 0, 0, Math.PI / 2), cyl(0.12, 0.14, 0.35, METAL, 0.8, 1.25, 0), cyl(0.05, 0.07, 0.9, '#5fb8f0', 0.8, 0.6, 0), box(0.5, 0.08, 0.1, '#e5533d', 0, 1.6, 0)),
  sword: () => G(box(0.16, 2, 0.05, '#dfe6ec', 0, 1.6, 0), box(0.7, 0.12, 0.14, GOLD, 0, 0.6, 0), cyl(0.07, 0.07, 0.5, DWOOD, 0, 0.3, 0)),
  shield: (c) => G(extrude([[-0.8, 2], [0.8, 2], [0.8, 1], [0, 0.1], [-0.8, 1]], 0.15, c || '#3f78c9'), box(0.16, 1.4, 0.2, GOLD, 0, 1.15, 0), box(1.2, 0.16, 0.2, GOLD, 0, 1.4, 0)),
  crown: () => G(cyl(0.8, 0.7, 0.5, GOLD, 0, 0.4, 0, 10), range(6).map((i) => cone(0.2, 0.5, GOLD, Math.cos(i * 1.047) * 0.68, 0.85, Math.sin(i * 1.047) * 0.68, 4))),
  flag: (c) => G(cyl(0.05, 0.05, 3, METAL, 0, 1.5, 0), box(1.4, 0.8, 0.05, c || '#e5533d', 0.72, 2.5, 0)),
  heart: () => { const g = G(ball(0.5, '#e8384f', -0.36, 1.7, 0, 2), ball(0.5, '#e8384f', 0.36, 1.7, 0, 2), rot(cone(0.78, 1.2, '#e8384f', 0, 0.98, 0, 10), Math.PI)); g.userData.hover = 1; return g; },
  axe: () => G(rot(cyl(0.07, 0.07, 2.2, WOOD, 0, 1.1, 0), 0, 0, 0.15), extrude([[-0.1, 1.7], [-0.8, 1.5], [-0.8, 2.3], [-0.1, 2.1]], 0.12, METAL)),
  hammer: () => G(cyl(0.08, 0.08, 1.8, WOOD, 0, 0.9, 0), box(0.9, 0.45, 0.45, METAL, 0, 1.9, 0)),
  rope: (c) => G(range(4).map((i) => { const t = torus(0.6, 0.12, c || '#d1b27a', 0, 0.12 + i * 0.2, 0); t.rotation.x = Math.PI / 2; return t; })),
  umbrella: (c) => G(cyl(0.04, 0.04, 2.2, DWOOD, 0, 1.1, 0), cone(1.3, 0.7, c || '#e5533d', 0, 2.3, 0, 8)),
  shoe: (c) => G(box(1.5, 0.15, 0.6, DARK, 0, 0.08, 0), box(1.4, 0.35, 0.55, c || '#e5533d', 0, 0.32, 0), box(0.7, 0.5, 0.55, c || '#e5533d', -0.35, 0.7, 0)),
  question: () => { const g = G(mesh(new THREE.TorusGeometry(0.5, 0.16, 6, 16, Math.PI * 1.35), '#ffd23f', 0, 2.1, 0, glow('#8a6500')).rotateZ(-Math.PI * 0.4), box(0.3, 0.65, 0.3, '#ffd23f', 0, 1.35, 0, glow('#8a6500')), ball(0.2, '#ffd23f', 0, 0.65, 0, 1, glow('#8a6500'))); g.userData.hover = 1; return g; },
  warning: () => G(extrude([[-1, 0.1], [1, 0.1], [0, 1.9]], 0.2, '#ffcf33'), box(0.16, 0.7, 0.26, DARK, 0, 0.95, 0), box(0.16, 0.16, 0.26, DARK, 0, 0.4, 0)),
  sphere: (c) => { const g = G(ball(0.9, c || '#8b45e8', 0, 1.6, 0, 1)); g.userData.hover = 1; return g; },
  cube: (c) => G(box(1.3, 1.3, 1.3, c || '#3f8fd9', 0, 0.65, 0)),
};
export { flame, tree, pine, rock, house, building, box, cyl, ball, cone, G, at };
