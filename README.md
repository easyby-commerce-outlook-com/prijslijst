# Prijscheck – prijslijsten beoordelen

Klein, lokaal programma dat PDF-prijslijsten inleest, controleert en vergelijkt.
Geen server, geen database, geen internet nodig. Alleen code en **regels** staan
in versiebeheer; prijslijsten en rapporten blijven op je eigen pc.

## Wat doet het?

| Functie | Uitleg |
|---|---|
| **Stijgers / dalers** | Top-N op %, met oud/nieuw/Δ€/Δ% |
| **Samenvatting** | Per categorie, verpakkingsgroep (bulk / vat / can / klein) en merk |
| **Nieuw / vervallen** | Artikelen die erbij komen of verdwijnen |
| **Vlaggen** | `CONTROLEREN` (≥15%), `AFWIJKER` (beweegt anders dan productfamilie), `OMSCHRIJVING` (naam/verpakking gewijzigd), `VERNUMMERD` |
| **Verpakkingsanomalie** | Kleinere verpakking goedkoper per 100 l dan grotere: fout in de lijst of inkoopkans |
| **Bronfouten** | Onmogelijke prijzen (bv. negatief) worden apart gemeld en niet meegenomen |
| **Impact** *(optioneel)* | Met `volumes.csv` zie je de €-impact per jaar |
| **Trend op aanvraag** | Index per categorie + verloop per artikel over alle PDF's in de map |
| **Beslislog** | Per regel: hoeveel artikelen hij raakte en waarom |
| **Excel-export** | Alle tabbladen, filterbaar |

## Installatie (eenmalig)

1. Installeer **Python 3.10+** ([python.org](https://www.python.org/downloads/), vink *Add to PATH* aan).
2. Download of kloon deze map.
3. Dubbelklik **`Vergelijk.bat`**. De eerste keer installeert hij zelf wat nodig is (±15 MB).

Zonder Python? Laat via GitHub een losse `prijscheck.exe` bouwen (zie `ONTWERP.md` §4).

## Gebruik

1. Zet de PDF's in de map **`prijslijsten/`**. Bestandsnaam maakt niet uit: de datum komt uit de PDF zelf.
2. Dubbelklik:
   - **`Vergelijk.bat`**: vergelijkt de twee nieuwste lijsten en opent het rapport in de browser
   - **`Trend.bat`**: trend over alle lijsten (optioneel zoeken op naam of artikelnummer)
   - **`Bijwerken.bat`**: haalt nieuwe regels/code op en draait de tests
3. Rapporten (HTML + Excel) komen in **`rapporten/`**.

Opdrachtregel:

```bash
python -m prijscheck                                   # twee nieuwste vergelijken
python -m prijscheck vergelijk oud.pdf nieuw.pdf       # twee specifieke
python -m prijscheck trend --zoek AZOLLA               # trend voor één productlijn
python -m prijscheck controleer nieuwe_lijst.pdf       # alleen inlezen + validatie
```

### Optioneel: volumes

`volumes.csv` naast het programma (staat **niet** in git):

```
artikelnummer;liters_per_jaar
1110477;12000
1300766;85000
```

## Regels aanpassen

Alles wat een beslissing is, staat in **`regels.yaml`**: drempels, verpakkingen,
categorieën, familie-definitie, indexmethode. Werkwijze:

1. Pas `regels.yaml` aan en verhoog `versie`.
2. Draai `python tests/test_prijscheck.py`.
3. Commit met een korte reden (*"drempel controleren 15→10%: inkoop wil eerder signaal"*).

Elk rapport toont de regelversie waarmee het gemaakt is.

## Mappen

```
prijscheck/        code (parser, vergelijk, trend, rapport)
regels.yaml        ALLE regels en drempels  ← hier pas je dingen aan
tests/             tests met verzonnen data
prijslijsten/      jouw PDF's              (niet in git)
rapporten/         uitvoer                 (niet in git)
.cache/            snel-geheugen per PDF   (niet in git, mag weg)
```
