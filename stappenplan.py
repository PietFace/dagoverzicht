"""Stappenplan per les-reeks: wat plak je in één keer, wat haal je weg, wat voeg je los toe.

Reeks = zelfde weekdag, zelfde tijd en zelfde les, over meerdere datums (de trainer hoort niet bij de reeks).
Per datum:
  blok        vaste kern die op die dag aanwezig is: in één keer plakken
  verwijderen vaste kern die die dag NIET aanwezig is: uit de agenda halen
  toevoegen   aanwezig maar niet in de kern: los toevoegen
Alleen indicatie-cliënten (de declarabele rijen) komen erin.
"""
from collections import defaultdict
from datetime import date

KERN = 0.30       # vanaf dit aandeel van de trainingen hoort iemand bij de groep (weghalen is sneller dan los toevoegen)
PERIODE_MIN = 3    # een periode met een eigen groep telt minstens zoveel trainingen
WISSEL_KOSTEN = 5  # een extra periode moet minstens zoveel keer weghalen schelen
REEKS_MIN = 2      # meer dan dit aantal gelijke trainingen = reeks met vaste groep

DAGEN = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]


def _weekdag(datum):
    return date.fromisoformat(datum).weekday()


def _nl(datum):
    return date.fromisoformat(datum).strftime("%d-%m-%Y")



def _teller(sessies):
    teller = defaultdict(int)
    for namen in sessies:
        for naam in namen:
            teller[naam] += 1
    return teller


def _werk(sessies, kern):
    """Werk voor deze trainingen met één vaste groep, geteld in keren weghalen.

    Bij de grens (kern) zijn weghalen en toevoegen evenveel werk; daaruit volgt wat toevoegen kost."""
    n, toevoegen = len(sessies), (1 - kern) / kern
    return sum(min(n - c, c * toevoegen) for c in _teller(sessies).values())


def verdeel_in_periodes(sessies, kern=KERN):
    """sessies: sets met namen, op volgorde van datum. Geeft [(begin, eind)] met het minste werk."""
    n = len(sessies)
    beste = {0: (0, [])}  # aantal verwerkte trainingen -> (werk, periodes)
    for eind in range(1, n + 1):
        keuzes = []
        for begin in range(eind):
            heel = begin == 0 and eind == n
            if begin in beste and (heel or eind - begin >= PERIODE_MIN):
                werk, periodes = beste[begin]
                wissel = WISSEL_KOSTEN if periodes else 0
                keuzes.append((werk + wissel + _werk(sessies[begin:eind], kern), periodes + [(begin, eind)]))
        if keuzes:
            beste[eind] = min(keuzes, key=lambda k: (k[0], len(k[1])))
    return beste[n][1]


def stappenplan(rijen, koppeling, kern=KERN):
    """rijen: declarabele regels met naam, datum, tijd, les, trainer.
    Geeft een lijst van dicts met datum, tijd, les, trainer, actie, naam, patient_nr, opmerking."""
    reeksen = defaultdict(lambda: defaultdict(set))  # (weekdag, tijd, les) -> datum -> namen
    for r in rijen:
        reeksen[(_weekdag(r["datum"]), r["tijd"], r["les"])][r["datum"]].add(r["naam"])

    stappen = []
    for (_, tijd, les), per_datum in reeksen.items():
        datums = sorted(per_datum)

        def stap(datum, actie, naam):
            stappen.append({
                "periode": periode, "datum": datum, "tijd": tijd, "les": les, "trainer": "", "actie": actie,
                "naam": naam, "patient_nr": koppeling.get(naam, ""), "opmerking": "",
            })

        delen = verdeel_in_periodes([per_datum[d] for d in datums], kern)
        for periode, (begin, eind) in enumerate(delen, 1):
            teller = _teller(per_datum[d] for d in datums[begin:eind])
            vast = {p for p, c in teller.items() if c / (eind - begin) >= kern}
            for datum in datums[begin:eind]:
                aanwezig = per_datum[datum]
                for naam in sorted(vast & aanwezig):
                    stap(datum, "blok", naam)
                for naam in sorted(vast - aanwezig):
                    stap(datum, "verwijderen", naam)
                for naam in sorted(aanwezig - vast):
                    stap(datum, "toevoegen", naam)
    stappen.sort(key=lambda s: (s["datum"], s["tijd"], s["les"], s["actie"], s["naam"]))
    return stappen


def _namen(namen, teken=" "):
    return [f"      {teken} {n}" for n in namen] or ["        niemand"]


def maak_instructie(plan):
    """Eerst alle gevonden groepen, dan per groep een blokje per dag met de namen onder elkaar."""
    if not plan:
        return "Geen groepen gevonden in de export.\n"
    reeksen = defaultdict(list)
    for s in plan:
        reeksen[(_weekdag(s["datum"]), s["tijd"], s["les"])].append(s)
    overzicht = ["GEVONDEN GROEPEN"]
    regels = []
    for sleutel in sorted(reeksen):
        dag, tijd, les = sleutel
        stappen = reeksen[sleutel]
        datums = sorted({s["datum"] for s in stappen})
        titel = f"{DAGEN[dag]} {tijd} - {les}"
        overzicht.append(f"   {titel}: {len(datums)} keer")
        regels += ["", "=" * 50, titel.upper(), f"{len(datums)} keer: {_nl(datums[0])} t/m {_nl(datums[-1])}", "=" * 50]
        reeks = len(datums) > REEKS_MIN
        periodes = {s["datum"]: s["periode"] for s in stappen}
        aantal_periodes = max(periodes.values())
        vorige_periode, vorige_kern = 0, set()
        if not reeks:
            regels.append("Te weinig trainingen voor een vaste groep.")
        elif aantal_periodes > 1:
            regels.append(f"Deze groep verandert onderweg: {aantal_periodes} periodes met elk een eigen vaste groep.")
        for datum in datums:
            periode = periodes[datum]
            if reeks and periode != vorige_periode:
                eigen = [d for d in datums if periodes[d] == periode]
                kern = {s["naam"] for s in stappen if s["actie"] == "blok" and s["periode"] == periode}
                if aantal_periodes > 1:
                    regels += ["", f"***** PERIODE {periode}: {_nl(eigen[0])} t/m {_nl(eigen[-1])} ({len(eigen)} keer) *****"]
                regels += [f"VASTE GROEP ({len(kern)}), bij elke training neerzetten:", *_namen(sorted(kern))]
                if vorige_periode:
                    regels += ["Anders dan de vorige periode:",
                               *[f"      - {n}" for n in sorted(vorige_kern - kern)],
                               *[f"      + {n}" for n in sorted(kern - vorige_kern)]]
                vorige_periode, vorige_kern = periode, kern
            per_actie = defaultdict(list)
            for s in stappen:
                if s["datum"] == datum:
                    per_actie[s["actie"]].append(s)
            iedereen = sorted(s["naam"] for s in per_actie["blok"] + per_actie["toevoegen"])
            regels += ["", f"--- {DAGEN[dag]} {_nl(datum)} ---"]
            if reeks:
                erbij = [s["naam"] for s in per_actie["toevoegen"]]
                regels += ["   Eruit halen:", *_namen([s["naam"] for s in per_actie["verwijderen"]], "-")]
                regels += ["   Erbij zetten:", *_namen(erbij, "+")]
            regels += [f"   Iedereen die er moet staan ({len(iedereen)}):", *_namen(iedereen)]
    return "\n".join(overzicht + regels) + "\n"
