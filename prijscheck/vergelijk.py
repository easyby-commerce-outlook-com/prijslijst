"""Twee prijslijsten vergelijken. Alle beslissingen zijn regelgebaseerd en
worden in een beslislog vastgelegd, zodat elke vlag te herleiden is."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import median

from .parser import Prijslijst, Artikel
from .regels import categorie, familie, product_sleutel, verpakkingsgroep


@dataclass
class Mutatie:
    artikelnummer: str
    naam: str
    verpakking: str
    categorie: str
    familie: str
    oud: float
    nieuw: float
    verschil: float
    pct: float
    klasse: str
    vlaggen: list[str] = field(default_factory=list)
    toelichting: list[str] = field(default_factory=list)
    oud_artikelnummer: str | None = None
    pagina: int = 0                      # pagina in de nieuwe PDF (om zelf na te kijken)
    volume: float | None = None
    impact: float | None = None


@dataclass
class Resultaat:
    oud: Prijslijst
    nieuw: Prijslijst
    mutaties: list[Mutatie]
    nieuwe: list[Artikel]
    vervallen: list[Artikel]
    anomalieen: list[dict]
    samenvatting: dict
    beslislog: list[dict]
    onbekende_families: list[str]


def klasse(pct: float, k: dict) -> str:
    a = abs(pct)
    if a == 0:
        return "gelijk"
    if a >= k["controleren"]:
        return "controleren"
    if a >= k["sterk"]:
        return "sterk"
    if a >= k["normaal"]:
        return "normaal"
    return "licht"


def verpakkingsanomalieen(lijst: Prijslijst, regels: dict) -> list[dict]:
    """Kleinere verpakking goedkoper per 100 l dan grotere van hetzelfde product."""
    rang = regels["verpakking_rang"]
    tol = regels.get("verpakking_tolerantie_pct", 0.5) / 100
    groepen: dict[str, list[Artikel]] = defaultdict(list)
    for a in lijst.artikelen.values():
        groepen[product_sleutel(a.naam, regels)].append(a)
    out = []
    for prod, arts in groepen.items():
        for groot in arts:
            for klein in arts:
                rg, rk = rang.get(groot.verpakkingsvorm), rang.get(klein.verpakkingsvorm)
                if rg is None or rk is None or rk <= rg:
                    continue
                if klein.prijs < groot.prijs * (1 - tol):
                    out.append({
                        "product": prod,
                        "groot": f"{groot.verpakking} ({groot.artikelnummer})", "prijs_groot": groot.prijs,
                        "klein": f"{klein.verpakking} ({klein.artikelnummer})", "prijs_klein": klein.prijs,
                        "verschil_pct": round(100 * (klein.prijs / groot.prijs - 1), 2),
                    })
    return sorted(out, key=lambda d: d["verschil_pct"])


def _stats(ms: list[Mutatie]) -> dict:
    p = [m.pct for m in ms]
    return {
        "aantal": len(ms),
        "gestegen": sum(x > 0 for x in p),
        "gedaald": sum(x < 0 for x in p),
        "gelijk": sum(x == 0 for x in p),
        "mediaan_pct": round(median(p), 2) if p else 0.0,
        "gem_pct": round(sum(p) / len(p), 2) if p else 0.0,
        "min_pct": round(min(p), 2) if p else 0.0,
        "max_pct": round(max(p), 2) if p else 0.0,
        "impact": round(sum(m.impact for m in ms if m.impact is not None), 2),
    }


def vergelijk(oud: Prijslijst, nieuw: Prijslijst, regels: dict, volumes: dict[str, float] | None = None) -> Resultaat:
    cfg = regels["vergelijken"]
    k = cfg["klassen"]
    volumes = volumes or {}
    log: list[dict] = []

    def logboek(regel, waarom, aantal):
        log.append({"regel": regel, "waarom": waarom, "aantal": aantal})

    # Guardrail: volgorde
    if nieuw.datum <= oud.datum:
        raise ValueError(f"'Nieuw' ({nieuw.datum}) is niet later dan 'oud' ({oud.datum}). Omgedraaid?")

    oud_n, nieuw_n = set(oud.artikelen), set(nieuw.artikelen)
    gedeeld = sorted(oud_n & nieuw_n)
    weg = {n: oud.artikelen[n] for n in oud_n - nieuw_n}
    erbij = {n: nieuw.artikelen[n] for n in nieuw_n - oud_n}
    paren = [(n, n) for n in gedeeld]
    logboek("Koppelen op artikelnummer", "Artikelnummer is de enige unieke sleutel; naam kan wijzigen.", len(gedeeld))

    # Vernummering: zelfde naam + verpakking, ander nummer
    if cfg.get("vernummering_herkennen"):
        idx = defaultdict(list)
        for n, a in weg.items():
            idx[(product_sleutel(a.naam, regels), a.verpakking)].append(n)
        verv = 0
        for n, a in sorted(erbij.items()):
            kandidaten = idx.get((product_sleutel(a.naam, regels), a.verpakking), [])
            if len(kandidaten) == 1:        # alleen bij precies één kandidaat: geen gok
                o = kandidaten.pop()
                paren.append((o, n))
                weg.pop(o)
                erbij.pop(n)
                verv += 1
        logboek("Mogelijke vernummering", "Vervallen + nieuw artikel met identieke naam én verpakking (precies 1 kandidaat) worden gekoppeld en gemarkeerd.", verv)

    mutaties = []
    eenheid_fout = 0
    for on, nn in paren:
        a, b = oud.artikelen[on], nieuw.artikelen[nn]
        if a.eenheid != b.eenheid:
            eenheid_fout += 1
            continue   # appels en peren: niet vergelijken
        pct = 100 * (b.prijs - a.prijs) / a.prijs
        m = Mutatie(nn, b.naam, b.verpakking, categorie(b.naam, regels), familie(b.naam, regels),
                    a.prijs, b.prijs, round(b.prijs - a.prijs, 2), round(pct, 2), klasse(pct, k))
        m.pagina = b.pagina
        if on != nn:
            m.oud_artikelnummer = on
            m.vlaggen.append("VERNUMMERD")
            m.toelichting.append(f"Was artikel {on}")
        if (a.naam, a.verpakking) != (b.naam, b.verpakking):
            if on == nn:
                m.vlaggen.append("OMSCHRIJVING")
                m.toelichting.append(f"Was: {a.naam} / {a.verpakking}")
        if m.klasse == "controleren":
            m.vlaggen.append("CONTROLEREN")
            m.toelichting.append(f"|Δ| ≥ {k['controleren']}%")
        if nn in volumes:
            m.volume = volumes[nn]
            m.impact = round(m.verschil * volumes[nn] / 100, 2)   # prijs is per 100 l
        mutaties.append(m)
    logboek("Eenheid gewijzigd → niet vergeleken", "Prijs per andere eenheid is niet vergelijkbaar.", eenheid_fout)
    for kl in ("controleren", "sterk", "normaal", "licht", "gelijk"):
        logboek(f"Klasse '{kl}'", f"Grenzen uit regels.yaml: {k}", sum(m.klasse == kl for m in mutaties))

    # Afwijkers t.o.v. familie
    fam = defaultdict(list)
    for m in mutaties:
        fam[m.familie].append(m)
    afw = 0
    for f, ms in fam.items():
        if len(ms) < cfg["afwijker_min_familie_grootte"]:
            continue
        med = median(x.pct for x in ms)
        for m in ms:
            if abs(m.pct - med) >= cfg["afwijker_drempel_pp"]:
                m.vlaggen.append("AFWIJKER")
                m.toelichting.append(f"Familie {f} mediaan {med:+.2f}%")
                afw += 1
    logboek("Afwijker t.o.v. productfamilie",
            f"|Δ% − mediaan familie| ≥ {cfg['afwijker_drempel_pp']} pp, familie ≥ {cfg['afwijker_min_familie_grootte']} artikelen.", afw)
    logboek("Omschrijving gewijzigd", "Zelfde artikelnummer, andere naam of verpakking.",
            sum("OMSCHRIJVING" in m.vlaggen for m in mutaties))

    anomalieen = verpakkingsanomalieen(nieuw, regels)
    oude_anom = {(d["groot"], d["klein"]) for d in verpakkingsanomalieen(oud, regels)}
    for d in anomalieen:
        d["status"] = "bestond al" if (d["groot"], d["klein"]) in oude_anom else "NIEUW"
    logboek("Verpakkingsanomalie", "Kleinere verpakking goedkoper per 100 l dan grotere verpakking van zelfde product.", len(anomalieen))
    logboek("Ongeldige prijs in bron", f"Prijs buiten {regels['inlezen']['prijs_min']}–{regels['inlezen']['prijs_max']}: niet meegenomen.",
            len(nieuw.ongeldige_prijs))
    logboek("Nieuw in assortiment", "Artikelnummer alleen in nieuwe lijst.", len(erbij))
    logboek("Vervallen", "Artikelnummer alleen in oude lijst.", len(weg))

    # Samenvattingen
    def groepeer(sleutel):
        g = defaultdict(list)
        for m in mutaties:
            g[sleutel(m)].append(m)
        return {naam: _stats(ms) for naam, ms in sorted(g.items())}

    samenvatting = {
        "totaal": _stats(mutaties),
        "per_categorie": groepeer(lambda m: m.categorie),
        "per_verpakking": groepeer(lambda m: verpakkingsgroep(m.verpakking.split()[0])),
        "per_merk": groepeer(lambda m: m.naam.split()[0]),
        "per_familie": groepeer(lambda m: m.familie),
        "nieuw_per_categorie": defaultdict(int),
    }
    for a in erbij.values():
        samenvatting["nieuw_per_categorie"][categorie(a.naam, regels)] += 1

    onbekend = sorted({familie(a.naam, regels) for a in nieuw.artikelen.values() if categorie(a.naam, regels) == "Overig"})
    logboek("Categorie 'Overig'", "Productlijn komt niet voor in regels.yaml → toevoegen?", len(onbekend))

    return Resultaat(oud, nieuw, mutaties, sorted(erbij.values(), key=lambda a: a.naam),
                     sorted(weg.values(), key=lambda a: a.naam), anomalieen, samenvatting, log, onbekend)
