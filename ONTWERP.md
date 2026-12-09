# Ontwerp & keuzes – Prijscheck

## 1. Uitgangspunten

1. **Script beslist, mens beoordeelt.** Elke beslissing is een regel in `regels.yaml`, deterministisch en herhaalbaar. Dezelfde PDF's met dezelfde regels geven altijd hetzelfde rapport.
2. **Niets verdwijnt stilletjes.** Een regel die niet gelezen kan worden, wordt gemeld. Bij te veel fouten stopt het programma in plaats van een half rapport te maken.
3. **Licht en lokaal.** 3 pakketten (`pypdfium2`, `PyYAML`, `openpyxl`), geen server en geen database. Het rapport is één HTML-bestand dat offline werkt.
4. **Versiebeheer voor regels, niet voor data.** Prijslijsten en rapporten staan in `.gitignore`.
5. **De mens keurt goed.** Het script beoordeelt (stoplicht), maar een lijst wordt pas de nieuwe vergelijkingslijst na *Goedkeuren*. Dit is bewust een kleine stap vanaf het huidige handmatige controleren, geen sprong naar volledig automatisch.
6. **Simpel voor de gebruiker.** Eén scherm, slepen, stoplicht, twee knoppen. Alles wat technisch is (regels, drempels) zit achter de schermen bij de beheerder.

## 2. Opbouw

### Gebruikersflow (app)

```
 mail met PDF ──► opslaan ──► [Prijscheck-venster]
                                 │ 1. vorige goedgekeurde lijst (staat er al)
                                 │ 2. nieuwe PDF slepen / kiezen
                                 ▼
                         inlezen + validatie ──✕──► duidelijke foutmelding, niets opgeslagen
                                 │
                         vergelijken + vlaggen (+ marge / impact als aangezet)
                                 ▼
                       STOPLICHT + punten in gewone taal + details
                                 │
                 ┌───────────────┴───────────────┐
            ✓ Goedkeuren                    ✕ Afkeuren
     lijst → prijslijsten/ (archief)     bestand weg, niets verandert
     = nieuwe vergelijkingslijst
                 └──────── logboek.csv (wie, wanneer, stoplicht) ────────┘
```

Techniek van het venster: een mini-webserver uit de standaardbibliotheek van
Python, die **alleen op deze pc** luistert (127.0.0.1) en de browser opent.
Waarom deze keuze en geen Windows-programma (Tkinter/Qt):
- Slepen en neerzetten werkt in elke browser zonder extra onderdelen.
- Het rapport is al HTML, dus resultaatscherm, afdrukken en export zijn hetzelfde.
- Er zijn geen extra pakketten nodig, dus de exe blijft klein en overal hetzelfde.

Beveiliging: alleen bereikbaar vanaf de eigen pc. Elke actie vraagt een geheim
token dat per start wordt aangemaakt, zodat andere websites niets kunnen uploaden of
goedkeuren. Bestandsnamen worden opgeschoond. Uploads moeten een echte PDF zijn
(controle op `%PDF`) en maximaal 50 MB.

### Modules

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
| `rapport.py` | stoplicht (`beoordeel`), HTML-rapport, Excel |
| `marge.py` | optioneel marge-alarm + lezer voor Excel/CSV (kolom A/B) |
| `app.py` | het venster: slepen, resultaat, goedkeuren/afkeuren, instellingen, geschiedenis, trend |
| `instellingen.py` | aan/uit-vinkjes van de klant (lokaal, niet in git) |
| `paden.py` | alle mappen; bij de exe staat alles naast de exe |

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

### Stoplicht en app (`rapport.py → beoordeel`, `app.py`, `regels.yaml → beoordeling`)

| Keuze | Waarom |
|---|---|
| Elk signaal heeft een vaste kleur in `regels.yaml` (rood: onmogelijke prijs, ≥15%, negatieve marge; oranje: de rest) | Het stoplicht is een regel en geen gevoel. Een signaal verplaatsen van oranje naar rood is één regel in de yaml. |
| Goedkeuren bij **rood** vraagt een extra bevestiging | De mens houdt de laatste beslissing, maar kan rood niet per ongeluk wegklikken. |
| Nieuwe lijst met **dezelfde of een oudere datum** dan de huidige → geweigerd | Voorkomt dubbel controleren of per ongeluk terug in de tijd gaan. |
| Maar één lijst tegelijk in behandeling (`_te_controleren/`) | Overzichtelijk: wat er staat, wacht op een beslissing. Na herstart zie je hem terug op het startscherm. |
| Logboek met gebruiker, actie en stoplicht | Aantoonbaar wie wat heeft goedgekeurd. Vervangt het "paraafje" van de handmatige controle. |
| Marge- en volumebestand: **vaste kolommen** (A = artikelnummer, B = waarde) | Kolomnamen raden is foutgevoelig. Vaste posities zijn uit te leggen in één zin. |
| Marge: factor > 3 tussen inkoop en verkoop → overgeslagen en gemeld | Vrijwel zeker een eenheidsfout (per liter tegenover per 100 liter). Anders zou de lijst vol staan met valse "negatieve marges". |
| Bestand toevoegen in Instellingen zet de functie meteen aan | Minder stappen voor de gebruiker. |
| Kapot `instellingen.json` → standaardwaarden | Het programma start altijd. |
| Programma stopt vanzelf 3 minuten nadat de browser dicht is | Geen vergeten processen op de achtergrond. Opnieuw dubbelklikken start hem weer. Draait hij al, dan opent alleen de browser. |

### Trend (`trend.py`, `regels.yaml → trend`)

| Keuze | Waarom |
|---|---|
| Geen database: de PDF's in de map zijn de bron, met een lokale cache per PDF | Voldoet aan "geen database in versiebeheer". Een PDF wordt maar één keer gelezen. De cache mag altijd weg. |
| Index = **gekoppeld gemiddelde zonder uitschieters** (≥ controleren-grens) | Eerst met mediaan geprobeerd. Maar per maand wijzigt vaak maar een fractie van de prijzen (nov→dec: 4 van 800), dan is de mediaan altijd 0 en blijft de index plat. Uitschieters eruit, zodat één prijsfout de index niet verstoort. Instelbaar. |
| Alleen artikelen die in beide opeenvolgende lijsten staan | Nieuwe en vervallen artikelen vertekenen de index anders. |

## 4. Versiebeheer op afstand

Er zijn twee soorten wijzigingen met elk een eigen route:

| Wat | Waar | Hoe het bij de klant komt |
|---|---|---|
| **Regels** (drempels, verpakkingen, categorieën, stoplichtkleuren) | `regels.yaml` in onze GitHub-repository | Automatisch bij het opstarten via *Instellingen → Beheer → Adres centrale regels*. Guardrails: alleen https; het bestand moet als geldige regels laden **en** de huidige goedgekeurde prijslijst foutloos lezen. Anders blijven de lokale regels werken (backup in `regels.vorige.yaml`). Elke update staat in het logboek. |
| **Code** (nieuwe functies, schermen) | Deze repository | Versietag → GitHub Actions draait de tests en bouwt `Prijscheck.exe` → exe vervangen bij de klant. |
| **Data** (PDF's, rapporten, marge, volumes, instellingen) | Alleen lokaal bij de klant | Nooit in versiebeheer. |

Waar staat het centrale `regels.yaml`?
- Een **openbare** GitHub-repository of gist met alleen `regels.yaml` (bevat geen prijzen, alleen drempels en productlijnnamen). Dit is het eenvoudigst.
- Of een privé-repository met een *raw*-link via een token of SharePoint-link. Dat is veiliger, maar je moet het token beheren.

Andere opties die zijn afgewogen: medewerkers zelf `git pull` laten doen (te technisch
voor de gebruikers) en OneDrive-map met versiegeschiedenis (geen tests en geen reden per
wijziging). Die blijven bruikbaar voor beheerders.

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

## 6. Workflow: in fases van handmatig naar automatisch

| Fase | Wat de medewerker doet | Wat automatisch gaat | Status |
|---|---|---|---|
| **0. Nu** | Prijslijst regel voor regel nalopen | – | huidige situatie |
| **1. Slepen** | PDF opslaan, in Prijscheck slepen, stoplicht lezen, goedkeuren | Inlezen, vergelijken, controleren, archiveren, logboek | ✅ gebouwd |
| **2. Extra inzicht** | Vinkje aan in Instellingen | Marge-alarm, trend, €-impact | ✅ gebouwd, staat uit |
| **3. Map-bewaking** | Alleen beoordelen en goedkeuren | Outlook-regel / Power Automate zet PDF-bijlagen van de leverancier in `_te_controleren`. Prijscheck toont "er wacht een lijst" | volgende stap (klein) |
| **4. Doorzetten** | Goedkeuren | Na goedkeuring prijzen klaarzetten voor import in het ERP, plus een melding naar verkoop | na keuze ERP |
| **5. Automatisch bij groen** | Alleen rood/oranje bekijken | Groen = automatisch goedgekeurd | pas als er vertrouwen is (bijv. na 6 maanden zonder gemiste fouten) |

Het verschil tussen de fases zit bewust in **wie goedkeurt**, niet in de controle zelf.
De regels zijn vanaf dag 1 hetzelfde. Zo bouw je vertrouwen op voordat je stappen automatiseert.

**Open vragen voor fase 3-4:**
- Komt de prijslijst altijd van hetzelfde mailadres en in hetzelfde formaat?
- Welk ERP of boekhoudpakket gebruikt Van Gelder? Daar komen ook de margegegevens vandaan.
- Wie mag goedkeuren? Eén persoon, of een vier-ogen-principe bij rood?

## 7. Bevindingen in de aangeleverde lijsten (1-11 → 2-12-2026)

Stoplicht: **rood**. Dit is wat een medewerker nu bovenaan het scherm ziet:

- 800 artikelen vergeleken: **3 gestegen, 1 gedaald**, 796 gelijk. 122 nieuw (vooral ELF-assortiment), 1 vervallen.
- ⚠ `1215706 TOTAL CAPRANO TDK 15W40 VAT 208 L`: €501 → €767 (**+53%**), terwijl de 20 L-can €539 kost. Waarschijnlijk een fout.
- ⚠ `1187009 TOTAL ESTAR XHT 68 CAN 20 L`: +15,9%.
- ◆ `1215721 TOTAL CARTER SH 100 CAN 20 L`: −10,2% terwijl de rest van Carter gelijk bleef.
- ⚠ `1310114 TOTAL CAPRANO TDJ 15W40 BULK`: prijs **€ −10.102,00** (bronfout).
- 4× `QUARTZ 9000 5W-40` hernoemd naar `QUARTZ EV3R 5W-40` onder hetzelfde artikelnummer.
- 53 verpakkingsanomalieën, waarvan 16 nieuw.
