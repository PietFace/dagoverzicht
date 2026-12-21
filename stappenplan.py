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
KANDIDAAT = 0.5   # vanaf dit aandeel is iemand die niet vast is een kandidaat voor de kern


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
    """Gewone tekst: per groep de vaste kern om in één keer te plakken, en per datum wat weg en wat erbij."""
    if not plan:
        return "Geen groepen gevonden in de export.\n"
    reeksen = defaultdict(list)
    for stap in plan:
        reeksen[(stap["les"], stap["tijd"])].append(stap)
    regels = []
    for (les, tijd) in sorted(reeksen, key=lambda k: (k[1], k[0])):
        stappen = reeksen[(les, tijd)]
        datums = sorted({s["datum"] for s in stappen})
        kern = sorted({s["naam"] for s in stappen if s["actie"] == "blok"})
        regels.append(f"=== {les}, {tijd} uur: {len(datums)} keer ({datums[0]} t/m {datums[-1]}) ===")
        if kern:
            regels.append(f"Vaste groep, {len(kern)} personen: in één keer plakken:")
            regels.append("   " + ", ".join(kern))
        else:
            regels.append("Geen vaste groep (niemand is vaak genoeg aanwezig).")
        regels.append("Per datum:")
        for datum in datums:
            dag = [s for s in stappen if s["datum"] == datum]
            weg = [s["naam"] for s in dag if s["actie"] == "verwijderen"]
            erbij = [s["naam"] for s in dag if s["actie"] == "toevoegen"]
            kand = [s["naam"] for s in dag if s["actie"] == "toevoegen" and s["opmerking"]]
            aanwezig = sorted(s["naam"] for s in dag if s["actie"] in ("blok", "toevoegen"))
            regels.append(f"   {datum}: iedereen ({len(aanwezig)}): " + ", ".join(aanwezig))
            if not weg and not erbij:
                regels.append("      wijziging: geen")
                continue
            onderdelen = []
            if weg:
                onderdelen.append("weghalen uit de agenda: " + ", ".join(weg))
            if erbij:
                tekst = "los toevoegen: " + ", ".join(erbij)
                if kand:
                    tekst += "  (kandidaat voor de vaste groep: " + ", ".join(kand) + ")"
                onderdelen.append(tekst)
            regels.append("      wijziging: " + " | ".join(onderdelen))
        regels.append("")
    return "\n".join(regels)
