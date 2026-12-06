# Kaynak: SmartDC (Kodlar/Bitnet/smartdc, v1.0.15, 26 Kasım 2026) kopyası. Değişen yalnızca içe aktarma yolları ve veri klasörü;
# hesap ve sayılar aynıdır (sunucudaki /api/results/metrics çıktısıyla birebir karşılaştırılır).
"""D3.4 yenilenebilir enerji çalışmasının girdileri (iDT4GDC D3.4 §3, Tablo 3; İstanbul, idt-bitnet)."""

from pydantic import BaseModel, Field


class RenewableEngineConfig(BaseModel):
    """Inputs of the D3.4 Renewable Energy Engine (iDT4GDC D3.4 §3, Table 3): an hourly year of
    PV, battery and renewable-aware workload timing. SCENARIO ASSUMPTIONS, as in D3.4."""

    latitude_deg: float = Field(default=41.0, ge=-66, le=66)
    # Hours are solar time; the present hour is found from UTC with the longitude.
    longitude_deg: float = Field(default=29.0, ge=-180, le=180)
    pv_peak_kw: float = Field(gt=0)
    pv_specific_yield_kwh_per_kwp: float = Field(gt=0)
    # Share of each day's compute energy that may move in time; cap on any one source hour.
    flexible_share: float = Field(ge=0, le=0.5)
    max_hour_reduction: float = Field(ge=0, le=1)
    battery_kwh: float = Field(ge=0)
    battery_kw: float = Field(ge=0)
    battery_round_trip: float = Field(gt=0, le=1)
    battery_soc_min: float = Field(ge=0, le=1)
    battery_soc_max: float = Field(ge=0, le=1)
    # D3.4's own reference server pool and grid factor (to put its Table 5 beside ours).
    reference_annual_mwh: float = Field(gt=0)
    reference_min_kw: float = Field(gt=0)
    reference_max_kw: float = Field(gt=0)
    reference_grid_kg_per_kwh: float = Field(gt=0)


RENEWABLE_ENGINE = {
    "latitude_deg": 41.0, "longitude_deg": 29.0, "pv_peak_kw": 20.0, "pv_specific_yield_kwh_per_kwp": 1350.0,
    "flexible_share": 0.08, "max_hour_reduction": 0.2,
    "battery_kwh": 30.0, "battery_kw": 10.0, "battery_round_trip": 0.9,
    "battery_soc_min": 0.1, "battery_soc_max": 0.9,
    "reference_annual_mwh": 57.23, "reference_min_kw": 4.93, "reference_max_kw": 7.85,
    "reference_grid_kg_per_kwh": 0.431,
}
