# Prijscheck – prijslijsten controleren

Klein, lokaal programma voor het controleren van nieuwe prijslijsten (PDF).
Sleep de nieuwe PDF erin. Het programma vergelijkt hem met de vorige goedgekeurde
lijst, geeft een stoplicht met toelichting, en een mens keurt goed of af.

- **Voor gebruikers:** zie [`HANDLEIDING.md`](HANDLEIDING.md)
- **Ontwerp, keuzes en guardrails:** zie [`ONTWERP.md`](ONTWERP.md)

## Wat zit erin

| Altijd aan | Aan te zetten in *Instellingen* |
|---|---|
| Elke prijs dubbel gelezen (2 onafhankelijke PDF-lezers) + telling | **Proefperiode** (staat standaard aan) |
| Stoplicht + punten in gewone taal | **Trendanalyse** over alle goedgekeurde lijsten |
| Gestegen / gedaald, nieuw / vervallen | **Marge-alarm** (met margebestand: Excel/CSV) |
| Vlaggen: ≥15%, afwijker binnen productlijn, naam gewijzigd, vernummerd | **Impact in € per jaar** (met volumebestand) |
| Onmogelijke prijzen (bv. negatief) apart gemeld | |
| Kleine verpakking goedkoper dan grote | |
| Steekproef met paginanummers om zelf na te kijken | |
| Goedkeuren / afkeuren + opmerking + logboek (wie, wanneer) | |
| Excel-export en afdrukken | |

## Installeren bij de klant

**Aanbevolen: installatiebestand** (geen Python nodig)
1. Ga op GitHub naar **Actions → tests → Run workflow** en klik op het groene **Run workflow**.
   Er worden tests gedraaid, `Prijscheck-Setup.exe` (Windows) en `Prijscheck.app` (Mac, Apple-chip) gebouwd,
   en een downloadpagina gemaakt voor de versie in `prijscheck/__init__.py`. Verhoog die bij een nieuwe versie.
2. Installeren (altijd de nieuwste versie), één regel:
   - Windows, in PowerShell: `irm https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/installeer-windows.ps1 | iex`
     (eigen ondertekende Python + Prijscheck, geen onondertekende exe, dus geen SmartScreen-blokkade)
   - Mac, in Terminal: `curl -fsSL https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/installeer-mac.sh | bash`
   - `Prijscheck-Setup.exe` staat er ook, maar wordt op veel pc's geblokkeerd zolang hij niet ondertekend is.
3. Gegevens (prijslijsten, rapporten, instellingen, `regels.yaml`) staan in `~/Prijscheck`, los van het programma.
   Bijwerken of verwijderen raakt ze niet.

> Windows kan de eerste keer waarschuwen ("onbekende uitgever"): *Meer info → Toch uitvoeren*.
> Dat verdwijnt met een code-signing-certificaat (±€200-400 per jaar).
> Een Mac blokkeert apps uit de browser die niet bij Apple zijn aangemeld; daarom installeert de Mac via Terminal.
> Wil je dat niet: Apple-ontwikkelaarsaccount (€99/jaar) en notarisatie toevoegen aan de workflow.
> De downloadlinks werken alleen zolang de repository openbaar is.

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
python tests/test_prijscheck.py                   # tests: logica
pip install -r requirements-dev.txt && python tests/test_app.py   # tests: programma + foutscenario's
```

## Mappen bij de klant

```
Prijscheck.exe
regels.yaml                 regels (centraal beheerd)
instellingen.json           aan/uit-vinkjes van de klant
prijslijsten/               goedgekeurde PDF's (= archief, bron voor trend)
prijslijsten/huidige.txt    met welke lijst de volgende wordt vergeleken
prijslijsten/_te_controleren/  geüpload, nog niet goedgekeurd
prijslijsten/_afgekeurd/    afgekeurde lijsten (bewaard, niet gebruikt)
rapporten/                  HTML + Excel per controle, logboek.csv, fouten.log
gegevens/                   marge.xlsx / volumes.xlsx (optioneel)
```
Niets hiervan, behalve `regels.yaml`, staat in versiebeheer.
