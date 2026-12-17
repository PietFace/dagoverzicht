"""Stappenplan per les-reeks: wat plak je in één keer, wat haal je weg, wat voeg je los toe.

Reeks = zelfde les, zelfde tijd, zelfde trainer, over meerdere datums.
Per datum:
  blok        vaste kern die op die dag aanwezig is: in één keer plakken
  verwijderen vaste kern die die dag NIET aanwezig is: uit de agenda halen
  toevoegen   aanwezig maar niet in de kern: los toevoegen
              (kandidaat voor kern als de persoon vaak genoeg terugkomt)
Alleen indicatie-cliënten (de declarabele rijen) komen erin.
"""
from collections import defaultdict

KERN = 0.75       # vanaf dit aandeel van de sessies is iemand vast
KANDIDAAT = 0.5   # vanaf dit aandeel is iemand die niet vast is een kandidaat voor de kern


def stappenplan(rijen, koppeling, kern=KERN, kandidaat=KANDIDAAT):
    """rijen: declarabele regels met naam, datum, tijd, les, trainer.
    Geeft een lijst van dicts met datum, tijd, les, trainer, actie, naam, patient_nr, opmerking."""
    reeksen = defaultdict(lambda: defaultdict(set))  # (les, tijd, trainer) -> datum -> namen
    for r in rijen:
        reeksen[(r["les"], r["tijd"], r["trainer"])][r["datum"]].add(r["naam"])

    stappen = []
    for (les, tijd, trainer), per_datum in reeksen.items():
        n = len(per_datum)
        teller = defaultdict(int)
        for namen in per_datum.values():
            for naam in namen:
                teller[naam] += 1
        vast = {p for p, c in teller.items() if c / n >= kern}

        def stap(datum, actie, naam, opmerking=""):
            stappen.append({
                "datum": datum, "tijd": tijd, "les": les, "trainer": trainer, "actie": actie,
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
