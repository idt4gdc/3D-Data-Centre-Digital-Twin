"""Sunucuların IPMI (BMC) sensörleri: cihaz modalının IPMI sekmesi.

Odada okunabilen BMC yok (iDRAC / iLO erişimi verilmedi); değerler her an, var olan verilerden HESAPLANIR. Yeni bir sayı
uydurulmaz, her sensör bir kaynağa dayanır:

  Inlet / Exhaust Temp   canlı sıcaklık modeli (thermal.py) — Temperature sekmesiyle aynı değer
  Fan Speed (%)          thermal.py'nin fan hava akışı kuralı: 40 % + 60 % × f, f = P / P_max (boşta 40 %, tam güçte 100 %)
  System Power (W)       NetBox power_draw_w — Power sekmesi ve odanın IT yüküyle aynı değer
  PSUn Input Power (W)   System Power, cihazın PDU'ya bağlı güç portları arasında eşit paylaşılır (yedekli PSU yük paylaşımı)
  PSUn Input Voltage (V) besleme 400 V üç faz (NetBox power feed) → faz gerilimi 400 / √3 ≈ 231 V; şebeke dalgalanması ±1,5 V
                         (EN 50160 sınırı ±%10'un çok içinde), yavaş ve tekrarlanabilir
  PSUn Input Current (A) güç / gerilim
  Power State, Health    NetBox durumu; arızalı cihazın olay kaydı NetBox açıklamasından (ör. MEM0001)
  PSU Redundancy         bağlı PSU sayısı (NetBox kabloları): 2 ve üstü "Full"

Eşikler: giriş havası için ASHRAE TC 9.9 (önerilen 27 °C → uyarı, izin verilen A1 32 °C → kritik; odanın her yerinde aynı).
Kapalı ve arızalı cihazlarda okuma yoktur ("na"), yalnızca durum sensörleri dolar. Yalnızca sunucular (rolünde "server").
"""
import math
import time

import room_metrics as R
import thermal as T

PHASE_V = 400 / math.sqrt(3)     # 400 V üç faz beslemenin faz gerilimi (NetBox power feed: 400 V, three-phase)
V_SWING = 1.5                    # şebeke gerilimi dalgalanması (V), yavaş
CACHE_S = 30
_cache: dict = {}


def fan_percent(w, rated):
    f = min(1.0, max(0.0, w / rated))
    return 100 * (T.FLOW_IDLE + (1 - T.FLOW_IDLE) * f)


def _status(value, warn=None, crit=None):
    if value is None:
        return "na"
    if crit is not None and value >= crit:
        return "critical"
    if warn is not None and value >= warn:
        return "warning"
    return "ok"


def readings(dev, t, temps=None):
    """Saf hesap. dev: {name, state ('on'|'off'|'fault'), w, rated, psus: [port adları, bağlı olanlar], reason}.
    temps: (inlet, exhaust) ya da None. Dönen: sensör listesi ve olay kaydı."""
    on = dev["state"] == "on" and dev.get("w") is not None and dev.get("rated")
    s = []

    def add(group, name, value, unit, decimals, warn=None, crit=None):
        v = round(value, decimals) if on and value is not None else None
        s.append({"group": group, "name": name, "value": v, "unit": unit,
                  "warn": warn, "crit": crit, "status": _status(v, warn, crit)})

    inlet, exhaust = temps if (on and temps) else (None, None)
    add("Temperature", "Inlet Temp", inlet, "°C", 1, T.LIMIT_REC, T.LIMIT_ALLOW)
    add("Temperature", "Exhaust Temp", exhaust, "°C", 1)
    add("Fan", "Fan Speed", fan_percent(dev["w"], dev["rated"]) if on else None, "%", 0)
    psus = dev.get("psus") or []
    n = len(psus)
    # PSU payları tam watta yuvarlanır ve toplamları System Power'a eşit kalır (609 W → 305 + 304, 304 + 304 değil)
    total = round(dev["w"]) if on else 0
    shares = [total // n + (1 if i < total % n else 0) for i in range(n)] if n else []
    for i, name in enumerate(psus):
        p = shares[i] if on else None
        v = PHASE_V + V_SWING * T._smooth_noise(f"v{dev['name']}{name}", t, 120) if on else None
        add("Power", f"{name} Input Power", p, "W", 0)
        add("Power", f"{name} Input Voltage", v, "V", 0)
        add("Power", f"{name} Input Current", p / v if on else None, "A", 2)
    add("Power", "System Power", dev["w"] if on else None, "W", 0)

    def status(name, text, level):
        s.append({"group": "Status", "name": name, "value": text, "unit": "", "warn": None, "crit": None, "status": level})

    status("Power State", "On" if on else "Off", "ok" if on else "na")
    status("PSU Redundancy", "Full" if n >= 2 else ("Not redundant" if n == 1 else "No PSU"), "ok" if n >= 2 else "warning")
    fault = dev["state"] == "fault"
    status("System Health", "Critical" if fault else "OK", "critical" if fault else "ok")
    events = [{"sensor": "System Health", "text": dev.get("reason") or "Device out of service", "status": "critical"}] if fault else []
    return {"sensors": s, "events": events}


def _device(dev_id):
    """NetBox'tan bir sunucunun durumu, gücü ve bağlı güç portları (30 s önbellek)."""
    c = _cache.get(dev_id)
    if c and time.time() - c[0] < CACHE_S:
        return c[1]
    R._load_static()
    d = R._get(f"devices/{dev_id}/")
    role = ((d.get("role") or {}).get("slug") or "")
    if "server" not in role:
        out = None
    else:
        status = (d.get("status") or {}).get("value")
        state = "fault" if status in R.FAULT_STATES else "off" if status in R.OFF_STATES else "on"
        ports = R._all(f"power-ports/?device_id={dev_id}&fields=id,name,cable&limit=50")
        out = {"id": dev_id, "name": d["name"], "rack": (d.get("rack") or {}).get("name", ""), "state": state,
               "w": R._num((d.get("custom_fields") or {}).get("power_draw_w")), "rated": R._static["rated"].get(dev_id),
               "psus": sorted(p["name"] for p in ports if p.get("cable")), "reason": (d.get("description") or "").strip()}
    _cache[dev_id] = (time.time(), out)
    return out


def state(dev_id, t=None):
    t = time.time() if t is None else t
    dev = _device(dev_id)
    if dev is None:
        return None
    temps = None
    if dev["state"] == "on":
        devs, rack_kw = T._devices()
        td = next((x for x in devs if x["id"] == dev_id), None)
        if td:
            temps = T.device_temps(td, t, rack_kw)
    return {"id": dev_id, "name": dev["name"], "t": int(t), **readings(dev, t, temps)}
