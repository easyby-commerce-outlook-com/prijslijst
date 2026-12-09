"""Optioneel marge-alarm: prijslijst naast een tweede prijzenbestand (Excel/CSV).

Het bestand heeft twee kolommen: A = artikelnummer, B = prijs per 100 liter.
Instelling 'lijst_is' bepaalt of de PDF de inkoop- of de verkoopprijs is;
het bestand bevat dan de andere kant.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


def _getal(x) -> float | None:
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("€", "").replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:          # 1.234,56
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:                     # 1234,56
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def laad_tabel(pad: Path) -> dict[str, float]:
    """Kolom A = artikelnummer, kolom B = getal. Kopregels en lege regels worden overgeslagen.
    KEUZE: vaste kolomposities i.p.v. kolomnamen raden: voorspelbaar en uit te leggen."""
    if not pad or not Path(pad).exists():
        return {}
    pad = Path(pad)
    rijen: list[tuple] = []
    if pad.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(pad, read_only=True, data_only=True)
        rijen = [tuple(r[:2]) for r in wb.worksheets[0].iter_rows(values_only=True) if r and len(r) >= 2]
        wb.close()
    else:
        tekst = pad.read_text(encoding="utf-8-sig", errors="replace")
        sep = ";" if tekst.count(";") >= tekst.count(",") else ","
        rijen = [tuple(r[:2]) for r in csv.reader(tekst.splitlines(), delimiter=sep) if len(r) >= 2]
    out = {}
    for a, b in rijen:
        nr = str(a).strip().split(".")[0] if a is not None else ""
        v = _getal(b)
        if nr.isdigit() and v is not None:
            out[nr] = v
    return out


@dataclass
class MargeRegel:
    artikelnummer: str
    naam: str
    verpakking: str
    inkoop: float
    verkoop: float
    marge_pct: float
    marge_oud_pct: float | None
    status: str          # NEGATIEF / LAAG / GEDAALD / OK
    toelichting: str


def marge_check(res, tabel: dict[str, float], lijst_is: str, min_marge_pct: float,
                daling_pp: float = 2.0) -> dict:
    """Geeft {'regels': [...], 'niet_gevonden': n, 'verdacht': [...]}"""
    regels, verdacht = [], []
    oud = res.oud.artikelen
    for nr, a in res.nieuw.artikelen.items():
        if nr not in tabel:
            continue
        andere = tabel[nr]
        ink, vk = (a.prijs, andere) if lijst_is == "inkoop" else (andere, a.prijs)
        # Guardrail: factor > 3 tussen in- en verkoop => vrijwel zeker andere eenheid
        if ink <= 0 or vk <= 0 or not (1 / 3 <= vk / ink <= 3):
            verdacht.append(f"{nr} {a.naam}: inkoop {ink:.2f} / verkoop {vk:.2f} – eenheid klopt waarschijnlijk niet, overgeslagen")
            continue
        m = 100 * (vk - ink) / vk
        m_oud = None
        if nr in oud:
            ink_o, vk_o = (oud[nr].prijs, andere) if lijst_is == "inkoop" else (andere, oud[nr].prijs)
            m_oud = 100 * (vk_o - ink_o) / vk_o
        if m < 0:
            st, tl = "NEGATIEF", "Verkoop onder inkoop"
        elif m < min_marge_pct:
            st, tl = "LAAG", f"Marge onder {min_marge_pct:.0f}%"
        elif m_oud is not None and m_oud - m >= daling_pp:
            st, tl = "GEDAALD", f"Marge {m_oud - m:.1f} procentpunt gedaald door deze prijslijst"
        else:
            st, tl = "OK", ""
        regels.append(MargeRegel(nr, a.naam, a.verpakking, ink, vk, round(m, 2),
                                 round(m_oud, 2) if m_oud is not None else None, st, tl))
    volgorde = {"NEGATIEF": 0, "LAAG": 1, "GEDAALD": 2, "OK": 3}
    regels.sort(key=lambda r: (volgorde[r.status], r.marge_pct))
    return {"regels": regels, "niet_gevonden": len(res.nieuw.artikelen) - len(regels) - len(verdacht),
            "verdacht": verdacht}
