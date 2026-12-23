#!/usr/bin/env python3
"""Dagoverzicht: werklijst voor één dag, controleren vóór invoer in Intramed.

Gebruik (lokaal, Windows):
  python dagrun.py --lijst export.xlsx --koppeling koppeling.csv --agendas agendas_ronde1.csv --datum 2026-12-16 --uit dagen

Maakt in de map --uit:
  werklijst_<datum>.csv   alle regels van die dag met code en status
  dagverslag_<datum>.csv  na invoer: per regel wat er is gebeurd (nu nog leeg)

Er wordt niets in Intramed ingevoerd. Dat is een apart, nog te bouwen onderdeel.
"""
import argparse
import sys
from pathlib import Path

from sessie import combineer_sessie, lees_sessie_sets
from stappenplan import maak_instructie, stappenplan
from declaratie import (
    WERKLIJST_KOLOMMEN,
    bouw_werklijst,
    lees_csv_dict,
    lees_declaratielijst,
    schrijf_csv,
)

KOLOMMEN_OVERZICHT = ["datum", "tijd", "agenda", "naam", "patient_nr", "code", "status"]
KOLOMMEN_VERSLAG = KOLOMMEN_OVERZICHT + ["ingevoerd", "opmerking"]


def werklijst_voor_dag(rijen, koppeling, agendas, datum, aantallen=None):
    """Filtert de exportregels op één datum (YYYY-MM-DD) en bouwt de werklijst."""
    dag = [r for r in rijen if r["datum"] == datum]
    dag_aantallen = {k: v for k, v in (aantallen or {}).items() if k[0] == datum}
    return bouw_werklijst(dag, koppeling, agendas, dag_aantallen)


def toon_overzicht(werklijst):
    """Geeft een leesbaar overzicht; regels die niet klaar zijn worden expliciet genoemd."""
    klaar = [w for w in werklijst if w["status"] == "klaar"]
    niet_klaar = [w for w in werklijst if w["status"] != "klaar"]
    print(f"Klaar voor invoer: {len(klaar)}")
    for w in klaar:
        print(f"  {w['tijd']}  {w['agenda']:<20} {w['naam']:<30} code {w['code']}  (les van {w['aantal_in_les']})")
    if niet_klaar:
        print(f"\nNIET klaar, eerst oplossen: {len(niet_klaar)}")
        for w in niet_klaar:
            print(f"  {w['tijd']}  {w['naam']:<30} {w['status']}")
    return klaar


STAPPEN_KOLOMMEN = ["periode", "datum", "tijd", "les", "trainer", "actie", "naam", "patient_nr", "opmerking"]


def toon_stappen(plan, datum):
    """Toont voor één datum: wat plakken, wat weghalen, wat los toevoegen."""
    dag = [s for s in plan if s["datum"] == datum]
    if not dag:
        return
    for actie, titel in [("blok", "Plakken in één keer"), ("verwijderen", "Uit de agenda halen"),
                         ("toevoegen", "Los toevoegen")]:
        regels = [s for s in dag if s["actie"] == actie]
        print(f"\n{titel}: {len(regels)}")
        for s in regels:
            extra = f"  <- {s['opmerking']}" if s["opmerking"] else ""
            print(f"  {s['tijd']}  {s['naam']:<30}{extra}")


def schrijf_verslag(pad, werklijst, ingevoerd=None):
    """Schrijft het dagverslag. ingevoerd: dict naam->'ja'/'nee'/'gestopt'; nog leeg bij eerste run."""
    ingevoerd = ingevoerd or {}
    regels = []
    for w in werklijst:
        regels.append({
            "datum": w["datum"], "tijd": w["tijd"], "agenda": w["agenda"],
            "naam": w["naam"], "patient_nr": w["patient_nr"], "code": w["code"],
            "status": w["status"],
            "ingevoerd": ingevoerd.get(w["naam"], ""),
            "opmerking": "",
        })
    schrijf_csv(pad, regels, KOLOMMEN_VERSLAG)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lijst", required=True, nargs="+", help="één of meer Trainin-exports (.xlsx of .csv)")
    parser.add_argument("--koppeling", default="", help="optioneel. csv: naam;patient_nr")
    parser.add_argument("--agendas", required=True, help="csv: trainer;agenda")
    parser.add_argument("--datum", required=True, help="dag in formaat YYYY-MM-DD")
    parser.add_argument("--uit", required=True, help="map voor de uitvoer")
    parser.add_argument("--hele-dagen", action="store_true", help="instructie per hele dag in plaats van per groep")
    parser.add_argument("--formaat", choices=["declaratie", "sessie"], default="declaratie",
                        help="declaratie: tabblad 'Declaratie (aanwezig)'; sessie: sessie-overzicht (aanwezig=1, Klantgroep=Indicatie)")
    args = parser.parse_args(argv)

    uit = Path(args.uit)
    uit.mkdir(parents=True, exist_ok=True)

    aantallen = None
    if args.formaat == "sessie":
        resultaten = []
        for pad in args.lijst:
            resultaat = lees_sessie_sets(pad)
            print(f"Gelezen: {Path(pad).name}: {len(resultaat[0])} declarabele regels")
            resultaten.append(resultaat)
        rijen, aantallen, overgeslagen = combineer_sessie(resultaten)
        print(f"Samengevoegd: {len(rijen)} declarabele regels; {overgeslagen} niet-aanwezige regels overgeslagen.")
    else:
        rijen = []
        for pad in args.lijst:
            rijen.extend(lees_declaratielijst(pad))
        rijen = list({(r["naam"], r["datum"], r["tijd"], r["les"], r["trainer"]): r for r in rijen}.values())
    koppeling = lees_csv_dict(args.koppeling, "naam", "patient_nr") if args.koppeling else {}
    agendas = lees_csv_dict(args.agendas, "trainer", "agenda")

    if aantallen is not None:
        plan = stappenplan(rijen, koppeling, hele_dagen=args.hele_dagen)
        schrijf_csv(uit / "stappenplan.csv", plan, STAPPEN_KOLOMMEN)
        instructie = maak_instructie(plan, args.hele_dagen)
        (uit / "instructie.txt").write_text(instructie, encoding="utf-8")

    werklijst, zonder_product = werklijst_voor_dag(rijen, koppeling, agendas, args.datum, aantallen)
    if not werklijst:
        print(f"Geen declaraties op {args.datum} in de export.")
        if aantallen is not None:
            print("\nINSTRUCTIE VOOR ALLE DATA IN DE EXPORT\n" + "=" * 40)
            print(instructie)
        return 0

    schrijf_csv(uit / f"werklijst_{args.datum}.csv", werklijst, WERKLIJST_KOLOMMEN)
    schrijf_verslag(uit / f"dagverslag_{args.datum}.csv", werklijst)
    toon_overzicht(werklijst)
    if aantallen is not None:
        print("\nINSTRUCTIE VOOR ALLE DATA IN DE EXPORT\n" + "=" * 40)
        print(instructie)
    print(f"\nRegels zonder product op deze dag (niet gedeclareerd): "
          f"{sum(1 for z in zonder_product if z['datum'] == args.datum)}")
    print(f"Bestanden in: {uit.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
