"""Lokale instellingen van de gebruiker (aan/uit-vinkjes).
Staan NIET in versiebeheer: dit is per pc/klant. Regels en drempels staan in regels.yaml."""
from __future__ import annotations

import json
from pathlib import Path

STANDAARD = {
    "proefperiode": True,           # bij goedkeuren vragen: klopte het met je eigen controle?
    "trend": False,                 # knop 'Trend' tonen
    "marge": False,                 # marge-alarm bij elke controle
    "lijst_is": "inkoop",           # de PDF bevat onze inkoopprijs (marge-bestand = verkoopprijzen) of omgekeerd
    "min_marge_pct": 15.0,
    "volume": False,                # €-impact per jaar o.b.v. volumes
    "regels_url": "",               # optioneel: centrale regels ophalen bij opstarten
}


def laad(pad: Path) -> dict:
    d = dict(STANDAARD)
    if pad.exists():
        try:
            d.update({k: v for k, v in json.loads(pad.read_text(encoding="utf-8")).items() if k in STANDAARD})
        except (ValueError, OSError):
            pass  # kapot bestand: standaardwaarden, niet crashen
    return d


def bewaar(pad: Path, d: dict) -> None:
    pad.write_text(json.dumps({k: d.get(k, v) for k, v in STANDAARD.items()}, indent=2, ensure_ascii=False), encoding="utf-8")
