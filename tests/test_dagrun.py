import csv
import tempfile
import unittest
from pathlib import Path

import declaratie
from dagrun import werklijst_voor_dag, schrijf_verslag


def regel(naam, datum, tijd, les, trainer, product="Indicatie"):
    return {"naam": naam, "product": product, "datum": datum, "tijd": tijd,
            "les": les, "trainer": trainer, "opmerking": ""}


class DagTests(unittest.TestCase):
    def setUp(self):
        self.rijen = [
            regel("A", "2026-12-16", "09:00", "Rug", "Frank"),
            regel("B", "2026-12-16", "09:00", "Rug", "Frank"),
            regel("C", "2026-12-17", "09:00", "Rug", "Frank"),
            regel("D", "2026-12-16", "10:00", "Nek", "Arjan", product="Geen product gekoppeld"),
        ]
        self.koppeling = {"A": "1", "B": "2", "C": "3"}
        self.agendas = {"Frank": "Pietersma, F.S.", "Arjan": "Pietersma, F.S."}

    def test_alleen_gekozen_dag(self):
        werklijst, _ = werklijst_voor_dag(self.rijen, self.koppeling, self.agendas, "2026-12-16")
        self.assertEqual({w["naam"] for w in werklijst}, {"A", "B"})

    def test_zonder_product_niet_in_werklijst(self):
        _, zonder = werklijst_voor_dag(self.rijen, self.koppeling, self.agendas, "2026-12-16")
        self.assertEqual([z["naam"] for z in zonder], ["D"])

    def test_code_per_les_blijft_gelden(self):
        werklijst, _ = werklijst_voor_dag(self.rijen, self.koppeling, self.agendas, "2026-12-16")
        self.assertTrue(all(w["code"] == "1316" for w in werklijst))

    def test_zonder_nummer_toch_klaar(self):
        rijen = self.rijen + [regel("E", "2026-12-16", "11:00", "Yoga", "Frank")]
        werklijst, _ = werklijst_voor_dag(rijen, self.koppeling, self.agendas, "2026-12-16")
        e = [w for w in werklijst if w["naam"] == "E"][0]
        self.assertEqual(e["status"], "klaar")
        self.assertEqual(e["patient_nr"], "")

    def test_twee_trainers_in_een_les_zelfde_code(self):
        # Zelfde les, twee trainers: de code hoort bij de les, niet bij de trainer
        rijen = [regel("A", "2026-12-16", "09:00", "Rug", "Frank"),
                 regel("B", "2026-12-16", "09:00", "Rug", "Arjan"),
                 regel("C", "2026-12-16", "09:00", "Rug", "Frank")]
        werklijst, _ = werklijst_voor_dag(rijen, {"A": "1", "B": "2", "C": "3"}, self.agendas, "2026-12-16")
        self.assertEqual({w["code"] for w in werklijst}, {"1317"})

    def test_verslag_begint_leeg(self):
        werklijst, _ = werklijst_voor_dag(self.rijen, self.koppeling, self.agendas, "2026-12-16")
        with tempfile.TemporaryDirectory() as d:
            pad = Path(d) / "v.csv"
            schrijf_verslag(pad, werklijst)
            with open(pad, encoding="utf-8-sig") as f:
                rijen = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual(len(rijen), 2)
        self.assertTrue(all(r["ingevoerd"] == "" for r in rijen))


class DubbeleNaamTests(unittest.TestCase):
    def test_dubbele_naam_geeft_fout(self):
        with tempfile.TemporaryDirectory() as d:
            pad = Path(d) / "k.csv"
            pad.write_text("naam;patient_nr\nJan;1\nJan;2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                declaratie.lees_csv_dict(pad, "naam", "patient_nr")

    def test_unieke_namen_werken(self):
        with tempfile.TemporaryDirectory() as d:
            pad = Path(d) / "k.csv"
            pad.write_text("naam;patient_nr\nJan;1\nPiet;2\n", encoding="utf-8")
            self.assertEqual(declaratie.lees_csv_dict(pad, "naam", "patient_nr"), {"Jan": "1", "Piet": "2"})


if __name__ == "__main__":
    unittest.main()
