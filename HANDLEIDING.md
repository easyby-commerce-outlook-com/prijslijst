# Handleiding Prijscheck

*Voor de medewerker die prijslijsten controleert. Leestijd: 3 minuten.*

## Installeren (eenmalig)

**Windows**
1. Klik op Start, typ **PowerShell** en druk op Enter. Er opent een blauw of zwart venster.
2. Plak deze regel (rechtermuisknop = plakken) en druk op Enter:

   `irm https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/installeer-windows.ps1 | iex`

3. Wacht 1 à 2 minuten tot er **Klaar** staat. Prijscheck opent vanzelf en staat daarna op je bureaublad.

   Er verschijnen geen veiligheidswaarschuwingen: er wordt alleen ondertekende software gebruikt.

**Mac** (met Apple-chip: M1 of nieuwer)
1. Open *Terminal* (Spotlight: ⌘ + spatie, typ *Terminal*, Enter).
2. Plak deze regel en druk op Enter:

   `curl -fsSL https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/installeer-mac.sh | bash`

3. Prijscheck wordt gedownload, in *Apps* gezet en geopend. Daarna start je hem gewoon vanuit *Apps* of Launchpad.

**Doorsturen naar een collega?** Stuur de link, niet het bestand: mailprogramma's weigeren programmabestanden.

**Waar staan mijn gegevens?** In de map **Prijscheck** in je thuismap
(Windows: *C:\Users\jouwnaam\Prijscheck*). Maak die map deel van je back-up.

**Nieuwe versie?** Doe hetzelfde als bij het installeren. Je prijslijsten, rapporten en instellingen blijven staan.

## Starten

Dubbelklik op **Prijscheck**. Het programma opent in je
internetbrowser. Er gaat niets over internet: alles blijft op deze computer.

## Een nieuwe prijslijst controleren

**1. Prijslijst opslaan.** De nieuwe prijslijst komt per mail binnen. Sla de PDF op,
bijvoorbeeld in *Downloads*.

**2. Slepen.** Sleep de PDF in het grote vak *"Sleep de nieuwe prijslijst hierheen"*.
Of klik op **Kies bestand…** en zoek hem op.

**3. Bekijken.** Na een paar seconden zie je het resultaat met een stoplicht:

| | Betekenis | Wat doe je? |
|---|---|---|
| 🟢 **Geen bijzonderheden** | Alles gelezen, niets opvallends | Goedkeuren |
| 🟠 **Punten om naar te kijken** | Bijvoorbeeld een nieuw artikel of een gewijzigde naam | Even doorlezen, dan goedkeuren |
| 🔴 **Eerst controleren** | Bijvoorbeeld een prijs die 15% of meer verandert, of een onmogelijke prijs | Navragen bij de leverancier. Pas goedkeuren als het klopt |

Onder het stoplicht staat in gewone taal wat er gevonden is. Daaronder staan de
prijzen die gestegen of gedaald zijn. Onder **Meer details** vind je alle lijsten.

**Zelf nakijken.** In het resultaat staat een *steekproef* van 5 regels met paginanummer.
Zoek ze op in de PDF en kijk of de prijs klopt. Elke prijs is al door twee
verschillende leesprogramma's gelezen; zo zie je het ook met eigen ogen.

**4. Goedkeuren of afkeuren.**
- **✓ Goedkeuren**: de nieuwe lijst wordt de vergelijkingslijst voor de volgende keer.
- **✕ Afkeuren**: er verandert niets. Vraag de leverancier om een gecorrigeerde lijst. Het bestand wordt apart bewaard.
- In het **opmerkingveld** schrijf je kort wat je gedaan hebt, bijvoorbeeld *"Prijsstijging vat nagevraagd, leverancier stuurt nieuwe lijst"*.
- **Proefperiode**: de eerste keren vraagt het programma of het resultaat klopte met je eigen controle. Vul dat eerlijk in: zo zien we samen of het programma te vertrouwen is.

**⬇ Excel** en **🖨 Afdrukken** gebruik je als je het resultaat wilt bewaren of doorsturen.

## Goed om te weten

- **Niets gaat automatisch.** Een lijst wordt pas de nieuwe vergelijkingslijst als jij op *Goedkeuren* klikt.
- **Foutmelding "kon niet betrouwbaar gelezen worden"?** Dan is de opmaak van de PDF waarschijnlijk veranderd. Het programma gokt dan niet maar stopt. Neem contact op met de beheerder.
- **"Dezelfde datum" of "ouder"?** Je hebt waarschijnlijk de verkeerde of een al gecontroleerde lijst gekozen.
- **Geschiedenis** laat zien wie wanneer wat gecontroleerd en goedgekeurd heeft.
- **Instellingen**: hier kun je extra functies aanzetten (trend, marge-alarm, impact in euro's). Die staan standaard uit.
- **Afsluiten**: klik rechtsboven op *Afsluiten*, of sluit gewoon de browser (na 3 minuten stopt het programma vanzelf).

## De eerste keer

Het programma vraagt eenmalig om de **huidige** prijslijst (de lijst die nu geldt).
Daarna vergelijk je elke nieuwe lijst daarmee.
