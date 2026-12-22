"""Stappenplan per les-reeks: wat plak je in één keer, wat haal je weg, wat voeg je los toe.

Reeks = zelfde weekdag, zelfde tijd en zelfde les, over meerdere datums (de trainer hoort niet bij de reeks).
Per datum:
  blok        vaste kern die op die dag aanwezig is: in één keer plakken
  verwijderen vaste kern die die dag NIET aanwezig is: uit de agenda halen
  toevoegen   aanwezig maar niet in de kern: los toevoegen
              (kandidaat voor kern als de persoon vaak genoeg terugkomt)
Alleen indicatie-cliënten (de declarabele rijen) komen erin.
"""
from collections import defaultdict
from datetime import date

KERN = 0.75       # vanaf dit aandeel van de sessies is iemand vast
KANDIDAAT = 0.5    # vanaf dit aandeel is iemand die niet vast is een kandidaat voor de kern
REEKS_MIN = 2      # meer dan dit aantal gelijke trainingen = reeks met vaste groep

DAGEN = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]


def _weekdag(datum):
    return date.fromisoformat(datum).weekday()


def _nl(datum):
    return date.fromisoformat(datum).strftime("%d-%m-%Y")


def stappenplan(rijen, koppeling, kern=KERN, kandidaat=KANDIDAAT):
    """rijen: declarabele regels met naam, datum, tijd, les, trainer.
    Geeft een lijst van dicts met datum, tijd, les, trainer, actie, naam, patient_nr, opmerking."""
    reeksen = defaultdict(lambda: defaultdict(set))  # (weekdag, tijd, les) -> datum -> namen
    for r in rijen:
        reeksen[(_weekdag(r["datum"]), r["tijd"], r["les"])][r["datum"]].add(r["naam"])

    stappen = []
    for (_, tijd, les), per_datum in reeksen.items():
        n = len(per_datum)
        teller = defaultdict(int)
        for namen in per_datum.values():
            for naam in namen:
                teller[naam] += 1
        vast = {p for p, c in teller.items() if c / n >= kern}

        def stap(datum, actie, naam, opmerking=""):
            stappen.append({
                "datum": datum, "tijd": tijd, "les": les, "trainer": "", "actie": actie,
                "naam": naam, "patient_nr": koppeling.get(naam, ""), "opmerking": opmerking,
            })

        for datum in sorted(per_datum):
            aanwezig = per_datum[datum]
            for naam in sorted(vast & aanwezig):
                stap(datum, "blok", naam)
            for naam in sorted(vast - aanwezig):
                stap(datum, "verwijderen", naam)
            for naam in sorted(aanwezig - vast):
                kand = teller[naam] / n >= kandidaat
                stap(datum, "toevoegen", naam, "kandidaat voor kern" if kand else "")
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
        if reeks:
            kern = sorted({s["naam"] for s in stappen if s["actie"] == "blok"})
            regels += [f"VASTE GROEP ({len(kern)}), bij elke training neerzetten:", *_namen(kern)]
        else:
            regels.append("Te weinig trainingen voor een vaste groep.")
        for datum in datums:
            per_actie = defaultdict(list)
            for s in stappen:
                if s["datum"] == datum:
                    per_actie[s["actie"]].append(s)
            iedereen = sorted(s["naam"] for s in per_actie["blok"] + per_actie["toevoegen"])
            regels += ["", f"--- {DAGEN[dag]} {_nl(datum)} ---"]
            if reeks:
                erbij = [s["naam"] + (" (komt vaak)" if s["opmerking"] else "") for s in per_actie["toevoegen"]]
                regels += ["   Eruit halen:", *_namen([s["naam"] for s in per_actie["verwijderen"]], "-")]
                regels += ["   Erbij zetten:", *_namen(erbij, "+")]
            regels += [f"   Iedereen die er moet staan ({len(iedereen)}):", *_namen(iedereen)]
    return "\n".join(overzicht + regels) + "\n"
