"""Betrouwbaarheidstest van het programma zoals de gebruiker het gebruikt, inclusief
alles wat mis kan gaan. Draait tegen een echte (tijdelijke) Prijscheck-server met
zelfgemaakte PDF's – er zit geen klantdata in.

    pip install reportlab      (alleen nodig voor deze test)
    python tests/test_app.py
"""
import json
import shutil
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from prijscheck import app, paden  # noqa: E402

BASIS_ARTIKELEN = [(f"20000{i:02d}", f"TOTAL AZOLLA ZS {10 + i}", "VAT 208 L", 400.00 + i) for i in range(30)] + \
                  [(f"30000{i:02d}", f"TOTAL QUARTZ 7000 {i}W-40", "CAN 20 L", 450.00 + i) for i in range(30)]


def maak_pdf(pad: Path, datum: str, artikelen, extra_regels=()):
    """PDF in dezelfde opmaak als de echte prijslijst (meerdere pagina's)."""
    c = canvas.Canvas(str(pad), pagesize=A4)
    y = 800

    def kop():
        nonlocal y
        c.setFont("Helvetica-Bold", 11)
        c.drawString(220, 810, "Voorbeeld Oliehandel B.V.")
        c.drawString(250, 795, f"Prijslijst {datum}")
        c.setFont("Helvetica", 8)
        c.drawString(30, 780, "Artikelnummer Artikelnaam")
        c.drawString(320, 780, "Verpakking   Nettoprijs      Prijs per")
        y = 765

    kop()
    for nr, naam, verp, prijs in artikelen:
        if y < 60:
            c.showPage()
            kop()
        p = f"{prijs:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        c.drawString(60, y, nr)
        c.drawString(105, y, naam)
        c.drawString(320, y, verp)
        c.drawString(420, y, f"€ {p}")
        c.drawString(540, y, "100 liter")
        y -= 12
    for regel in extra_regels:
        c.drawString(60, y, regel)
        y -= 12
    c.drawString(30, 30, "* Prijzen zijn onder voorbehoud van wijzigingen")
    c.save()
    return pad


class Omgeving:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="prijscheck_test_"))
        for naam in ("REGELS", "PRIJSLIJSTEN", "WACHT", "AFGEKEURD", "HUIDIGE", "RAPPORTEN", "GEGEVENS",
                     "INSTELLINGEN", "CACHE", "LOGBOEK", "FOUTLOG"):
            oud = getattr(paden, naam)
            rel = oud.relative_to(paden.BASIS)
            setattr(paden, naam, self.dir / rel)
        paden.BASIS = self.dir
        shutil.copy(ROOT / "regels.yaml", paden.REGELS)
        paden.zorg_voor_mappen()
        app.RESULTATEN.clear()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def get(self, pad):
        with urllib.request.urlopen(self.url + pad) as r:
            return r.read().decode()

    def post(self, pad, data=b"", headers=None, token=True):
        h = {"X-Token": app.TOKEN} if token else {}
        h.update(headers or {})
        req = urllib.request.Request(self.url + pad, data=data, headers=h, method="POST")
        try:
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as ex:
            return {"status": ex.code}

    def upload(self, doel, pad: Path, naam=None):
        return self.post(f"/upload?doel={doel}", pad.read_bytes(), {"X-Bestandsnaam": naam or pad.name})

    def stop(self):
        self.server.shutdown()
        shutil.rmtree(self.dir, ignore_errors=True)


def test_volledige_flow_en_alles_wat_mis_kan_gaan():
    o = Omgeving()
    try:
        t = o.dir / "in"
        t.mkdir()
        nov = maak_pdf(t / "Prijslijst_1-11-26.pdf", "1-11-2026", BASIS_ARTIKELEN)
        dec_art = [(n, a, v, p * 1.03 if n.startswith("2") else p) for n, a, v, p in BASIS_ARTIKELEN]
        dec_art[0] = (dec_art[0][0], dec_art[0][1], dec_art[0][2], 600.00)          # +50% -> rood
        dec = maak_pdf(t / "Prijslijst_2-12-26.pdf", "2-12-2026", dec_art)

        # 0. Zonder token kan niemand iets uploaden
        assert o.post("/upload?doel=eerste", nov.read_bytes(), token=False) == {"status": 403}

        # 1. Welkom -> eerste lijst
        assert "Welkom" in o.get("/")
        assert o.upload("eerste", nov)["ok"]
        assert paden.HUIDIGE.read_text() == nov.name
        assert "Stap 2" in o.get("/")

        # 2. Geen PDF / kapotte PDF / PDF zonder prijzen -> nette melding, niets opgeslagen
        nep = t / "nep.pdf"
        nep.write_bytes(b"dit is geen pdf")
        assert "geen PDF" in o.upload("nieuw", nep)["fout"]
        kapot = t / "kapot.pdf"
        kapot.write_bytes(b"%PDF-1.4\n kapot kapot")
        r = o.upload("nieuw", kapot)
        assert not r["ok"] and not list(paden.WACHT.iterdir())
        leeg = maak_pdf(t / "brief.pdf", "3-12-2026", [])
        r = o.upload("nieuw", leeg)
        assert not r["ok"] and "niet betrouwbaar" in r["fout"]

        # 3. Zelfde lijst nog eens -> geweigerd (zelfde datum)
        r = o.upload("nieuw", nov, "kopie.pdf")
        assert not r["ok"] and "dezelfde datum" in r["fout"]

        # 4. Nieuwe lijst -> resultaat rood, met volledigheid, pagina's en steekproef
        r = o.upload("nieuw", dec)
        assert r["ok"], r
        html = o.get(r["url"])
        assert "Eerst controleren" in html
        assert "alle <b>60</b> prijzen" in html
        assert "Dubbel gelezen: <b>60</b> van 60" in html
        assert "Zelf nakijken" in html

        # 5. Herstart van het programma terwijl er een lijst wacht -> komt terug op start
        app.RESULTATEN.clear()
        assert "wacht nog een prijslijst" in o.get("/")

        # 6. Dubbelklik op goedkeuren (twee keer tegelijk) -> precies één keer goedgekeurd
        uit = []
        th = [threading.Thread(target=lambda: uit.append(o.post(f"/goedkeuren/{dec.name}",
                                                                 json.dumps({"opmerking": "AZOLLA nagevraagd", "eigen": "ja"}).encode())))
              for _ in range(2)]
        [x.start() for x in th]
        [x.join() for x in th]
        assert all(u["ok"] for u in uit)
        log = paden.LOGBOEK.read_text(encoding="utf-8-sig")
        assert log.count(";goedgekeurd;") == 1 and "AZOLLA nagevraagd" in log
        assert paden.HUIDIGE.read_text() == dec.name

        # 7. Afkeuren bewaart het bestand in _afgekeurd
        jan = maak_pdf(t / "Prijslijst_5-1-27.pdf", "5-1-2027", dec_art)
        assert o.upload("nieuw", jan)["ok"]
        assert "Geen bijzonderheden" in o.get(f"/resultaat/{jan.name}")      # niets veranderd -> groen
        assert "Proefperiode" in o.get(f"/resultaat/{jan.name}")
        assert o.post(f"/afkeuren/{jan.name}", json.dumps({"eigen": "nee", "opmerking": "test"}).encode())["ok"]
        assert len(list(paden.AFGEKEURD.iterdir())) == 1 and paden.HUIDIGE.read_text() == dec.name

        # 8. Oudere lijst -> geweigerd
        r = o.upload("nieuw", nov, "oud.pdf")
        assert not r["ok"] and "ouder" in r["fout"]

        # 9. Vorige lijst verdwenen -> NIET stilletjes met een andere lijst vergelijken
        verplaatst = paden.PRIJSLIJSTEN / dec.name
        verplaatst.rename(o.dir / "weg.pdf")
        html = o.get("/")
        assert "niet vergeleken worden" in html and "Stap 2" not in html
        (o.dir / "weg.pdf").rename(verplaatst)
        assert "Stap 2" in o.get("/")

        # 10. Beschadigd regelbestand -> programma blijft werken op meegeleverde regels, met melding
        goed = paden.REGELS.read_text(encoding="utf-8")
        paden.REGELS.write_text("inlezen: [kapot", encoding="utf-8")
        html = o.get("/")
        assert "beschadigd" in html and "Stap 2" in html
        paden.REGELS.write_text(goed, encoding="utf-8")
        assert "beschadigd" not in o.get("/")

        # 11. Onverwachte fout -> nette pagina + fouten.log, geen crash
        echte = app.p_geschiedenis
        app.p_geschiedenis = lambda: 1 / 0
        try:
            try:
                o.get("/geschiedenis")
                raise AssertionError("had een foutpagina moeten geven")
            except urllib.error.HTTPError as ex:
                assert ex.code == 500 and "Er ging iets mis" in ex.read().decode()
        finally:
            app.p_geschiedenis = echte
        assert "ZeroDivisionError" in paden.FOUTLOG.read_text(encoding="utf-8")

        # 12. Geschiedenis toont wie wat deed
        g = o.get("/geschiedenis")
        assert "goedgekeurd" in g and "afgekeurd" in g
        assert "1 van 2 controles klopten" in g and "Klopte niet" in g
    finally:
        o.stop()


def test_ontbrekende_prijsregel_wordt_gevangen():
    """Onafhankelijke telling: een prijsregel zonder artikelnummer mag niet ongezien wegvallen."""
    from prijscheck.parser import lees_pdf
    from prijscheck.regels import laad_regels
    with tempfile.TemporaryDirectory() as td:
        pdf = maak_pdf(Path(td) / "Prijslijst_1-11-26.pdf", "1-11-2026", BASIS_ARTIKELEN,
                       extra_regels=["Losse regel zonder artikelnummer € 123,45 100 liter"])
        try:
            lees_pdf(pdf, laad_regels(ROOT / "regels.yaml"))
        except ValueError as ex:
            assert "telling klopt niet" in str(ex)
        else:
            raise AssertionError("ontbrekende prijsregel niet gevangen")


def test_lezers_oneens_wordt_rood():
    """Als de twee PDF-lezers een andere prijs lezen, moet het stoplicht rood worden."""
    from prijscheck import tweede_lezer
    from prijscheck.parser import lees_pdf
    from prijscheck.rapport import beoordeel
    from prijscheck.regels import laad_regels
    from prijscheck.vergelijk import vergelijk
    r = laad_regels(ROOT / "regels.yaml")
    with tempfile.TemporaryDirectory() as td:
        oud = lees_pdf(maak_pdf(Path(td) / "a.pdf", "1-11-2026", BASIS_ARTIKELEN), r)
        echte = tweede_lezer.prijzen
        tweede_lezer.prijzen = lambda pad: {**echte(pad), "2000003": 999.99}     # lezer 2 'ziet' iets anders
        try:
            nieuw = lees_pdf(maak_pdf(Path(td) / "b.pdf", "2-12-2026", BASIS_ARTIKELEN), r)
        finally:
            tweede_lezer.prijzen = echte
        assert len(nieuw.tweede_lezer_verschil) == 1
        kleur, punten = beoordeel(vergelijk(oud, nieuw, r), r)
        assert kleur == "rood" and any("twee PDF-lezers" in p for _, p in punten)


if __name__ == "__main__":
    for naam, f in list(globals().items()):
        if naam.startswith("test_"):
            f()
            print("OK ", naam)
