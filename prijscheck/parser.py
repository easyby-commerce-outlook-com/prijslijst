"""PDF-prijslijst inlezen met harde validatie.

Principe: liever een duidelijke foutmelding dan een stil verkeerd getal.
Elke regel die begint met een artikelnummer moet óf correct gelezen worden,
óf in de lijst `onleesbaar` terechtkomen. Er verdwijnt niets stilletjes.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path

import pypdfium2 as pdfium

DATUM_KOP = re.compile(r"Prijslijst\s+(\d{1,2})-(\d{1,2})-(\d{2,4})", re.I)
DATUM_BESTAND = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{2,4})")
PRIJS_TELLER = re.compile(r"€\s*-?\d[\d .]*,\d{2}")   # los van de artikelregel-logica
EURO = re.compile(r"€\s*(-?[\d .]+,\d{2})\s*(.*)$")


@dataclass
class Artikel:
    artikelnummer: str
    naam: str
    verpakking: str
    prijs: float          # nettoprijs per prijseenheid
    eenheid: str          # bv. "100 liter"
    pagina: int

    @property
    def verpakkingsvorm(self) -> str:
        return self.verpakking.split()[0] if self.verpakking else ""


@dataclass
class Prijslijst:
    bestand: str
    datum: date
    leverancier: str
    artikelen: dict[str, Artikel] = field(default_factory=dict)
    onleesbaar: list[str] = field(default_factory=list)
    meldingen: list[str] = field(default_factory=list)
    dubbel: list[str] = field(default_factory=list)
    ongeldige_prijs: list[str] = field(default_factory=list)
    conflicten: list[str] = field(default_factory=list)     # zelfde artikelnummer, verschillende prijs
    prijsregels_pdf: int = 0                                 # onafhankelijke telling van €-prijzen in de PDF
    tweede_lezer_gelijk: int = 0                             # prijzen die de 2e PDF-lezer precies zo las
    tweede_lezer_niet_gevonden: int = 0
    tweede_lezer_verschil: list[str] = field(default_factory=list)
    tweede_lezer_fout: str = ""


def _datum(d, m, y) -> date:
    y = int(y)
    if y < 100:
        y += 2000
    return date(y, int(m), int(d))


def _prijs(txt: str) -> float:
    # "1.003,00" / "6 17,80" (pdf splitst soms cijfers) -> 1003.00 / 617.80
    return float(txt.replace(" ", "").replace(".", "").replace(",", "."))


def _bouw_regex(verpakkingen: list[str]) -> re.Pattern:
    vorm = "|".join(sorted(map(re.escape, verpakkingen), key=len, reverse=True))
    # naam (gretig => laatste verpakkingsterm wint) + verpakking + rest tot €
    return re.compile(rf"^(?P<naam>.+)\s+(?P<verp>(?:{vorm})\b[^€]*?)\s*$")


def lees_pdf(pad: Path, regels: dict) -> Prijslijst:
    # KEUZE: pypdfium2 (PDF-engine van Chrome) i.p.v. pdfplumber: leest
    # overlappende/afgebroken tekst in de juiste volgorde en is lichter.
    regels_tekst: list[tuple[int, str]] = []
    try:
        pdf = pdfium.PdfDocument(str(pad))
    except Exception as ex:          # beschadigd, beveiligd met wachtwoord, geen echte PDF
        raise ValueError(f"{pad.name}: de PDF is beschadigd of beveiligd en kan niet geopend worden ({ex}).")
    try:
        for nr in range(len(pdf)):
            for r in pdf[nr].get_textpage().get_text_range().splitlines():
                if r.strip():
                    regels_tekst.append((nr + 1, " ".join(r.split())))
    finally:
        pdf.close()
    lijst = verwerk_tekst(regels_tekst, pad.name, regels)
    from .tweede_lezer import controleer        # elke prijs nog eens, met een andere PDF-lezer
    controleer(lijst, pad)
    return lijst


def verwerk_tekst(regels_tekst: list[tuple[int, str]], bestandsnaam: str, regels: dict) -> Prijslijst:
    """Tekstregels (pagina, tekst) -> gevalideerde Prijslijst. Los van PDF, zodat het testbaar is."""
    cfg = regels["inlezen"]
    art_re = re.compile(cfg["artikelnummer_regex"])
    verp_re = _bouw_regex(cfg["verpakkingen"])
    pad = Path(bestandsnaam)

    kop_regels = [t for pg, t in regels_tekst if pg == 1 and not art_re.match(t.split()[0])]
    alle_tekst = "\n".join(kop_regels)
    leverancier = next((t for t in kop_regels if "prijslijst" not in t.lower()
                        and "artikelnummer" not in t.lower() and "€" not in t and not t.startswith("*")), "?")

    # --- Datum: kop van de PDF wint, bestandsnaam is controle/terugval ---
    meldingen = []
    kop = DATUM_KOP.search(alle_tekst)
    fn = DATUM_BESTAND.search(pad.stem)
    d_kop = _datum(*kop.groups()) if kop else None
    d_fn = _datum(*fn.groups()) if fn else None
    if d_kop and d_fn and d_kop != d_fn:
        meldingen.append(f"Datum in PDF ({d_kop}) wijkt af van bestandsnaam ({d_fn}); PDF-datum gebruikt.")
    datum = d_kop or d_fn
    if datum is None:
        raise ValueError(f"{pad.name}: geen datum gevonden in kop of bestandsnaam.")
    if not d_kop:
        meldingen.append("Geen datum in PDF-kop gevonden; datum uit bestandsnaam gebruikt.")

    lijst = Prijslijst(bestand=pad.name, datum=datum, leverancier=leverancier, meldingen=meldingen)

    # --- Regels samenvoegen: een artikelnaam kan over 2 regels lopen ---
    samengevoegd: list[tuple[int, str]] = []
    los_prijs: list[int] = []       # pagina's waar alleen de prijs op een eigen tekstregel stond
    for pg, t in regels_tekst:
        eerste = t.split()[0]
        if art_re.match(eerste):
            samengevoegd.append((pg, t))
        elif samengevoegd and "€" not in samengevoegd[-1][1] and "€" in t:
            vpg, vt = samengevoegd[-1]
            samengevoegd[-1] = (vpg, f"{vt} {t}")
            vorige = vt.split(maxsplit=1)[1] if " " in vt else ""
            if t.lstrip().startswith("€") and verp_re.match(vorige):
                # KEUZE: naam + verpakking zijn compleet, alleen de prijs staat in de PDF als
                # aparte tekstregel (komt voor bij PDF's die vanuit Excel gemaakt zijn).
                # Dat is opmaak, geen leesprobleem: niet per regel melden, wel één keer als info.
                # De tweede lezer (op positie op de pagina) controleert de koppeling.
                los_prijs.append(vpg)
            else:
                # vervolgregel van een echt afgebroken artikelnaam: per regel melden
                lijst.meldingen.append(f"Regel samengevoegd (afgebroken naam): {vt[:60]}… + {t[:40]}")
    if los_prijs:
        pags = ", ".join(str(x) for x in sorted(set(los_prijs)))
        lijst.meldingen.append(
            f"Info: bij {len(los_prijs)} artikelen (pagina {pags}) stond de prijs in de PDF als aparte "
            "tekstregel. Dat komt door de opmaak van de PDF (bijvoorbeeld gemaakt vanuit Excel). "
            "De prijs is gekoppeld aan het artikel op dezelfde regel; het tweede leesprogramma "
            "controleert dat (zie 'Dubbel gelezen').")

    for pg, t in samengevoegd:
        artnr, rest = t.split(maxsplit=1) if " " in t else (t, "")
        m = EURO.search(rest)
        if not m:
            lijst.onleesbaar.append(f"p{pg}: {t}  [geen €-prijs]")
            continue
        voor_euro = rest[: m.start()].strip()
        try:
            prijs = _prijs(m.group(1))
        except ValueError:
            lijst.onleesbaar.append(f"p{pg}: {t}  [prijs onleesbaar]")
            continue
        vm = verp_re.match(voor_euro)
        if not vm:
            lijst.onleesbaar.append(f"p{pg}: {t}  [onbekende verpakking]")
            continue
        if not (cfg["prijs_min"] <= prijs <= cfg["prijs_max"]):
            # Gelezen, maar onmogelijk: apart melden (bronfout, geen leesfout)
            lijst.ongeldige_prijs.append(f"p{pg}: {artnr} {vm['naam']} {vm['verp']}: € {prijs:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.'))
            continue
        a = Artikel(artnr, " ".join(vm["naam"].split()), " ".join(vm["verp"].split()),
                    prijs, m.group(2).strip() or "?", pg)
        if artnr in lijst.artikelen:
            lijst.dubbel.append(artnr)
            if lijst.artikelen[artnr].prijs != prijs:
                eerste = lijst.artikelen[artnr]
                lijst.conflicten.append(f"{artnr} {eerste.naam}: staat 2x in de PDF, met € {eerste.prijs:.2f} (p{eerste.pagina}) "
                                        f"en € {prijs:.2f} (p{pg}). Eerste prijs gebruikt.".replace(".", ","))
            continue
        lijst.artikelen[artnr] = a

    # --- Onafhankelijke controle: tel alle €-prijzen in de hele PDF-tekst en vergelijk
    # met wat hierboven verwerkt is. Zo kan geen prijsregel stilletjes wegvallen,
    # ook niet als hij niet met een artikelnummer begint.
    lijst.prijsregels_pdf = sum(len(PRIJS_TELLER.findall(t)) for _, t in regels_tekst)
    verwerkt = (len(lijst.artikelen) + len(lijst.dubbel) + len(lijst.ongeldige_prijs)
                + sum(1 for o in lijst.onleesbaar if PRIJS_TELLER.search(o)))
    if verwerkt != lijst.prijsregels_pdf:
        raise ValueError(
            f"{pad.name}: telling klopt niet. De PDF bevat {lijst.prijsregels_pdf} prijzen, het programma "
            f"verwerkte er {verwerkt}. Gestopt, zodat er geen prijs ongezien blijft.")

    totaal = len(samengevoegd)
    pct = 100 * len(lijst.onleesbaar) / totaal if totaal else 100
    if totaal == 0 or pct > cfg["max_onleesbaar_pct"]:
        raise ValueError(
            f"{pad.name}: {len(lijst.onleesbaar)} van {totaal} artikelregels onleesbaar ({pct:.1f}%). "
            f"Grens is {cfg['max_onleesbaar_pct']}%. Lay-out veranderd? Gestopt i.p.v. half rapport.\n"
            + "\n".join(lijst.onleesbaar[:10]))
    return lijst


# --- Cache: een PDF hoeft maar één keer gelezen te worden (lokaal, niet in git) ---
def lees_met_cache(pad: Path, regels: dict, cache_dir: Path) -> Prijslijst:
    # Sleutel = PDF + leesregels + programmaversie: na een update wordt alles opnieuw gelezen.
    from . import __version__
    sleutel = hashlib.sha1(pad.read_bytes() + json.dumps(regels["inlezen"], sort_keys=True).encode()
                           + __version__.encode()).hexdigest()
    cpad = cache_dir / f"{sleutel}.json"
    if cpad.exists():
        d = json.loads(cpad.read_text(encoding="utf-8"))
        lijst = Prijslijst(d["bestand"], date.fromisoformat(d["datum"]), d["leverancier"],
                           {k: Artikel(**v) for k, v in d["artikelen"].items()},
                           d["onleesbaar"], d["meldingen"], d["dubbel"], d["ongeldige_prijs"],
                           d["conflicten"], d["prijsregels_pdf"], d["tweede_lezer_gelijk"],
                           d["tweede_lezer_niet_gevonden"], d["tweede_lezer_verschil"], d["tweede_lezer_fout"])
        return lijst
    lijst = lees_pdf(pad, regels)
    cache_dir.mkdir(parents=True, exist_ok=True)
    d = asdict(lijst)
    d["datum"] = lijst.datum.isoformat()
    tmp = cpad.with_suffix(".tmp")                 # eerst volledig schrijven, dan pas vervangen
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(cpad)
    return lijst
