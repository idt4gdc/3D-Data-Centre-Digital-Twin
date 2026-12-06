"""The one Grafana navigation: Bitnet's seven pages and the partner's two (Forecasting, Scheduling), one folder.

    python scripts/bitnet_grafana_menu.py          # rewrite grafana/dashboards/bitnet-*.json
    python scripts/bitnet_grafana_menu.py --check  # exit 1 if a dashboard's menu is out of date

All nine dashboards sit in the iDT4GDC folder. Their left menu copies the look of the partner's
"Demo Navigation" panel: our seven pages, then the partner's Forecasting and Scheduling, the open page
highlighted. In our dashboards it is panel id 1 (x 0, width 4); in the partner's two,
scripts/partner_dashboards.py puts `menu_html()` into their own navigation panel at load time (their
repo is only read). The partner's other seven pages are not loaded (kararlar, "Tek pano seti"). One
list here feeds both, and tests/test_bitnet_dashboards.py runs --check. Links are under /grafana/,
where nginx serves Grafana (local and on the shared server alike).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DASHBOARDS = Path(__file__).resolve().parent / "bitnet-dashboards"   # bu projede Bitnet panoları ayrı klasörde
PREFIX = "/grafana"

# uid, menu label (also the dashboard title). The order is the reading order of the menu.
PAGES: tuple[tuple[str, str], ...] = (
    ("bitnet-overview", "Overview"),
    ("bitnet-energy", "Sustainability"),
    ("bitnet-ai", "AI Optimisation"),
    ("bitnet-acceleration", "GPU-FPGA Acceleration"),
    ("bitnet-cooling", "Extended XGBoost"),
    ("bitnet-gpu-sharing", "GPU Sharing"),
    ("bitnet-kpis", "Project KPIs"),
)

# Menüde ayrıca görünmeyen panolar: uid → (menüde hangi sayfa vurgulanır, pano başlığı). Overview'un UK konumları
# ayrı panolardır (aynı içerik, sabit gizli "location" değişkeni) çünkü Grafana 11.1 panelleri seçime göre gizleyemez
# (satır/panel tekrarı boş değişkende de çizer) ve metin panelinde koşullu vurgu yazılamaz.
EXTRA_PAGES: dict[str, tuple[str, str]] = {
    "bitnet-overview-london": ("bitnet-overview", "Overview · London"),
    "bitnet-overview-reading": ("bitnet-overview", "Overview · Reading"),
    "bitnet-overview-edinburgh": ("bitnet-overview", "Overview · Edinburgh"),
    "bitnet-kpis-london": ("bitnet-kpis", "Project KPIs · London"),
    "bitnet-kpis-reading": ("bitnet-kpis", "Project KPIs · Reading"),
    "bitnet-kpis-edinburgh": ("bitnet-kpis", "Project KPIs · Edinburgh"),
}

# Overview'un Site çubuğu (panel id 3): Bitnet odası ve üç UK konumu. uid, etiket.
SITES: tuple[tuple[str, str], ...] = (
    ("bitnet-overview", "IDT-bitnet room"),
    ("bitnet-overview-london", "London"),
    ("bitnet-overview-reading", "Reading"),
    ("bitnet-overview-edinburgh", "Edinburgh"),
)
SITE_LINK = ("display:inline-block; padding:6px 14px; margin-right:6px; border-radius:999px; background:#111827; "
             "color:#d7dee9; text-decoration:none; font-weight:600; font-size:13px;")
SITE_ON = ("display:inline-block; padding:6px 14px; margin-right:6px; border-radius:999px; background:#0f8a7a; "
           "color:#ffffff; font-weight:700; font-size:13px;")


def site_bar_html(uid: str, prefix: str = PREFIX) -> str:
    """Overview'un ve Project KPIs'in Site seçicisi; açık olan site vurgulanır. Project KPIs'te uid'ler bitnet-kpis[-<site>]."""
    items = []
    group = "bitnet-kpis" if uid.startswith("bitnet-kpis") else "bitnet-overview"
    for site_uid, label in SITES:
        site_uid = site_uid.replace("bitnet-overview", group, 1)
        href = f"{prefix}/d/{site_uid}/"
        items.append(f'<span style="{SITE_ON}">{label}</span>' if site_uid == uid else f'<a href="{href}" style="{SITE_LINK}">{label}</a>')
    return ('<div style="display:flex; align-items:center; height:100%; flex-wrap:wrap;">'
            '<span style="font-size:13px; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; '
            'color:#8aa1c7; margin-right:12px;">Site</span>' + "".join(items) + "</div>")


# The partner's pages that stay, as their own navigation links them: uid, slug and query, label. The labels
# are the web navbar's (web/src/demoNav.ts), whose Forecasting and Scheduling pages embed these two
# dashboards (web/src/grafanaEmbed.ts, same uid and slug). Only these are loaded from their repo; their
# template variables keep their defaults.
PARTNER_PAGES: tuple[tuple[str, str, str], ...] = (
    ("idt4-forecasting", "solar-pv-forecasting?refresh=10s", "Forecasting"),
    ("idt4-scheduler", "scheduler?refresh=30s", "Scheduling"),
)

# The partner's navigation styles, copied so every page looks alike.
LINK = ("display:block; padding:10px 12px; margin:6px 0; border-radius:10px; background:#111827; color:#d7dee9; "
        "text-decoration:none; font-weight:600;")
ACTIVE = "padding:10px 12px; margin:6px 0; border-radius:10px; background:#1f2937; color:#ffffff; font-weight:700;"

# Grid units of the menu: nine links and the heading.
MENU_HEIGHT = 24


def _item(href: str, label: str, on: bool) -> str:
    return f'<div style="{ACTIVE}">{label}</div>' if on else f'<a href="{href}" style="{LINK}">{label}</a>'


def menu_html(current: str, prefix: str = PREFIX) -> str:
    ours = "".join(_item(f"{prefix}/d/{uid}", label, uid == current) for uid, label in PAGES)
    partner = "".join(_item(f"{prefix}/d/{uid}/{slug}", label, uid == current) for uid, slug, label in PARTNER_PAGES)
    return (
        '<div style="display:flex; flex-direction:column; height:100%; padding:6px 4px;">'
        '<div style="font-size:24px; font-weight:800; color:#f3f6fb; letter-spacing:0.01em; margin-bottom:4px;">'
        "iDT4GDC</div>"
        '<div style="font-size:12px; text-transform:uppercase; letter-spacing:0.16em; color:#8aa1c7; '
        'margin-bottom:14px;">Navigation</div>'
        + ours
        + partner
        + "</div>"
    )


def with_menu(dashboard: dict) -> dict:
    uid = dashboard["uid"]
    menu_uid, title = EXTRA_PAGES.get(uid, (uid, dict(PAGES).get(uid)))
    panels = [p for p in dashboard["panels"] if p.get("id") != 1]
    if menu_uid in ("bitnet-overview", "bitnet-kpis"):
        panels = [_with_site_bar(p, uid) if p.get("id") == 3 else p for p in panels]
    bottom = max((p["gridPos"]["y"] + p["gridPos"]["h"] for p in panels), default=0)
    menu = {
        "id": 1,
        "type": "text",
        "title": "",
        "transparent": True,
        "gridPos": {"h": max(bottom, MENU_HEIGHT), "w": 4, "x": 0, "y": 0},
        "options": {"mode": "html", "content": menu_html(menu_uid)},
    }
    # The title is the menu label: one name per page in the menu, the folder list and the browser tab.
    return {**dashboard, "title": title, "panels": [menu, *panels]}


def _with_site_bar(panel: dict, uid: str) -> dict:
    return _with_bar(panel, site_bar_html(uid))


def _with_bar(panel: dict, html: str) -> dict:
    return {**panel, "type": "text", "title": "", "transparent": True, "options": {"mode": "html", "content": html}}


def render(dashboard: dict) -> str:
    return json.dumps(with_menu(dashboard), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = []
    for uid in [u for u, _ in PAGES] + list(EXTRA_PAGES):
        path = DASHBOARDS / f"{uid}.json"
        current = path.read_text(encoding="utf-8")
        text = render(json.loads(current))
        if text != current:
            stale.append(path.name)
            if not args.check:
                path.write_text(text, encoding="utf-8")
    if args.check and stale:
        print("menu out of date:", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
