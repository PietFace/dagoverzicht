"""Leest het sessie-overzicht (export met kolom 'Deelnemers aanwezig' en 'Klantgroep').

Declareren: alleen aanwezig (1) met 'indicatie' in de kolom Creditproduct.
Abonnement wordt nooit gedeclareerd. Ontbreekt de kolom Creditproduct, dan geldt Klantgroep 'Indicatie'.
Code per les: op basis van ALLE aanwezigen in die les, abonnement en indicatie samen.
"""
import csv
from datetime import datetime
from pathlib import Path

import openpyxl

SESSIE_PRODUCT = "Indicatie (sessie-export)"


def _lees_rijen(pad):
    pad = Path(pad)
    if pad.suffix.lower() in (".xlsx", ".xlsm"):
        ws = openpyxl.load_workbook(pad, data_only=True).active
        rijen = list(ws.iter_rows(values_only=True))
        kop = [str(c or "").strip() for c in rijen[0]]
        return [dict(zip(kop, [("" if c is None else str(c)) for c in r])) for r in rijen[1:]]
    tekst = pad.read_bytes().decode("utf-8-sig")
    kopregel = tekst.split("\n", 1)[0]
    scheiding = max(["\t", ";", ","], key=kopregel.count)
    return list(csv.DictReader(tekst.splitlines(), delimiter=scheiding))


def _starttijd(waarde):
    if isinstance(waarde, datetime):
        return waarde
    return datetime.fromisoformat(str(waarde).strip())


def _is_indicatie(r):
    if "Creditproduct" in r:
        return "indicatie" in (r.get("Creditproduct") or "").lower()
    return (r.get("Klantgroep") or "").strip() == "Indicatie"


def lees_sessie_sets(pad):
    """Leest één export. Geeft (declarabele rijen, sets per les met aanwezige namen, overgeslagen).

    sets: (datum, tijd, les) -> set van namen van alle aanwezigen (abonnement én indicatie).
    Declarabel: aanwezig én 'indicatie' in Creditproduct (zonder die kolom: Klantgroep = Indicatie).
    """
    declarabel, sets, overgeslagen = [], {}, 0
    for r in _lees_rijen(pad):
        if not r.get("Voornaam") and not r.get("Achternaam"):
            continue
        if (r.get("Deelnemers aanwezig") or "").strip() != "1":
            overgeslagen += 1
            continue
        start = _starttijd(r["Sessie starttijd"])
        les = (r.get("Sessie") or "").strip()
        trainer = (r.get("Trainer") or "").strip()
        naam = f"{r['Voornaam'].strip()} {r['Achternaam'].strip()}".strip()
        sleutel = (start.date().isoformat(), start.strftime("%H:%M"), les)
        sets.setdefault(sleutel, set()).add(naam)
        if not _is_indicatie(r):
            continue
        declarabel.append({
            "naam": naam, "product": SESSIE_PRODUCT,
            "datum": sleutel[0], "tijd": sleutel[1], "les": les, "trainer": trainer,
            "opmerking": "",
        })
    return declarabel, sets, overgeslagen


def combineer_sessie(resultaten):
    """Voegt exports samen. Dezelfde regel uit meerdere bestanden telt één keer.

    Geeft (declarabele rijen, aantallen per les, overgeslagen).
    """
    uniek = {}
    sets = {}
    overgeslagen = 0
    for declarabel, per_les, over in resultaten:
        overgeslagen += over
        for r in declarabel:
            sleutel = (r["naam"], r["datum"], r["tijd"], r["les"], r["trainer"])
            uniek.setdefault(sleutel, r)
        for les, namen in per_les.items():
            sets.setdefault(les, set()).update(namen)
    return list(uniek.values()), {les: len(n) for les, n in sets.items()}, overgeslagen


def lees_sessie_export(pad):
    """Geeft (declarabele rijen, aantallen per les, aantal overgeslagen regels) voor één bestand."""
    return combineer_sessie([lees_sessie_sets(pad)])
