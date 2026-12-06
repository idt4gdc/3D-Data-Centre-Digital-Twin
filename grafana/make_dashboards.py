# Kaynak: SmartDC scripts/partner_dashboards.py (kopya; tek ekleme: ortağın "demo" etiketinin çıkarılması).
# Menü listesi yanındaki bitnet_grafana_menu.py'de. Kullanım (Git Bash'te MSYS_NO_PATHCONV=1 ve C:/ yolları):
#   python -I grafana/make_dashboards.py <ortak-depo>/grafana/dashboards grafana/dashboards --embed-out grafana/dashboards-embed --prefix /grafana
#   python grafana/bitnet_grafana_menu.py   (grafana/bitnet-dashboards içindeki menüyü yeniden yazar)
"""Copy the partner's (iDT4GDC) Grafana dashboards for our Grafana, which runs under /grafana/.

Only the partner's pages listed in scripts/bitnet_grafana_menu.py (`PARTNER_PAGES`: Forecasting and
Scheduler) are loaded; their other seven ran on their earlier simulated data and are replaced by
Bitnet's pages (kararlar, "Tek pano seti"). Two changes in the loaded ones, nothing else:
- The partner's dashboards link to each other with absolute paths (`/d/idt4-...`) that assume
  Grafana at the site root; behind our nginx those land on the web page. The sub-path goes in front
  of every such link.
- Their left "Demo Navigation" panel shows the one menu of the folder (`menu_html()`), so it does
  not link to the pages that are not loaded. Its size, other panels, queries, uids stay as they are.
With --embed-out, each also gets an embed copy for the web's Forecasting and Scheduling pages, which
frame it under the web navbar (web/src/grafanaEmbed.ts): uid + EMBED_SUFFIX, without the menu panel
(the navbar is the menu there), the other panels widened onto the freed columns, stat panels showing
the value without the series name. Grafana itself keeps the dashboards with the menu.
The partner's files are only read: the output goes to our provisioning directories (in compose, the
`partner-dashboards` and `partner-dashboards-embed` volumes), never back to their repo.

Standard library only, so compose runs it in a plain python image (bitnet_grafana_menu.py next to it):
    python scripts/partner_dashboards.py <partner>/grafana/dashboards <out-dir> [--prefix /grafana]
        [--embed-out <embed-dir>]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any


def _menu_module() -> ModuleType:
    # Loaded by path: compose runs this file with `python -I`, which keeps its directory off sys.path.
    path = Path(__file__).with_name("bitnet_grafana_menu.py")
    spec = importlib.util.spec_from_file_location("bitnet_grafana_menu", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MENU = _menu_module()
NAV_MARK = "Demo Navigation"
KEPT = {uid for uid, _, _ in MENU.PARTNER_PAGES}
# The embed copy's uid is the dashboard's uid + this (web/src/grafanaEmbed.ts uses the same suffix).
EMBED_SUFFIX = "-embed"
GRID_COLUMNS = 24  # Grafana's dashboard grid

# href="/d/..." inside text panels, and link objects whose url is "/d/...". A link that already
# carries the prefix does not match, so running twice changes nothing.
_HREF = re.compile(r'(href\s*=\s*["\'])/d/')


def prefix_links(value: Any, prefix: str) -> Any:
    """Return `value` with every absolute dashboard link moved under `prefix`."""
    if isinstance(value, str):
        out = _HREF.sub(lambda m: f"{m.group(1)}{prefix}/d/", value)
        return f"{prefix}{out}" if out.startswith("/d/") else out
    if isinstance(value, list):
        return [prefix_links(v, prefix) for v in value]
    if isinstance(value, dict):
        return {k: prefix_links(v, prefix) for k, v in value.items()}
    return value


def _is_navigation(panel: dict) -> bool:
    options = panel.get("options") or {}
    return panel.get("type") == "text" and options.get("mode") == "html" and NAV_MARK in options.get("content", "")


def embed_copy(dashboard: dict) -> dict:
    """The dashboard as the web pages frame it: own uid, no navigation panel, the other panels spread over
    the columns it held (each panel edge scaled, so neighbours still meet), stat values without the name."""
    nav = [p for p in dashboard.get("panels", []) if _is_navigation(p)]
    offset = nav[0]["gridPos"]["w"] if nav and nav[0]["gridPos"]["x"] == 0 else 0
    scale = GRID_COLUMNS / (GRID_COLUMNS - offset)

    def edge(column: int) -> int:
        return round((column - offset) * scale)

    panels = []
    for panel in dashboard.get("panels", []):
        if _is_navigation(panel):
            continue
        grid = panel.get("gridPos")
        if grid and offset:
            x, right = edge(grid["x"]), edge(grid["x"] + grid["w"])
            panel = {**panel, "gridPos": {**grid, "x": x, "w": right - x}}
        if panel.get("type") == "stat" and (panel.get("options") or {}).get("textMode") == "value_and_name":
            # Their stat queries return one column named "value": the name line only repeats that word.
            panel = {**panel, "options": {**panel["options"], "textMode": "value"}}
        panels.append(panel)
    # Saat dilimi UTC: ortağın tabloları "Start (UTC)" diye başlık atıyor; tarayıcı saatine göre gösterilirse (ör. Türkiye, UTC+3)
    # başlık yanlış olur. Grafana 11.1 adresteki timezone parametresini tanımadığı için panoya yazılır.
    return {**dashboard, "uid": dashboard["uid"] + EMBED_SUFFIX, "id": None, "panels": panels, "timezone": "utc"}


# Metin düzeltmeleri: ortağın zamanlayıcısı üç konum kullanır (Reading, London, Edinburgh; app.py DATA_CENTRES),
# panonun açıklaması ise "four data centres" der (dördüncü "Cardiff Edge Lab" gizli, işlere katılmaz).
TEXT_FIXES = (("across four data centres.", "across three data centres."),)


def fix_text(value: Any) -> Any:
    if isinstance(value, str):
        for old, new in TEXT_FIXES:
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [fix_text(v) for v in value]
    if isinstance(value, dict):
        return {k: fix_text(v) for k, v in value.items()}
    return value


def replace_navigation(dashboard: dict, prefix: str) -> dict:
    """Put the folder's one menu into the partner's navigation panel; a dashboard without one is unchanged."""
    panels = []
    for panel in dashboard.get("panels", []):
        if _is_navigation(panel):
            panel = {**panel, "options": {**panel["options"], "content": MENU.menu_html(dashboard["uid"], prefix=prefix)}}
        panels.append(panel)
    return {**dashboard, "panels": panels}


def _write(path: Path, dashboard: dict) -> None:
    path.write_text(json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def convert(src: Path, out: Path, prefix: str, embed_out: Path | None = None) -> list[Path]:
    """Writes the kept dashboards to `out` (and their embed copies to `embed_out`); returns those in `out`."""
    prefix = "/" + prefix.strip("/") if prefix.strip("/") else ""
    files = sorted(src.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"no dashboards (*.json) in {src}")
    # A dashboard removed (by the partner, or from the kept list) must not stay provisioned from an earlier run.
    for directory in (out, embed_out):
        if directory is not None:
            directory.mkdir(parents=True, exist_ok=True)
            for old in directory.glob("*.json"):
                old.unlink()
    written = []
    for f in files:
        dashboard = json.loads(f.read_text(encoding="utf-8"))
        if dashboard.get("uid") not in KEPT:
            continue
        # Proje kuralı: arayüzde "demo" yazmaz; ortağın pano etiketlerinden çıkarılır (başka değişiklik yok)
        dashboard["tags"] = [t for t in dashboard.get("tags", []) if t.lower() != "demo"]
        converted = replace_navigation(prefix_links(dashboard, prefix), prefix)
        converted = fix_text(converted)
        _write(out / f.name, converted)
        written.append(out / f.name)
        if embed_out is not None:
            _write(embed_out / f.name, embed_copy(converted))
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("src", type=Path, help="the partner's grafana/dashboards directory (read only)")
    parser.add_argument("out", type=Path, help="directory our Grafana provisions from")
    parser.add_argument("--prefix", default="/grafana", help="Grafana's sub-path (default /grafana)")
    parser.add_argument("--embed-out", type=Path, help="directory for the copies the web pages frame (no menu)")
    args = parser.parse_args(argv)
    written = convert(args.src, args.out, args.prefix, args.embed_out)
    print(f"{len(written)} partner dashboards written to {args.out} (links under {args.prefix}/d/, one menu)"
          + (f"; embed copies in {args.embed_out}" if args.embed_out else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
