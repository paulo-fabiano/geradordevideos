// Cenários + direção. Tudo é função pura do tempo: renderAt(t) sempre dá o mesmo quadro,
// o que permite renderizar trechos em paralelo.
import * as THREE from 'three';
import { PROPS, flame, tree, pine, rock, house, building, box, cyl, ball, cone, G, at, mat } from './kit.js';

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (x) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
const back = (x) => { x = clamp(x); const c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2; };
const lerp = (a, b, k) => a + (b - a) * k;
const rnd = (i) => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };

const SKY = {
  dia: ['#6fb4ea', '#dff1fb', '#fff3dc', 2.6], entardecer: ['#7d9cc9', '#ffd9ac', '#ffd9a8', 2.4], noite: ['#101a3c', '#33437a', '#b9c8ff', 1.7],
};
const GROUND = { rio: '#69a852', campo: '#74b356', vila: '#74b356', deserto: '#e2bd78', neve: '#eef5fa', cidade: '#8c929b', praia: '#ecd59b', caverna: '#6b625c', sala: '#b98552', espaco: '#8b8f9c' };

// Open-front workshop: the camera can travel from the service bay to the road.
function sign(text, width, height, x, y, z, color = '#ffe5a1') {
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 256;
  const ctx = cv.getContext('2d'); ctx.fillStyle = '#183546'; ctx.fillRect(0, 0, 1024, 256);
  ctx.strokeStyle = '#eab447'; ctx.lineWidth = 12; ctx.strokeRect(12, 12, 1000, 232);
  ctx.fillStyle = color; ctx.font = 'bold 90px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, 512, 133, 940);
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(width, height), new THREE.MeshBasicMaterial({ map: tex })); m.position.set(x, y, z); return m;
}
function workshop() {
  const g = G(box(17, 0.2, 17, '#9caeb7', 0, -0.12, -1), box(17, 7.5, 0.3, '#d5d7cd', 0, 3.75, -6),
    box(17, 1.6, 0.05, '#285165', 0, 0.8, -5.82), box(0.3, 7.5, 11, '#a6bdc4', -8.5, 3.75, -0.5),
    box(17, 0.18, 0.2, '#e5a946', 0, 1.65, -5.75), sign('MAGNATA MOTOS', 7, 1.5, 0, 5.5, -5.78),
    box(5.8, 0.12, 3.7, '#324e60', 0, 0.02, 0), box(5.8, 0.025, 0.12, '#f2bc4c', 0, 0.09, 1.8));
  for (let i = -4; i <= 4; i++) g.add(box(0.022, 0.008, 17, '#768f9a', i*2, 0, -1),box(17,0.008,0.022,'#768f9a',0,0,i*2-1));
  // Cabinet drawers, bench, pegboard and individually modeled tools.
  for (const x of [-5.4, 4.8]) {
    g.add(box(3.6,1.45,1.05,'#c94d34',x,0.73,-4.8), box(3.9,0.15,1.35,'#344a58',x,1.52,-4.7));
    for(let j=0;j<4;j++)g.add(box(3.3,0.035,0.03,'#752d26',x,0.3+j*0.31,-4.25),box(1.9,0.04,0.06,'#d4dee0',x,0.42+j*0.31,-4.19));
    g.add(box(3.6,1.9,0.1,'#355363',x,3.05,-5.74));
    for(let j=0;j<6;j++) {
      const xx=x-1.45+j*0.57;
      g.add(box(0.07,0.65,0.07,'#b8c9cc',xx,3.1,-5.61),box(0.24,0.12,0.08,j%2?'#e5ad49':'#c2ccd0',xx,3.44,-5.61));
      for(let k=0;k<3;k++)g.add(box(0.035,0.035,0.025,'#6b8791',xx,2.5+k*0.45,-5.67));
    }
  }
  g.add(at(PROPS.helmet(),4.7,1.6,-4.7,0.55),at(PROPS.fuel_tank(),-5.4,1.6,-4.7,0.46));
  for(let i=0;i<3;i++) g.add(at(PROPS.wheel(),7,0.2+i*0.44,-4.5,0.48));
  g.add(box(0.14,5,0.14,'#365363',-7.1,2.5,-3.6),box(0.14,5,0.14,'#365363',7.1,2.5,-3.6),
    box(14.4,0.16,0.18,'#365363',0,5,-3.6),box(5,0.07,0.25,'#fff7d5',0,4.9,-3.6,{emissive:'#fff2c2',emissiveIntensity:0.7}));
  return g;
}
function roadside() {
  const g = G(box(70,0.15,65,'#87ad64',0,-0.15,-10),box(24,0.08,7,'#42505e',0,-0.03,0));
  for(const z of [-3.2,3.2])g.add(box(24,0.015,0.09,'#ece8d5',0,0.02,z));
  for(let i=-4;i<5;i++)g.add(box(1.3,0.015,0.09,'#f3c34d',i*2.6,0.02,-1.5));
  for(let i=0;i<14;i++) {
    g.add(at((i%3?pine:tree)(),-10+i*1.6,0,-8-rnd(i)*7,1.1+rnd(i+3)));
    if(i%2)g.add(at(rock(),-10+i*1.6,0,-5-rnd(i)*2,0.8));
  }
  for(let i=0;i<6;i++)g.add(at(PROPS.mountain(),-25+i*10,0,-29,3+rnd(i)*2));
  for(let i=-2;i<3;i++)g.add(box(0.1,0.8,0.1,'#eff1e7',i*4,0.4,-4),box(0.13,0.16,0.13,'#df9f35',i*4,0.72,-4));
  g.add(sign('SIGA COM CUIDADO',4,0.9,3,2.9,-5),box(0.1,2.6,0.1,'#a7b9bf',3,1.3,-5.1));
  return g;
}
const MOTO_ENVS = new Set(['oficina', 'estrada']);

function environment(scene, env) {
  const g = new THREE.Group(); scene.add(g);
  const c = GROUND[env] || GROUND.campo;
  const ring = (n, make, r0 = 11, r1 = 24) => { for (let i = 0; i < n; i++) {
    const a = Math.PI + (i + 0.5) / n * Math.PI + (rnd(i) - 0.5) * 0.12, r = lerp(r0, r1, rnd(i + 50));
    const o = make(i); o.position.set(Math.cos(a) * r * 1.1, 0, Math.sin(a) * r - 1); o.rotation.y = rnd(i + 9) * 0.8 - 0.4; o.scale.multiplyScalar(0.9 + rnd(i + 3) * 0.6); g.add(o); } };
  const clouds = () => { for (let i = 0; i < 6; i++) { const k = PROPS.cloud(); k.traverse((m) => { m.castShadow = false; }); k.position.set(-20 + i * 8, 8 + rnd(i) * 4, -26 - rnd(i + 4) * 6); k.scale.setScalar(1.6); g.add(k); } };
  if (env === 'oficina') { g.add(workshop()); } else if (env === 'estrada') { g.add(roadside()); } else if (env === 'rio') {
    for (const s of [-1, 1]) g.add(box(40, 3, 90, c, s * 22.8, -1.5, -10), box(0.7, 2.9, 90, '#a98b5d', s * 2.6, -1.62, -10));
    const w = box(7, 0.1, 90, mat('#3fa0dc', { roughness: 0.25 }), 0, -1.0, -10); g.add(w);
    for (let i = 0; i < 16; i++) { const f = box(0.9, 0.02, 0.1, '#c8ecff', (rnd(i) - 0.5) * 4, -0.93, 0); f.userData.flow = i * 2.2; g.add(f); }
    for (let i = 0; i < 12; i++) { const s = i % 2 ? 1 : -1; g.add(at((i % 3 ? pine : tree)(), s * (7 + rnd(i) * 8), 0, -5 - i * 1.6, 1 + rnd(i + 2) * 0.6)); }
    for (let i = 0; i < 6; i++) g.add(at(rock(), (i % 2 ? 1 : -1) * 3.6, 0, -4 - i * 2.4, 0.6));
    clouds();
  } else if (env === 'sala') {
    g.add(box(26, 0.2, 26, c, 0, -0.1, 0), box(26, 12, 0.3, '#ecd9bd', 0, 6, -7), box(26, 0.35, 0.4, '#8a5a34', 0, 0.2, -6.8));
    for (let i = 0; i < 12; i++) g.add(box(0.04, 0.02, 26, '#9d6d40', -12 + i * 2.2, 0.01, 0));
    for (const x of [-5, 5]) g.add(box(2.4, 3, 0.1, '#8a5a34', x, 4.6, -6.82), box(2.1, 2.7, 0.12, '#a6dcf5', x, 4.6, -6.8), box(2.1, 0.1, 0.16, '#8a5a34', x, 4.6, -6.78));
    g.add(at(PROPS.pillar(), -8.5, 0, -5.5), at(PROPS.pillar(), 8.5, 0, -5.5), box(6, 0.04, 5, '#b94a5a', 0, 0.02, 0));
  } else if (env === 'espaco') {
    g.add(ball(40, c, 0, -40.15, 0, 4));
    for (let i = 0; i < 160; i++) { const s = ball(0.06 + rnd(i) * 0.08, mat('#ffffff', { emissive: '#ffffff' }), (rnd(i + 1) - 0.5) * 70, rnd(i + 2) * 40, -32); s.castShadow = false; g.add(s); }
    ring(6, () => rock('#777b88')); g.add(at(PROPS.planet(), -9, 9, -26, 3));
  } else {
    const gr = new THREE.Mesh(new THREE.CircleGeometry(60, 32).rotateX(-Math.PI / 2), mat(c)); gr.receiveShadow = true; g.add(gr);
    if (env === 'campo') { ring(22, (i) => (i % 3 ? tree : pine)()); clouds(); }
    if (env === 'vila') { ring(9, (i) => house(['#f0d9b0', '#e9c7a4', '#f5e6c8'][i % 3]), 11, 15); ring(16, () => tree(), 18, 26); clouds(); }
    if (env === 'deserto') { ring(12, (i) => (i % 3 ? rock('#c99a5b') : at(PROPS.pyramid(), 0, 0, 0, 1.3)), 13, 26); clouds(); }
    if (env === 'neve') { ring(18, (i) => (i % 4 ? pine() : at(PROPS.mountain(), 0, 0, 0, 1.8)), 12, 26); clouds(); }
    if (env === 'cidade') { ring(16, (i) => building(4 + rnd(i) * 7, ['#7d93ad', '#a98f80', '#8c9aa0', '#6f7f99'][i % 4], 2.4), 13, 24); g.add(box(60, 0.04, 4, '#4d525b', 0, 0.02, -6)); for (let i = 0; i < 14; i++) g.add(box(1, 0.05, 0.12, '#f4f1e8', -20 + i * 3, 0.03, -6)); clouds(); }
    if (env === 'praia') { g.add(box(80, 0.1, 30, mat('#3fb0dc', { roughness: 0.25 }), 0, 0.03, -21)); ring(5, () => rock(), 8, 10); clouds(); }
    if (env === 'caverna') { for (let i = 0; i < 26; i++) { const a = Math.PI * (0.92 + i / 25 * 1.16); g.add(at(ball(2.6, i % 2 ? '#5d5550' : '#6b625c', 0, 0, 0, 0), Math.cos(a) * 10, (i % 3) * 2.2, Math.sin(a) * 9, 1.2)); } g.add(box(40, 22, 0.5, '#4a4440', 0, 10, -12)); for (let i = 0; i < 7; i++) { const s = cone(0.5, 2.4, '#5d5550', -7 + i * 2.3, 9, -7); s.rotation.x = Math.PI; g.add(s); } }
  }
  return g;
}

const SPOT = { centro: [0, 0], esquerda: [-2.5, 0.4], direita: [2.5, 0.4], frente: [0.4, 2.3], fundo: [0, -2.8] };
const SPOT_RIVER = { centro: [-4.8, 1.2], esquerda: [-6.4, 0.4], direita: [5, 0.6], frente: [-4.2, 3], fundo: [5.2, -2.4] };
const DESTROY = new Set(['quebrar', 'queimar', 'apodrecer', 'afundar', 'tombar', 'derreter']);

// Pure pose functions: every field is recomputed from scene-local time.
function animateMechanic(item, effect, lt, t) {
  const {head,arms,tool}=item.inner.userData.mechanic;
  const reach=effect==='ajustar', react=effect==='reagir';
  head.rotation.set(0,0.14*Math.sin(t*1.1),react?-0.12:0);
  const blink=t%4.3<0.14?0.15:1;
  head.children[3].scale.y=blink;head.children[4].scale.y=blink;
  head.children[5].scale.y=0.65+Math.abs(Math.sin(t*6))*0.9;
  arms[0].rotation.set(0,0,-0.12);
  arms[1].rotation.set(0,0,0.18);
  tool.visible=reach;
  if(reach) {
    item.root.position.x+=0.85; item.root.position.z+=0.45;
    item.inner.rotation.z=-0.1;
    arms[1].rotation.set(0.72,0,1.08+Math.sin(lt*5)*0.13);
    arms[0].rotation.set(0.35,0,0.35);
    head.rotation.z=-0.15;
  } else if(react) {
    item.inner.rotation.z=0;
    const surprise=1-smooth((lt-2)/1.2);
    arms[0].rotation.z=-0.3-surprise*1.7; arms[1].rotation.z=0.3+surprise*1.7;
    head.rotation.x=-surprise*0.12;
  } else {
    item.inner.rotation.z=0;
    arms[1].rotation.z=1.0+Math.sin(lt*1.8)*0.14;
    arms[1].rotation.x=0.25;
    arms[0].rotation.x=Math.sin(t*2)*0.08;
  }
}
function animateBike(item, effect, lt, duration, t) {
  const {motor,reservoir,carb}=item.inner.userData.bike;
  const u=item.inner.userData.demo;
  const intake=['misturar','enriquecer','obstruir'].includes(effect);
  const injection=effect==='injetar', ignition=effect==='centelhar', cold=effect==='frio', warm=effect==='aquecer';
  u.g.children.forEach(o=>{o.visible=false;});
  carb.visible=!injection; carb.position.set(-0.65,1.25,-0.05); carb.scale.setScalar(0.21);
  reservoir.position.set(0.3,1.65,0); reservoir.scale.setScalar(0.7);
  const pulse=(lt%1.15)/1.15;
  if(effect==='engasgar') {
    const running=1-smooth((lt-2.0)/0.7);
    item.root.position.x+=Math.sin(lt*37)*0.045*running;
    item.root.rotation.z=Math.sin(lt*29)*0.018*running;
    // Light exhaust puffs end as the engine stalls; no black smoke diagnosis.
    u.smoke.forEach((o,j)=>{
      const age=(lt*0.65+j/6)%1;
      o.visible=lt<2.8; o.position.set(-1.8-age*1.1,0.92+age*0.6,0.48);
      o.scale.setScalar(0.4+age*1.6);o.material.opacity=(1-age)*0.23*running;
    });
  }
  if(cold||warm) {
    const amount=cold?0.32:0.15*smooth(lt/4);
    const tint=new THREE.Color(cold?'#79c6ef':'#e2ae6d');
    motor.traverse(o=>{if(o.isMesh)o.material.color.lerp(tint,amount);});
    u.frost.visible=cold;
    if(cold)u.fuel.forEach((o,j)=>{
      const age=(lt*0.35+j/12)%1; o.visible=true;
      o.position.set(-0.35+(j%4)*0.18,1.65-age*0.5,0.64);o.scale.setScalar(0.55);
    });
    if(warm) {
      u.temperature.visible=true;
      const level=0.2+0.65*smooth(lt/Math.max(4,duration*0.7));
      u.mercury.scale.y=level;u.mercury.position.y=1.37+0.33*level;
      u.mercury.material.color.set('#76cae5').lerp(new THREE.Color('#efb65b'),smooth(lt/5));
    }
    if(warm)u.heat.forEach((o,j)=>{o.visible=true;o.position.x=-0.4+j*0.35+Math.sin(lt*2+j)*0.04;o.position.y=1.95+((lt*0.15+j*0.1)%0.3);});
  }
  if(intake) {
    const reveal=smooth(lt/0.9);
    carb.position.set(-0.65,0.9+0.35*(1-reveal),-0.05+reveal*0.9);carb.scale.setScalar(0.21+0.24*reveal);
    // Blue arrows: intake air; gold droplets: fuel. This is a didactic cutaway.
    u.air.forEach((o,j)=>{
      const a=(lt*0.55+j/12)%1;
      o.visible=effect!=='enriquecer'||j%2===0;
      o.position.set(-2.1+a*1.5,1.62+Math.sin(j*2.4)*0.13,1.27);
      o.scale.setScalar(0.7);
    });
    u.fuel.forEach((o,j)=>{
      const a=(lt*0.65+j/12)%1, blocked=effect==='obstruir'&&a>0.62;
      o.visible=!blocked;o.scale.setScalar(effect==='enriquecer'?0.9:0.7);
      o.position.set(0.35-a,2.3-a*0.68,1.3);
    });
    // Debris stops fuel while the blue air stream continues.
    u.blockage.visible=effect==='obstruir';
  }
  if(injection) {
    u.injected.visible=true;
    u.spray.forEach((o,j)=>{
      const a=(lt*1.5+j/14)%1; o.visible=pulse<0.65;
      o.position.set(-0.65+Math.sin(j*2.4)*a*0.32,1.4-a*0.7,0.8+Math.cos(j*2.4)*a*0.23);
      o.scale.setScalar(1-a*0.5);
    });
  }
  if(ignition) {
    u.electrode.visible=true;
    // First intermittent, then regular sparks: a comparison, not an automatic repair.
    const active=lt<duration*0.45 ? (Math.floor(lt*3)%5===0) : (lt%0.65<0.23);
    u.spark.visible=active;u.spark.scale.setScalar(1);
  }
}
const DETAIL_FRAMES = {
  engine: {center:[-0.15,1.5,0.4],size:[2.7,2.2,1]},
  carburetor: {center:[-0.7,1.7,0.8],size:[3,2.1,1]},
  injector: {center:[-0.65,1.75,0.7],size:[2.3,2.2,1]},
  spark_plug: {center:[0,1.9,1],size:[1.9,2.5,0.8]},
  fuel_tank: {center:[0.25,2.1,0.3],size:[2.7,2.2,1]},
};

class Item {
  constructor(spec, beatStart, env, look, scene, bridge, offset = new THREE.Vector3()) {
    this.kind = spec.kind; this.t0 = beatStart; this.t1 = 1e9; this.segs = [];
    this.root = new THREE.Group(); this.inner = PROPS[spec.kind](spec.color || undefined, { look }); 
    this.root.add(this.inner); scene.add(this.root);
    this.env = env; this.offset = offset; this.base = this.place(spec, bridge); this.root.position.copy(this.base);
    this.root.updateMatrixWorld(true); this.bbox = new THREE.Box3().setFromObject(this.inner);
    if (this.inner.userData.demo) this.inner.add(this.inner.userData.demo.g);
    this.mats = []; this.inner.traverse((m) => { if (m.isMesh) this.mats.push([m.material, m.material.color.clone()]); });
    this.fires = null; this.halves = null; this.scene = scene;
  }
  place(spec, bridge) { // onde o objeto pisa nesta cena (a altura muda conforme a ponte)
    const env = this.env, u = this.inner.userData; let [x, z] = (env === 'rio' ? SPOT_RIVER : SPOT)[spec.spot] || [0, 0], y = 0;
    if (u.span) { x = 0; z = 0; } else if (env === 'rio' && u.float) { x = 0; z = spec.spot === 'fundo' ? -3 : 1; y = -1; }
    else if (env === 'rio' && ['person', 'crowd', 'car', 'truck', 'cart', 'train', 'horse'].includes(spec.kind) && spec.spot === 'centro') {
      const b = bridge; if (b) { x = b.float ? 0 : -0.8; z = b.float ? 1 : 0; y = b.deck ?? 0; } }
    return new THREE.Vector3(x, y, z).add(this.offset);
  }
  split() { // corta a geometria de verdade em duas metades (x<0 e x>0)
    if (this.halves) return this.halves;
    this.root.updateMatrixWorld(true); const inv = this.root.matrixWorld.clone().invert(), src = [];
    this.inner.traverse((m) => { if (m.isMesh) { const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone(); g.applyMatrix4(inv.clone().multiply(m.matrixWorld)); src.push([g.attributes.position, m.material]); } });
    this.halves = [-1, 1].map((s) => {
      const p = new THREE.Group(); this.root.add(p);
      for (const [pos, material] of src) {
        const out = [];
        for (let i = 0; i < pos.count; i += 3) {
          const tri = [0, 1, 2].map((k) => new THREE.Vector3().fromBufferAttribute(pos, i + k)), poly = [];
          tri.forEach((a, k) => { const b = tri[(k + 1) % 3], A = a.x * s >= 0, B = b.x * s >= 0; if (A) poly.push(a); if (A !== B) poly.push(a.clone().lerp(b, a.x / (a.x - b.x))); });
          for (let k = 1; k + 1 < poly.length; k++) for (const v of [poly[0], poly[k], poly[k + 1]]) out.push(v.x, v.y, v.z);
        }
        if (!out.length) continue;
        const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(out, 3)); g.computeVertexNormals();
        const mt = material.clone(); mt.side = THREE.DoubleSide; const m = new THREE.Mesh(g, mt); m.castShadow = m.receiveShadow = true; p.add(m);
      }
      return { p, s };
    });
    return this.halves;
  }
  update(t, dur) {
    const on = t >= this.t0 && t < this.t1 + 0.35; this.root.visible = on; if (!on) return;
    const i = this.inner, r = this.root, u = i.userData;
    const k = back((t - this.t0) / 0.55) * (t > this.t1 ? 1 - smooth((t - this.t1) / 0.35) : 1);
    r.scale.setScalar(Math.max(0.001, k)); r.rotation.set(0, 0, 0);
    const si = Math.max(0, this.segs.findLastIndex((s) => t >= s.t0)), sb = this.segs[si];
    r.position.copy(si ? this.segs[si - 1].base : sb.base).lerp(sb.base, smooth((t - sb.t0) / 0.6));
    i.visible = true; i.scale.setScalar(1); if (this.halves) this.halves.forEach((h) => { h.p.visible = false; }); if (this.fires) this.fires.visible = false;
    this.mats.forEach(([m, c]) => m.color.copy(c));
    if (u.hover) r.position.y += Math.sin(t * 1.8 + this.base.x) * 0.12;
    if (u.float) { r.position.y += Math.sin(t * 1.6) * 0.07; r.rotation.z = Math.sin(t * 1.2) * 0.035; }
    if (u.rotor) u.rotor.rotation.z = -t * 1.8;
    if (u.rain) u.rain.forEach((d, n) => { d.position.y = 3.2 - ((t * 4 + rnd(n) * 3.2) % 3.2); });
    i.traverse((o) => { if (o.userData.flicker) { o.scale.y = 1 + Math.sin(t * 17 + o.id) * 0.1 + Math.sin(t * 29) * 0.06; } });
    const seg = this.segs.findLast((s) => t >= s.t0) || this.segs[0], lt = t - seg.t0, e = seg.effect;
    const q = clamp((lt - Math.min(1.6, seg.d * 0.3)) / 1.4); // efeitos destrutivos: deixa ver o objeto inteiro antes
    let walk = 0;
    if (e === 'quebrar' && q > 0) {
      i.visible = false; r.updateMatrixWorld(true);
      for (const h of this.split()) { h.p.visible = true; const f = q * q; if (u.span) { const a = h.s * f * 0.36; h.p.rotation.z = a; h.p.position.set(h.s * 4 * (1 - Math.cos(a)), -h.s * 4 * Math.sin(a), 0); } // pende das margens
        else { h.p.rotation.z = -h.s * f * 0.65; h.p.position.set(h.s * f * 0.5, -f * 0.1, 0); } }
    } else if (e === 'queimar') {
      if (!this.fires) { const b = this.bbox.getSize(new THREE.Vector3()); this.fires = G([...Array(6).keys()].map((n) => at(flame(0.8 + rnd(n) * 0.5), (rnd(n + 1) - 0.5) * b.x * 0.8, b.y * 0.35 * rnd(n + 5), (rnd(n + 8) - 0.5) * b.z * 0.6 + b.z * 0.3))); r.add(this.fires); }
      this.fires.visible = true; this.fires.scale.setScalar(Math.max(0.001, q)); this.fires.children.forEach((f, n) => { f.scale.y = 1 + Math.sin(t * 14 + n * 2) * 0.18; });
      const d = new THREE.Color('#2a2220'); this.mats.forEach(([m]) => m.color.lerp(d, q * 0.75));
    } else if (e === 'apodrecer') { const d = new THREE.Color('#5c6330'); this.mats.forEach(([m]) => m.color.lerp(d, q * 0.75)); i.scale.y = 1 - q * 0.12; }
    else if (e === 'derreter') { i.scale.set(1 + q * 0.35, 1 - q * 0.75, 1 + q * 0.35); }
    else if (e === 'afundar') { r.position.y -= q * q * 2.2; r.rotation.z += q * 0.5; }
    else if (e === 'tombar') { r.rotation.z = q * q * 1.45; }
    else if (e === 'tremer') { r.position.x += Math.sin(t * 38) * 0.05; r.rotation.z += Math.sin(t * 31) * 0.02; }
    else if (e === 'girar') { i.rotation.y = lt * 1.1; }
    else if (e === 'pular') { r.position.y += Math.abs(Math.sin(lt * 4)) * 0.45; }
    else if (e === 'crescer') { i.scale.setScalar(0.5 + 0.6 * smooth(lt / Math.min(3, seg.d))); }
    else if (e === 'voar') { r.position.y += smooth(lt / seg.d) * 3.2; }
    else if (e === 'andar') { walk = 1; r.position.x += lerp(-1.1, 1.1, clamp(lt / seg.d)); }
    if (u.wheels) u.wheels.forEach(w => { w.rotation.z = e === 'andar' ? -lt * 2.3 : 0; });
    if (e !== 'girar') i.rotation.y = this.kind === 'person' && walk ? 1.1 : 0;
    const poseLimbs = (L, ph) => { const s = Math.sin(t * (walk ? 7 : 2.2) + ph), a = walk ? 0.6 : 0.12; L[0].rotation.x = s * a; L[1].rotation.x = -s * a; L[2].rotation.x = walk ? -s * a : 0; L[3].rotation.x = walk ? s * a : 0; L[0].rotation.z = -0.18; L[1].rotation.z = walk ? 0.18 : 0.18 + Math.max(0, Math.sin(t * 1.3 + ph)) * 0.9; };
    i.traverse((o) => { if (o.userData.limbs) poseLimbs(o.userData.limbs, o.id); });
    if (u.mechanic) animateMechanic(this,e,lt,t);
    if (u.bike) animateBike(this,e,lt,seg.d,t);
  }
}

export function build(stage, W, H) {
  const R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  R.setPixelRatio(1); R.setSize(W, H); document.body.appendChild(R.domElement);
  R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap; R.toneMapping = THREE.NoToneMapping;
  const scene = new THREE.Scene(), env = stage.environment, night = env === 'espaco' || env === 'caverna' ? 'noite' : stage.time;
  const [top, bot, sunC, sunI] = SKY[night] || SKY.dia;
  const cv = document.createElement('canvas'); cv.width = 4; cv.height = 256; const x = cv.getContext('2d'), gr = x.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, top); gr.addColorStop(0.75, bot); x.fillStyle = gr; x.fillRect(0, 0, 4, 256); const bg = new THREE.CanvasTexture(cv); bg.colorSpace = THREE.SRGBColorSpace; scene.background = bg;
  if (env !== 'espaco') scene.fog = new THREE.Fog(bot, 30, 75);
  scene.add(new THREE.HemisphereLight(night === 'noite' ? '#a9b8ff' : '#ffffff', '#b9a184', night === 'noite' ? 2.1 : 1.7));
  const sun = new THREE.DirectionalLight(sunC, env === 'caverna' ? 1.6 : sunI); sun.position.set(-7, 13, 9); sun.castShadow = true; sun.shadow.mapSize.set(1536, 1536); sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.03;
  Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, far: 45 }); scene.add(sun);
  if (MOTO_ENVS.has(env)) {
    sun.position.x += 11; sun.target.position.set(11, 0, 0); scene.add(sun.target);
    Object.assign(sun.shadow.camera, { left: -30, right: 30, top: 25, bottom: -25, far: 85 });
    sun.shadow.mapSize.set(2048, 2048);
  }
  const world = environment(scene, env);
  const locations = new Set(stage.beats.map(b => b.environment || env));
  const offsets = new Map([[env, new THREE.Vector3()]]);
  for (const place of locations) if (place !== env) {
    const offset = new THREE.Vector3(offsets.size * 22, 0, 0);
    offsets.set(place, offset); environment(scene, place).position.copy(offset);
  }
  if (MOTO_ENVS.has(env)) {
    const fill = new THREE.DirectionalLight('#bce7ff', 1.1); fill.position.set(8, 6, -3); scene.add(fill);
  }

  const items = []; let live = new Map();
  const beats = stage.beats.map((b, n) => {
    const beatEnv = b.environment || env, offset = offsets.get(beatEnv);
    const next = new Map(), specs = b.objects.filter((o) => PROPS[o.kind]);
    const ordered = [...specs].sort((a, z) => (a.kind === 'person') - (z.kind === 'person')); let bridge = null; const focus = [];
    ordered.forEach((s, j) => {
      const key = beatEnv + s.kind + s.spot + (s.color || ''); let it = live.get(key);
      const prev = it && it.segs.at(-1);
      if (!it || DESTROY.has(prev.effect)) it = new Item(s, n ? b.t0 + 0.15 + 0.12 * j : b.t0 - 1, beatEnv, stage.look, scene, bridge, offset); else live.delete(key);
      if (!items.includes(it)) items.push(it);
      it.segs.push({ t0: b.t0, d: b.t1 - b.t0, effect: s.effect, base: it.place(s, bridge) }); next.set(key, it);
      const u = it.inner.userData; if (u.span || u.float) bridge = { deck: u.span ? u.deck : it.base.y + 0.45, float: u.float };
      focus.push(it);
    });
    live.forEach((it) => { it.t1 = b.t0; }); live = next;
    // câmera: enquadra o protagonista (1º objeto) ou o conjunto
    const main = focus.find((f) => f.kind === specs[0]?.kind), bb = new THREE.Box3();
    const detail = main?.kind === 'motorcycle' && DETAIL_FRAMES[b.focus];
    if (detail) bb.setFromCenterAndSize(new THREE.Vector3(...detail.center).add(offset), new THREE.Vector3(...detail.size));
    else if (b.shot === 'perto' && main) bb.copy(main.bbox); else focus.forEach((f) => bb.union(f.bbox));
    if (bb.isEmpty()) bb.set(new THREE.Vector3(-3, 0, -2), new THREE.Vector3(3, 3, 2));
    const c = bb.getCenter(new THREE.Vector3()), s = bb.getSize(new THREE.Vector3()), hf = Math.tan(THREE.MathUtils.degToRad(48) / 2), wf = hf * W / H;
    let d = Math.max(Math.max(s.x, s.z * 0.6) / 2 / wf, s.y / 2 / (hf * 0.6)) * 1.1 + s.z / 2;
    d = clamp(d * (b.shot === 'geral' ? 1.25 : 1), detail ? 4.0 : 4.8, 17);
    const side = n % 2 ? 1 : -1, el = { baixo: 0.1, alto: 0.6, geral: 0.32 }[b.shot] ?? 0.22;
    const a0 = b.shot === 'orbita' ? side * (detail ? 0.28 : 0.6) : side * (0.12 + rnd(n) * 0.22), a1 = b.shot === 'orbita' ? -side * (detail ? 0.28 : 0.6) : a0 - side * 0.22;
    return { ...b, pose: (k) => { const a = lerp(a0, a1, k), dd = d * lerp(1.06, 0.92, k); return [c.x + Math.sin(a) * Math.cos(el) * dd, Math.max(0.7, c.y + Math.sin(el) * dd), c.z + Math.cos(a) * Math.cos(el) * dd, c.x, c.y, c.z]; } };
  });
  const cam = new THREE.PerspectiveCamera(48, W / H, 0.1, 200);
  const raw = (n, t) => beats[n].pose(clamp((t - beats[n].t0) / (beats[n].t1 - beats[n].t0), 0, 1.3));
  const pose = (t) => {
    let n = beats.findLastIndex((b) => t >= b.t0); if (n < 0) n = 0; let p = raw(n, t);
    if (n > 0) { const k = smooth((t - beats[n].t0) / ((beats[n].environment || env) !== (beats[n-1].environment || env) ? 2.3 : 1.5)); if (k < 1) { const o = raw(n - 1, t); p = p.map((v, i) => lerp(o[i], v, k)); } }
    else { const k = smooth(t / 2.4), far = [p[0] - 2, p[1] + 1.5, p[2] + 3, p[3], p[4], p[5]]; p = p.map((v, i) => lerp(far[i], v, k)); } // abertura: voa até a cena
    return p;
  };
  const step = (t) => {
      items.forEach((i) => i.update(t));
      world.children.forEach((o) => { if (o.userData.flow !== undefined) o.position.z = -30 + ((o.userData.flow + t * 1.6) % 36); });
      const p = pose(t); cam.position.set(p[0], p[1], p[2]); cam.lookAt(p[3], p[4], p[5]);
  };
  // exportação para o Blender: geometria uma vez, depois só o que mudou em cada quadro
  const ids = new Map(), last = [], rd = (a) => Array.from(a, (v) => Math.round(v * 1e4) / 1e4);
  return {
    canvas: R.domElement,
    renderAt(t) { step(t); R.render(scene, cam); },
    dumpAt(t) {
      step(t); scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
      const meshes = [], moves = [], seen = new Set();
      const walk = (o) => { if (!o.visible) return; if (o.isMesh) {
        let id = ids.get(o); const m = o.material;
        if (id === undefined) { id = ids.size; ids.set(o, id); const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry; meshes.push({ id, pos: rd(g.attributes.position.array), emissive: m.emissive.getHex() ? m.emissiveIntensity : 0, opacity: m.transparent ? m.opacity : 1, shadow: o.castShadow }); }
        seen.add(id); const mx = rd(o.matrixWorld.elements), c = rd(m.color.toArray()), k = mx.join() + c.join();
        if (last[id] !== k) { last[id] = k; moves.push([id, mx, c]); } }
        o.children.forEach(walk); };
      walk(scene);
      const hidden = []; last.forEach((k, id) => { if (k && !seen.has(id)) { last[id] = null; hidden.push(id); } });
      return { meshes, moves, hidden, cam: rd(cam.matrixWorld.elements) };
    },
    look: { top, bot, sun: sunC, night: night === 'noite', fog: env !== 'espaco' },
  };
}
