#!/usr/bin/env python3
"""Maakt de werklijst met declaraties per bezoek op indicatie.

Invoer:
  - het Excel-bestand uit Trainin, tabblad 'Declaratie (aanwezig)'
  - koppeling.csv: naam (exact zoals in Trainin) ; patient_nr   (eenmalig per cliënt)
  - agendas.csv:   trainer ; agenda                              (per fysio)

Uitvoer:
  - werklijst.csv: één regel per declaratie, met code en status
  - geen_product.csv: regels zonder product, niet gedeclareerd, om na te kijken

Codes per les, op basis van het aantal indicatie-cliënten in die les:
  1 -> 1000, 2 -> 1316, 3 -> 1317, 4 -> 1318, 5 of meer -> 1319
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import openpyxl

GEEN_PRODUCT = "Geen product gekoppeld"
CODES = {1: "1000", 2: "1316", 3: "1317", 4: "1318"}
CODE_VIJF_OF_MEER = "1319"

WERKLIJST_KOLOMMEN = [
    "agenda", "datum", "tijd", "les", "patient_nr", "naam", "product",
    "code", "aantal_in_les", "status", "ingevoerd", "controle",
]


def code_voor(aantal):
    """Geeft de declaratiecode voor een les met dit aantal indicatie-cliënten."""
    if aantal < 1:
        raise ValueError("een les moet minstens één indicatie-cliënt hebben")
    if aantal >= 5:
        return CODE_VIJF_OF_MEER
    return CODES[aantal]


def _datum(waarde):
    if isinstance(waarde, datetime):
        return waarde.date().isoformat()
    if isinstance(waarde, date):
        return waarde.isoformat()
    return str(waarde).strip()


def lees_declaratielijst(pad):
    """Leest de regels uit het tabblad 'Declaratie (aanwezig)' van de Trainin-export."""
    wb = openpyxl.load_workbook(pad, data_only=True)
    if "Declaratie (aanwezig)" not in wb.sheetnames:
        raise ValueError("tabblad 'Declaratie (aanwezig)' niet gevonden")
    ws = wb["Declaratie (aanwezig)"]
    rijen = []
    # Rij 1-4 zijn titel en kopregel; gegevens beginnen op rij 5
    for r in ws.iter_rows(min_row=5, values_only=True):
        if not r[0]:
            continue
        naam, product, datum, _dag, tijd, les, trainer, opmerking = (list(r) + [None] * 8)[:8]
        rijen.append({
            "naam": str(naam).strip(),
            "product": str(product or "").strip(),
            "datum": _datum(datum),
            "tijd": str(tijd or "").strip(),
            "les": str(les or "").strip(),
            "trainer": str(trainer or "").strip(),
            "opmerking": str(opmerking or "").strip(),
        })
    return rijen


def lees_csv_dict(pad, sleutel, waarde):
    tekst = Path(pad).read_bytes().decode("utf-8-sig", errors="strict")
    kopregel = tekst.split("\n", 1)[0]
    scheiding = ";" if kopregel.count(";") >= kopregel.count(",") else ","
    rijen = csv.DictReader(tekst.splitlines(), delimiter=scheiding)
    uit = {}
    for r in rijen:
        if not r.get(sleutel):
            continue
        sleutelwaarde = r[sleutel].strip()
        if sleutelwaarde in uit:
            # Twee regels met dezelfde naam: niet raden welke cliënt bedoeld is
            raise ValueError(f"'{sleutelwaarde}' staat dubbel in {pad}; maak de naam uniek")
        uit[sleutelwaarde] = (r[waarde] or "").strip()
    return uit


def bouw_werklijst(rijen, koppeling, agendas, aantallen=None):
    """Geeft (werklijst, regels zonder product) terug.

    aantallen: optioneel dict (datum, tijd, les) -> aantal voor de code; standaard het aantal regels.
    De code hoort bij de les, niet bij de trainer.
    """
    zonder_product = [r for r in rijen if r["product"] == GEEN_PRODUCT]
    met_product = [r for r in rijen if r["product"] != GEEN_PRODUCT]

    sessies = defaultdict(list)
    for r in met_product:
        sessies[(r["datum"], r["tijd"], r["les"])].append(r)

    werklijst = []
    for (datum, tijd, les), leden in sessies.items():
        aantal = (aantallen or {}).get((datum, tijd, les), len(leden))
        code = code_voor(aantal)
        for r in leden:
            nr = koppeling.get(r["naam"], "")
            agenda = agendas.get(r["trainer"], "")
            if not agenda:
                status = "ontbreekt agenda voor trainer"
            else:
                status = "klaar"
            werklijst.append({
                "agenda": agenda or f"ONBEKEND ({r['trainer']})",
                "datum": datum, "tijd": tijd, "les": les,
                "patient_nr": nr, "naam": r["naam"], "product": r["product"],
                "code": code, "aantal_in_les": aantal,
                "status": status, "ingevoerd": "", "controle": "",
            })

    werklijst.sort(key=lambda w: (w["agenda"], w["datum"], w["tijd"], w["naam"]))
    return werklijst, zonder_product


def schrijf_csv(pad, rijen, kolommen):
    with open(pad, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=kolommen, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rijen)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lijst", required=True, help="Trainin-export (.xlsx)")
    parser.add_argument("--koppeling", required=True, help="csv: naam;patient_nr")
    parser.add_argument("--agendas", required=True, help="csv: trainer;agenda")
    parser.add_argument("--uit", required=True, help="pad voor werklijst.csv")
    args = parser.parse_args(argv)

    rijen = lees_declaratielijst(args.lijst)
    koppeling = lees_csv_dict(args.koppeling, "naam", "patient_nr")
    agendas = lees_csv_dict(args.agendas, "trainer", "agenda")
    werklijst, zonder_product = bouw_werklijst(rijen, koppeling, agendas)

    schrijf_csv(args.uit, werklijst, WERKLIJST_KOLOMMEN)
    uit_geel = Path(args.uit).with_name("geen_product.csv")
    schrijf_csv(uit_geel, zonder_product, ["naam", "datum", "tijd", "les", "trainer", "opmerking"])

    telling = defaultdict(int)
    for w in werklijst:
        telling[w["status"]] += 1
    print(f"{len(werklijst)} declaraties -> {args.uit}")
    for status, n in sorted(telling.items()):
        print(f"  {status}: {n}")
    print(f"{len(zonder_product)} regels zonder product -> {uit_geel} (niet gedeclareerd)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
