// UK salonları (London, Reading, Edinburgh): ortağın ExaDigiT canlı ikizleri. Veri henüz bağlı değil;
// burada yalnızca salonun şekli var. Sayılar twin-grafana-export deposundan:
//   CDU sayısı: config/integrations/idt_locations.yaml (ortağın 10 Kasım 2026 e-postası: Reading 18 + 6, Edinburgh 6 + 2;
//   London 17, ortağın kılavuzu: 204 kabin / 12). Bir CDU 12 kabin besler (partners/exadigit.py: RACKS_PER_CDU).
// Kabin yerleşimi ortağın göndermediği bir planın bizim varsayımımızdır (api/idt_locations.py: twin_placement):
// her CDU'nun 12 kabini bir sırada, bir sırada iki CDU, sıralar çiftler halinde soğuk koridorun iki yanında,
// çiftler sırt sırta sıcak koridorla. Canlı veri (MQTT) bağlanınca CDU sayısı ikizin kendi bildirdiğiyle doğrulanacak.

export const RACKS_PER_CDU = 12;

export const HALLS = {
  london: { name: 'London', cdus: 17, gpuCdus: 4 },
  reading: { name: 'Reading', cdus: 24, gpuCdus: 6 },
  edinburgh: { name: 'Edinburgh', cdus: 8, gpuCdus: 2 },
};

// Ölçüler api/idt_locations.py'deki _RACK_W, _RACK_D, _COLD, _HOT, _CDU_GAP ile aynı (m)
const RACK_W = 0.6, RACK_D = 1.2, COLD = 1.8, HOT = 1.2, CDU_GAP = 1.2;
const CDUS_PER_ROW = 2;

/** i. kabinin yeri. x doğu, y kuzey (m); yaw 0: ön yüz güneye (−y), 180: kuzeye. */
export function placement(i) {
  const cdu = Math.floor(i / RACKS_PER_CDU), slot = i % RACKS_PER_CDU;
  const row = Math.floor(cdu / CDUS_PER_ROW), side = cdu % CDUS_PER_ROW;
  const pair = Math.floor(row / 2), southern = row % 2;
  return {
    x: side * (RACKS_PER_CDU * RACK_W + CDU_GAP) + slot * RACK_W + RACK_W / 2,
    y: -(pair * (2 * RACK_D + COLD + HOT) + southern * (RACK_D + COLD)),
    yaw: southern ? 180 : 0,
    cdu: cdu + 1,
  };
}

export function layoutOf(id) {
  const h = HALLS[id];
  if (!h) return null;
  const racks = Array.from({ length: h.cdus * RACKS_PER_CDU }, (_, i) => ({ i, ...placement(i) }));
  return { ...h, id, racks };
}
