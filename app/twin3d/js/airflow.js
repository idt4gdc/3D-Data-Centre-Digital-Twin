// Soğuk/sıcak koridor: hava hacimleri ve hareketli hava akışı parçacıkları.
// InRow soğutucular sıcak koridordan (rack arkası) emer, soğuk koridora (rack önü) üfler.
// Rack'ler soğuk havayı önden alır, arkadan sıcak koridora atar. Delikli karolardan da soğuk hava yükselir.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, z, -y);

function dotTexture() {
  const S = 64, c = document.createElement('canvas'); c.width = c.height = S;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
  grd.addColorStop(0, 'rgba(255,255,255,1)'); grd.addColorStop(0.4, 'rgba(255,255,255,0.55)'); grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd; g.fillRect(0, 0, S, S);
  return new THREE.CanvasTexture(c);
}

/**
 * @param scene three sahnesi
 * @param o { row, racks, coolers, zf, depth, room } — tek sıra (yaw 0: ön güneye bakar)
 */
export function buildAirflow(scene, o) {
  const { racks, coolers, zf, depth, room } = o;
  const rowY = o.row.y;
  const front = rowY - depth / 2, rear = rowY + depth / 2;
  const x0 = Math.min(...coolers.map((c) => c.x0), ...racks.map((r) => r.x0));
  const x1 = Math.max(...coolers.map((c) => c.x1), ...racks.map((r) => r.x1));
  const top = zf + 2.0;
  const group = new THREE.Group(); scene.add(group);

  // Hava hacimleri: soğuk koridor (rack önü → cam duvar), sıcak koridor (rack arkası → kuzey duvarı, kapalı)
  const vol = (a, b, color, opacity) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(b[0] - a[0], b[2] - a[2], b[1] - a[1]),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false, side: THREE.DoubleSide }));
    m.position.copy(V((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2));
    m.renderOrder = 4; group.add(m); return m;
  };
  vol([x0, room.y0 + 0.02, zf + 0.005], [x1, front - 0.005, top], 0x3d8bff, 0.07);
  vol([x0, rear + 0.005, zf + 0.005], [x1, room.y1 - 0.005, top], 0xff5a3c, 0.09);
  // Zemin şeritleri (koridor rengi döşemede de okunsun)
  const strip = (y0, y1, color) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, y1 - y0),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.16, depthWrite: false }));
    m.rotation.x = -Math.PI / 2; m.position.copy(V((x0 + x1) / 2, (y0 + y1) / 2, zf + 0.004)); m.renderOrder = 4; group.add(m);
  };
  strip(room.y0 + 0.02, front, 0x3d8bff);
  strip(rear, room.y1, 0xff5a3c);

  // Parçacık yolları: [başlangıç, ara, bitiş] (NetBox çerçevesi)
  const R = Math.random;
  const nearestCooler = (x) => coolers.reduce((a, c) => (Math.abs(c.cx - x) < Math.abs(a.cx - x) ? c : a), coolers[0]);
  const randRackX = () => { const r = racks[Math.floor(R() * racks.length)]; return r.x0 + 0.05 + R() * (r.x1 - r.x0 - 0.1); };
  const paths = [];
  const N_COLD = 420, N_HOT = 420;
  for (let i = 0; i < N_COLD; i++) {
    const z = zf + 0.25 + R() * 1.65, tx = randRackX();
    if (i % 3 === 0) {
      // Delikli karodan yükselen hava
      const sy = front - 0.1 - R() * 0.5;
      paths.push({ cold: true, p: [[tx + (R() - 0.5) * 0.3, sy, zf + 0.02], [tx, sy + 0.05, z], [tx, front + 0.05, z]] });
    } else {
      // InRow önünden çıkıp soğuk koridordan rack önüne
      const c = coolers[Math.floor(R() * coolers.length)];
      const sx = c.cx + (R() - 0.5) * 0.22, my = front - 0.35 - R() * 0.45;
      paths.push({ cold: true, p: [[sx, front - 0.01, z], [(sx + tx) / 2, my, z + (R() - 0.5) * 0.2], [tx, front + 0.05, z]] });
    }
  }
  for (let i = 0; i < N_HOT; i++) {
    const sx = randRackX(), z = zf + 0.3 + R() * 1.6;
    const c = nearestCooler(sx), ex = c.cx + (R() - 0.5) * 0.2;
    const my = rear + 0.35 + R() * 0.5;
    paths.push({ cold: false, p: [[sx, rear + 0.02, z], [(sx + ex) / 2, my, Math.min(top - 0.05, z + 0.25)], [ex, rear - 0.03, Math.min(top - 0.1, z + 0.1)]] });
  }
  const n = paths.length;
  const pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
  paths.forEach((p) => {
    p.v = p.p.map((q) => V(...q));
    p.l1 = p.v[0].distanceTo(p.v[1]); p.l2 = p.v[1].distanceTo(p.v[2]);
    p.t = R(); p.speed = (0.35 + R() * 0.3) / (p.l1 + p.l2); // ~0,35–0,65 m/s
    p.c = new THREE.Color(p.cold ? 0x7cc4ff : 0xff7a45);
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({
    size: 0.05, map: dotTexture(), vertexColors: true, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending, sizeAttenuation: true,
  }));
  pts.frustumCulled = false; pts.renderOrder = 5;
  group.add(pts);

  const tmp = new THREE.Vector3();
  function update(dt) {
    for (let i = 0; i < n; i++) {
      const p = paths[i];
      p.t += p.speed * dt; if (p.t > 1) p.t -= 1;
      const d = p.t * (p.l1 + p.l2);
      if (d < p.l1) tmp.lerpVectors(p.v[0], p.v[1], d / p.l1);
      else tmp.lerpVectors(p.v[1], p.v[2], (d - p.l1) / p.l2);
      pos[i * 3] = tmp.x; pos[i * 3 + 1] = tmp.y; pos[i * 3 + 2] = tmp.z;
      const f = Math.sin(Math.PI * p.t) * 0.9; // uçlarda söner
      col[i * 3] = p.c.r * f; col[i * 3 + 1] = p.c.g * f; col[i * 3 + 2] = p.c.b * f;
    }
    geo.attributes.position.needsUpdate = true;
    geo.attributes.color.needsUpdate = true;
  }
  update(0);
  return { update, x0, x1, front, rear, top };
}
