"""Tests met verzonnen regels (geen echte prijsdata in de repository).
Draai na elke regelwijziging:  python -m pytest  (of: python tests/test_prijscheck.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prijscheck.parser import verwerk_tekst  # noqa: E402
from prijscheck.regels import laad_regels  # noqa: E402
from prijscheck.vergelijk import vergelijk  # noqa: E402

R = laad_regels(Path(__file__).resolve().parent.parent / "regels.yaml")


def lijst(regels, datum="1-11-2026", naam="Prijslijst_1-11-26.pdf"):
    kop = [(1, "Voorbeeld Oliehandel B.V."), (1, f"Prijslijst {datum}")]
    return verwerk_tekst(kop + [(1, r) for r in regels], naam, R)


def test_basis_en_duizendtallen():
    l = lijst(["1000001 TOTAL AZOLLA ZS 46 VAT 208 L € 386,00 100 liter",
               "1000002 TOTAL CARTER SG 220 CAN 20 L € 1.003,00 100 liter",
               "1000003 TOTAL LICAL EP 2 BLIK 50 KG € 6 17,80 100 liter"])
    assert l.artikelen["1000002"].prijs == 1003.0
    assert l.artikelen["1000003"].prijs == 617.80
    assert l.artikelen["1000001"].verpakking == "VAT 208 L"
    assert l.leverancier == "Voorbeeld Oliehandel B.V."


def test_laatste_verpakkingsterm_wint():
    l = lijst(["1000004 TOTAL QUARTZ 9000 5W-40 BIB BIB 20 LTR € 488,00 100 liter"])
    a = l.artikelen["1000004"]
    assert a.verpakking == "BIB 20 LTR" and a.naam.endswith("BIB")


def test_afgebroken_naam_wordt_samengevoegd():
    l = lijst(["1000005 TOTAL MULTIS COMPLEX SHD 460 FLUIDBAG BULK (800KG)", "FLUIDBAG 800 € 1.154,00 100 liter"])
    assert l.artikelen["1000005"].prijs == 1154.0


def test_prijs_op_eigen_regel_is_info_geen_melding():
    # PDF vanuit Excel: naam compleet, prijs als aparte tekstregel -> één info-regel
    l = lijst(["1000010 TOTAL EQUIVIS ZS 46 VAT 208 L", "€ 381,00 100 liter",
               "1000011 TOTAL EQUIVIS ZS 46 CAN 20 L", "€ 442,00 100 liter"])
    assert l.artikelen["1000010"].prijs == 381.0 and l.artikelen["1000011"].prijs == 442.0
    assert not any("afgebroken" in m for m in l.meldingen)
    assert len(l.meldingen) == 1 and l.meldingen[0].startswith("Info: bij 2 artikelen")


def test_negatieve_prijs_wordt_apart_gemeld():
    l = lijst(["1000001 TOTAL AZOLLA ZS 46 VAT 208 L € 386,00 100 liter"] * 1 +
              [f"10001{i:02d} TOTAL AZOLLA ZS 46 VAT 208 L € 386,00 100 liter" for i in range(99)] +
              ["1000006 TOTAL CAPRANO TDJ 15W40 BULK € -10.102,00 100 liter"])
    assert "1000006" not in l.artikelen and len(l.ongeldige_prijs) == 1


def test_onbekende_verpakking_stopt_bij_te_veel_fouten():
    try:
        lijst(["1000007 TOTAL IETS NIEUWS ZAKJE 5 KG € 100,00 100 liter"])
    except ValueError as e:
        assert "onleesbaar" in str(e)
    else:
        raise AssertionError("had moeten stoppen")


def test_datum_kop_wint_van_bestandsnaam():
    l = lijst(["1000001 TOTAL AZOLLA ZS 46 VAT 208 L € 386,00 100 liter"], datum="2-12-2026", naam="Prijslijst_1-11-26.pdf")
    assert str(l.datum) == "2026-12-02" and any("wijkt af" in m for m in l.meldingen)


def test_vergelijking_vlaggen():
    basis = [f"20000{i:02d} TOTAL AZOLLA ZS {i} VAT 208 L € 400,00 100 liter" for i in range(10)]
    oud = lijst(basis + ["3000001 TOTAL CARTER EP 220 VAT 208 L € 500,00 100 liter",
                         "3000002 TOTAL CARTER EP 220 CAN 20 L € 520,00 100 liter",
                         "4000001 TOTAL RUBIA TIR 15W40 VAT 208 L € 450,00 100 liter"])
    nieuw_r = [r.replace("400,00", "412,00") for r in basis]          # familie +3%
    nieuw_r[0] = nieuw_r[0].replace("412,00", "480,00")                 # uitschieter +20%
    nieuw = lijst(nieuw_r + ["3000001 TOTAL CARTER EP 220 VAT 208 L € 530,00 100 liter",
                             "3000002 TOTAL CARTER EP 220 CAN 20 L € 520,00 100 liter",   # klein < groot
                             "4000099 TOTAL RUBIA TIR 15W40 VAT 208 L € 455,00 100 liter"],   # vernummerd
                  datum="2-12-2026", naam="Prijslijst_2-12-26.pdf")
    res = vergelijk(oud, nieuw, R)
    m = {x.artikelnummer: x for x in res.mutaties}
    assert m["2000000"].klasse == "controleren" and "AFWIJKER" in m["2000000"].vlaggen
    assert m["2000001"].pct == 3.0 and not m["2000001"].vlaggen
    assert "VERNUMMERD" in m["4000099"].vlaggen and m["4000099"].oud_artikelnummer == "4000001"
    assert any(a["status"] == "NIEUW" for a in res.anomalieen)
    assert not res.nieuwe and not res.vervallen


def test_margebestand_en_marge_alarm(tmp=None):
    import tempfile
    from prijscheck.marge import laad_tabel, marge_check
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "marge.csv"
        f.write_text("Artikelnummer;Verkoop\n3000001;600,00\n3000002;1.100,00\n4000001;abc\n", encoding="utf-8")
        t = laad_tabel(f)
    assert t == {"3000001": 600.0, "3000002": 1100.0}
    oud = lijst(["3000001 TOTAL CARTER EP 220 VAT 208 L € 500,00 100 liter",
                 "3000002 TOTAL CARTER EP 220 CAN 20 L € 520,00 100 liter"])
    nieuw = lijst(["3000001 TOTAL CARTER EP 220 VAT 208 L € 620,00 100 liter",
                   "3000002 TOTAL CARTER EP 220 CAN 20 L € 520,00 100 liter"], datum="2-12-2026", naam="b.pdf")
    m = marge_check(vergelijk(oud, nieuw, R), t, "inkoop", 15.0)
    st = {r.artikelnummer: r.status for r in m["regels"]}
    assert st["3000001"] == "NEGATIEF"        # inkoop 620 > verkoop 600
    assert st["3000002"] == "OK"
    # Guardrail: verkoopprijs per liter i.p.v. per 100 liter -> overgeslagen, niet als 'negatief'
    m2 = marge_check(vergelijk(oud, nieuw, R), {"3000001": 6.0}, "inkoop", 15.0)
    assert not m2["regels"] and len(m2["verdacht"]) == 1


def test_stoplicht():
    from prijscheck.rapport import beoordeel
    basis = ["5000001 TOTAL AZOLLA ZS 46 VAT 208 L € 400,00 100 liter"]
    oud = lijst(basis)
    gelijk = lijst(basis, datum="2-12-2026", naam="b.pdf")
    assert beoordeel(vergelijk(oud, gelijk, R), R)[0] == "groen"
    sprong = lijst([basis[0].replace("400,00", "500,00")], datum="2-12-2026", naam="b.pdf")
    assert beoordeel(vergelijk(oud, sprong, R), R)[0] == "rood"


def test_instellingen_kapot_bestand():
    import tempfile
    from prijscheck.instellingen import laad, STANDAARD
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "i.json"
        f.write_text("{kapot", encoding="utf-8")
        assert laad(f) == STANDAARD


if __name__ == "__main__":
    for naam, f in list(globals().items()):
        if naam.startswith("test_"):
            f()
            print("OK ", naam)
