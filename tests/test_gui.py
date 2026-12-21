import tempfile
import unittest
from pathlib import Path

import openpyxl

import gui


def maak_export(map_):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Sessie starttijd", "Sessie eindtijd", "Voornaam", "Achternaam", "Sessie",
               "Trainer", "Deelnemers aanwezig", "Klantgroep"])
    ws.append(["2026-12-17 09:00:00", "2026-12-17 10:00:00", "Anna", "Test", "Rugschool", "Frank", 1, "Indicatie"])
    ws.append(["2026-12-17 09:00:00", "2026-12-17 10:00:00", "Ben", "Test", "Rugschool", "Frank", 1, "Abonnement"])
    pad = Path(map_) / "export.xlsx"
    wb.save(pad)
    return pad


class DraaiTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        base = Path(self.d.name)
        self.export = maak_export(base)
        self.koppeling = base / "koppeling.csv"
        self.koppeling.write_text("naam;patient_nr\nAnna Test;999001\n", encoding="utf-8")
        self.agendas = base / "agendas.csv"
        self.agendas.write_text("trainer;agenda\nFrank;Agenda Test\n", encoding="utf-8")
        self.uit = base / "dagen"

    def tearDown(self):
        self.d.cleanup()

    def draai(self, datum="2026-12-17"):
        return gui.draai(str(self.export), str(self.koppeling), str(self.agendas),
                         datum, "sessie", str(self.uit))

    def test_werkt_en_telt_abonnement_mee(self):
        gelukt, tekst = self.draai()
        self.assertTrue(gelukt)
        self.assertIn("Klaar voor invoer: 1", tekst)
        self.assertIn("code 1316", tekst)  # 2 aanwezigen in de les (1 indicatie + 1 abonnement) -> 1316
        self.assertTrue((self.uit / "werklijst_2026-12-17.csv").exists())

    def test_ongeldige_datum(self):
        gelukt, tekst = self.draai("17-12-2026")
        self.assertFalse(gelukt)
        self.assertIn("JJJJ-MM-DD", tekst)

    def test_leeg_koppelingsveld_is_toegestaan(self):
        gelukt, tekst = gui.draai(str(self.export), "", str(self.agendas), "2026-12-17", "sessie", str(self.uit))
        self.assertTrue(gelukt, tekst)

    def test_opgegeven_koppeling_die_ontbreekt_geeft_melding(self):
        gelukt, tekst = gui.draai(str(self.export), str(self.uit / "geen.csv"), str(self.agendas),
                                  "2026-12-17", "sessie", str(self.uit))
        self.assertFalse(gelukt)
        self.assertIn("koppeling.csv", tekst)

    def test_ontbrekend_bestand_geeft_melding_geen_crash(self):
        gelukt, tekst = gui.draai("bestaat_niet.xlsx", str(self.koppeling), str(self.agendas),
                                  "2026-12-17", "sessie", str(self.uit))
        self.assertFalse(gelukt)
        self.assertIn("Kies een bestand", tekst)


if __name__ == "__main__":
    unittest.main()
