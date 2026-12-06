// Fare tekerleği ile yakınlaştırma.
// OrbitControls (three r160) her wheel olayında sabit %5 adım atar; olay sayısına bakar, tekerleğin ne kadar
// döndüğüne bakmaz. Serbest dönen tekerlek, touchpad veya "yumuşak kaydırma" tek harekette onlarca olay
// gönderince kamera bir anda minDistance / maxDistance sınırına gidiyordu. Burada adım deltaY ile orantılı,
// olay başına ve toplamda sınırlı, ve birkaç kareye yayılarak uygulanır.
export function wheelZoom(controls, dom) {
  const camera = controls.object;
  controls.enableZoom = false; // OrbitControls'ün kendi tekerlek yakınlaştırması kapalı
  const PER_PX = Math.log(1.05) / 100; // normal fare tıkı (deltaY 100) = %5, eskisiyle aynı his
  const EVENT_MAX = 150;                // bir olayın en fazla katkısı (px)
  const PENDING_MAX = Math.log(1.3);    // bekleyen toplam en fazla ~%30
  const FRAME_MAX = Math.log(1.04);     // bir karede en fazla %4
  let pending = 0;
  const off = camera.position.clone();

  dom.addEventListener('wheel', (e) => {
    if (!controls.enabled) return;
    e.preventDefault();
    let d = e.deltaY;
    if (e.deltaMode === 1) d *= 33;       // satır
    else if (e.deltaMode === 2) d *= 800; // sayfa
    d = Math.max(-EVENT_MAX, Math.min(EVENT_MAX, d));
    pending = Math.max(-PENDING_MAX, Math.min(PENDING_MAX, pending + d * PER_PX));
  }, { passive: false });

  return {
    // Her karede controls.update()'ten önce çağrılır
    tick() {
      if (Math.abs(pending) < 1e-4) { pending = 0; return; }
      let step = pending * 0.35;
      step = Math.max(-FRAME_MAX, Math.min(FRAME_MAX, step));
      if (Math.abs(pending) < 0.002) step = pending;
      pending -= step;
      off.copy(camera.position).sub(controls.target);
      const dist = off.length();
      const nd = Math.max(controls.minDistance, Math.min(controls.maxDistance, dist * Math.exp(step)));
      if (nd === controls.minDistance || nd === controls.maxDistance) pending = 0; // sınıra dayandı
      camera.position.copy(controls.target).addScaledVector(off, nd / Math.max(dist, 1e-6));
    },
    reset() { pending = 0; }, // kamera animasyonu başlarken bekleyen adım bırakılır
  };
}
