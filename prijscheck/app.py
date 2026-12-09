"""Prijscheck-venster: een klein programma dat in de browser opent.

Draait alleen op deze pc (127.0.0.1); er gaat niets over internet.
Gebruikt alleen de standaardbibliotheek van Python, dus niets extra te installeren.

Werkwijze voor de gebruiker:
  1. Vorige (goedgekeurde) prijslijst staat al in het programma.
  2. Nieuwe PDF in het vak slepen of via 'Kies bestand'.
  3. Resultaat bekijken (stoplicht + toelichting).
  4. Goedkeuren (wordt de nieuwe 'vorige' lijst) of afkeuren.
"""
from __future__ import annotations

import csv
import getpass
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, unquote

from . import __version__, paden
from .instellingen import laad as laad_inst, bewaar as bewaar_inst
from .marge import laad_tabel, marge_check
from .parser import lees_met_cache
from .rapport import CSS, JS, vergelijking_body, html_vergelijking, excel_vergelijking, beoordeel, e
from .regels import laad_regels
from .trend import bereken, trend_body
from .vergelijk import vergelijk

POORT = 8765
TOKEN = secrets.token_urlsafe(16)
MAX_MB = 50
STATUS = {"regels": "", "laatste_ping": time.time()}
RESULTATEN: dict[str, dict] = {}       # bestandsnaam in WACHT -> analyse
SLOT = threading.RLock()   # één actie tegelijk (dubbelklik, twee tabbladen)

APP_CSS = """
header{display:flex;align-items:center;gap:20px;padding:12px 24px;border-bottom:1px solid var(--grid);background:var(--surface-2)}
header .logo{font-weight:800;font-size:18px}header nav{display:flex;gap:6px;flex:1}
header a,header button{color:var(--text-primary);text-decoration:none;padding:7px 12px;border-radius:6px;font:inherit;border:0;background:none;cursor:pointer}
header a.actief{background:var(--surface-1);font-weight:600}header a:hover,header button:hover{background:var(--surface-1)}
.kaart{border:1px solid var(--grid);border-radius:12px;padding:18px 22px;margin:16px 0}
.stap{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--text-secondary);font-weight:700}
.kaart h3{margin:4px 0 8px;font-size:18px}
.vak{border:3px dashed var(--grid);border-radius:14px;padding:44px 20px;text-align:center;transition:.15s;cursor:pointer}
.vak .icoon{font-size:40px}.vak.compact{padding:14px 16px}.vak.compact .icoon{display:none}.vak.compact .groot{font-size:16px;margin:2px 0}
.vak.compact div[style]{margin-top:8px!important}.blok{margin:4px 0 18px 26px}.verborgen{display:none}
.vak.over{border-color:var(--s1);background:var(--surface-2)}.vak .groot{font-size:20px;font-weight:700;margin:8px 0}
.knop{display:inline-block;padding:11px 20px;border-radius:8px;border:1px solid var(--grid);background:var(--surface-1);color:var(--text-primary);
font:inherit;font-weight:600;cursor:pointer;text-decoration:none;margin:4px 6px 4px 0}
.knop:disabled{opacity:.5;cursor:wait}.knop:hover{background:var(--surface-2)}.knop.groen{background:var(--ok);border-color:var(--ok);color:#fff}
.knop.rood{background:var(--surface-1);border-color:var(--crit);color:var(--crit)}.knop.blauw{background:var(--s1);border-color:var(--s1);color:#fff}
.melding{padding:12px 16px;border-radius:8px;margin:12px 0;border-left:5px solid var(--ok);background:var(--surface-2)}
.melding.fout{border-color:var(--crit)}.melding.let{border-color:var(--warn)}
.actiebalk{position:sticky;top:0;z-index:5;background:var(--surface-1);border-bottom:1px solid var(--grid);padding:10px 0;margin-bottom:8px}
.bezig{display:none;margin-top:14px}.spin{display:inline-block;width:18px;height:18px;border:3px solid var(--grid);border-top-color:var(--s1);
border-radius:50%;animation:d 0.8s linear infinite;vertical-align:middle;margin-right:8px}@keyframes d{to{transform:rotate(360deg)}}
.inst label{display:block;margin:10px 0}.inst .uitleg{color:var(--text-secondary);font-size:13px;margin:-6px 0 10px 26px}
.inst input[type=checkbox]{width:18px;height:18px;vertical-align:-3px;margin-right:8px}
.inst input[type=number],.inst input[type=text]{padding:6px 8px;border:1px solid var(--grid);border-radius:6px;background:var(--surface-1);color:var(--text-primary)}
footer{color:var(--text-secondary);font-size:12px;padding:24px;text-align:center}
.klein{font-size:13px;color:var(--text-secondary)}
"""

APP_JS = """
const TOKEN=%s;
function post(url,body,headers){return fetch(url,{method:'POST',body:body,headers:Object.assign({'X-Token':TOKEN},headers||{})})}
setInterval(()=>post('/ping'),20000);
function uploadVak(vak,doel){
  const inp=vak.querySelector('input[type=file]'),bezig=document.getElementById('bezig-'+doel);
  const stuur=async f=>{if(!f)return;
    if(!f.name.toLowerCase().match(doel==='marge'||doel==='volumes'?/\\.(xlsx|csv)$/:/\\.pdf$/)){alert('Dit bestandstype wordt niet ondersteund: '+f.name);return}
    if(bezig)bezig.style.display='block';
    let d;try{const r=await post('/upload?doel='+doel,f,{'X-Bestandsnaam':encodeURIComponent(f.name)});d=await r.json()}
    catch(err){d={ok:false,fout:'Geen verbinding met Prijscheck. Is het programma afgesloten? Start het opnieuw.'}}
    if(d.ok){location.href=d.url}else{if(bezig)bezig.style.display='none';toonFout(d.fout)}};
  vak.onclick=()=>inp.click();inp.onchange=()=>stuur(inp.files[0]);
  vak.ondragover=ev=>{ev.preventDefault();vak.classList.add('over')};vak.ondragleave=()=>vak.classList.remove('over');
  vak.ondrop=ev=>{ev.preventDefault();vak.classList.remove('over');stuur(ev.dataTransfer.files[0])};
}
function toonFout(t){const m=document.getElementById('fout');m.innerHTML=t;m.style.display='block';m.scrollIntoView({behavior:'smooth'})}
document.querySelectorAll('.vak').forEach(v=>uploadVak(v,v.dataset.doel));
async function actie(url,vraag){
  const pr=document.getElementById('proef'),keuze=document.querySelector('input[name=eigen]:checked');
  if(pr&&!keuze){alert('Proefperiode: geef eerst aan of het resultaat klopte met je eigen controle.');pr.scrollIntoView();return}
  if(vraag&&!confirm(vraag))return;
  const knoppen=document.querySelectorAll('.actiebalk button,.knop');knoppen.forEach(k=>k.disabled=true);   // geen dubbelklik
  const o=document.getElementById('opm');
  try{const r=await post(url,JSON.stringify({opmerking:o?o.value:'',eigen:keuze?keuze.value:''}),{'Content-Type':'application/json'});const d=await r.json();
    if(d.ok){location.href=d.url;return}toonFout(d.fout)}catch(err){toonFout('Geen verbinding met Prijscheck. Is het programma afgesloten? Start het opnieuw.')}
  knoppen.forEach(k=>k.disabled=false)}
async function stoppen(){if(!confirm('Prijscheck afsluiten?'))return;await post('/stop');
  document.body.innerHTML='<main><h1>Prijscheck is afgesloten</h1><p>Je kunt dit tabblad sluiten.</p></main>'}
"""


# ----------------------------------------------------------------- helpers
class ReferentieFout(ValueError):
    """De vorige (goedgekeurde) prijslijst is er niet of niet leesbaar: dan NIET stilletjes
    met een andere lijst vergelijken, maar stoppen en het zeggen."""


def fout_log(ex: BaseException) -> None:
    import traceback
    try:
        with open(paden.FOUTLOG, "a", encoding="utf-8") as f:
            f.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} · versie {__version__}\n")
            f.write("".join(traceback.format_exception(type(ex), ex, ex.__traceback__)))
    except OSError:
        pass


def regels() -> dict:
    """Regels laden. Beschadigd bestand -> meegeleverde regels (en dat melden)."""
    try:
        r = laad_regels(paden.REGELS)
        STATUS.pop("regels_fout", None)
        return r
    except Exception as ex:
        STATUS["regels_fout"] = str(ex)
        reserve = paden.MEEGELEVERD / "regels.yaml"
        if reserve.resolve() != paden.REGELS.resolve():
            return laad_regels(reserve)
        raise


def pdfs_in(map_: Path) -> list[Path]:
    return sorted(p for p in map_.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")


def goedgekeurde_lijsten() -> tuple[list, list[str]]:
    """Alle goedgekeurde lijsten (voor trend/geschiedenis) + welke niet leesbaar zijn."""
    r = regels()
    uit, fouten = [], []
    for p in pdfs_in(paden.PRIJSLIJSTEN):
        try:
            uit.append(lees_met_cache(p, r, paden.CACHE))
        except ValueError as ex:
            fouten.append(f"{p.name}: {str(ex).splitlines()[0]}")
    return sorted(uit, key=lambda l: l.datum), fouten


def zet_huidige(naam: str) -> None:
    tmp = paden.HUIDIGE.with_suffix(".tmp")
    tmp.write_text(naam, encoding="utf-8")
    tmp.replace(paden.HUIDIGE)


def huidige():
    """De lijst waarmee vergeleken wordt staat expliciet in huidige.txt (niet 'de nieuwste die toevallig leesbaar is')."""
    if paden.HUIDIGE.exists():
        naam = paden.HUIDIGE.read_text(encoding="utf-8").strip()
        pad = paden.PRIJSLIJSTEN / naam
        if not pad.exists():
            raise ReferentieFout(f"De vorige prijslijst ({naam}) is niet meer te vinden in de map 'prijslijsten'.")
        try:
            return lees_met_cache(pad, regels(), paden.CACHE)
        except ValueError as ex:
            raise ReferentieFout(f"De vorige prijslijst ({naam}) kan niet meer betrouwbaar gelezen worden: "
                                 f"{str(ex).splitlines()[0]}")
    lijsten, _ = goedgekeurde_lijsten()           # eenmalig: oudere installatie zonder huidige.txt
    if not lijsten:
        return None
    zet_huidige(lijsten[-1].bestand)
    log("vorige lijst vastgelegd", lijsten[-1].bestand)
    return lijsten[-1]


def wachtend() -> list[Path]:
    return pdfs_in(paden.WACHT)


EIGEN = {"ja": "klopte", "nee": "klopte NIET", "niet": "niet zelf gecontroleerd"}


def log(actie: str, bestand: str, oordeel: str = "", opmerking: str = "", eigen: str = "") -> None:
    nieuw = not paden.LOGBOEK.exists()
    with open(paden.LOGBOEK, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        if nieuw:
            w.writerow(["datum_tijd", "gebruiker", "actie", "bestand", "stoplicht", "opmerking", "eigen_controle"])
        try:
            gebruiker = getpass.getuser()
        except Exception:
            gebruiker = "?"
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), gebruiker, actie, bestand, oordeel, opmerking, EIGEN.get(eigen, "")])


def logboek(n=8) -> list[list[str]]:
    if not paden.LOGBOEK.exists():
        return []
    with open(paden.LOGBOEK, encoding="utf-8-sig") as f:
        rijen = list(csv.reader(f, delimiter=";"))[1:]
    return rijen[-n:][::-1]


def veilige_naam(naam: str) -> str:
    naam = Path(unquote(naam)).name
    naam = re.sub(r"[^\w.\- ]", "_", naam).strip() or "prijslijst.pdf"
    return naam


def datum_nl(d) -> str:
    return d.strftime("%d-%m-%Y")


def analyseer(naam: str) -> dict:
    """Vergelijk een wachtende lijst met de huidige goedgekeurde lijst. Resultaat in geheugen."""
    with SLOT:
        if naam in RESULTATEN:
            return RESULTATEN[naam]
        r = regels()
        inst = laad_inst(paden.INSTELLINGEN)
        pad = paden.WACHT / naam
        nieuw = lees_met_cache(pad, r, paden.CACHE)
        oud = huidige()
        if oud is None:
            raise ValueError("Er is nog geen vorige prijslijst.")
        # Guardrails op volgorde
        if nieuw.datum == oud.datum:
            raise ValueError(f"Deze prijslijst heeft dezelfde datum ({datum_nl(nieuw.datum)}) als de huidige. "
                             "Is hij al eerder gecontroleerd?")
        if nieuw.datum < oud.datum:
            raise ValueError(f"Deze prijslijst ({datum_nl(nieuw.datum)}) is ouder dan de huidige ({datum_nl(oud.datum)}). "
                             "Controleer of je het goede bestand hebt gekozen.")
        volumes = laad_tabel(paden.gegevensbestand("volumes")) if inst["volume"] else {}
        res = vergelijk(oud, nieuw, r, volumes)
        marge = None
        if inst["marge"] and paden.gegevensbestand("marge"):
            marge = marge_check(res, laad_tabel(paden.gegevensbestand("marge")), inst["lijst_is"],
                                float(inst["min_marge_pct"]), r.get("marge", {}).get("daling_pp", 2.0))
        stam = f"controle_{oud.datum:%Y-%m-%d}_{nieuw.datum:%Y-%m-%d}"
        html_vergelijking(res, r, paden.RAPPORTEN / f"{stam}.html", marge)
        excel_vergelijking(res, paden.RAPPORTEN / f"{stam}.xlsx", marge)
        kleur, _ = beoordeel(res, r, marge)
        RESULTATEN[naam] = {"res": res, "marge": marge, "stam": stam, "kleur": kleur, "regels": r,
                            "marge_mist": inst["marge"] and not paden.gegevensbestand("marge")}
        return RESULTATEN[naam]


# ----------------------------------------------------------------- pagina's
def pagina(titel: str, inhoud: str, actief: str = "", extra_js: str = "") -> bytes:
    inst = laad_inst(paden.INSTELLINGEN)
    nav = [("/", "Controleren", "start")]
    if inst["trend"]:
        nav.append(("/trend", "Trend", "trend"))
    nav += [("/geschiedenis", "Geschiedenis", "gesch"), ("/instellingen", "Instellingen", "inst")]
    links = "".join(f'<a href="{u}" class="{"actief" if k == actief else ""}">{t}</a>' for u, t, k in nav)
    return (f'<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(titel)} – Prijscheck</title><style>{CSS}{APP_CSS}</style></head><body class="viz-root">'
            f'<header class="geenprint"><span class="logo">Prijscheck</span><nav>{links}</nav><button onclick="stoppen()">Afsluiten</button></header>'
            f'<main><div id="fout" class="melding fout" style="display:none"></div>{inhoud}</main>'
            f'<footer class="geenprint">Prijscheck {__version__} · regels v{e(regelversie())} {e(STATUS["regels"])} · draait alleen op deze computer</footer>'
            f'<div id="tip"></div><script>{JS}{APP_JS % json.dumps(TOKEN)}{extra_js}</script></body></html>').encode("utf-8")


def proef_vraag() -> str:
    return ('<div id="proef" style="margin:8px 0 2px"><b>Proefperiode:</b> klopte dit resultaat met je eigen controle? '
            + "".join(f'<label style="margin-left:12px;white-space:nowrap"><input type="radio" name="eigen" value="{k}"> {t}</label>'
                      for k, t in (("ja", "Ja"), ("nee", "Nee"), ("niet", "Niet zelf gecontroleerd")))
            + '</div>')


def regelversie() -> str:
    try:
        return str(regels().get("versie", "?"))
    except Exception:
        return "? (regels niet leesbaar)"


def foutpagina(ex) -> bytes:
    return pagina("Fout", f'<div class="melding fout"><b>Er ging iets mis.</b><br>{e(ex)}<br><br>Er is niets goedgekeurd of veranderd. '
                          'De details zijn opgeslagen in <i>rapporten/fouten.log</i>; stuur dat bestand naar de beheerder.</div>'
                          '<a class="knop" href="/">Terug naar start</a>')


def vak(doel: str, tekst: str, sub: str, accept: str = ".pdf", compact: bool = False) -> str:
    return (f'<div class="vak{" compact" if compact else ""}" data-doel="{doel}"><div class="icoon">📄</div><div class="groot">{tekst}</div>'
            f'<div class="klein">{sub}</div><div style="margin-top:14px"><span class="knop blauw">Kies bestand…</span></div>'
            f'<input type="file" accept="{accept}" hidden></div>'
            f'<div class="bezig" id="bezig-{doel}"><span class="spin"></span>Bezig met lezen en controleren…</div>')


def p_start(q: dict) -> bytes:
    melding = ""
    if "goedgekeurd" in q:
        melding = (f'<div class="melding">✓ <b>{e(q["goedgekeurd"][0])}</b> is goedgekeurd. '
                   'Dit is nu de vorige prijslijst voor de volgende controle.</div>')
    elif "afgekeurd" in q:
        melding = f'<div class="melding let">{e(q["afgekeurd"][0])} is afgekeurd en niet opgeslagen.</div>'
    elif "eerste" in q:
        melding = f'<div class="melding">✓ <b>{e(q["eerste"][0])}</b> is opgeslagen als vorige prijslijst.</div>'

    waarschuwing = ""
    regelversie()                                  # eerst regels laden, dan pas status bekijken
    if STATUS.get("regels_fout"):
        waarschuwing = ('<div class="melding fout">Het regelbestand is beschadigd; de meegeleverde regels worden gebruikt. '
                        'Neem contact op met de beheerder.</div>')
    try:
        h = huidige()
    except ReferentieFout as ex:
        return pagina("Start", f"""{waarschuwing}<h1>Prijslijst controleren</h1>
<div class="melding fout"><b>Er kan nu niet vergeleken worden.</b><br>{e(ex)}<br><br>
Het programma vergelijkt bewust niet met een andere lijst. Neem contact op met de beheerder.</div>""", "start")
    melding = waarschuwing + melding
    if h is None:
        return pagina("Start", f"""{melding}
<h1>Welkom bij Prijscheck</h1>
<div class="kaart"><div class="stap">Eenmalig</div><h3>Zet eerst de huidige prijslijst in het programma</h3>
<p>Dit is de prijslijst die nu geldt. Volgende keer vergelijk je een nieuwe lijst hiermee.</p>
{vak('eerste', 'Sleep de huidige prijslijst (PDF) hierheen', 'of klik om een bestand te kiezen')}</div>""", "start")

    wacht = ""
    for p in wachtend():
        wacht += (f'<div class="melding let">Er wacht nog een prijslijst op beoordeling: <b>{e(p.name)}</b> '
                  f'<a class="knop" href="/resultaat/{e(p.name)}">Bekijken</a></div>')
    return pagina("Start", f"""{melding}{wacht}
<h1>Prijslijst controleren</h1>
<div class="kaart"><div class="stap">Stap 1 · Vorige prijslijst</div>
<h3>✓ {e(h.bestand)}</h3><div class="klein">Datum {datum_nl(h.datum)} · {len(h.artikelen)} artikelen · {e(h.leverancier)}</div></div>
<div class="kaart"><div class="stap">Stap 2 · Nieuwe prijslijst</div>
{vak('nieuw', 'Sleep de nieuwe prijslijst (PDF) hierheen', 'of klik om een bestand te kiezen, bijvoorbeeld uit Downloads')}</div>
<div class="kaart" style="opacity:.6"><div class="stap">Stap 3 · Bekijken en goedkeuren</div>
<p class="klein" style="margin:4px 0 0">Na het slepen zie je direct het resultaat. Pas als jij op <b>Goedkeuren</b> klikt, wordt de nieuwe lijst de vorige lijst.</p></div>
""", "start")


def p_resultaat(naam: str) -> bytes:
    if not (paden.WACHT / naam).exists():
        return pagina("Niet gevonden", '<h1>Deze prijslijst staat niet (meer) klaar</h1><a class="knop" href="/">Terug</a>')
    try:
        a = analyseer(naam)
    except ValueError as ex:
        return pagina("Fout", f'<div class="melding fout">{e(ex)}</div>'
                              f'<button class="knop rood" onclick="actie(\'/afkeuren/{e(naam)}\')">Bestand verwijderen</button>'
                              f'<a class="knop" href="/">Terug</a>')
    vraag = ("Er zijn RODE punten. Heb je die gecontroleerd en wil je de lijst toch goedkeuren?"
             if a["kleur"] == "rood" else "Prijslijst goedkeuren? Hij wordt dan de vorige lijst voor de volgende controle.")
    marge_mist = ('<div class="melding let">Marge-alarm staat aan, maar er is nog geen margebestand. '
                  'Voeg het toe via <a href="/instellingen">Instellingen</a>.</div>') if a["marge_mist"] else ""
    balk = (f'<div class="actiebalk geenprint"><span class="stap">Stap 3 · Bekijken en goedkeuren</span><br>'
            f'<button class="knop groen" onclick="actie(\'/goedkeuren/{e(naam)}\',{e(json.dumps(vraag))})">✓ Goedkeuren</button>'
            f'<button class="knop rood" onclick="actie(\'/afkeuren/{e(naam)}\',\'Prijslijst afkeuren? Er verandert niets aan de vorige lijst. Het bestand wordt apart bewaard als afgekeurd.\')">✕ Afkeuren</button>'
            f'<a class="knop" href="/bestand/{a["stam"]}.xlsx">⬇ Excel</a>'
            f'<button class="knop" onclick="window.print()">🖨 Afdrukken</button><br>'
            + (proef_vraag() if laad_inst(paden.INSTELLINGEN)["proefperiode"] else "") +
            '<input id="opm" type="text" maxlength="500" placeholder="Opmerking (optioneel), bijv. \'CAPRANO nagevraagd bij leverancier\'" '
            'style="width:100%;max-width:640px;padding:8px 10px;margin-top:6px;border:1px solid var(--grid);border-radius:6px;'
            'background:var(--surface-1);color:var(--text-primary)"></div>'
            )
    return pagina("Resultaat", balk + marge_mist + vergelijking_body(a["res"], a["regels"], a["marge"]), "start")


def p_instellingen(q: dict) -> bytes:
    i = laad_inst(paden.INSTELLINGEN)
    ck = lambda k: "checked" if i[k] else ""
    mb, vb = paden.gegevensbestand("marge"), paden.gegevensbestand("volumes")
    opgeslagen = '<div class="melding">✓ Instellingen opgeslagen.</div>' if "ok" in q else ""
    return pagina("Instellingen", f"""{opgeslagen}
<h1>Instellingen</h1>
<form class="inst" id="f"><div class="kaart"><div class="stap">Extra functies</div>
<label><input type="checkbox" name="proefperiode" {ck('proefperiode')}>Proefperiode</label>
<div class="uitleg">Bij goedkeuren/afkeuren vragen of het resultaat klopte met je eigen controle. De score staat bij <b>Geschiedenis</b>.</div>
<label><input type="checkbox" name="trend" {ck('trend')}>Trendanalyse</label>
<div class="uitleg">Toont de knop <b>Trend</b>: prijsontwikkeling over alle goedgekeurde prijslijsten.</div>
<label><input type="checkbox" name="marge" {ck('marge')} onchange="wissel(this,'b-marge')">Marge-alarm</label>
<div class="uitleg">Bij elke controle: artikelen met een te lage of negatieve marge.</div>
<div class="blok {'' if i['marge'] else 'verborgen'}" id="b-marge">
<p>De PDF-prijslijst bevat onze
<select name="lijst_is"><option value="inkoop" {'selected' if i['lijst_is'] == 'inkoop' else ''}>inkoopprijzen (margebestand = verkoopprijzen)</option>
<option value="verkoop" {'selected' if i['lijst_is'] == 'verkoop' else ''}>verkoopprijzen (margebestand = inkoopprijzen)</option></select>
· minimale marge <input type="number" name="min_marge_pct" value="{i['min_marge_pct']}" min="0" max="90" step="0.5" style="width:70px">%</p>
<p class="klein"><b>Margebestand:</b> {'✓ ' + e(mb.name) + ' aanwezig' if mb else 'nog niet aanwezig'} · Excel of CSV,
kolom A = artikelnummer, kolom B = prijs per 100 liter (de andere kant dan de PDF).</p>
{vak('marge', 'Sleep het margebestand hierheen' if not mb else 'Ander margebestand? Sleep het hierheen', 'Excel (.xlsx) of CSV', '.xlsx,.csv', True)}</div>
<label><input type="checkbox" name="volume" {ck('volume')} onchange="wissel(this,'b-volume')">Impact in euro's per jaar</label>
<div class="uitleg">Rekent de prijswijziging om naar € per jaar op basis van jullie volumes.</div>
<div class="blok {'' if i['volume'] else 'verborgen'}" id="b-volume">
<p class="klein"><b>Volumebestand:</b> {'✓ ' + e(vb.name) + ' aanwezig' if vb else 'nog niet aanwezig'} · Excel of CSV,
kolom A = artikelnummer, kolom B = liters per jaar.</p>
{vak('volumes', 'Sleep het volumebestand hierheen' if not vb else 'Ander volumebestand? Sleep het hierheen', 'Excel (.xlsx) of CSV', '.xlsx,.csv', True)}</div>
<button type="button" class="knop groen" onclick="opslaan()">Opslaan</button></div>
<details class="kaart"><summary class="stap">Beheer (alleen op aanwijzing van de beheerder)</summary>
<label>Adres centrale regels <input type="text" name="regels_url" value="{e(i['regels_url'])}" style="width:100%" placeholder="https://…/regels.yaml"></label>
<div class="uitleg" style="margin-left:0">Bij het opstarten worden de regels hier opgehaald en eerst getest. Lukt dat niet, dan blijven de huidige regels gewoon werken.</div>
<button type="button" class="knop" onclick="opslaan()">Opslaan</button>
<a class="knop" href="/map">Open map met bestanden</a></details></form>""", "inst", """
function wissel(cb,id){document.getElementById(id).classList.toggle('verborgen',!cb.checked)}
async function opslaan(){const f=document.getElementById('f'),d={};
f.querySelectorAll('input,select').forEach(x=>{if(!x.name)return;d[x.name]=x.type==='checkbox'?x.checked:x.value});
const r=await post('/instellingen',JSON.stringify(d),{'Content-Type':'application/json'});const j=await r.json();
if(j.ok)location.href='/instellingen?ok=1';else toonFout(j.fout)}""")


def p_geschiedenis() -> bytes:
    lijsten, onleesbaar = goedgekeurde_lijsten()
    l_rijen = "".join(f"<tr><td>{datum_nl(l.datum)}</td><td>{e(l.bestand)}</td><td class='n'>{len(l.artikelen)}</td></tr>"
                      for l in reversed(lijsten))
    alles = logboek(10000)
    beslist = [r for r in alles if len(r) > 6 and r[6]]
    klopte = sum(r[6] == EIGEN["ja"] for r in beslist)
    niet = [r for r in beslist if r[6] == EIGEN["nee"]]
    proef = (f'<div class="kaart"><div class="stap">Proefperiode</div><h3>{klopte} van {len(beslist)} controles klopten met de eigen controle</h3>'
             + ("".join(f'<div class="melding fout">Klopte niet: {e(r[0])} · {e(r[3])} · {e(r[5])}</div>' for r in niet))
             + '<p class="klein">Telt alleen goedgekeurde/afgekeurde lijsten waarbij dit is ingevuld. '
               'Uitzetten kan bij Instellingen zodra er genoeg vertrouwen is.</p></div>') if beslist else ""
    g_rijen = "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for r in logboek(50))
    rapporten = sorted(paden.RAPPORTEN.glob("controle_*.html"), reverse=True)[:30]
    r_rijen = "".join(f'<tr><td><a href="/bestand/{e(p.name)}" target="_blank">{e(p.stem)}</a></td>'
                      f'<td><a href="/bestand/{e(p.stem)}.xlsx">Excel</a></td></tr>' for p in rapporten)
    return pagina("Geschiedenis", f"""<h1>Geschiedenis</h1>{proef}
<div class="kaart"><div class="stap">Wie deed wat</div><table><thead><tr><th>Wanneer</th><th>Gebruiker</th><th>Actie</th><th>Bestand</th>
<th>Stoplicht</th><th>Opmerking</th><th>Eigen controle</th></tr></thead><tbody>{g_rijen or '<tr><td colspan=7>Nog niets.</td></tr>'}</tbody></table></div>
<div class="kaart"><div class="stap">Goedgekeurde prijslijsten</div><table><thead><tr><th>Datum</th><th>Bestand</th><th class="n">Artikelen</th></tr></thead>
<tbody>{l_rijen}</tbody></table>{''.join(f'<div class="melding fout">Niet leesbaar: {e(x)}</div>' for x in onleesbaar)}</div>
<div class="kaart"><div class="stap">Eerdere controles</div><table><tbody>{r_rijen or '<tr><td>Nog geen.</td></tr>'}</tbody></table></div>""", "gesch")


def p_trend(q: dict) -> bytes:
    if not laad_inst(paden.INSTELLINGEN)["trend"]:
        return pagina("Trend", '<h1>Trendanalyse staat uit</h1><p>Zet hem aan via <a href="/instellingen">Instellingen</a>.</p>')
    zoek = (q.get("zoek") or [""])[0].strip() or None
    lijsten, _ = goedgekeurde_lijsten()
    if len(lijsten) < 2:
        return pagina("Trend", f'<h1>Trendanalyse</h1><div class="melding let">Er zijn pas {len(lijsten)} goedgekeurde prijslijst(en). '
                               'Na de volgende goedkeuring is er een trend te zien.</div>', "trend")
    body, js = trend_body(bereken(lijsten, regels(), zoek), zoek)
    form = (f'<form class="geenprint" style="margin:8px 0"><input type="search" name="zoek" value="{e(zoek or "")}" '
            f'placeholder="Artikelnummer of naam, bijv. AZOLLA"> <button class="knop">Zoeken</button></form>')
    return pagina("Trend", form + body, "trend", js)


# ----------------------------------------------------------------- acties
def upload(doel: str, naam: str, data: bytes) -> dict:
    with SLOT:
        return _upload(doel, veilige_naam(naam), data)


def _upload(doel: str, naam: str, data: bytes) -> dict:
    if len(data) > MAX_MB * 1024 * 1024:
        return {"ok": False, "fout": f"Bestand is groter dan {MAX_MB} MB."}
    if doel in ("marge", "volumes"):
        ext = Path(naam).suffix.lower()
        if ext not in (".xlsx", ".csv"):
            return {"ok": False, "fout": "Gebruik een Excel- (.xlsx) of CSV-bestand."}
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / f"test{ext}"
            tmp.write_bytes(data)
            try:
                n = len(laad_tabel(tmp))
            except Exception as ex:
                return {"ok": False, "fout": f"Bestand kon niet gelezen worden: {e(ex)}"}
            if n == 0:
                return {"ok": False, "fout": "Geen regels gevonden met een artikelnummer in kolom A en een getal in kolom B."}
            for oud in paden.GEGEVENS.glob(f"{doel}.*"):
                oud.unlink()
            shutil.copy(tmp, paden.GEGEVENS / f"{doel}{ext}")
        inst = laad_inst(paden.INSTELLINGEN)          # bestand toegevoegd = functie aan
        inst["marge" if doel == "marge" else "volume"] = True
        bewaar_inst(paden.INSTELLINGEN, inst)
        with SLOT:
            RESULTATEN.clear()
        log(f"{doel}bestand vervangen", naam, opmerking=f"{n} regels")
        return {"ok": True, "url": "/instellingen?ok=1"}

    if not data.startswith(b"%PDF"):
        return {"ok": False, "fout": "Dit is geen PDF-bestand."}
    if doel == "eerste":
        if huidige() is not None:
            return {"ok": False, "fout": "Er is al een vorige prijslijst."}
        doelpad = paden.PRIJSLIJSTEN / naam
    else:
        for p in wachtend():            # maar één lijst tegelijk in behandeling
            log("vervangen door nieuwe upload", p.name)
            p.unlink()
        with SLOT:
            RESULTATEN.clear()
        doelpad = paden.WACHT / naam
    doelpad.write_bytes(data)
    try:
        l = lees_met_cache(doelpad, regels(), paden.CACHE)
    except Exception as ex:                # wat er ook misgaat: bestand niet laten staan
        if not isinstance(ex, ValueError):
            fout_log(ex)
        doelpad.unlink(missing_ok=True)
        log("niet leesbaar", naam, opmerking=str(ex).splitlines()[0])
        return {"ok": False, "fout": "<b>Deze PDF kon niet betrouwbaar gelezen worden.</b><br>" + e(str(ex)).replace("\n", "<br>")
                + "<br><br>Neem contact op met de beheerder; mogelijk is de opmaak van de prijslijst veranderd."}
    if doel == "eerste":
        zet_huidige(naam)
        log("eerste prijslijst", naam, opmerking=f"{len(l.artikelen)} artikelen")
        return {"ok": True, "url": f"/?eerste={naam}"}
    try:
        a = analyseer(naam)
    except ValueError as ex:
        doelpad.unlink(missing_ok=True)
        with SLOT:
            RESULTATEN.pop(naam, None)
        return {"ok": False, "fout": e(ex)}
    log("gecontroleerd", naam, a["kleur"])
    return {"ok": True, "url": f"/resultaat/{naam}"}


def goedkeuren(naam: str, opmerking: str = "", eigen: str = "") -> dict:
    with SLOT:
        pad = paden.WACHT / naam
        if not pad.exists():
            return {"ok": True, "url": "/"}          # al afgehandeld (dubbelklik): gewoon terug naar start
        a = analyseer(naam)
        doel = paden.PRIJSLIJSTEN / naam
        if doel.exists():
            doel = paden.PRIJSLIJSTEN / f"{pad.stem}_{datetime.now():%Y%m%d%H%M%S}{pad.suffix}"
        shutil.move(str(pad), doel)
        zet_huidige(doel.name)
        log("goedgekeurd", doel.name, a["kleur"], opmerking, eigen)
        RESULTATEN.clear()
        return {"ok": True, "url": f"/?goedgekeurd={doel.name}"}


def afkeuren(naam: str, opmerking: str = "", eigen: str = "") -> dict:
    """Afgekeurd = niet gebruikt, maar wel bewaard (niets gaat verloren)."""
    with SLOT:
        pad = paden.WACHT / naam
        if not pad.exists():
            return {"ok": True, "url": "/"}
        shutil.move(str(pad), paden.AFGEKEURD / f"{datetime.now():%Y%m%d_%H%M%S}_{naam}")
        kleur = RESULTATEN.pop(naam, {}).get("kleur", "")
        log("afgekeurd", naam, kleur, opmerking, eigen)
        return {"ok": True, "url": f"/?afgekeurd={naam}"}


def open_map(pad: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(pad)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(pad)])
    else:
        subprocess.Popen(["xdg-open", str(pad)])


# ----------------------------------------------------------------- server
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):          # geen ruis in het venster
        pass

    def stuur(self, inhoud: bytes, type_="text/html; charset=utf-8", code=200, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(inhoud)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(inhoud)

    def json(self, d: dict):
        self.stuur(json.dumps(d).encode(), "application/json")

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        pad = unquote(u.path)
        try:
            if pad == "/":
                return self.stuur(p_start(q))
            if pad == "/wie":
                return self.stuur(b"prijscheck", "text/plain")
            if pad.startswith("/resultaat/"):
                return self.stuur(p_resultaat(veilige_naam(pad[len("/resultaat/"):])))
            if pad == "/instellingen":
                return self.stuur(p_instellingen(q))
            if pad == "/geschiedenis":
                return self.stuur(p_geschiedenis())
            if pad == "/trend":
                return self.stuur(p_trend(q))
            if pad == "/map":
                open_map(paden.BASIS)
                self.send_response(303)
                self.send_header("Location", "/instellingen")
                return self.end_headers()
            if pad.startswith("/bestand/"):
                f = paden.RAPPORTEN / veilige_naam(pad[len("/bestand/"):])
                if f.exists() and f.suffix in (".html", ".xlsx"):
                    t = "text/html; charset=utf-8" if f.suffix == ".html" else \
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    ex = {} if f.suffix == ".html" else {"Content-Disposition": f'attachment; filename="{f.name}"'}
                    return self.stuur(f.read_bytes(), t, extra=ex)
            self.stuur(pagina("Niet gevonden", "<h1>Pagina niet gevonden</h1>"), code=404)
        except Exception as ex:                     # nooit een kale foutpagina
            fout_log(ex)
            self.stuur(foutpagina(ex), code=500)

    def do_POST(self):
        # Alleen verzoeken vanuit onze eigen pagina (token) – andere websites kunnen niets doen
        if self.headers.get("X-Token") != TOKEN:
            return self.stuur(b"geen toegang", "text/plain", 403)
        u = urlparse(self.path)
        q = parse_qs(u.query)
        pad = unquote(u.path)
        lengte = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(lengte) if lengte else b""
        STATUS["laatste_ping"] = time.time()
        try:
            if pad == "/ping":
                return self.json({"ok": True})
            if pad == "/stop":
                self.json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if pad == "/upload":
                doel = (q.get("doel") or ["nieuw"])[0]
                if doel not in ("eerste", "nieuw", "marge", "volumes"):
                    return self.json({"ok": False, "fout": "Onbekend doel"})
                return self.json(upload(doel, self.headers.get("X-Bestandsnaam", "prijslijst.pdf"), data))
            if pad.startswith("/goedkeuren/") or pad.startswith("/afkeuren/"):
                try:
                    d = json.loads(data or b"{}")
                except ValueError:
                    d = {}
                opm, eigen = str(d.get("opmerking", ""))[:500], str(d.get("eigen", ""))
                if pad.startswith("/goedkeuren/"):
                    return self.json(goedkeuren(veilige_naam(pad[len("/goedkeuren/"):]), opm, eigen))
                return self.json(afkeuren(veilige_naam(pad[len("/afkeuren/"):]), opm, eigen))
            if pad == "/instellingen":
                d = json.loads(data or b"{}")
                i = laad_inst(paden.INSTELLINGEN)
                for k in ("proefperiode", "trend", "marge", "volume"):
                    i[k] = bool(d.get(k))
                i["lijst_is"] = "verkoop" if d.get("lijst_is") == "verkoop" else "inkoop"
                try:
                    i["min_marge_pct"] = max(0.0, min(90.0, float(str(d.get("min_marge_pct", 15)).replace(",", "."))))
                except ValueError:
                    return self.json({"ok": False, "fout": "Minimale marge moet een getal zijn."})
                url = str(d.get("regels_url", "")).strip()
                if url and not url.startswith("https://"):
                    return self.json({"ok": False, "fout": "Adres centrale regels moet met https:// beginnen."})
                i["regels_url"] = url
                bewaar_inst(paden.INSTELLINGEN, i)
                with SLOT:
                    RESULTATEN.clear()
                return self.json({"ok": True})
            self.json({"ok": False, "fout": "Onbekende actie"})
        except Exception as ex:
            fout_log(ex)
            self.json({"ok": False, "fout": f"Er ging iets mis: {e(ex)}<br>De details zijn opgeslagen in rapporten/fouten.log. "
                                            "Er is niets goedgekeurd of veranderd."})


def regels_bijwerken() -> None:
    """Centrale regels ophalen (optioneel). Guardrails: alleen https, moet laden als geldige
    regels én de huidige prijslijst nog foutloos kunnen lezen. Anders blijven de oude regels."""
    url = laad_inst(paden.INSTELLINGEN)["regels_url"]
    if not url:
        return
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            tekst = r.read(512 * 1024).decode("utf-8")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "regels.yaml"
            tmp.write_text(tekst, encoding="utf-8")
            nieuw = laad_regels(tmp)
            if nieuw.get("versie") == regels().get("versie"):
                STATUS["regels"] = "(actueel)"
                return
            h = huidige()
            if h is not None:                     # zelftest op de huidige lijst
                from .parser import lees_pdf
                lees_pdf(paden.PRIJSLIJSTEN / h.bestand, nieuw)
            shutil.copy(paden.REGELS, paden.BASIS / "regels.vorige.yaml")
            shutil.copy(tmp, paden.REGELS)
        STATUS["regels"] = f"(bijgewerkt naar v{nieuw.get('versie')})"
        log("regels bijgewerkt", url, opmerking=f"v{nieuw.get('versie')}")
    except Exception as ex:
        STATUS["regels"] = "(centrale regels niet bereikbaar of afgekeurd – lokale regels gebruikt)"
        log("regels niet bijgewerkt", url, opmerking=str(ex)[:200])


def waakhond(server, max_stil=180):
    """Sluit af als de browser al een paar minuten weg is (geen losse processen laten hangen)."""
    while True:
        time.sleep(15)
        if time.time() - STATUS["laatste_ping"] > max_stil:
            server.shutdown()
            return


def start(openen: bool = True, poort: int = POORT) -> None:
    paden.zorg_voor_mappen()
    # Draait hij al? Dan alleen de browser openen (dubbel dubbelklikken is geen probleem).
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{poort}/wie", timeout=1) as r:
            if r.read() == b"prijscheck":
                if openen:
                    webbrowser.open(f"http://127.0.0.1:{poort}/")
                print("Prijscheck draait al; browser geopend.")
                return
    except Exception:
        pass
    try:
        server = ThreadingHTTPServer(("127.0.0.1", poort), Handler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)   # poort bezet door iets anders
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    regels_bijwerken()
    STATUS["laatste_ping"] = time.time() + 60                     # eerste minuut: browser laten opstarten
    threading.Thread(target=waakhond, args=(server,), daemon=True).start()
    print(f"Prijscheck draait op {url}\nDit venster mag geminimaliseerd blijven. Sluiten = programma stoppen.")
    if openen:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
