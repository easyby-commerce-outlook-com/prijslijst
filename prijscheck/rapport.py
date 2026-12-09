"""Uitvoer: zelfstandig HTML-rapport (werkt offline, één bestand) + Excel."""
from __future__ import annotations

import html
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

CSS = """
.viz-root{color-scheme:light;--surface-1:#fff;--surface-2:#f6f6f4;--text-primary:#191919;--text-secondary:#666;
--grid:#e4e4e0;--up:#c0392b;--down:#257de0;--warn:#f2a600;--crit:#ec4647;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647}
@media (prefers-color-scheme:dark){.viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#232323;--text-primary:#efefef;
--text-secondary:#9c9c9c;--grid:#333;--up:#eb6263;--down:#338ced;--warn:#d28e05;--crit:#eb6263;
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
details{margin:8px 0}summary{cursor:pointer;font-weight:600}.warnbox{border-left:4px solid var(--crit);background:var(--surface-2);padding:8px 12px;margin:8px 0}
.scroll{max-height:520px;overflow:auto;border:1px solid var(--grid);border-radius:6px}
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


def mut_rij(m) -> str:
    vl = "".join(f'<span class="flag {f}" title="{e("; ".join(m.toelichting))}">{f}</span>' for f in m.vlaggen)
    imp = f'<td class="n" data-v="{m.impact}">{eur(m.impact)}</td>' if m.impact is not None else '<td class="n" data-v="0">–</td>'
    return (f"<tr><td>{e(m.artikelnummer)}</td><td>{e(m.naam)}</td><td>{e(m.verpakking)}</td><td>{e(m.categorie)}</td>"
            f'<td class="n" data-v="{m.oud}">{eur(m.oud)}</td><td class="n" data-v="{m.nieuw}">{eur(m.nieuw)}</td>'
            f'<td class="n" data-v="{m.verschil}">{eur(m.verschil)}</td>{pct(m.pct)}{imp}<td>{vl}</td></tr>')


MUT_KOP = ["Art.nr", "Artikel", "Verpakking", "Categorie", "Oud#", "Nieuw#", "Δ €#", "Δ %#", "Impact/jr#", "Vlaggen"]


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


def html_vergelijking(res, regels: dict, uit: Path) -> Path:
    o, n, t = res.oud, res.nieuw, res.samenvatting["totaal"]
    gewijzigd = [m for m in res.mutaties if m.pct != 0]
    stijgers = sorted([m for m in gewijzigd if m.pct > 0], key=lambda m: -m.pct)
    dalers = sorted([m for m in gewijzigd if m.pct < 0], key=lambda m: m.pct)
    top = regels["vergelijken"]["top_n"]
    vlag = [m for m in res.mutaties if m.vlaggen]
    heeft_impact = any(m.impact is not None for m in res.mutaties)

    stop = []
    if n.ongeldige_prijs:
        stop.append("<b>Ongeldige prijs in nieuwe lijst</b> (niet meegenomen):<br>" + "<br>".join(map(e, n.ongeldige_prijs)))
    ctrl = [m for m in res.mutaties if "CONTROLEREN" in m.vlaggen]
    if ctrl:
        stop.append(f"<b>{len(ctrl)} artikel(en) met mutatie ≥ {regels['vergelijken']['klassen']['controleren']}%</b> – handmatig controleren:<br>"
                    + "<br>".join(f"{e(m.artikelnummer)} {e(m.naam)} {e(m.verpakking)}: {eur(m.oud)} → {eur(m.nieuw)} ({m.pct:+.1f}%)" for m in ctrl))
    nieuw_anom = [a for a in res.anomalieen if a["status"] == "NIEUW"]
    if nieuw_anom:
        stop.append(f"<b>{len(nieuw_anom)} nieuwe verpakkingsanomalie(ën)</b>: kleinere verpakking goedkoper dan grotere – zie onder.")
    for x in o.meldingen + n.meldingen:
        stop.append(e(x))

    tiles = [
        (len(res.mutaties), "vergeleken artikelen"),
        (t["gestegen"], "gestegen"), (t["gedaald"], "gedaald"), (t["gelijk"], "ongewijzigd"),
        (f'{t["gem_pct"]:+.2f}%', "gem. mutatie (vergeleken)"),
        (len(res.nieuwe), "nieuw in lijst"), (len(res.vervallen), "vervallen"),
        (len(vlag), "artikelen met vlag"),
    ]
    if heeft_impact:
        tiles.append((eur(t["impact"]), "impact per jaar (volumes)"))

    anom_rijen = [f'<tr><td>{e(a["status"])}</td><td>{e(a["product"])}</td><td>{e(a["groot"])}</td><td class="n">{eur(a["prijs_groot"])}</td>'
                  f'<td>{e(a["klein"])}</td><td class="n">{eur(a["prijs_klein"])}</td>{pct(a["verschil_pct"])}</tr>'
                  for a in sorted(res.anomalieen, key=lambda a: (a["status"] != "NIEUW", a["verschil_pct"]))]
    art_rij = lambda a: (f"<tr><td>{e(a.artikelnummer)}</td><td>{e(a.naam)}</td><td>{e(a.verpakking)}</td>"
                         f'<td class="n" data-v="{a.prijs}">{eur(a.prijs)}</td></tr>')
    log_rijen = [f'<tr><td>{e(l["regel"])}</td><td class="n">{l["aantal"]}</td><td>{e(l["waarom"])}</td></tr>' for l in res.beslislog]

    body = f"""
<h1>Prijslijstvergelijking – {e(n.leverancier)}</h1>
<div class="sub">{e(o.bestand)} ({o.datum:%d-%m-%Y}, {len(o.artikelen)} art.) → {e(n.bestand)} ({n.datum:%d-%m-%Y}, {len(n.artikelen)} art.)
 · regels v{e(regels.get('versie','?'))} · gemaakt {datetime.now():%d-%m-%Y %H:%M}</div>
<div class="tiles">{''.join(f'<div class="tile"><b>{v}</b><span>{e(l)}</span></div>' for v, l in tiles)}</div>
<h2>Eerst bekijken</h2>{''.join(f'<div class="warnbox">{s}</div>' for s in stop) or '<p>Geen blokkerende meldingen.</p>'}
<h2>Top stijgers</h2>{tabel('stijgers', MUT_KOP, [mut_rij(m) for m in stijgers[:top]], zoek=False) if stijgers else '<p>Geen.</p>'}
<h2>Top dalers</h2>{tabel('dalers', MUT_KOP, [mut_rij(m) for m in dalers[:top]], zoek=False) if dalers else '<p>Geen.</p>'}
<h2>Per categorie</h2>{groep_tabel('cat', res.samenvatting['per_categorie'], 'Categorie')}
<h2>Per verpakkingsgroep</h2>{groep_tabel('verp', res.samenvatting['per_verpakking'], 'Verpakking')}
<h2>Per merk</h2>{groep_tabel('merk', res.samenvatting['per_merk'], 'Merk')}
<h2>Alle artikelen met een vlag ({len(vlag)})</h2>{tabel('vlag', MUT_KOP, [mut_rij(m) for m in vlag])}
<h2>Verpakkingsanomalieën ({len(res.anomalieen)})</h2>
<p class="sub">Kleinere verpakking is per 100 l goedkoper dan een grotere verpakking van hetzelfde product. Kan een fout in de lijst zijn – of een inkoopkans.</p>
{tabel('anom', ['Status', 'Product', 'Grote verpakking', 'Prijs#', 'Kleine verpakking', 'Prijs#', 'Verschil#'], anom_rijen)}
<h2>Nieuw in assortiment ({len(res.nieuwe)})</h2>{tabel('nieuw', ['Art.nr', 'Artikel', 'Verpakking', 'Prijs#'], [art_rij(a) for a in res.nieuwe])}
<h2>Vervallen ({len(res.vervallen)})</h2>{tabel('weg', ['Art.nr', 'Artikel', 'Verpakking', 'Laatste prijs#'], [art_rij(a) for a in res.vervallen])}
<details><summary>Alle vergeleken artikelen ({len(res.mutaties)})</summary>{tabel('alles', MUT_KOP, [mut_rij(m) for m in res.mutaties])}</details>
<h2>Beslislog – welke regel besliste wat</h2>{tabel('log', ['Regel', 'Aantal#', 'Waarom'], log_rijen, zoek=False)}
{('<p class="sub">Productlijnen zonder categorie (aanvullen in regels.yaml): ' + e(', '.join(res.onbekende_families)) + '</p>') if res.onbekende_families else ''}
"""
    uit.write_text(pagina(f"Prijsvergelijking {n.datum:%d-%m-%Y}", body), encoding="utf-8")
    return uit


def pagina(titel: str, body: str, extra_js: str = "") -> str:
    return (f'<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(titel)}</title><style>{CSS}</style></head><body class="viz-root"><main>{body}</main><div id="tip"></div>'
            f'<script>{JS}{extra_js}</script></body></html>')


def excel_vergelijking(res, uit: Path) -> Path:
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

    kop = ["Artikelnummer", "Artikel", "Verpakking", "Categorie", "Familie", "Oud", "Nieuw", "Δ €", "Δ %", "Klasse",
           "Vlaggen", "Toelichting", "Volume l/jr", "Impact €/jr"]
    ws = blad("Mutaties", kop, [[m.artikelnummer, m.naam, m.verpakking, m.categorie, m.familie, m.oud, m.nieuw, m.verschil,
                                 m.pct / 100, m.klasse, ", ".join(m.vlaggen), "; ".join(m.toelichting), m.volume, m.impact]
                                for m in sorted(res.mutaties, key=lambda m: -abs(m.pct))], eerste=True)
    for rij in ws.iter_rows(min_row=2):
        rij[8].number_format = "0.00%"
        if rij[10].value:
            for c in rij:
                c.fill = geel
    blad("Nieuw", ["Artikelnummer", "Artikel", "Verpakking", "Prijs"], [[a.artikelnummer, a.naam, a.verpakking, a.prijs] for a in res.nieuwe])
    blad("Vervallen", ["Artikelnummer", "Artikel", "Verpakking", "Laatste prijs"], [[a.artikelnummer, a.naam, a.verpakking, a.prijs] for a in res.vervallen])
    blad("Verpakkingsanomalie", ["Status", "Product", "Groot", "Prijs groot", "Klein", "Prijs klein", "Verschil %"],
         [[a["status"], a["product"], a["groot"], a["prijs_groot"], a["klein"], a["prijs_klein"], a["verschil_pct"]] for a in res.anomalieen])
    blad("Per categorie", ["Categorie", "Aantal", "Gestegen", "Gedaald", "Gelijk", "Mediaan %", "Gem %", "Min %", "Max %", "Impact"],
         [[k, s["aantal"], s["gestegen"], s["gedaald"], s["gelijk"], s["mediaan_pct"], s["gem_pct"], s["min_pct"], s["max_pct"], s["impact"]]
          for k, s in res.samenvatting["per_categorie"].items()])
    blad("Beslislog", ["Regel", "Aantal", "Waarom"], [[l["regel"], l["aantal"], l["waarom"]] for l in res.beslislog])
    wb.save(uit)
    return uit
