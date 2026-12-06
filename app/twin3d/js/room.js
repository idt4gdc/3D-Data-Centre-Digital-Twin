// Oda kabuğu ve NetBox'ta kaydı olmayan nesneler.
// Kaynak: iDT4GDC oda verisi (pages/bitnet_oda_3b.html, dizi "E") ve büyütülmüş altyapı (pages/bitnet_altyapi.html; 2026-12-03'te silindi, git geçmişinde).
// Çerçeve NetBox ile aynı: x doğu, y kuzey, z yukarı (m). Bina zemini z = 0, yükseltilmiş döşeme z = 0,4.
import * as THREE from 'three';
import * as TX from './textures.js';

const V = (x, y, z) => new THREE.Vector3(x, z, -y);

export const ROOMDATA = {
  slab: [[-1.72, -2.92, -0.3], [4.72, 3.39, 0.0]],
  inner: { x0: -1.6, x1: 4.6, y0: -2.8, y1: 3.27 },   // iç duvar yüzleri (oda + ofis)
  raised: [[-1.6, 0.0, 0.0], [4.6, 3.27, 0.4]],       // yükseltilmiş döşeme (oda)
  office: [[-1.6, -2.8, 0.0], [4.6, -0.04, 0.01]],
  ceil: 3.0, ground: -0.3,
  glass: [[[-1.6, -0.04, 0.0], [3.25, 0.0, 3.0]], [[4.15, -0.04, 0.0], [4.6, 0.0, 3.0]], [[3.25, -0.04, 2.5], [4.15, 0.0, 3.0]]],
  door: [[3.25, -0.04, 0.0], [4.15, 0.0, 2.5]],
  lights: [[0.0, 0.45], [1.8, 0.45], [3.35, 0.45], [0.0, 2.62], [1.8, 2.62], [3.35, 2.62]], // 1,2 × 0,3 m panel, sol-alt köşe
  officeLights: [[0.0, -1.7], [1.8, -1.7]],          // ofis armatürü (oda verisinde yok, gösterim)
  powerPanel: [[4.35, 0.35, 0.9], [4.6, 1.05, 2.4]],
  fireTank: [[-1.45, 2.765, 0.4], [-1.1, 3.115, 1.85]],
  ups: [[3.75, 2.17, 0.4], [4.55, 3.17, 2.3]],
  // Sıcak koridor kapatması (oda verisi, 3,3 m'ye uzatılmış hali: pages/bitnet_oda_3b.html)
  hotRoof: [[0.0, 2.27, 2.4], [3.3, 3.27, 2.42]],
  hotDoors: [[[-0.03, 2.27, 0.4], [0.0, 3.27, 2.4]], [[3.3, 2.27, 0.4], [3.33, 3.27, 2.4]]],
  battery: [[3.75, 1.3, 0.4], [4.55, 2.02, 2.3]],
  chillers: [[[0.9, 3.7, -0.3], [2.3, 4.9, 1.5]], [[2.5, 3.7, -0.3], [3.9, 4.9, 1.5]]],
  desk: [[0.5, -1.75, 0.01], [2.1, -1.0, 0.75]],
  laptop: [[0.85, -1.63, 0.75], [1.2, -1.38, 0.77]],
  fpga: [[1.5, -1.57, 0.75], [1.64, -1.45, 0.795]],
};

const SRC = "NetBox'ta kaydı yok. Konum iDT4GDC oda verisinden (pages/bitnet_oda_3b.html).";

function boxAB(a, b, mat) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(b[0] - a[0], b[2] - a[2], b[1] - a[1]), mat);
  m.position.copy(V((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2));
  return m;
}
/** İki nokta arası boru (NetBox çerçevesinde noktalar). */
function pipe(points, r, mat, group) {
  for (let i = 0; i + 1 < points.length; i++) {
    const a = V(...points[i]), b = V(...points[i + 1]);
    const len = a.distanceTo(b);
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 16), mat);
    m.position.copy(a).add(b).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
    m.castShadow = true; group.add(m);
  }
  for (let i = 1; i + 1 < points.length; i++) {
    const s = new THREE.Mesh(new THREE.SphereGeometry(r, 16, 12), mat);
    s.position.copy(V(...points[i])); group.add(s);
  }
}

export function buildFacility(scene) {
  const group = new THREE.Group(); scene.add(group);
  const pick = [], walls = [], spinners = [];
  const reg = (obj, info) => {
    const i = { ...info, root: obj };
    obj.traverse((o) => { if (o.isMesh) { o.userData.info = i; pick.push(o); } });
  };
  const std = (o) => new THREE.MeshStandardMaterial(o);
  const M = {
    concrete: std({ color: 0x8d9192, roughness: 0.95 }),
    raisedSide: std({ color: 0x8f9599, roughness: 0.7, metalness: 0.2 }),
    wall: std({ color: 0xd3d6d2, roughness: 0.95 }),
    cap: std({ color: 0x5b6063, roughness: 0.9 }),
    glass: new THREE.MeshPhysicalMaterial({ color: 0xcfe6ee, roughness: 0.05, metalness: 0, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide }),
    alu: std({ color: 0x6f767c, roughness: 0.35, metalness: 0.8 }),
    lamp: new THREE.MeshBasicMaterial({ color: 0xfbfdff }),
    black: std({ color: 0x15171a, roughness: 0.5, metalness: 0.4 }),
    panel: std({ color: 0xbfc4c6, roughness: 0.6, metalness: 0.3 }),
    red: std({ color: 0xb3261e, roughness: 0.4, metalness: 0.3 }),
    chiller: std({ color: 0xd5dad8, roughness: 0.6, metalness: 0.3 }),
    supply: std({ color: 0x2f6fb0, roughness: 0.6 }),
    retn: std({ color: 0xb5523b, roughness: 0.6 }),
    wood: std({ color: 0xb08a5e, roughness: 0.65 }),
    leg: std({ color: 0x2b2f33, roughness: 0.4, metalness: 0.7 }),
  };

  /* Dış zemin ve bina döşemesi */
  const gt = TX.ground(); gt.repeat.set(30, 30);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), std({ map: gt, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2; ground.position.copy(V(1.5, 1, ROOMDATA.ground - 0.002)); ground.receiveShadow = true;
  group.add(ground);
  const slab = boxAB(...ROOMDATA.slab, M.concrete); slab.receiveShadow = true; group.add(slab);

  /* Yükseltilmiş döşeme (oda) */
  const [ra, rb] = ROOMDATA.raised;
  const ft = TX.floorTile(false); ft.repeat.set((rb[0] - ra[0]) / 0.6, (rb[1] - ra[1]) / 0.6);
  const floorTop = std({ map: ft, roughness: 0.8, metalness: 0.05 });
  const raised = boxAB(ra, rb, [M.raisedSide, M.raisedSide, floorTop, M.raisedSide, M.raisedSide, M.raisedSide]);
  raised.receiveShadow = true; group.add(raised);

  /* Ofis halısı */
  const ct = TX.carpet(); ct.repeat.set(8, 4);
  const carpet = boxAB(...ROOMDATA.office, std({ map: ct, roughness: 1 })); carpet.receiveShadow = true; group.add(carpet);

  /* Duvarlar: iç yüzler, yalnızca içten görünür. Dışarıdan bakınca kesit görünümü verir. */
  const I = ROOMDATA.inner, H = ROOMDATA.ceil;
  const wallPlane = (w, x, y, ry) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, H), M.wall);
    m.position.copy(V(x, y, H / 2)); m.rotation.y = ry; m.receiveShadow = true; group.add(m); walls.push(m);
  };
  const wx = I.x1 - I.x0, wy = I.y1 - I.y0, cx = (I.x0 + I.x1) / 2, cy = (I.y0 + I.y1) / 2;
  wallPlane(wx, cx, I.y1, 0);             // kuzey
  wallPlane(wx, cx, I.y0, Math.PI);       // ofis güney
  wallPlane(wy, I.x0, cy, Math.PI / 2);   // batı
  wallPlane(wy, I.x1, cy, -Math.PI / 2);  // doğu
  // Bitnet logosu: ofisin batı duvarında, masaya bakar (genel görünümde görünen duvar).
  // Duvar gibi yalnızca içten görünür; şeffaf PNG, duvar ışığıyla aydınlanır.
  {
    const logoW = 1.2, logoH = logoW * 178 / 480;
    const tex = new THREE.TextureLoader().load('public/logo/bitnet.png');
    tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    const logo = new THREE.Mesh(new THREE.PlaneGeometry(logoW, logoH),
      new THREE.MeshStandardMaterial({ map: tex, transparent: true, alphaTest: 0.02, roughness: 0.7 }));
    const [da, db] = ROOMDATA.desk;
    logo.position.copy(V(I.x0 + 0.006, (da[1] + db[1]) / 2, 1.75));
    logo.rotation.y = Math.PI / 2;
    group.add(logo); walls.push(logo);
  }
  // Duvar başlıkları (kalınlık üstten görünsün)
  [[[-1.72, -2.92, H - 0.01], [-1.6, 3.39, H]], [[4.6, -2.92, H - 0.01], [4.72, 3.39, H]],
   [[-1.6, 3.27, H - 0.01], [4.6, 3.39, H]], [[-1.6, -2.92, H - 0.01], [4.6, -2.8, H]]].forEach(([a, b]) => {
    const m = boxAB(a, b, M.cap); group.add(m); walls.push(m);
  });

  /* Tavan (aşağı bakar; üstten görünmez) */
  const cet = TX.ceilingTile(); cet.repeat.set(wx / 0.6, wy / 0.6);
  const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(wx, wy), std({ map: cet, roughness: 0.95 }));
  ceiling.rotation.x = Math.PI / 2; ceiling.position.copy(V(cx, cy, H)); group.add(ceiling); walls.push(ceiling);
  [...ROOMDATA.lights, ...ROOMDATA.officeLights].forEach(([x, y]) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.3), M.lamp); // aşağı bakar, üstten görünmez
    m.rotation.x = Math.PI / 2; m.position.copy(V(x + 0.6, y + 0.15, H - 0.008)); group.add(m); walls.push(m);
  });

  /* Cam duvar, kapı ve kayıtlar */
  ROOMDATA.glass.forEach(([a, b]) => { const m = boxAB(a, b, M.glass); m.renderOrder = 3; group.add(m); walls.push(m); });
  const door = boxAB(...ROOMDATA.door, M.glass); door.renderOrder = 3; group.add(door); walls.push(door);
  const mull = (a, b) => { const m = boxAB(a, b, M.alu); m.castShadow = true; group.add(m); walls.push(m); };
  [-1.6, -0.4, 0.8, 2.0, 3.25, 4.15].forEach((x) => mull([x, -0.05, 0], [x + 0.04, 0.01, H]));
  mull([-1.6, -0.05, 0], [4.6, 0.01, 0.06]);
  mull([-1.6, -0.05, H - 0.05], [4.6, 0.01, H]);
  mull([3.25, -0.05, 2.48], [4.15, 0.01, 2.53]);
  mull([4.0, -0.09, 0.95], [4.02, -0.05, 1.35]); // kapı kolu (ofis tarafı)

  /* Enerji panosu ve gazlı söndürme tüpü */
  const pp = boxAB(...ROOMDATA.powerPanel, M.panel); pp.castShadow = true;
  pp.add(new THREE.LineSegments(new THREE.EdgesGeometry(pp.geometry), new THREE.LineBasicMaterial({ color: 0x6f767c })));
  group.add(pp);
  reg(pp, { title: 'Enerji panosu', sub: 'Ana pano: şebeke → UPS, chiller', rows: [['Konum', 'doğu duvarı']], note: SRC });
  const [fa, fb] = ROOMDATA.fireTank, fr = (fb[0] - fa[0]) / 2, fh = fb[2] - fa[2];
  const tank = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(fr, fr, fh - 0.12, 32), M.red);
  body.position.y = (fh - 0.12) / 2;
  const dome = new THREE.Mesh(new THREE.SphereGeometry(fr, 32, 12, 0, Math.PI * 2, 0, Math.PI / 2), M.red);
  dome.position.y = fh - 0.12;
  const valve = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.1, 16), M.alu);
  valve.position.y = fh - 0.12 + fr;
  tank.add(body, dome, valve);
  tank.position.copy(V((fa[0] + fb[0]) / 2, (fa[1] + fb[1]) / 2, fa[2]));
  tank.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  group.add(tank);
  reg(tank, { title: 'Gazlı söndürme tüpü', sub: 'Yangın söndürme', rows: [['Konum', 'kuzeybatı köşesi']], note: SRC });

  /* APC Symmetra PX ve akü kabini: ön yüzleri batıya (oda içine) bakar */
  const upsTx = TX.upsFront();
  const upsFront = std({ map: upsTx.map, emissiveMap: upsTx.emissive, emissive: 0xffffff, emissiveIntensity: 1.3, roughness: 0.5, metalness: 0.4 });
  const upsBody = std({ color: 0x2a2e33, roughness: 0.45, metalness: 0.5 });
  const ups = boxAB(...ROOMDATA.ups, [upsBody, upsFront, upsBody, upsBody, upsBody, upsBody]);
  ups.castShadow = ups.receiveShadow = true; group.add(ups);
  { // Ön yüz çerçevesi (gümüş) ve üst durum ışığı
    const [ua, ub] = ROOMDATA.ups, trim = std({ color: 0xaab1b7, roughness: 0.3, metalness: 0.85 });
    const fx = ua[0] - 0.012;
    [[ua[1], ua[1] + 0.03], [ub[1] - 0.03, ub[1]]].forEach(([y0, y1]) => group.add(boxAB([fx, y0, ua[2]], [ua[0], y1, ub[2]], trim)));
    group.add(boxAB([fx, ua[1], ub[2] - 0.03], [ua[0], ub[1], ub[2]], trim));
    group.add(boxAB([fx - 0.002, ua[1] + 0.2, ub[2] - 0.08], [fx, ub[1] - 0.2, ub[2] - 0.05], new THREE.MeshBasicMaterial({ color: 0x35ff6a, toneMapped: false })));
  }
  reg(ups, {
    card: 'APC Symmetra PX UPS',
    title: 'APC Symmetra PX', sub: 'UPS · 128 kW kurulu (4 × 32 kW), N+1 ile 96 kW',
    rows: [['Konum', 'x 3,75–4,55 · y 2,17–3,17 m'], ['Boyut', '0,8 × 1,0 × 1,9 m'], ['Çıkış yükü', '24,5 kW boşta · 57,3 kW tam yük'], ['Besleme', 'A ve B, 8 × 32 A']],
    note: SRC + ' Mevcut UPS ayak izi kullanıldı; ölçüler üretici veri sayfasıyla doğrulanmadı. Tek UPS A ve B beslemesini verir (2N değil).',
  });
  const batTx = TX.batteryFront();
  const batFront = std({ map: batTx.map, emissiveMap: batTx.emissive, emissive: 0xffffff, emissiveIntensity: 1.2, roughness: 0.5, metalness: 0.4 });
  const bat = boxAB(...ROOMDATA.battery, [M.black, batFront, M.black, M.black, M.black, M.black]);
  bat.castShadow = bat.receiveShadow = true; group.add(bat);
  reg(bat, {
    card: 'Battery cabinet',
    title: 'Akü kabini', sub: 'Symmetra PX harici pil kabini',
    rows: [['Konum', 'x 3,75–4,55 · y 1,30–2,02 m'], ['Boyut', '0,8 × 0,72 × 1,9 m'], ['Çalışma süresi', '≈ 10 dk · ≈ 12,6 kWh']],
    note: SRC + ' Tek kabin tam yükte yetmeyebilir; ikinci kabine bu odada yer yok.',
  });

  /* Chiller: bina dışı, kuzey duvarının ardında, iki ünite */
  const sideTx = TX.chillerSide(), fanTx = TX.fanTop();
  const sideMat = std({ map: sideTx, roughness: 0.6, metalness: 0.3 });
  const fanMat = std({ map: fanTx, roughness: 0.6, metalness: 0.3 });
  const chInfo = {
    card: 'Chiller',
    title: 'Chiller 2 × 70 kW', sub: 'Hava soğutmalı, bina dışı (kuzey duvarının ardı)',
    rows: [['Kapasite', '140 kW kurulu · N+1 ile 70 kW'], ['Isı yükü', '25,8 kW boşta · 60,3 kW tam yük'], ['Besleme', 'ana pano (UPS dışı)'], ['Boyut', '1,4 × 1,2 × 1,8 m (şematik)']],
    note: "NetBox'ta kaydı yok. Yer ve ölçü şematik (pages/bitnet_oda_3b.html); model seçilmedi.",
  };
  ROOMDATA.chillers.forEach(([a, b], i) => {
    const g = new THREE.Group();
    const pad = boxAB([a[0] - 0.1, a[1] - 0.1, a[2]], [b[0] + 0.1, b[1] + 0.1, a[2] + 0.1], M.concrete);
    pad.receiveShadow = true; g.add(pad);
    const unit = boxAB([a[0], a[1], a[2] + 0.1], b, [sideMat, sideMat, M.chiller, M.chiller, sideMat, sideMat]);
    unit.castShadow = unit.receiveShadow = true; g.add(unit);
    for (let f = 0; f < 2; f++) {
      const fx = a[0] + 0.35 + f * 0.7, fy = (a[1] + b[1]) / 2;
      const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.06, 32, 1, true), M.chiller);
      ring.position.copy(V(fx, fy, b[2] + 0.03)); g.add(ring);
      const fan = new THREE.Mesh(new THREE.CircleGeometry(0.33, 40), fanMat);
      fan.rotation.x = -Math.PI / 2; fan.position.copy(V(fx, fy, b[2] + 0.005)); g.add(fan);
      spinners.push({ o: fan, speed: 7 + i });
    }
    group.add(g);
    reg(g, chInfo);
  });
  // Soğuk su: duvardan geçip ünitelere (döşeme altı bölüm görünmez)
  const pipes = new THREE.Group();
  pipe([[3.09, 3.27, 0.15], [3.09, 3.7, 0.15]], 0.04, M.supply, pipes);
  pipe([[3.09, 3.55, 0.15], [1.6, 3.55, 0.15], [1.6, 3.7, 0.15]], 0.04, M.supply, pipes);
  pipe([[3.21, 3.27, 0.35], [3.21, 3.7, 0.35]], 0.04, M.retn, pipes);
  pipe([[3.21, 3.62, 0.35], [1.75, 3.62, 0.35], [1.75, 3.7, 0.35]], 0.04, M.retn, pipes);
  group.add(pipes);
  reg(pipes, { title: 'Soğuk su hattı', sub: 'Gidiş (mavi) · dönüş (kırmızı)', rows: [['Güzergâh', 'chiller → duvar → döşeme altı kolektör → 3 InRow']], note: 'Boru yolu şematik (pages/bitnet_oda_3b.html).' });

  /* FPGA geliştirme masası, dizüstü ve KV260 (ofis, cam duvarın önü) */
  const [da, db] = ROOMDATA.desk, topT = 0.03;
  const desk = new THREE.Group();
  desk.add(boxAB([da[0], da[1], db[2] - topT], db, M.wood));
  [[da[0] + 0.04, da[1] + 0.04], [db[0] - 0.09, da[1] + 0.04], [da[0] + 0.04, db[1] - 0.09], [db[0] - 0.09, db[1] - 0.09]].forEach(([x, y]) => {
    desk.add(boxAB([x, y, da[2]], [x + 0.05, y + 0.05, db[2] - topT], M.leg));
  });
  desk.add(boxAB([da[0] + 0.09, db[1] - 0.07, 0.3], [db[0] - 0.09, db[1] - 0.05, db[2] - topT], M.leg)); // ön panel
  desk.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  group.add(desk);
  reg(desk, { title: 'FPGA geliştirme masası', sub: 'Ofis, gözlem camının önünde', rows: [['Boyut', '1,6 × 0,75 m']], note: SRC });

  const [la, lb] = ROOMDATA.laptop;
  const laptop = new THREE.Group();
  const kb = TX.keyboard();
  laptop.add(boxAB([la[0], la[1], la[2]], [lb[0], lb[1], la[2] + 0.016], [M.alu, M.alu, std({ map: kb, roughness: 0.5, metalness: 0.4 }), M.alu, M.alu, M.alu]));
  const lid = new THREE.Group();
  const sw = lb[0] - la[0], sh = 0.23;
  const screenMat = new THREE.MeshBasicMaterial({ map: TX.laptopScreen(), toneMapped: false });
  const lidMesh = new THREE.Mesh(new THREE.BoxGeometry(sw, sh, 0.006), [M.alu, M.alu, M.alu, M.alu, screenMat, M.alu]);
  lidMesh.position.set(0, sh / 2, -0.003);
  lid.add(lidMesh);
  lid.position.copy(V((la[0] + lb[0]) / 2, lb[1], la[2] + 0.016));
  lid.rotation.x = -0.28; // ekran 16° geriye yatık, yüzü güneye (kullanıcıya)
  laptop.add(lid);
  laptop.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  group.add(laptop);
  reg(laptop, { title: 'FPGA geliştirme dizüstüsü', sub: 'KV260 ile USB/UART bağlı', rows: [['Konum', 'masa üstü']], note: SRC });
  const glow = new THREE.PointLight(0x9fd0ff, 0.25, 1.2, 2); glow.position.copy(V((la[0] + lb[0]) / 2, la[1] - 0.15, 0.95)); group.add(glow);

  const [qa, qb] = ROOMDATA.fpga;
  const fp = new THREE.Group();
  const bz = qa[2] + 0.008; // ayaklar
  [[qa[0] + 0.006, qa[1] + 0.006], [qb[0] - 0.006, qa[1] + 0.006], [qa[0] + 0.006, qb[1] - 0.006], [qb[0] - 0.006, qb[1] - 0.006]].forEach(([x, y]) => {
    const s = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.008, 8), M.alu); s.position.copy(V(x, y, qa[2] + 0.004)); fp.add(s);
  });
  const pcbMat = std({ map: TX.pcb(), roughness: 0.6 });
  fp.add(boxAB([qa[0], qa[1], bz], [qb[0], qb[1], bz + 0.0016], [M.leg, M.leg, pcbMat, M.leg, M.leg, M.leg]));
  const sx = (qa[0] + qb[0]) / 2 + 0.01, sy = (qa[1] + qb[1]) / 2;
  fp.add(boxAB([sx - 0.038, sy - 0.03, bz + 0.0016], [sx + 0.038, sy + 0.03, bz + 0.008], std({ color: 0x1f5135, roughness: 0.6 }))); // K26 SOM
  fp.add(boxAB([sx - 0.034, sy - 0.028, bz + 0.008], [sx + 0.034, sy + 0.028, qb[2] - 0.002], M.black));                         // soğutucu/fan kapağı
  const ffan = new THREE.Mesh(new THREE.CircleGeometry(0.022, 24), std({ map: fanTx, color: 0x666666, roughness: 0.6 }));
  ffan.rotation.x = -Math.PI / 2; ffan.position.copy(V(sx, sy, qb[2] - 0.0015)); fp.add(ffan);
  spinners.push({ o: ffan, speed: 25 });
  const led = new THREE.MeshBasicMaterial({ color: 0x35ff6a, toneMapped: false });
  [0, 1, 2].forEach((i) => { const l = boxAB([qa[0] + 0.012 + i * 0.008, qb[1] - 0.012, bz + 0.0016], [qa[0] + 0.016 + i * 0.008, qb[1] - 0.008, bz + 0.003], led); fp.add(l); });
  fp.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  group.add(fp);
  const fpgaInfo = { id: 'fpga', title: 'AMD Kria KV260', sub: 'FPGA geliştirme kiti (masada)', rows: [], note: SRC };
  reg(fp, fpgaInfo);
  // USB kablosu: kart → dizüstü
  const cable = new THREE.CatmullRomCurve3([V(qa[0], (qa[1] + qb[1]) / 2, bz + 0.002), V(1.4, -1.52, 0.751), V(1.28, -1.47, 0.751), V(lb[0], -1.45, 0.758)]);
  group.add(new THREE.Mesh(new THREE.TubeGeometry(cable, 40, 0.0022, 8), M.leg));

  /* Sıcak koridor kapatması */
  const smoke = new THREE.MeshPhysicalMaterial({ color: 0x8f989e, roughness: 0.2, metalness: 0.1, transparent: true, opacity: 0.38, depthWrite: false, side: THREE.DoubleSide });
  const roof = boxAB(...ROOMDATA.hotRoof, smoke); roof.renderOrder = 3; group.add(roof);
  const [hra, hrb] = ROOMDATA.hotRoof;
  [[hra[0], hra[0] + 0.04], [hrb[0] - 0.04, hrb[0]]].forEach(([a, b]) => group.add(boxAB([a, hra[1], hrb[2]], [b, hrb[1], hrb[2] + 0.04], M.alu)));
  group.add(boxAB([hra[0], hrb[1] - 0.04, hrb[2]], [hrb[0], hrb[1], hrb[2] + 0.04], M.alu));
  ROOMDATA.hotDoors.forEach(([a, b]) => {
    const g = boxAB(a, b, M.glass); g.renderOrder = 3; group.add(g);
    const t = 0.035;
    group.add(boxAB([a[0], a[1], a[2]], [b[0], a[1] + t, b[2]], M.alu));
    group.add(boxAB([a[0], b[1] - t, a[2]], [b[0], b[1], b[2]], M.alu));
    group.add(boxAB([a[0], a[1], b[2] - t], [b[0], b[1], b[2]], M.alu));
    group.add(boxAB([a[0] - 0.02, (a[1] + b[1]) / 2 - 0.01, a[2] + 0.9], [b[0] + 0.02, (a[1] + b[1]) / 2 + 0.01, a[2] + 1.2], M.leg));
  });

  /* Ofis ışığı */
  const op = new THREE.PointLight(0xfff4e8, 4, 7, 1.6); op.position.copy(V(1.5, -1.4, H - 0.3)); group.add(op);

  return {
    pick, walls, fpgaInfo,
    update(dt) { spinners.forEach((s) => { s.o.rotation.z += s.speed * dt; }); },
  };
}
