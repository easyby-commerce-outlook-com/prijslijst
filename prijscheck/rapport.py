"""Uitvoer: zelfstandig HTML-rapport (werkt offline, één bestand) + Excel."""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

CSS = """
.viz-root{color-scheme:light;--surface-1:#fff;--surface-2:#f6f6f4;--text-primary:#191919;--text-secondary:#666;
--grid:#e4e4e0;--up:#c0392b;--down:#257de0;--warn:#d98c00;--crit:#d93b3c;--ok:#1e8a3a;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647}
@media (prefers-color-scheme:dark){.viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#232323;--text-primary:#efefef;
--text-secondary:#9c9c9c;--grid:#333;--up:#eb6263;--down:#338ced;--warn:#d28e05;--crit:#eb6263;--ok:#2ea44f;
--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263}}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Arial,sans-serif;background:var(--surface-1);color:var(--text-primary)}
main{max-width:1200px;margin:0 auto;padding:24px}h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 8px;border-bottom:1px solid var(--grid);padding-bottom:4px}
.sub{color:var(--text-secondary)}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:16px 0}
.tile{background:var(--surface-2);border-radius:8px;padding:12px}.tile b{display:block;font-size:24px}.tile span{color:var(--text-secondary);font-size:12px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{cursor:pointer;user-select:none;position:sticky;top:0;background:var(--surface-1)}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.flag{display:inline-block;font-size:11px;padding:1px 6px;border-radius:9px;margin:1px;border:1px solid var(--grid)}
.flag.CONTROLEREN{border-color:var(--crit)}.flag.AFWIJKER,.flag.NIEUW{border-color:var(--warn)}
.flag.CONTROLEREN::before{content:"⚠ "}.flag.AFWIJKER::before{content:"◆ "}
input[type=search]{padding:6px 10px;width:320px;max-width:100%;border:1px solid var(--grid);border-radius:6px;background:var(--surface-1);color:var(--text-primary)}
.bar{display:inline-block;height:8px;border-radius:0 4px 4px 0;vertical-align:middle}.bar.neg{border-radius:4px 0 0 4px}
details{margin:8px 0}summary{cursor:pointer;font-weight:600}.warnbox{border-left:4px solid var(--crit);background:var(--surface-2);padding:8px 12px;margin:8px 0}.infobox{border-left:4px solid var(--grid);padding:8px 12px;margin:8px 0;color:var(--text-secondary)}
.scroll{max-height:520px;overflow:auto;border:1px solid var(--grid);border-radius:6px}
.oordeel{display:flex;gap:16px;align-items:flex-start;border:2px solid;border-radius:12px;padding:16px 20px;margin:8px 0 12px}
.licht{flex:none;width:52px;height:52px;border-radius:50%;color:#fff;font-size:28px;font-weight:700;display:flex;align-items:center;justify-content:center}
.volledig{margin-top:10px;font-size:13px;color:var(--text-secondary)}
.oordeel-kop{font-size:20px;font-weight:700;margin:4px 0 6px}.punten{margin:0;padding-left:18px}.punten li{margin:3px 0}
.flag.MNEGATIEF{border-color:var(--crit)}.flag.MLAAG,.flag.MGEDAALD{border-color:var(--warn)}
details{border:1px solid var(--grid);border-radius:8px;padding:8px 12px}details[open] summary{margin-bottom:8px}
@media print{details{border:none}.geenprint{display:none!important}}
#tip{position:fixed;pointer-events:none;background:var(--surface-1);border:1px solid var(--grid);border-radius:6px;padding:6px 8px;font-size:12px;display:none;box-shadow:0 2px 8px #0002}
"""

JS = """
function sorteer(th){const t=th.closest('table'),i=[...th.parentNode.children].indexOf(th),b=t.tBodies[0],
asc=th.dataset.asc!=='1';th.dataset.asc=asc?'1':'0';const num=th.classList.contains('n');
[...b.rows].sort((a,c)=>{let x=a.cells[i].dataset.v??a.cells[i].innerText,y=c.cells[i].dataset.v??c.cells[i].innerText;
if(num){x=parseFloat(x)||0;y=parseFloat(y)||0}return (x>y?1:x<y?-1:0)*(asc?1:-1)}).forEach(r=>b.appendChild(r))}
document.querySelectorAll('th').forEach(th=>th.onclick=()=>sorteer(th));
function filter(inp,id){const q=inp.value.toLowerCase();document.querySelectorAll('#'+id+' tbody tr').forEach(r=>
r.style.display=r.innerText.toLowerCase().includes(q)?'':'none')}
"""


def e(x) -> str:
    return html.escape(str(x))


def eur(x) -> str:
    return f"€ {x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x) -> str:
    cls = "up" if x > 0 else "down" if x < 0 else ""
    return f'<td class="n {cls}" data-v="{x}">{x:+.2f}%</td>'


def tabel(id_, kop, rijen, zoek=True) -> str:
    th = "".join(f'<th class="{"n" if k.endswith("#") else ""}">{e(k.rstrip("#"))}</th>' for k in kop)
    z = f'<input type="search" placeholder="Zoeken…" oninput="filter(this,\'{id_}\')"> ' if zoek else ""
    return f'{z}<div class="scroll"><table id="{id_}"><thead><tr>{th}</tr></thead><tbody>{"".join(rijen)}</tbody></table></div>'


def mut_rij(m, impact: bool = True) -> str:
    vl = "".join(f'<span class="flag {f}" title="{e("; ".join(m.toelichting))}">{f}</span>' for f in m.vlaggen)
    imp = "" if not impact else (f'<td class="n" data-v="{m.impact}">{eur(m.impact)}</td>' if m.impact is not None
                                 else '<td class="n" data-v="0">–</td>')
    return (f"<tr><td>{e(m.artikelnummer)}</td><td>{e(m.naam)}</td><td>{e(m.verpakking)}</td><td>{e(m.categorie)}</td>"
            f'<td class="n" data-v="{m.pagina}">{m.pagina}</td>'
            f'<td class="n" data-v="{m.oud}">{eur(m.oud)}</td><td class="n" data-v="{m.nieuw}">{eur(m.nieuw)}</td>'
            f'<td class="n" data-v="{m.verschil}">{eur(m.verschil)}</td>{pct(m.pct)}{imp}<td>{vl}</td></tr>')


MUT_KOP = ["Art.nr", "Artikel", "Verpakking", "Categorie", "Pag.#", "Oud#", "Nieuw#", "Δ €#", "Δ %#", "Impact/jr#", "Vlaggen"]


def groep_tabel(id_, data: dict, label: str) -> str:
    # Vaste schaal over alle tabellen: volle balk = 5% (anders lijkt 0,07% even groot als 3%)
    rijen = []
    for naam, s in data.items():
        w = round(60 * min(abs(s["gem_pct"]), 5) / 5)
        kleur = "var(--up)" if s["gem_pct"] > 0 else "var(--down)"
        bar = f'<span class="bar{" neg" if s["gem_pct"] < 0 else ""}" style="width:{w}px;background:{kleur}"></span>' if w else ""
        rijen.append(f'<tr><td>{e(naam)}</td><td class="n">{s["aantal"]}</td><td class="n">{s["gestegen"]}</td>'
                     f'<td class="n">{s["gedaald"]}</td><td class="n">{s["gelijk"]}</td>{pct(s["mediaan_pct"])}{pct(s["gem_pct"])}'
                     f'<td>{bar}</td><td class="n" data-v="{s["min_pct"]}">{s["min_pct"]:+.2f}%</td>'
                     f'<td class="n" data-v="{s["max_pct"]}">{s["max_pct"]:+.2f}%</td></tr>')
    return tabel(id_, [label, "Artikelen#", "↑#", "↓#", "=#", "Mediaan#", "Gemiddeld#", "(balk: 5% = vol)", "Min#", "Max#"], rijen, zoek=False)


def beoordeel(res, regels: dict, marge: dict | None = None) -> tuple[str, list[tuple[str, str]]]:
    """Stoplicht + punten in gewone taal. Kleur per signaal uit regels.yaml -> beoordeling."""
    b = regels.get("beoordeling", {"rood": [], "oranje": []})
    k = regels["vergelijken"]["klassen"]["controleren"]
    signalen: dict[str, str] = {}

    def zet(code, aantal, enkel, meer):
        if aantal:
            signalen[code] = f"<b>{aantal}</b> " + (enkel if aantal == 1 else meer)

    n = res.nieuw
    tel = lambda v: sum(v in m.vlaggen for m in res.mutaties)
    zet("LEZERS_ONEENS", len(n.tweede_lezer_verschil), "prijs wordt door de twee PDF-lezers verschillend gelezen. Kijk zelf in de PDF.",
        "prijzen worden door de twee PDF-lezers verschillend gelezen. Kijk zelf in de PDF.")
    if n.tweede_lezer_fout:
        signalen["TWEEDE_LEZER_FOUT"] = e(n.tweede_lezer_fout) + " De prijzen zijn wel gelezen, maar niet dubbel gecontroleerd."
    zet("ONLEESBAAR", len(n.onleesbaar), "regel kon het programma niet lezen. Kijk deze zelf na in de PDF.",
        "regels kon het programma niet lezen. Kijk deze zelf na in de PDF.")
    zet("CONFLICT", len(n.conflicten), "artikelnummer staat 2x in de PDF met verschillende prijzen.",
        "artikelnummers staan 2x in de PDF met verschillende prijzen.")
    zet("ONGELDIGE_PRIJS", len(n.ongeldige_prijs), "onmogelijke prijs in de PDF (bijv. negatief). Navragen bij de leverancier.",
        "onmogelijke prijzen in de PDF (bijv. negatief). Navragen bij de leverancier.")
    zet("CONTROLEREN", tel("CONTROLEREN"), f"prijs is {k:.0f}% of meer veranderd. Controleer of dit klopt.",
        f"prijzen zijn {k:.0f}% of meer veranderd. Controleer of dit klopt.")
    zet("AFWIJKER", tel("AFWIJKER"), "artikel verandert anders dan de rest van zijn productlijn.",
        "artikelen veranderen anders dan de rest van hun productlijn.")
    zet("VERPAKKING_NIEUW", sum(a["status"] == "NIEUW" for a in res.anomalieen),
        "nieuw geval waarin een kleine verpakking goedkoper is dan een grote.",
        "nieuwe gevallen waarin een kleine verpakking goedkoper is dan een grote.")
    zet("OMSCHRIJVING", tel("OMSCHRIJVING"), "artikel met een andere naam of verpakking onder hetzelfde nummer.",
        "artikelen met een andere naam of verpakking onder hetzelfde nummer.")
    zet("VERNUMMERD", tel("VERNUMMERD"), "artikel heeft waarschijnlijk een nieuw artikelnummer.",
        "artikelen hebben waarschijnlijk een nieuw artikelnummer.")
    zet("VERVALLEN", len(res.vervallen), "artikel staat niet meer in de lijst.", "artikelen staan niet meer in de lijst.")
    if marge:
        c = lambda st: sum(r.status == st for r in marge["regels"])
        zet("MARGE_NEGATIEF", c("NEGATIEF"), "artikel met verkoopprijs ONDER inkoopprijs.", "artikelen met verkoopprijs ONDER inkoopprijs.")
        zet("MARGE_LAAG", c("LAAG"), "artikel met een te lage marge.", "artikelen met een te lage marge.")
        zet("MARGE_GEDAALD", c("GEDAALD"), "artikel waarvan de marge flink daalt door deze lijst.",
            "artikelen waarvan de marge flink daalt door deze lijst.")
    punten = []
    kleur = "groen"
    for code, tekst in signalen.items():
        if code in b.get("rood", []):
            kleur = "rood"
            punten.append(("rood", tekst))
        elif code in b.get("oranje", []):
            kleur = "oranje" if kleur == "groen" else kleur
            punten.append(("oranje", tekst))
    punten.sort(key=lambda p: p[0] != "rood")
    return kleur, punten


STOPLICHT = {"groen": ("✓", "Geen bijzonderheden gevonden", "var(--ok)"),
             "oranje": ("!", "Er zijn punten om even naar te kijken", "var(--warn)"),
             "rood": ("✕", "Eerst controleren voordat je goedkeurt", "var(--crit)")}


def marge_sectie(marge: dict) -> str:
    rijen = [f'<tr><td><span class="flag M{r.status}">{r.status}</span></td><td>{e(r.artikelnummer)}</td><td>{e(r.naam)}</td>'
             f'<td>{e(r.verpakking)}</td><td class="n" data-v="{r.inkoop}">{eur(r.inkoop)}</td><td class="n" data-v="{r.verkoop}">{eur(r.verkoop)}</td>'
             f'<td class="n" data-v="{r.marge_pct}">{r.marge_pct:.1f}%</td>'
             f'<td class="n" data-v="{r.marge_oud_pct if r.marge_oud_pct is not None else 0}">{"" if r.marge_oud_pct is None else f"{r.marge_oud_pct:.1f}%"}</td>'
             f"<td>{e(r.toelichting)}</td></tr>" for r in marge["regels"] if r.status != "OK"]
    extra = "".join(f'<div class="warnbox">{e(v)}</div>' for v in marge["verdacht"][:20])
    return (f'<h2>Marge-alarm ({len(rijen)})</h2><p class="sub">{len(marge["regels"])} artikelen met marge berekend, '
            f'{marge["niet_gevonden"]} niet in het margebestand.</p>{extra}'
            + (tabel('marge', ['Status', 'Art.nr', 'Artikel', 'Verpakking', 'Inkoop#', 'Verkoop#', 'Marge#', 'Marge was#', 'Toelichting'], rijen)
               if rijen else '<p>Geen marge-problemen.</p>'))


def steekproef(res, aantal: int) -> list:
    """Vaste (niet toevallige) keuze: zelfde lijsten geven altijd dezelfde steekproef,
    verspreid over de hele PDF. Bij voorkeur ongewijzigde prijzen: die ziet niemand anders na."""
    import hashlib
    kandidaten = sorted(res.mutaties, key=lambda m: hashlib.md5(f"{res.nieuw.datum}{m.artikelnummer}".encode()).hexdigest())
    return sorted(kandidaten[:aantal], key=lambda m: (m.pagina, m.artikelnummer))


def steekproef_sectie(res, regels: dict) -> str:
    n = regels.get("steekproef", 5)
    if not n or not res.mutaties:
        return ""
    rijen = "".join(f'<tr><td class="n">{m.pagina}</td><td>{e(m.artikelnummer)}</td><td>{e(m.naam)}</td><td>{e(m.verpakking)}</td>'
                    f'<td class="n">{eur(m.nieuw)}</td><td class="n">{eur(m.oud)}</td></tr>' for m in steekproef(res, n))
    return (f'<h2>Zelf nakijken (steekproef)</h2><p class="sub">Zoek deze {n} regels op in de nieuwe PDF. Klopt de prijs? '
            f'Dan heeft het programma de lijst goed gelezen.</p>'
            f'<div class="scroll"><table><thead><tr><th class="n">Pagina</th><th>Art.nr</th><th>Artikel</th><th>Verpakking</th>'
            f'<th class="n">Prijs volgens programma</th><th class="n">Vorige prijs</th></tr></thead><tbody>{rijen}</tbody></table></div>')


def vergelijking_body(res, regels: dict, marge: dict | None = None) -> str:
    o, n, t = res.oud, res.nieuw, res.samenvatting["totaal"]
    gewijzigd = [m for m in res.mutaties if m.pct != 0]
    stijgers = sorted([m for m in gewijzigd if m.pct > 0], key=lambda m: -m.pct)
    dalers = sorted([m for m in gewijzigd if m.pct < 0], key=lambda m: m.pct)
    top = regels["vergelijken"]["top_n"]
    vlag = [m for m in res.mutaties if m.vlaggen]
    heeft_impact = any(m.impact is not None for m in res.mutaties)
    KOP = MUT_KOP if heeft_impact else [k for k in MUT_KOP if not k.startswith("Impact")]
    rij = lambda m: mut_rij(m, heeft_impact)
    kleur, punten = beoordeel(res, regels, marge)
    icoon, kop, kl = STOPLICHT[kleur]

    detail = []
    if n.tweede_lezer_verschil:
        detail.append("<b>Twee PDF-lezers zijn het oneens – zelf nakijken</b>:<br>" + "<br>".join(map(e, n.tweede_lezer_verschil)))
    if n.onleesbaar:
        detail.append("<b>Niet gelezen – zelf nakijken in de PDF</b>:<br>" + "<br>".join(map(e, n.onleesbaar)))
    if n.conflicten:
        detail.append("<b>Dubbel artikelnummer met verschillende prijs</b>:<br>" + "<br>".join(map(e, n.conflicten)))
    if n.ongeldige_prijs:
        detail.append("<b>Onmogelijke prijs in de PDF</b> (niet meegenomen):<br>" + "<br>".join(map(e, n.ongeldige_prijs)))
    ctrl = [m for m in res.mutaties if "CONTROLEREN" in m.vlaggen]
    if ctrl:
        detail.append("<b>Grote prijswijzigingen</b>:<br>" + "<br>".join(
            f"{e(m.artikelnummer)} {e(m.naam)} {e(m.verpakking)}: {eur(m.oud)} → {eur(m.nieuw)} ({m.pct:+.1f}%)" for m in ctrl))
    # Meldingen over het inlezen zijn informatie, geen alarm: grijs, niet rood.
    info = [e(x) for x in o.meldingen + n.meldingen]

    tiles = [(t["gestegen"], "prijzen gestegen"), (t["gedaald"], "prijzen gedaald"), (t["gelijk"], "ongewijzigd"),
             (len(res.nieuwe), "nieuwe artikelen"), (len(res.vervallen), "vervallen")]
    if heeft_impact:
        tiles.append((eur(t["impact"]), "impact per jaar (volumes)"))

    anom_rijen = [f'<tr><td>{e(a["status"])}</td><td>{e(a["product"])}</td><td>{e(a["groot"])}</td><td class="n">{eur(a["prijs_groot"])}</td>'
                  f'<td>{e(a["klein"])}</td><td class="n">{eur(a["prijs_klein"])}</td>{pct(a["verschil_pct"])}</tr>'
                  for a in sorted(res.anomalieen, key=lambda a: (a["status"] != "NIEUW", a["verschil_pct"]))]
    art_rij = lambda a: (f"<tr><td>{e(a.artikelnummer)}</td><td>{e(a.naam)}</td><td>{e(a.verpakking)}</td>"
                         f'<td class="n" data-v="{a.prijs}">{eur(a.prijs)}</td></tr>')
    log_rijen = [f'<tr><td>{e(l["regel"])}</td><td class="n">{l["aantal"]}</td><td>{e(l["waarom"])}</td></tr>' for l in res.beslislog]
    volledig = (f'<div class="volledig">✓ Volledigheid: alle <b>{n.prijsregels_pdf}</b> prijzen in de nieuwe PDF zijn verwerkt '
                f'({len(n.artikelen)} gelezen'
                + (f', {len(n.ongeldige_prijs)} onmogelijk' if n.ongeldige_prijs else '')
                + (f', {len(n.onleesbaar)} niet leesbaar' if n.onleesbaar else '')
                + (f', {len(n.dubbel)} dubbel' if n.dubbel else '') + ').'
                + (f'<br>✓ Dubbel gelezen: <b>{n.tweede_lezer_gelijk}</b> van {len(n.artikelen)} prijzen zijn door een tweede, '
                   f'onafhankelijke PDF-lezer precies hetzelfde gelezen'
                   + (f' ({n.tweede_lezer_niet_gevonden} niet dubbel te controleren)' if n.tweede_lezer_niet_gevonden else '')
                   + '.' if not n.tweede_lezer_fout else '') + '</div>') if n.prijsregels_pdf else ""
    punten_html = "".join(f'<li class="p-{c}">{p}</li>' for c, p in punten)

    return f"""
<div class="oordeel" style="border-color:{kl}"><div class="licht" style="background:{kl}">{icoon}</div>
<div><div class="oordeel-kop">{kop}</div><ul class="punten">{punten_html or '<li>Alle prijzen zijn gelezen en gecontroleerd volgens de regels.</li>'}</ul>{volledig}</div></div>
<div class="sub">Vorige: <b>{e(o.bestand)}</b> ({o.datum:%d-%m-%Y}, {len(o.artikelen)} art.) → nieuw: <b>{e(n.bestand)}</b> ({n.datum:%d-%m-%Y}, {len(n.artikelen)} art.)
 · {e(n.leverancier)} · regels v{e(regels.get('versie','?'))} · {datetime.now():%d-%m-%Y %H:%M}</div>
<div class="tiles">{''.join(f'<div class="tile"><b>{v}</b><span>{e(l)}</span></div>' for v, l in tiles)}</div>
{('<h2>Toelichting</h2>' + ''.join(f'<div class="warnbox">{s}</div>' for s in detail)
   + ''.join(f'<div class="infobox">{s}</div>' for s in info)) if detail or info else ''}
{marge_sectie(marge) if marge else ''}
<h2>Gestegen ({len(stijgers)})</h2>{tabel('stijgers', KOP, [rij(m) for m in stijgers[:top]], zoek=False) if stijgers else '<p>Geen.</p>'}
<h2>Gedaald ({len(dalers)})</h2>{tabel('dalers', KOP, [rij(m) for m in dalers[:top]], zoek=False) if dalers else '<p>Geen.</p>'}
{steekproef_sectie(res, regels)}
<h2>Meer details</h2>
<details><summary>Artikelen met een opmerking ({len(vlag)})</summary>{tabel('vlag', KOP, [rij(m) for m in vlag])}</details>
<details><summary>Kleine verpakking goedkoper dan grote ({len(res.anomalieen)})</summary>
<p class="sub">Per 100 liter is een kleinere verpakking goedkoper dan een grotere van hetzelfde product. Kan een fout zijn – of een kans.</p>
{tabel('anom', ['Status', 'Product', 'Grote verpakking', 'Prijs#', 'Kleine verpakking', 'Prijs#', 'Verschil#'], anom_rijen)}</details>
<details><summary>Nieuwe artikelen ({len(res.nieuwe)})</summary>{tabel('nieuw', ['Art.nr', 'Artikel', 'Verpakking', 'Prijs#'], [art_rij(a) for a in res.nieuwe])}</details>
<details><summary>Vervallen artikelen ({len(res.vervallen)})</summary>{tabel('weg', ['Art.nr', 'Artikel', 'Verpakking', 'Laatste prijs#'], [art_rij(a) for a in res.vervallen])}</details>
<details><summary>Per productgroep</summary>{groep_tabel('cat', res.samenvatting['per_categorie'], 'Categorie')}</details>
<details><summary>Per verpakking</summary>{groep_tabel('verp', res.samenvatting['per_verpakking'], 'Verpakking')}</details>
<details><summary>Alle vergeleken artikelen ({len(res.mutaties)})</summary>{tabel('alles', KOP, [rij(m) for m in res.mutaties])}</details>
<details><summary>Hoe is dit beoordeeld? (beslislog)</summary>{tabel('log', ['Regel', 'Aantal#', 'Waarom'], log_rijen, zoek=False)}
{('<p class="sub">Productlijnen zonder categorie: ' + e(', '.join(res.onbekende_families)) + '</p>') if res.onbekende_families else ''}</details>
"""


def html_vergelijking(res, regels: dict, uit: Path, marge: dict | None = None) -> Path:
    n = res.nieuw
    uit.write_text(pagina(f"Prijscontrole {n.datum:%d-%m-%Y}", vergelijking_body(res, regels, marge)), encoding="utf-8")
    return uit


def pagina(titel: str, body: str, extra_js: str = "") -> str:
    return (f'<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(titel)}</title><style>{CSS}</style></head><body class="viz-root"><main>{body}</main><div id="tip"></div>'
            f'<script>{JS}{extra_js}</script></body></html>')


def excel_vergelijking(res, uit: Path, marge: dict | None = None) -> Path:
    wb = Workbook()
    vet = Font(bold=True)
    geel = PatternFill("solid", fgColor="FFF2CC")

    def blad(titel, kop, rijen, eerste=False):
        ws = wb.active if eerste else wb.create_sheet()
        ws.title = titel[:31]
        ws.append(kop)
        for c in ws[1]:
            c.font = vet
        for r in rijen:
            ws.append(r)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, _ in enumerate(kop, 1):
            ws.column_dimensions[get_column_letter(i)].width = 14 if i != 2 else 42
        return ws

    kop = ["Artikelnummer", "Artikel", "Verpakking", "Pagina", "Categorie", "Familie", "Oud", "Nieuw", "Δ €", "Δ %", "Klasse",
           "Vlaggen", "Toelichting", "Volume l/jr", "Impact €/jr"]
    ws = blad("Mutaties", kop, [[m.artikelnummer, m.naam, m.verpakking, m.pagina, m.categorie, m.familie, m.oud, m.nieuw, m.verschil,
                                 m.pct / 100, m.klasse, ", ".join(m.vlaggen), "; ".join(m.toelichting), m.volume, m.impact]
                                for m in sorted(res.mutaties, key=lambda m: -abs(m.pct))], eerste=True)
    for rij in ws.iter_rows(min_row=2):
        rij[9].number_format = "0.00%"
        if rij[11].value:
            for c in rij:
                c.fill = geel
    blad("Nieuw", ["Artikelnummer", "Artikel", "Verpakking", "Prijs"], [[a.artikelnummer, a.naam, a.verpakking, a.prijs] for a in res.nieuwe])
    blad("Vervallen", ["Artikelnummer", "Artikel", "Verpakking", "Laatste prijs"], [[a.artikelnummer, a.naam, a.verpakking, a.prijs] for a in res.vervallen])
    blad("Verpakkingsanomalie", ["Status", "Product", "Groot", "Prijs groot", "Klein", "Prijs klein", "Verschil %"],
         [[a["status"], a["product"], a["groot"], a["prijs_groot"], a["klein"], a["prijs_klein"], a["verschil_pct"]] for a in res.anomalieen])
    blad("Per categorie", ["Categorie", "Aantal", "Gestegen", "Gedaald", "Gelijk", "Mediaan %", "Gem %", "Min %", "Max %", "Impact"],
         [[k, s["aantal"], s["gestegen"], s["gedaald"], s["gelijk"], s["mediaan_pct"], s["gem_pct"], s["min_pct"], s["max_pct"], s["impact"]]
          for k, s in res.samenvatting["per_categorie"].items()])
    if marge:
        blad("Marge", ["Status", "Artikelnummer", "Artikel", "Verpakking", "Inkoop", "Verkoop", "Marge %", "Marge was %", "Toelichting"],
             [[r.status, r.artikelnummer, r.naam, r.verpakking, r.inkoop, r.verkoop, r.marge_pct, r.marge_oud_pct, r.toelichting]
              for r in marge["regels"]])
    blad("Beslislog", ["Regel", "Aantal", "Waarom"], [[l["regel"], l["aantal"], l["waarom"]] for l in res.beslislog])
    wb.save(uit)
    return uit
