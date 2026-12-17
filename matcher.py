#!/usr/bin/env python3
"""Koppelt deelnemers uit Training groepen aan patiëntdossiers in Intramed.

Draait volledig lokaal. Er wordt niets verstuurd en niets in Intramed geschreven.

Stap 1 - voorstel:
    python matcher.py voorstel --groepen groepen.csv --patienten patienten.csv --uit voorstel.csv

Stap 2 - na handmatige controle (kolom 'goedgekeurd' op 'ja' zetten):
    python matcher.py invoer --voorstel voorstel.csv --uit klaar_voor_invoer.csv
"""
import argparse
import csv
import difflib
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

TITELS = {"dr", "drs", "mw", "dhr", "prof", "ir"}

DREMPEL_ZEKER = 0.97
DREMPEL_NAAM = 0.85          # hieronder: geen match
DREMPEL_TWEEDE_KANDIDAAT = 0.90

DATUMFORMATEN = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d")

VOORSTEL_KOLOMMEN = [
    "groep_id", "groep_naam", "datum", "tijd",
    "deelnemer_naam", "deelnemer_geboortedatum",
    "status", "patient_nr", "patient_naam", "score", "toelichting",
    "goedgekeurd",
]


def lees_tekst(pad):
    """Leest utf-8; valt terug op cp1252 als Excel het bestand zo heeft opgeslagen."""
    raw = Path(pad).read_bytes()
    for codering in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(codering)
        except UnicodeDecodeError:
            pass
    raise ValueError(f"{pad}: onbekende tekencodering")


def lees_csv(pad):
    """Leest een CSV. Scheidingsteken wordt bepaald aan de hand van de kopregel."""
    tekst = lees_tekst(pad)
    kopregel = tekst.split("\n", 1)[0]
    scheidingsteken = ";" if kopregel.count(";") >= kopregel.count(",") else ","
    return list(csv.DictReader(tekst.splitlines(), delimiter=scheidingsteken))


def schrijf_csv(pad, rijen, kolommen):
    # utf-8-sig met puntkomma: opent goed in Excel op Windows
    with open(pad, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=kolommen, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rijen)


def normaliseer(naam):
    """Kleine letters, geen accenten, geen leestekens, geen titels."""
    s = unicodedata.normalize("NFKD", naam or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z\s]", " ", s.lower())
    woorden = [w for w in s.split() if w not in TITELS]
    return " ".join(woorden)


def normaliseer_datum(waarde):
    """Zet een datum om naar JJJJ-MM-DD. Onbekende formaten blijven ongewijzigd.

    Let op: tweecijferige jaartallen worden bewust niet ondersteund,
    omdat '58' niet eenduidig is (1958 of 2058).
    """
    s = (waarde or "").strip()
    for formaat in DATUMFORMATEN:
        try:
            return datetime.strptime(s, formaat).date().isoformat()
        except ValueError:
            pass
    return s


def zoek_patient(deelnemer, patienten):
    """Geeft (status, patiënt, score, toelichting) terug voor één deelnemer."""
    naam = normaliseer(deelnemer.get("naam", ""))
    geboorte = normaliseer_datum(deelnemer.get("geboortedatum"))
    if not naam:
        return "geen_match", None, 0.0, "lege naam in groepsexport"

    kandidaten = []
    for p in patienten:
        p_geboorte = normaliseer_datum(p.get("geboortedatum"))
        score = difflib.SequenceMatcher(None, naam, normaliseer(p.get("naam", ""))).ratio()
        zelfde_geboorte = bool(geboorte) and geboorte == p_geboorte
        # Een patiënt met een andere, bekende geboortedatum past niet bij deze deelnemer
        strijdig = bool(geboorte) and bool(p_geboorte) and geboorte != p_geboorte
        kandidaten.append({"score": score, "zelfde": zelfde_geboorte,
                           "strijdig": strijdig, "patient": p})

    if not kandidaten:
        return "geen_match", None, 0.0, "patiëntenlijst is leeg"

    # Eerst op naam filteren, dan pas sorteren: een toevallig gelijke geboortedatum
    # mag nooit een patiënt met een totaal andere naam boven een goede naamsmatch zetten
    beste_naamscore = max(k["score"] for k in kandidaten)
    kandidaten = [k for k in kandidaten if k["score"] >= DREMPEL_NAAM]
    if not kandidaten:
        return "geen_match", None, beste_naamscore, "geen patiënt met vergelijkbare naam"

    # Een patiënt met dezelfde geboortedatum gaat voor, daarna de naamscore
    kandidaten.sort(key=lambda k: (k["zelfde"], k["score"]), reverse=True)
    beste = kandidaten[0]
    beste_score, beste_patient = beste["score"], beste["patient"]

    # Ambigu alleen als een andere patiënt die niet door de geboortedatum is uitgesloten
    # ook sterk op de naam lijkt
    andere_mogelijk = [
        k for k in kandidaten[1:]
        if not k["strijdig"] and k["score"] >= DREMPEL_TWEEDE_KANDIDAAT
    ]
    if andere_mogelijk:
        return "controleren", beste_patient, beste_score, "meerdere patiënten met vergelijkbare naam"

    if not geboorte:
        return "controleren", beste_patient, beste_score, "geen geboortedatum in groepsexport"

    if beste["zelfde"] and beste_score >= DREMPEL_ZEKER:
        return "zeker", beste_patient, beste_score, "naam en geboortedatum komen overeen"

    if beste["zelfde"]:
        return "controleren", beste_patient, beste_score, "geboortedatum klopt, naam wijkt iets af"

    return "controleren", beste_patient, beste_score, "geboortedatum komt niet overeen"


def maak_voorstel(groepen, patienten):
    rijen = []
    for rij in groepen:
        status, patient, score, toelichting = zoek_patient(
            {"naam": rij.get("deelnemer_naam"), "geboortedatum": rij.get("deelnemer_geboortedatum")},
            patienten,
        )
        rijen.append({
            "groep_id": rij.get("groep_id", ""),
            "groep_naam": rij.get("groep_naam", ""),
            "datum": rij.get("datum", ""),
            "tijd": rij.get("tijd", ""),
            "deelnemer_naam": rij.get("deelnemer_naam", ""),
            "deelnemer_geboortedatum": rij.get("deelnemer_geboortedatum", ""),
            "status": status,
            "patient_nr": patient.get("patient_nr", "") if patient else "",
            "patient_naam": patient.get("naam", "") if patient else "",
            "score": f"{score:.2f}",
            "toelichting": toelichting,
            "goedgekeurd": "",
        })
    return rijen


def cmd_voorstel(args):
    groepen = lees_csv(args.groepen)
    patienten = lees_csv(args.patienten)
    voorstel = maak_voorstel(groepen, patienten)
    schrijf_csv(args.uit, voorstel, VOORSTEL_KOLOMMEN)

    telling = {}
    for r in voorstel:
        telling[r["status"]] = telling.get(r["status"], 0) + 1
    print(f"{len(voorstel)} regels verwerkt -> {args.uit}")
    for status in ("zeker", "controleren", "geen_match"):
        print(f"  {status}: {telling.get(status, 0)}")
    print("Zet in de kolom 'goedgekeurd' op 'ja' wat klopt, en draai daarna de stap 'invoer'.")


def cmd_invoer(args):
    voorstel = lees_csv(args.voorstel)
    klaar = [
        r for r in voorstel
        if (r.get("goedgekeurd") or "").strip().lower() == "ja"
        and r.get("status") in ("zeker", "controleren")
        and r.get("patient_nr")
    ]
    schrijf_csv(args.uit, klaar, VOORSTEL_KOLOMMEN)
    print(f"{len(klaar)} goedgekeurde regels -> {args.uit}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="stap", required=True)

    p1 = sub.add_parser("voorstel", help="maak een voorstel met matches")
    p1.add_argument("--groepen", required=True)
    p1.add_argument("--patienten", required=True)
    p1.add_argument("--uit", required=True)
    p1.set_defaults(func=cmd_voorstel)

    p2 = sub.add_parser("invoer", help="bewaar alleen de goedgekeurde regels")
    p2.add_argument("--voorstel", required=True)
    p2.add_argument("--uit", required=True)
    p2.set_defaults(func=cmd_invoer)

    args = parser.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
