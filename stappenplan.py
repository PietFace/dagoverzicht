"""Stappenplan per les-reeks: wat plak je in één keer, wat haal je weg, wat voeg je los toe.

Reeks = zelfde les en zelfde tijd, over meerdere datums (de trainer hoort niet bij de reeks).
Per datum:
  blok        vaste kern die op die dag aanwezig is: in één keer plakken
  verwijderen vaste kern die die dag NIET aanwezig is: uit de agenda halen
  toevoegen   aanwezig maar niet in de kern: los toevoegen
              (kandidaat voor kern als de persoon vaak genoeg terugkomt)
Alleen indicatie-cliënten (de declarabele rijen) komen erin.
"""
from collections import defaultdict

KERN = 0.75       # vanaf dit aandeel van de sessies is iemand vast
KANDIDAAT = 0.5    # vanaf dit aandeel is iemand die niet vast is een kandidaat voor de kern
REEKS_MIN = 2      # meer dan dit aantal gelijke trainingen = reeks met vaste groep


def stappenplan(rijen, koppeling, kern=KERN, kandidaat=KANDIDAAT):
    """rijen: declarabele regels met naam, datum, tijd, les, trainer.
    Geeft een lijst van dicts met datum, tijd, les, trainer, actie, naam, patient_nr, opmerking."""
    reeksen = defaultdict(lambda: defaultdict(set))  # (les, tijd) -> datum -> namen
    for r in rijen:
        reeksen[(r["les"], r["tijd"])][r["datum"]].add(r["naam"])

    stappen = []
    for (les, tijd), per_datum in reeksen.items():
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


def maak_instructie(plan):
    """Overzicht per groep en per dag, als blokjes onder elkaar."""
    if not plan:
        return "Geen groepen gevonden in de export.\n"
    reeksen = defaultdict(list)
    for stap in plan:
        reeksen[(stap["les"], stap["tijd"])].append(stap)
    blokken = []
    for (les, tijd) in sorted(reeksen, key=lambda k: (k[1], k[0])):
        stappen = reeksen[(les, tijd)]
        datums = sorted({s["datum"] for s in stappen})
        kern = sorted({s["naam"] for s in stappen if s["actie"] == "blok"})
        if len(datums) <= REEKS_MIN:
            # Minder dan 3 keer: geen vaste groep, alleen per datum de namen.
            regels = [f"##### {les}, {tijd} uur (losse trainingen: {', '.join(datums)})", ""]
        else:
            regels = [
                f"##### {les}, {tijd} uur ({len(datums)} keer, {datums[0]} t/m {datums[-1]})",
                "",
                f"VASTE GROEP ({len(kern)}): " + (", ".join(kern) if kern else "geen"),
                "",
            ]
        for datum in datums:
            dag = [s for s in stappen if s["datum"] == datum]
            aanwezig = sorted(s["naam"] for s in dag if s["actie"] in ("blok", "toevoegen"))
            weg = sorted(s["naam"] for s in dag if s["actie"] == "verwijderen")
            erbij = sorted(s["naam"] for s in dag if s["actie"] == "toevoegen")
            kand = sorted(s["naam"] for s in dag if s["actie"] == "toevoegen" and s["opmerking"])
            regels.append(f"{datum}")
            regels.append(f"   Iedereen ({len(aanwezig)}): " + ", ".join(aanwezig))
            regels.append("   Weghalen: " + (", ".join(weg) if weg else "niemand"))
            erbij_tekst = ", ".join(erbij) if erbij else "niemand"
            if kand:
                erbij_tekst += f"   (kandidaat voor vaste groep: {', '.join(kand)})"
            regels.append("   Erbij:    " + erbij_tekst)
            regels.append("")
        blokken.append("\n".join(regels))
    return "\n".join(blokken)
