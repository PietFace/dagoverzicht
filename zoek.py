"""Zoekt iemand op in de exports: wanneer aanwezig, welk product, welke code en wat er in de agenda moet gebeuren."""
import unicodedata
from collections import defaultdict

from declaratie import code_voor
from sessie import _is_indicatie, _lees_rijen, _starttijd, combineer_sessie, lees_sessie_sets
from stappenplan import DAGEN, REEKS_MIN, _nl, _reeks, _weekdag, stappenplan

MAX_PERSONEN = 15


def _plat(tekst):
    """Kleine letters zonder accenten, zodat 'jose' ook 'José' vindt."""
    los = unicodedata.normalize("NFKD", tekst.lower())
    return " ".join("".join(c for c in los if not unicodedata.combining(c)).split())


def _boekingen(paden):
    """(naam, datum, tijd, les) -> aanwezig, indicatie en producten. Dubbele regels tellen één keer."""
    uit = {}
    for pad in paden:
        for r in _lees_rijen(pad):
            naam = f"{(r.get('Voornaam') or '').strip()} {(r.get('Achternaam') or '').strip()}".strip()
            if not naam:
                continue
            start = _starttijd(r["Sessie starttijd"])
            sleutel = (naam, start.date().isoformat(), start.strftime("%H:%M"), (r.get("Sessie") or "").strip())
            b = uit.setdefault(sleutel, {"aanwezig": False, "indicatie": False, "producten": set()})
            aanwezig = (r.get("Deelnemers aanwezig") or "").strip() == "1"
            b["aanwezig"] |= aanwezig
            b["indicatie"] |= aanwezig and _is_indicatie(r)
            product = (r.get("Creditproduct") or r.get("Klantgroep") or "").strip()
            b["producten"].add(product or "geen product")
    return uit


def zoek(paden, term, hele_dagen=False):
    """Geeft (gevonden, tekst)."""
    woorden = _plat(term or "").split()
    if not woorden:
        return False, "Typ een (deel van een) naam."
    boekingen = _boekingen(paden)
    namen = sorted({k[0] for k in boekingen if all(w in _plat(k[0]) for w in woorden)})
    if not namen:
        return False, f"Niemand gevonden met '{term.strip()}' in de exports in de map invoer."
    if len(namen) > MAX_PERSONEN:
        return False, f"{len(namen)} mensen gevonden. Typ iets meer van de naam."

    rijen, aantallen, _ = combineer_sessie([lees_sessie_sets(p) for p in paden])
    plan = stappenplan(rijen, {}, hele_dagen=hele_dagen)
    keren = defaultdict(set)
    for s in plan:
        keren[_reeks(s, hele_dagen)].add(s["datum"])
    acties = {}
    for s in plan:
        reeks = len(keren[_reeks(s, hele_dagen)]) > REEKS_MIN
        if reeks or s["actie"] != "verwijderen":  # zonder vaste groep valt er niets weg te halen
            acties[(s["naam"], s["datum"], s["tijd"], s["les"])] = s["actie"] if reeks else "los"

    vast = "vaste dag" if hele_dagen else "vaste groep"
    doen = {"blok": f"niets doen, zit in de {vast}", "verwijderen": "ERUIT HALEN",
            "toevoegen": "ERBIJ ZETTEN", "los": f"NEERZETTEN (geen {vast})"}
    regels = [f"{len(namen)} {'persoon' if len(namen) == 1 else 'mensen'} gevonden"]
    for naam in namen:
        plekken = sorted({k[1:] for k in list(boekingen) + list(acties) if k[0] == naam})
        eigen = [boekingen[k] for k in boekingen if k[0] == naam]
        producten = sorted(set().union(*(b["producten"] for b in eigen)))
        regels += ["", "=" * 50, naam.upper(), "=" * 50,
                   f"Geboekt: {len(eigen)} keer, aanwezig: {sum(b['aanwezig'] for b in eigen)} keer, "
                   f"te declareren: {sum(b['indicatie'] for b in eigen)} keer",
                   "Product: " + ", ".join(producten)]
        groepen = defaultdict(list)
        for datum, tijd, les in plekken:
            groepen[(_weekdag(datum), tijd, les)].append(datum)
        for (dag, tijd, les), datums in sorted(groepen.items()):
            regels += ["", f"{DAGEN[dag]} {tijd} - {les}"]
            for datum in datums:
                sleutel = (naam, datum, tijd, les)
                b, actie = boekingen.get(sleutel), acties.get(sleutel)
                if b is None:
                    status = "niet geboekt"
                elif not b["aanwezig"]:
                    status = "afwezig"
                elif b["indicatie"]:
                    status = f"aanwezig, code {code_voor(aantallen[sleutel[1:]])}"
                else:
                    status = "aanwezig, geen indicatie"
                regels.append(f"   {_nl(datum)}  {status:<25} {doen.get(actie, 'niets doen')}")
    return True, "\n".join(regels) + "\n"
