# Dagoverzicht Trainin → Intramed

Lokaal hulpprogramma voor de declaratie van groepslessen op indicatie. Het maakt per dag een
werklijst en een stappenplan. Er wordt niets ingevoerd in Intramed en er gaat niets het internet op.

**Geen gegevens in deze repository.** Exports, koppelingen en agendabestanden met echte namen blijven
op de pc van de praktijk, in de map `invoer` naast het programma.

## Gebruik (Windows)
1. Installeer Python (python.org, met "Add to PATH") en draai eenmalig `python -m pip install openpyxl`.
2. Zet in de map `invoer`: de Trainin-export (xlsx of csv) en `koppeling.csv`. Het agendabestand maakt het programma zelf aan.
3. Dubbelklik op `start_dagoverzicht.pyw`. Het venster opent in Edge. De eerste keer komt er een
   snelkoppeling op het bureaublad.
4. Kies de bestanden, de datum en klik op **Maak overzicht**. De uitvoer komt in de map `dagen`.

Het venster stopt vanzelf ongeveer 30 seconden nadat je het sluit.

## Formaten
- `koppeling.csv`: `naam;patient_nr` (naam exact zoals in Trainin)
- `agendas.csv`: `trainer;agenda`
- Export: `--formaat sessie` (sessie-overzicht, met "Deelnemers aanwezig" en "Klantgroep")
  of `declaratie` (oud tabblad "Declaratie (aanwezig)")

## Regels
- Declareren: alleen aanwezig (1) en Klantgroep = Indicatie.
- Code per les: op basis van **alle** aanwezigen in die les (abonnement én indicatie):
  1 → 1000, 2 → 1316, 3 → 1317, 4 → 1318, 5 of meer → 1319.
- **Iemand opzoeken**: typ een deel van een naam; je ziet per training of iemand er was, het product, de code en wat er in de agenda moet gebeuren.
- Vinkje **Hele dagen kopiëren**: de hele weekdag is één geheel om te kopiëren; per dag staat dan per uur wat eruit en erbij moet.
- Verandert een groep blijvend, dan splitst het programma de reeks zelf in periodes (minstens 3 trainingen).
- Stappenplan: vaste groep (iedereen die er minstens 30% van de keren was), uit de agenda halen, los toevoegen. Instelling `KERN` in `stappenplan.py`.

## Tests
    python -m unittest discover -s tests

## Updates
In het venster: **Controleer op update**. Is er een nieuwe versie, dan verschijnt **Installeer update**.
Het programma downloadt alleen de release van deze repository, controleert de SHA-256 en zet de
bestanden pas neer als alles klopt. Daarna start het zichzelf opnieuw.

**Nieuwe versie uitbrengen:** verhoog `VERSIE` (bijvoorbeeld naar `0.2.0`) en push naar `main`.
De workflow `release.yml` maakt dan de release met `Dagoverzicht.zip` en de controle-som.
