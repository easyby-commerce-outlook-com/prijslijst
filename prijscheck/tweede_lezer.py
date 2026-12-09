"""Tweede, onafhankelijke PDF-lezer (pdfminer, andere techniek dan pypdfium2).

Doel: elke prijs wordt door twee verschillende programma's gelezen. Zijn ze het
oneens, dan wordt dat rood gemeld. Kan de tweede lezer een regel niet vinden
(bv. een afgebroken naam over twee regels), dan telt dat als 'niet dubbel
gecontroleerd' – dat is geen fout, maar wordt wel getoond.

Deze lezer gebruikt bewust GEEN code van de hoofdparser: alleen 'artikelnummer
vooraan, prijs na het €-teken' op een rij tekst die hij zelf samenstelt uit de
posities op de pagina.
"""
from __future__ import annotations

import re
from pathlib import Path

RIJ = re.compile(r"^\s*(\d{6,8})\b.*?€\s*(-?[\d .]*\d,\d{2})")


def rijen_per_pagina(pad: Path) -> list[list[str]]:
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LAParams, LTTextContainer, LTTextLine

    paginas = []
    for pagina in extract_pages(str(pad), laparams=LAParams(line_margin=0.1, char_margin=1.0)):
        stukken = []                                   # (y, x, tekst) van elke tekstregel op de pagina
        for doos in pagina:
            if isinstance(doos, LTTextContainer):
                for regel in doos:
                    if isinstance(regel, LTTextLine):
                        t = regel.get_text().strip()
                        if t:
                            stukken.append(((regel.y0 + regel.y1) / 2, regel.x0, t))
        # stukken met (bijna) dezelfde hoogte vormen samen één rij
        stukken.sort(key=lambda s: (-s[0], s[1]))
        rijen, huidige, y_rij = [], [], None
        for y, x, t in stukken:
            if y_rij is not None and abs(y - y_rij) > 3:
                rijen.append(" ".join(s for _, s in sorted(huidige)))
                huidige = []
            if not huidige:
                y_rij = y
            huidige.append((x, t))
        if huidige:
            rijen.append(" ".join(s for _, s in sorted(huidige)))
        paginas.append(rijen)
    return paginas


def prijzen(pad: Path) -> dict[str, float]:
    uit: dict[str, float] = {}
    for rijen in rijen_per_pagina(pad):
        for r in rijen:
            m = RIJ.match(r)
            if m:
                getal = m.group(2).replace(" ", "").replace(".", "").replace(",", ".")
                uit.setdefault(m.group(1), float(getal))
    return uit


def controleer(lijst, pad: Path) -> None:
    """Vult lijst.tweede_lezer_* in. Fouten van de tweede lezer zelf maken de controle
    niet onmogelijk, maar worden wel gemeld (dan is er minder zekerheid, niet minder data)."""
    try:
        tweede = prijzen(pad)
    except Exception as ex:                            # tweede lezer kapot: melden, niet crashen
        lijst.tweede_lezer_fout = f"Tweede controle kon niet worden uitgevoerd ({type(ex).__name__})."
        return
    for nr, a in lijst.artikelen.items():
        if nr not in tweede:
            lijst.tweede_lezer_niet_gevonden += 1
        elif abs(tweede[nr] - a.prijs) > 0.004:
            lijst.tweede_lezer_verschil.append(
                f"{nr} {a.naam} {a.verpakking} (p{a.pagina}): lezer 1 € {a.prijs:.2f}, lezer 2 € {tweede[nr]:.2f}".replace(".", ","))
        else:
            lijst.tweede_lezer_gelijk += 1
