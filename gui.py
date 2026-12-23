#!/usr/bin/env python3
"""Venster voor het dagoverzicht: zonder opdrachtprompt.

Start: dubbelklik op start_dagoverzicht.bat (of: python gui.py).
Kies de bestanden, de datum en klik op 'Maak overzicht'. Het resultaat komt in het venster,
en de bestanden komen in de uitvoermap. Er wordt niets in Intramed ingevoerd.
"""
import contextlib
import io
import re
import sys
from datetime import date
from pathlib import Path

import dagrun

# Naast een .exe is de map van het programma de map van de .exe; anders de map van het script.
HIER = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATUM_PATROON = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def draai(lijst, koppeling, agendas, datum, formaat, uit, hele_dagen=False):
    """Voert het dagoverzicht uit. Geeft (gelukt, tekst voor in het venster)."""
    if not DATUM_PATROON.match(datum or ""):
        return False, "De datum moet in de vorm JJJJ-MM-DD staan, bijvoorbeeld 2026-12-17."
    lijsten = [lijst] if isinstance(lijst, str) else list(lijst)
    controle = [("Trainin-export", pad) for pad in lijsten] + [("agendas.csv", agendas)]
    if koppeling:
        controle.append(("koppeling.csv", koppeling))
    for naam, pad in controle:
        if not pad or not Path(pad).is_file():
            return False, (f"Kies een bestand bij '{naam}'.\n"
                           f"Dit veld is nu leeg of wijst niet naar een bestand: {pad or '(leeg)'}")
    if not uit:
        return False, "Kies een uitvoermap."
    lijsten = [lijst] if isinstance(lijst, str) else list(lijst)
    argv = ["--lijst", *lijsten, "--agendas", agendas,
            "--datum", datum, "--uit", uit, "--formaat", formaat]
    if hele_dagen:
        argv.append("--hele-dagen")
    if koppeling:
        argv += ["--koppeling", koppeling]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code = dagrun.main(argv)
    except Exception as fout:  # fout tonen in het venster, niet laten crashen
        return False, f"Er ging iets mis:\n{fout}"
    return code == 0, buf.getvalue()


def start():
    import os
    import tkinter as tk
    from tkinter import filedialog, scrolledtext

    venster = tk.Tk()
    venster.title("Dagoverzicht Trainin / Intramed")
    venster.geometry("820x560")

    def standaard(naam):
        pad = HIER / naam
        return str(pad) if pad.exists() else ""

    velden = {
        "lijst": tk.StringVar(value=""),
        "koppeling": tk.StringVar(value=standaard("koppeling.csv")),
        "agendas": tk.StringVar(value=standaard("agendas_ronde1.csv")),
        "datum": tk.StringVar(value=date.today().isoformat()),
        "formaat": tk.StringVar(value="sessie"),
        "uit": tk.StringVar(value=str(HIER / "dagen")),
    }

    def kies(sleutel, titel, typen):
        pad = filedialog.askopenfilename(title=titel, filetypes=typen)
        if pad:
            velden[sleutel].set(pad)

    def kies_map():
        pad = filedialog.askdirectory(title="Kies de uitvoermap")
        if pad:
            velden["uit"].set(pad)

    rij = 0
    def regel(tekst, sleutel, knop=None):
        nonlocal rij
        tk.Label(venster, text=tekst, anchor="w", width=22).grid(row=rij, column=0, sticky="w", padx=8, pady=3)
        tk.Entry(venster, textvariable=velden[sleutel], width=70).grid(row=rij, column=1, sticky="we", padx=4)
        if knop:
            tk.Button(venster, text="Kies...", command=knop).grid(row=rij, column=2, padx=8)
        rij += 1

    regel("Trainin-export (xlsx/csv)", "lijst",
          lambda: kies("lijst", "Kies de export", [("Excel of CSV", "*.xlsx *.csv"), ("Alle bestanden", "*.*")]))
    regel("koppeling.csv", "koppeling",
          lambda: kies("koppeling", "Kies koppeling.csv", [("CSV", "*.csv"), ("Alle bestanden", "*.*")]))
    regel("agendas.csv", "agendas",
          lambda: kies("agendas", "Kies agendas.csv", [("CSV", "*.csv"), ("Alle bestanden", "*.*")]))
    regel("Datum (JJJJ-MM-DD)", "datum")
    regel("Formaat export", "formaat")
    regel("Uitvoermap", "uit", kies_map)

    tk.Label(venster, text="Formaat: 'sessie' voor het sessie-overzicht, 'declaratie' voor het oude tabblad.",
             anchor="w", fg="#555").grid(row=rij, column=0, columnspan=3, sticky="w", padx=8)
    rij += 1

    tekstvak = scrolledtext.ScrolledText(venster, height=20, wrap="word", font=("Consolas", 10))
    tekstvak.grid(row=rij + 1, column=0, columnspan=3, sticky="nsew", padx=8, pady=8)

    def maak():
        tekstvak.delete("1.0", "end")
        tekstvak.insert("end", "Bezig...\n")
        venster.update_idletasks()
        gelukt, tekst = draai(velden["lijst"].get(), velden["koppeling"].get(), velden["agendas"].get(),
                              velden["datum"].get().strip(), velden["formaat"].get(), velden["uit"].get())
        tekstvak.delete("1.0", "end")
        tekstvak.insert("end", tekst if gelukt else tekst + "\n")

    def open_map():
        uit = velden["uit"].get()
        if os.path.isdir(uit):
            os.startfile(uit)  # alleen op Windows

    knoppen = tk.Frame(venster)
    knoppen.grid(row=rij, column=0, columnspan=3, sticky="w", padx=8, pady=6)
    tk.Button(knoppen, text="Maak overzicht", command=maak, width=18).pack(side="left", padx=4)
    tk.Button(knoppen, text="Open uitvoermap", command=open_map, width=18).pack(side="left", padx=4)

    venster.columnconfigure(1, weight=1)
    venster.rowconfigure(rij + 1, weight=1)
    venster.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test-draai":
        print(draai(*sys.argv[2:8])[1])
    else:
        start()
