# Ontwerp & keuzes – Prijscheck

## 1. Uitgangspunten

1. **Script beslist, mens beoordeelt.** Elke beslissing is een regel in `regels.yaml`, deterministisch en herhaalbaar. Dezelfde PDF's met dezelfde regels geven altijd hetzelfde rapport.
2. **Niets verdwijnt stilletjes.** Een regel die niet gelezen kan worden, wordt gemeld. Bij te veel fouten stopt het programma in plaats van een half rapport te maken.
3. **Licht en lokaal.** 3 pakketten (`pypdfium2`, `PyYAML`, `openpyxl`), geen server en geen database. Het rapport is één HTML-bestand dat offline werkt.
4. **Versiebeheer voor regels, niet voor data.** Prijslijsten en rapporten staan in `.gitignore`.

## 2. Opbouw

```
PDF ──► parser ──► validatie ──► vergelijk ──► vlaggen ──► rapport (HTML + Excel)
           │            │              │            │
           └────────────┴── regels.yaml ┴────────────┘
                                  │
PDF's in map ──► (cache) ──► trend ──► index per categorie + verloop per artikel
```

| Module | Taak |
|---|---|
| `parser.py` | PDF → tekstregels → artikelen + meldingen |
| `regels.py` | regels laden/valideren, categorie, familie, productsleutel |
| `vergelijk.py` | koppelen, klassen, vlaggen, anomalieën, samenvattingen, beslislog |
| `trend.py` | reeksen per artikel, gekoppelde index per categorie |
| `rapport.py` | HTML-rapport + Excel |

## 3. Waar welke keuze wordt gemaakt, en waarom

### Inlezen (`parser.py`, `regels.yaml → inlezen`)

| Keuze | Waarom |
|---|---|
| **pypdfium2** als PDF-lezer (in plaats van pdfplumber) | Bij jullie decemberlijst gooide pdfplumber een afgebroken regel door elkaar (`BULK (800FKLGU)IDBAG`). pypdfium2 las hem goed en is lichter. |
| Artikelregel = begint met 6-8 cijfers | Kopteksten en voetteksten vallen zo vanzelf af. |
| Verpakking via **vaste woordenlijst**, laatste treffer vóór het € wint | Kolomposities verschuiven per pagina en de spaties zijn onbetrouwbaar (`10W50 DS 12X1 L`). Namen kunnen een verpakkingswoord bevatten (`… 5W-40 BIB  BIB 20 LTR`), daarom wint de laatste treffer. |
| Onbekende verpakking → **niet raden, melden** | In de test stopte het programma op `BIB` (bag-in-box): 15 regels onleesbaar. Dat is bedoeld: één regel toegevoegd aan `regels.yaml` en het werkt. |
| Max. 1% onleesbaar, anders **stoppen** | Als de leverancier de lay-out wijzigt, wil je een foutmelding en geen rapport met gaten. |
| Prijs buiten €1–€10.000 → **"ongeldige prijs"**, apart gemeld | Echte vondst: `1310114 TOTAL CAPRANO TDJ 15W40 BULK € -10.102,00` in de lijst van 2-12. Dat is een bronfout en geen leesfout, dus hij krijgt een eigen melding. |
| Afgebroken naam over 2 regels → samenvoegen | Alleen als de vorige regel nog geen € had en de volgende wel. Elke samenvoeging wordt gemeld. |
| Datum uit **PDF-kop**, bestandsnaam als controle | Bestandsnamen zijn mensenwerk (`Prijslijst__2-12-26`). Bij een verschil wint de kop en volgt een melding. |
| Twee PDF's met dezelfde datum → stop | Dubbel opgeslagen of verkeerde versie. |

### Vergelijken (`vergelijk.py`, `regels.yaml → vergelijken`)

| Keuze | Waarom |
|---|---|
| Koppelen op **artikelnummer** | De enige unieke sleutel. Namen wijzigen soms (nov→dec: `QUARTZ 9000 5W-40` → `QUARTZ EV3R 5W-40` onder hetzelfde nummer). |
| Naam of verpakking gewijzigd → vlag `OMSCHRIJVING` | Het kan een productwissel zijn (andere spec onder hetzelfde nummer), en dat is commercieel relevant. |
| **Vernummering**: vervallen + nieuw met identieke naam én verpakking → koppelen | Alleen bij precies één kandidaat. Bij twijfel wordt er niet gekoppeld. |
| Klassen `licht / normaal / sterk / controleren` (2 / 5 / 15%) | Vaste grenzen, dus voorspelbaar. Het script zegt niet dat iets "fout" is, alleen dat het buiten de bandbreedte valt. |
| `AFWIJKER`: ≥ 3 procentpunt afwijking van de **mediaan van de productfamilie** (≥ 4 artikelen) | Een leverancier verhoogt meestal per productlijn. Een artikel dat anders beweegt is óf een fout óf een bewuste herpositionering. Familie = merk + productlijn (`TOTAL AZOLLA`). |
| Andere prijseenheid → niet vergelijken | Je vergelijkt geen prijs per 100 liter met een prijs per stuk. |
| **Verpakkingsanomalie**: kleinere verpakking > 0,5% goedkoper per 100 l dan grotere | De verwachting is bulk < vat < can < doos. Afwijkingen zijn fouten of inkoopkansen. Status `NIEUW` of `bestond al`, zodat je alleen nieuwe gevallen hoeft te bekijken. |
| Productsleutel normaliseert `10W-40` = `10W40` en negeert verpakkingswoorden in de naam | Anders worden varianten van hetzelfde product niet als één product herkend. |
| Categorie via trefwoorden, eerste match wint, anders `Overig` + melding | Een nieuwe productlijn komt in het rapport en kan dan in `regels.yaml` worden toegevoegd. Het script verzint geen categorie. |

### Trend (`trend.py`, `regels.yaml → trend`)

| Keuze | Waarom |
|---|---|
| Geen database: de PDF's in de map zijn de bron, met een lokale cache per PDF | Voldoet aan "geen database in versiebeheer". Een PDF wordt maar één keer gelezen. De cache mag altijd weg. |
| Index = **gekoppeld gemiddelde zonder uitschieters** (≥ controleren-grens) | Eerst met mediaan geprobeerd. Maar per maand wijzigt vaak maar een fractie van de prijzen (nov→dec: 4 van 800), dan is de mediaan altijd 0 en blijft de index plat. Uitschieters eruit, zodat één prijsfout de index niet verstoort. Instelbaar. |
| Alleen artikelen die in beide opeenvolgende lijsten staan | Nieuwe en vervallen artikelen vertekenen de index anders. |

## 4. Versiebeheer op afstand – mogelijkheden

| Optie | Hoe | Voor wie | Advies |
|---|---|---|---|
| **A. GitHub/GitLab private repo + `Bijwerken.bat`** | Code en regels in een repo. Medewerkers doen *Bijwerken* (`git pull`). CI draait bij elke wijziging de tests. | 1-10 gebruikers, iemand die af en toe een regel aanpast | ✅ **Aanbevolen.** Gratis, volledige historie ("wie wijzigde de drempel, wanneer, waarom"), wijzigingen via web-editor mogelijk. |
| B. Repo + losse `.exe` (GitHub Actions) | Bij een versietag bouwt GitHub `prijscheck.exe`. Gebruikers hoeven geen Python te hebben; `regels.yaml` staat naast de exe. | Gebruikers zonder Python | Goed als vervolgstap. Staat al klaar in `.github/workflows/ci.yml`. |
| C. Regels centraal ophalen bij opstarten | Programma downloadt bij start `regels.yaml` van een vaste URL (repo/SharePoint). | Als iedereen altijd exact dezelfde regels moet hebben | Kan later. Nadeel: afhankelijk van internet, en het moet terugvallen op de lokale kopie. |
| D. OneDrive/SharePoint-map met versiegeschiedenis | Map synchroniseren, versiegeschiedenis van Microsoft 365 gebruiken. | Geen technische kennis aanwezig | Werkt, maar zonder tests, zonder reden per wijziging en met risico op sync-conflicten. |

**Advies:** begin met A (private GitHub-repo). Wie regels wijzigt doet dat via
een pull request, CI draait de tests, en na de merge doet iedereen *Bijwerken*.

## 5. AI: waar wel en niet?

**De kern heeft geen AI nodig.** Een prijslijst lezen, vergelijken en vlaggen
gaat beter met vaste regels: exact, uitlegbaar, gratis en reproduceerbaar.
Een AI die prijzen leest kan getallen verzinnen, en dat mag hier niet.

AI is wel zinvol als **adviseur aan de rand**, met de regels als controle:

| Toepassing | Hoe, met guardrail | Waarde |
|---|---|---|
| **Categorie voorstellen** voor nieuwe productlijnen (`Overig`) | AI stelt de regel voor `regels.yaml` voor, een mens keurt goed via een pull request | Klein, wel handig |
| **Lay-out-wijziging leverancier** | Als de parser stopt, laat AI een nieuwe regex of verpakkingslijst voorstellen. Daarna moet dezelfde validatie (≥ 99% gelezen, controle op aantal) slagen. | Middel |
| **Andere leveranciers / Excel / scans** | AI extraheert naar hetzelfde schema. Daarna dezelfde validatie, en steekproef-vergelijking tegen de PDF. | Groot als jullie meerdere leveranciers hebben |
| **Toelichting schrijven** | AI krijgt de *uitkomst* (vlaggen en samenvatting) en schrijft een management-samenvatting of klantbrief ("per 1-1 stijgt Rubia met 3%"). Getallen komen uit het script, niet uit AI. | Groot voor sales |
| **Marktcontext** | Brent / base-oil-index / EUR-USD naast de index leggen: loopt de leverancier voor of achter op de markt? | Groot voor inkooponderhandeling |

Een AI-beslissing komt dus nooit direct in een prijs terecht. AI stelt voor,
het script valideert, een mens keurt goed.

## 6. Workflow: verder kijken? Ja, daar zit de echte winst

Het programma lost de *analyse* op. De tijdwinst zit in wat ervoor en erna gebeurt:

1. **Binnenkomst:** prijslijst komt per e-mail binnen. Een Power Automate-regel (Outlook/M365) of Outlook-regel slaat de bijlage automatisch op in `prijslijsten/`.
2. **Draaien:** Windows Taakplanner start dagelijks `python -m prijscheck --niet-openen`. Is er een nieuwe lijst, dan komt er een rapport.
3. **Signaleren:** rapport naar Teams-kanaal of mail naar inkoop. Bij `CONTROLEREN` of `ongeldige prijs`: eerst navragen bij de leverancier.
4. **Doorvertalen naar verkoop:** met `volumes.csv` (export uit ERP) zie je de €-impact. Logische vervolgstap: **eigen verkoopprijzen naast de inkoopprijzen** → marge-alarm per artikel en een lijst "verkoopprijzen aan te passen per datum X".
5. **Klantcommunicatie:** welke klanten kopen artikelen die stijgen? Dat vraagt een koppeling met de orderhistorie, en daar komt AI-tekstgeneratie voor klantbrieven in beeld.
6. **Onderhandeling:** de trend en de anomalieën (bijvoorbeeld een can die goedkoper is dan een vat) als onderbouwing in het leveranciersgesprek.

**Open vragen om de volgende stap te bepalen:**

- Is Van Gelder jullie **leverancier** (inkooplijst) of is dit jullie **eigen verkooplijst**? Dat bepaalt of de marge-check of de klantimpact het eerst komt.
- Zijn er meer leveranciers, met andere formats?
- Welk ERP of boekhoudpakket? Daar komen volumes en verkoopprijzen vandaan.

## 7. Bevindingen in de aangeleverde lijsten (1-11 → 2-12-2026)

- 800 artikelen vergeleken: **3 gestegen, 1 gedaald**, 796 gelijk. 122 nieuw (vooral ELF-assortiment), 1 vervallen.
- ⚠ `1215706 TOTAL CAPRANO TDK 15W40 VAT 208 L`: €501 → €767 (**+53%**), terwijl de 20 L-can €539 kost. Waarschijnlijk een fout.
- ⚠ `1187009 TOTAL ESTAR XHT 68 CAN 20 L`: +15,9%.
- ◆ `1215721 TOTAL CARTER SH 100 CAN 20 L`: −10,2% terwijl de rest van Carter gelijk bleef.
- ⚠ `1310114 TOTAL CAPRANO TDJ 15W40 BULK`: prijs **€ −10.102,00** (bronfout).
- 4× `QUARTZ 9000 5W-40` hernoemd naar `QUARTZ EV3R 5W-40` onder hetzelfde artikelnummer.
- 53 verpakkingsanomalieën, waarvan 16 nieuw.
