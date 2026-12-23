"""Stappenplan per les-reeks: wat plak je in één keer, wat haal je weg, wat voeg je los toe.

Reeks = zelfde weekdag, zelfde tijd en zelfde les, over meerdere datums (de trainer hoort niet bij de reeks).
Met hele_dagen is een reeks de hele weekdag: alle groepen van die dag samen.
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
    # Bij meer mensen (een hele dag) telt toeval sneller op, dus daar moet een extra periode meer opleveren.
    wisselkosten = max(WISSEL_KOSTEN, sum(len(s) for s in sessies) / n / 3)
    beste = {0: (0, [])}  # aantal verwerkte trainingen -> (werk, periodes)
    for eind in range(1, n + 1):
        keuzes = []
        for begin in range(eind):
            heel = begin == 0 and eind == n
            if begin in beste and (heel or eind - begin >= PERIODE_MIN):
                werk, periodes = beste[begin]
                wissel = wisselkosten if periodes else 0
                keuzes.append((werk + wissel + _werk(sessies[begin:eind], kern), periodes + [(begin, eind)]))
        if keuzes:
            beste[eind] = min(keuzes, key=lambda k: (k[0], len(k[1])))
    return beste[n][1]


def _reeks(regel, hele_dagen):
    """Wat samen één reeks is: de hele weekdag, of één groep (weekdag, tijd, les)."""
    dag = _weekdag(regel["datum"])
    return (dag,) if hele_dagen else (dag, regel["tijd"], regel["les"])


def _plek(regel):
    return regel["tijd"], regel["les"], regel["naam"]


def stappenplan(rijen, koppeling, kern=KERN, hele_dagen=False):
    """rijen: declarabele regels met naam, datum, tijd, les, trainer.
    hele_dagen: de hele weekdag is één geheel om te kopiëren, in plaats van elke groep apart.
    Geeft een lijst van dicts met periode, datum, tijd, les, trainer, actie, naam, patient_nr, opmerking."""
    reeksen = defaultdict(lambda: defaultdict(set))  # reeks -> datum -> {(tijd, les, naam)}
    for r in rijen:
        reeksen[_reeks(r, hele_dagen)][r["datum"]].add(_plek(r))

    stappen = []
    for per_datum in reeksen.values():
        datums = sorted(per_datum)
        delen = verdeel_in_periodes([per_datum[d] for d in datums], kern)
        for periode, (begin, eind) in enumerate(delen, 1):
            teller = _teller(per_datum[d] for d in datums[begin:eind])
            vast = {p for p, c in teller.items() if c / (eind - begin) >= kern}
            for datum in datums[begin:eind]:
                aanwezig = per_datum[datum]
                for actie, plekken in [("blok", vast & aanwezig), ("verwijderen", vast - aanwezig),
                                       ("toevoegen", aanwezig - vast)]:
                    for tijd, les, naam in plekken:
                        stappen.append({
                            "periode": periode, "datum": datum, "tijd": tijd, "les": les, "trainer": "",
                            "actie": actie, "naam": naam, "patient_nr": koppeling.get(naam, ""), "opmerking": "",
                        })
    stappen.sort(key=lambda s: (s["datum"], s["tijd"], s["les"], s["actie"], s["naam"]))
    return stappen


def _namen(plekken, teken=" "):
    return [f"      {teken} {naam}" for _, _, naam in sorted(plekken)] or ["        niemand"]


def _per_uur(plekken, teken=" "):
    """Namen onder elkaar, met een kopje per uur."""
    regels = []
    for tijd, les in sorted({p[:2] for p in plekken}):
        regels += [f"   {tijd} - {les}:", *_namen([p for p in plekken if p[:2] == (tijd, les)], teken)]
    return regels or ["        niemand"]


def _dagblok(per_actie, reeks):
    """Eruit, erbij en iedereen, voor één groep op één dag."""
    iedereen = per_actie["blok"] | per_actie["toevoegen"]
    regels = []
    if reeks:
        regels += ["   Eruit halen:", *_namen(per_actie["verwijderen"], "-")]
        regels += ["   Erbij zetten:", *_namen(per_actie["toevoegen"], "+")]
    return regels + [f"   Iedereen die er moet staan ({len(iedereen)}):", *_namen(iedereen)]


def maak_instructie(plan, hele_dagen=False):
    """Eerst wat er gevonden is, dan per groep (of per hele weekdag) een blokje per dag met de namen onder elkaar."""
    if not plan:
        return "Geen groepen gevonden in de export.\n"
    reeksen = defaultdict(list)
    for s in plan:
        reeksen[_reeks(s, hele_dagen)].append(s)
    wat, elke = ("VASTE DAG", "1x neerzetten en dan de hele dag kopiëren") if hele_dagen else (
        "VASTE GROEP", "bij elke training neerzetten")
    lijst = _per_uur if hele_dagen else _namen
    overzicht = ["GEVONDEN DAGEN" if hele_dagen else "GEVONDEN GROEPEN"]
    regels = []
    for sleutel in sorted(reeksen):
        stappen = reeksen[sleutel]
        datums = sorted({s["datum"] for s in stappen})
        dag = DAGEN[sleutel[0]]
        titel = f"hele {dag}" if hele_dagen else f"{dag} {sleutel[1]} - {sleutel[2]}"
        overzicht.append(f"   {titel}: {len(datums)} keer")
        regels += ["", "=" * 50, titel.upper(), f"{len(datums)} keer: {_nl(datums[0])} t/m {_nl(datums[-1])}", "=" * 50]
        reeks = len(datums) > REEKS_MIN
        periodes = {s["datum"]: s["periode"] for s in stappen}
        aantal_periodes = max(periodes.values())
        vorige_periode, vorige_kern = 0, set()
        if not reeks:
            regels.append(f"Te weinig {'dagen' if hele_dagen else 'trainingen'} voor een {wat.lower()}.")
        elif aantal_periodes > 1:
            regels.append(f"Dit verandert onderweg: {aantal_periodes} periodes met elk een eigen {wat.lower()}.")
        for datum in datums:
            periode = periodes[datum]
            if reeks and periode != vorige_periode:
                eigen = [d for d in datums if periodes[d] == periode]
                kern = {_plek(s) for s in stappen if s["actie"] == "blok" and s["periode"] == periode}
                if aantal_periodes > 1:
                    regels += ["", f"***** PERIODE {periode}: {_nl(eigen[0])} t/m {_nl(eigen[-1])} ({len(eigen)} keer) *****"]
                regels += [f"{wat} ({len(kern)}), {elke}:", *lijst(kern)]
                if vorige_periode:
                    regels.append("Anders dan de vorige periode:")
                    for verschil, teken in [(vorige_kern - kern, "-"), (kern - vorige_kern, "+")]:
                        if verschil:
                            regels += lijst(verschil, teken)
                vorige_periode, vorige_kern = periode, kern
            vandaag = [s for s in stappen if s["datum"] == datum]
            regels += ["", f"--- {dag} {_nl(datum)} ---"]
            for tijd, les in sorted({(s["tijd"], s["les"]) for s in vandaag}):
                per_actie = defaultdict(set)
                for s in vandaag:
                    if (s["tijd"], s["les"]) == (tijd, les):
                        per_actie[s["actie"]].add(_plek(s))
                if hele_dagen:
                    regels += ["", f"  [ {tijd} - {les} ]"]
                regels += _dagblok(per_actie, reeks)
    return "\n".join(overzicht + regels) + "\n"
