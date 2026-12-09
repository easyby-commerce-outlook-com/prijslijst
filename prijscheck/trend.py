"""Trendanalyse op aanvraag over alle prijslijsten in een map.
Geen database: de PDF's zelf zijn de bron; een lokale cache maakt het snel."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from statistics import median

from .parser import Prijslijst
from .rapport import pagina, tabel, e, eur, pct
from .regels import categorie

KLEUREN = [f"var(--s{i})" for i in range(1, 9)]


def bereken(lijsten: list[Prijslijst], regels: dict, zoek: str | None = None) -> dict:
    lijsten = sorted(lijsten, key=lambda l: l.datum)
    data = [l.datum.isoformat() for l in lijsten]
    zoek_u = zoek.upper() if zoek else None

    # Reeks per artikel
    reeksen: dict[str, dict] = {}
    for i, l in enumerate(lijsten):
        for nr, a in l.artikelen.items():
            if zoek_u and zoek_u not in a.naam.upper() and zoek_u != nr:
                continue
            r = reeksen.setdefault(nr, {"naam": a.naam, "verpakking": a.verpakking,
                                        "categorie": categorie(a.naam, regels), "prijzen": [None] * len(lijsten)})
            r["prijzen"][i] = a.prijs
            r["naam"], r["verpakking"] = a.naam, a.verpakking   # laatste omschrijving wint

    for r in reeksen.values():
        p = [x for x in r["prijzen"] if x is not None]
        r["eerste"], r["laatste"] = p[0], p[-1]
        r["totaal_pct"] = round(100 * (p[-1] / p[0] - 1), 2)
        stappen = [100 * (b / a - 1) for a, b in zip(p, p[1:])]
        r["wijzigingen"] = sum(s != 0 for s in stappen)
        r["grootste_stap"] = round(max(stappen, key=abs), 2) if stappen else 0.0
        r["punten"] = len(p)

    # Gekoppelde index per categorie (zie regels.yaml trend.index_methode)
    # KEUZE: alleen artikelen die in BEIDE opeenvolgende lijsten staan tellen mee,
    # zodat in- en uitstroom van artikelen de index niet vertekent.
    cats = sorted({r["categorie"] for r in reeksen.values()})
    index = {c: [100.0] for c in ["Totaal"] + cats}
    for i in range(1, len(lijsten)):
        per_cat: dict[str, list[float]] = {c: [] for c in index}
        for r in reeksen.values():
            a, b = r["prijzen"][i - 1], r["prijzen"][i]
            if a and b:
                st = b / a - 1
                per_cat[r["categorie"]].append(st)
                per_cat["Totaal"].append(st)
        grens = regels["vergelijken"]["klassen"]["controleren"] / 100
        for c in index:
            st = per_cat[c]
            if regels["trend"].get("index_methode") == "mediaan":
                stap = median(st) if st else 0.0
            else:
                st = [x for x in st if abs(x) < grens]
                stap = sum(st) / len(st) if st else 0.0
            index[c].append(round(index[c][-1] * (1 + stap), 2))

    return {"data": data, "bestanden": [l.bestand for l in lijsten], "reeksen": reeksen, "index": index,
            "min_punten": regels["trend"]["min_punten"]}


GRAFIEK_JS = """
const D=JSON.parse(document.getElementById('d').textContent);const svg=document.getElementById('g'),tip=document.getElementById('tip');
const W=900,H=320,L=48,R=150,T=16,B=36;const kleuren=%s;let aan=new Set(['Totaal']);
function teken(){const ser=Object.entries(D.index).filter(([k])=>aan.has(k));const all=ser.flatMap(([,v])=>v);
let lo=Math.min(...all,100),hi=Math.max(...all,100);if(hi-lo<2){lo-=1;hi+=1}const n=D.data.length;
const x=i=>L+(n>1?i*(W-L-R)/(n-1):(W-L-R)/2),y=v=>T+(hi-v)*(H-T-B)/(hi-lo);let s='';
for(let k=0;k<=4;k++){const v=lo+k*(hi-lo)/4;s+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--grid)"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end" font-size="11" style="fill:var(--text-secondary)">${v.toFixed(1)}</text>`}
D.data.forEach((d,i)=>{if(n<=12||i%%Math.ceil(n/12)==0)s+=`<text x="${x(i)}" y="${H-12}" text-anchor="middle" font-size="11" style="fill:var(--text-secondary)">${d.split('-').reverse().join('-')}</text>`});
const labels=[];ser.forEach(([k,v])=>{const c=kleuren[Object.keys(D.index).indexOf(k)%%kleuren.length];
s+=`<polyline style="fill:none;stroke:${c}" stroke-width="2" points="${v.map((p,i)=>x(i)+','+y(p)).join(' ')}"/>`;
v.forEach((p,i)=>s+=`<circle cx="${x(i)}" cy="${y(p)}" r="4" style="fill:${c};stroke:var(--surface-1)" stroke-width="2"/>`);labels.push([y(v[n-1]),k,c])});
labels.sort((a,b)=>a[0]-b[0]);let prev=-99;labels.forEach(l=>{let yy=Math.max(l[0],prev+13);prev=yy;
s+=`<text x="${W-R+8}" y="${yy+4}" font-size="11" style="fill:var(--text-primary)">● ${l[1]}</text>`.replace('●',`<tspan style="fill:${l[2]}">●</tspan>`)});
s+=`<line id="xh" y1="${T}" y2="${H-B}" style="stroke:var(--text-secondary)" stroke-dasharray="3 3" visibility="hidden"/><rect x="${L}" y="${T}" width="${W-L-R}" height="${H-T-B}" fill="transparent" id="hit"/>`;
svg.innerHTML=s;const hit=document.getElementById('hit'),xh=document.getElementById('xh');
hit.onmousemove=ev=>{const r=svg.getBoundingClientRect(),px=(ev.clientX-r.left)*W/r.width;const i=n>1?Math.round((px-L)/((W-L-R)/(n-1))):0;
if(i<0||i>=n)return;xh.setAttribute('x1',x(i));xh.setAttribute('x2',x(i));xh.setAttribute('visibility','visible');
tip.style.display='block';tip.style.left=(ev.clientX+14)+'px';tip.style.top=(ev.clientY+10)+'px';
tip.innerHTML='<b>'+D.data[i].split('-').reverse().join('-')+'</b><br>'+ser.map(([k,v])=>k+': '+v[i].toFixed(2)).join('<br>')};
hit.onmouseleave=()=>{tip.style.display='none';xh.setAttribute('visibility','hidden')}}
document.querySelectorAll('#keuze input').forEach(cb=>cb.onchange=()=>{cb.checked?aan.add(cb.value):aan.delete(cb.value);teken()});teken();
"""


def spark(prijzen: list) -> str:
    p = [(i, v) for i, v in enumerate(prijzen) if v is not None]
    if len(p) < 2:
        return ""
    lo, hi = min(v for _, v in p), max(v for _, v in p)
    n = max(len(prijzen) - 1, 1)
    pts = " ".join(f"{2 + 96 * i / n:.1f},{(10 if hi == lo else 18 - 16 * (v - lo) / (hi - lo)):.1f}" for i, v in p)
    titel = " → ".join(eur(v) for _, v in p)
    return (f'<svg width="100" height="20" viewBox="0 0 100 20"><title>{e(titel)}</title>'
            f'<polyline points="{pts}" style="fill:none;stroke:var(--s1)" stroke-width="1.5"/></svg>')


def trend_body(t: dict, zoek: str | None = None) -> tuple[str, str]:
    n = len(t["data"])
    rs = sorted(t["reeksen"].items(), key=lambda kv: -abs(kv[1]["totaal_pct"]))
    rijen = []
    for nr, r in rs:
        prijzen = spark(r["prijzen"])
        rijen.append(f"<tr><td>{e(nr)}</td><td>{e(r['naam'])}</td><td>{e(r['verpakking'])}</td><td>{e(r['categorie'])}</td>"
                     f'<td class="n" data-v="{r["eerste"]}">{eur(r["eerste"])}</td><td class="n" data-v="{r["laatste"]}">{eur(r["laatste"])}</td>'
                     f'{pct(r["totaal_pct"])}<td class="n">{r["wijzigingen"]}</td>{pct(r["grootste_stap"])}<td class="n">{r["punten"]}/{n}</td>'
                     f"<td>{prijzen}</td></tr>")
    keuze = "".join(f'<label style="margin-right:12px"><input type="checkbox" value="{e(c)}" {"checked" if c == "Totaal" else ""}> {e(c)}</label>'
                    for c in t["index"])
    idx_rijen = "".join(f"<tr><td>{e(c)}</td>" + "".join(f'<td class="n">{v:.2f}</td>' for v in vals) + "</tr>" for c, vals in t["index"].items())
    idx_kop = "".join(f'<th class="n">{d[8:10]}-{d[5:7]}-{d[:4]}</th>' for d in t["data"])
    waarschuwing = (f'<div class="warnbox">Slechts {n} prijslijst(en) – minimaal {t["min_punten"]} nodig voor een trend. '
                    f'Zet meer PDF\'s in de map.</div>') if n < t["min_punten"] else ""
    body = f"""
<h1>Trendanalyse{(' – ' + e(zoek)) if zoek else ''}</h1>
<div class="sub">{n} prijslijsten: {t['data'][0] if n else ''} t/m {t['data'][-1] if n else ''} · {len(t['reeksen'])} artikelen · gemaakt {datetime.now():%d-%m-%Y %H:%M}</div>
{waarschuwing}
<h2>Prijsindex per categorie (basis eerste lijst = 100)</h2>
<p class="sub">Gekoppeld gemiddelde van de prijsmutaties tussen opeenvolgende lijsten (uitschieters ≥ controle-grens weggelaten); alleen artikelen die in beide lijsten staan. Vink categorieën aan.</p>
<div id="keuze">{keuze}</div>
<svg id="g" viewBox="0 0 900 320" style="width:100%;max-width:900px;height:auto" role="img" aria-label="Prijsindex per categorie"></svg>
<details><summary>Index als tabel</summary><div class="scroll"><table><thead><tr><th>Categorie</th>{idx_kop}</tr></thead><tbody>{idx_rijen}</tbody></table></div></details>
<h2>Artikelen (gesorteerd op grootste totale verandering)</h2>
{tabel('art', ['Art.nr', 'Artikel', 'Verpakking', 'Categorie', 'Eerste#', 'Laatste#', 'Totaal %#', 'Wijzigingen#', 'Grootste stap#', 'Punten#', 'Verloop'], rijen)}
<script type="application/json" id="d">{json.dumps({'data': t['data'], 'index': t['index']}).replace('</', '<\\/')}</script>
"""
    return body, GRAFIEK_JS % json.dumps(KLEUREN)


def html_trend(t: dict, uit: Path, zoek: str | None = None) -> Path:
    body, js = trend_body(t, zoek)
    uit.write_text(pagina("Trendanalyse", body, js), encoding="utf-8")
    return uit
