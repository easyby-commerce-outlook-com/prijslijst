# Prijscheck – prijslijsten controleren

Klein, lokaal programma voor het controleren van nieuwe prijslijsten (PDF).
Sleep de nieuwe PDF erin. Het programma vergelijkt hem met de vorige goedgekeurde
lijst, geeft een stoplicht met toelichting, en een mens keurt goed of af.

- **Voor gebruikers:** zie [`HANDLEIDING.md`](HANDLEIDING.md)
- **Ontwerp, keuzes en guardrails:** zie [`ONTWERP.md`](ONTWERP.md)

## Wat zit erin

| Altijd aan | Aan te zetten in *Instellingen* |
|---|---|
| Stoplicht + punten in gewone taal | **Trendanalyse** over alle goedgekeurde lijsten |
| Gestegen / gedaald, nieuw / vervallen | **Marge-alarm** (met margebestand: Excel/CSV) |
| Vlaggen: ≥15%, afwijker binnen productlijn, naam gewijzigd, vernummerd | **Impact in € per jaar** (met volumebestand) |
| Onmogelijke prijzen (bv. negatief) apart gemeld | |
| Kleine verpakking goedkoper dan grote | |
| Goedkeuren / afkeuren + logboek (wie, wanneer) | |
| Excel-export en afdrukken | |

## Installeren bij de klant

**Aanbevolen: losse `Prijscheck.exe`** (geen Python nodig)
1. Maak een versietag: `git tag v0.2.0 && git push --tags`. GitHub Actions bouwt `Prijscheck.exe` (tests moeten eerst slagen).
2. Zet `Prijscheck.exe` in een eigen map, bijvoorbeeld `Documenten\Prijscheck\`. Maak een snelkoppeling op het bureaublad.
3. Bij de eerste start maakt hij zelf `regels.yaml`, `prijslijsten\`, `rapporten\` en `gegevens\` aan.

> Windows kan de eerste keer waarschuwen ("onbekende uitgever"). Dat komt doordat
> de exe niet digitaal ondertekend is. Klik *Meer info → Toch uitvoeren*, of laat
> hem ondertekenen met een code-signing-certificaat (±€200-400 per jaar).

**Alternatief: met Python 3.10+.** Kopieer de map en dubbelklik `Prijscheck starten.bat`.
De eerste keer installeert hij zelf wat nodig is.

## Regels beheren (op afstand)

Alle drempels en beslissingen staan in `regels.yaml`, en die staat in deze repository.

1. Pas `regels.yaml` aan, verhoog `versie` en commit met een reden. CI draait de tests.
2. Bij de klant staat onder *Instellingen → Beheer* het adres van het centrale `regels.yaml`.
   Bij elke start haalt het programma de regels op, **test ze eerst op de huidige prijslijst**
   en gebruikt ze alleen als dat lukt. Anders blijven de lokale regels werken.
3. Codewijzigingen bereiken de klant via een nieuwe `Prijscheck.exe`.

## Voor beheerders: opdrachtregel

```bash
python -m prijscheck                              # programma starten (venster)
python -m prijscheck vergelijk oud.pdf nieuw.pdf  # rapport zonder venster
python -m prijscheck controleer nieuw.pdf         # alleen inlezen + validatie (na regelwijziging)
python -m prijscheck trend --zoek AZOLLA
python tests/test_prijscheck.py                   # tests
```

## Mappen bij de klant

```
Prijscheck.exe
regels.yaml                 regels (centraal beheerd)
instellingen.json           aan/uit-vinkjes van de klant
prijslijsten/               goedgekeurde PDF's (= archief, bron voor trend)
prijslijsten/_te_controleren/  geüpload, nog niet goedgekeurd
rapporten/                  HTML + Excel per controle, logboek.csv
gegevens/                   marge.xlsx / volumes.xlsx (optioneel)
```
Niets hiervan, behalve `regels.yaml`, staat in versiebeheer.
