import tempfile
import unittest
from pathlib import Path

from zoek import zoek

KOP = "Sessie starttijd;Voornaam;Achternaam;Sessie;Trainer;Deelnemers aanwezig;Klantgroep;Creditproduct\n"
IND, ABO = "Sporten op indicatie", "Abonnement"
DATUMS = ["2026-12-03", "2026-12-10", "2026-12-17"]


class ZoekTests(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.TemporaryDirectory()
        self.addCleanup(self.map.cleanup)

    def zoek(self, regels, term, **kw):
        pad = Path(self.map.name) / "e.csv"
        pad.write_text(KOP + "".join(f"{d} {t}:00;{v};{a};Rug;T;{n};Indicatie;{p}\n" for d, t, v, a, n, p in regels),
                       encoding="utf-8")
        return zoek([str(pad)], term, **kw)

    def test_toont_per_training_wat_te_doen(self):
        regels = [(d, "09:00", "Anna", "Test", 1, IND) for d in DATUMS]
        regels += [(DATUMS[0], "09:00", "Ben", "Test", 1, IND), (DATUMS[1], "09:00", "Ben", "Test", 0, IND)]
        gelukt, tekst = self.zoek(regels, "ben")
        self.assertTrue(gelukt)
        self.assertNotIn("ANNA", tekst)
        self.assertIn("Geboekt: 2 keer, aanwezig: 1 keer, te declareren: 1 keer", tekst)
        self.assertRegex(tekst, r"03-12-2026  aanwezig, code 1316 +niets doen, zit in de vaste groep")
        self.assertRegex(tekst, r"10-12-2026  afwezig +ERUIT HALEN")
        self.assertRegex(tekst, r"17-12-2026  niet geboekt +ERUIT HALEN")

    def test_abonnement_is_te_vinden_maar_hoeft_niets(self):
        _, tekst = self.zoek([(d, "09:00", "Cas", "Test", 1, ABO) for d in DATUMS], "cas")
        self.assertIn("te declareren: 0 keer", tekst)
        self.assertRegex(tekst, r"aanwezig, geen indicatie +niets doen\n")

    def test_losse_training_is_neerzetten(self):
        _, tekst = self.zoek([(DATUMS[0], "09:00", "Anna", "Test", 1, IND)], "anna")
        self.assertIn("NEERZETTEN", tekst)

    def test_accent_hoofdletters_en_volgorde_maken_niet_uit(self):
        regels = [(DATUMS[0], "09:00", "José", "de Vries", 1, IND)]
        self.assertTrue(self.zoek(regels, "VRIES jose")[0])

    def test_niets_of_niemand(self):
        regels = [(DATUMS[0], "09:00", "Anna", "Test", 1, IND)]
        self.assertFalse(self.zoek(regels, "  ")[0])
        self.assertIn("Niemand gevonden", self.zoek(regels, "xyz")[1])


if __name__ == "__main__":
    unittest.main()
