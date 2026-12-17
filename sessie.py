"""Leest het sessie-overzicht (export met kolom 'Deelnemers aanwezig' en 'Klantgroep').

Declareren: alleen aanwezig (1) met Klantgroep 'Indicatie'.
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


def lees_sessie_export(pad):
    """Geeft (declarabele rijen, aantallen per les, aantal overgeslagen regels).

    aantallen: (datum, tijd, les, trainer) -> aantal aanwezigen, ongeacht abonnement of indicatie.
    Declarabel: aanwezig én Klantgroep = Indicatie.
    """
    declarabel, aantallen, overgeslagen = [], {}, 0
    for r in _lees_rijen(pad):
        if not r.get("Voornaam") and not r.get("Achternaam"):
            continue
        if (r.get("Deelnemers aanwezig") or "").strip() != "1":
            overgeslagen += 1
            continue
        start = _starttijd(r["Sessie starttijd"])
        les = (r.get("Sessie") or "").strip()
        trainer = (r.get("Trainer") or "").strip()
        sleutel = (start.date().isoformat(), start.strftime("%H:%M"), les, trainer)
        aantallen[sleutel] = aantallen.get(sleutel, 0) + 1
        if (r.get("Klantgroep") or "").strip() != "Indicatie":
            continue
        declarabel.append({
            "naam": f"{r['Voornaam'].strip()} {r['Achternaam'].strip()}".strip(),
            "product": SESSIE_PRODUCT,
            "datum": sleutel[0], "tijd": sleutel[1], "les": les, "trainer": trainer,
            "opmerking": "",
        })
    return declarabel, aantallen, overgeslagen
