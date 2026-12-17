import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import declaratie  # noqa: E402

IND = "Sporten op indicatie 1x p/w"
RIT = "Rittenkaart indicatie"


def regel(naam, product=IND, datum="2026-09-16", tijd="14:00", les="Groepstraining", trainer="Arjan"):
    return {"naam": naam, "product": product, "datum": datum, "tijd": tijd,
            "les": les, "trainer": trainer, "opmerking": ""}


class CodeTests(unittest.TestCase):
    def test_codes_per_aantal(self):
        self.assertEqual(declaratie.code_voor(1), "1000")
        self.assertEqual(declaratie.code_voor(2), "1316")
        self.assertEqual(declaratie.code_voor(3), "1317")
        self.assertEqual(declaratie.code_voor(4), "1318")
        self.assertEqual(declaratie.code_voor(5), "1319")
        self.assertEqual(declaratie.code_voor(9), "1319")

    def test_nul_cliënten_is_fout(self):
        with self.assertRaises(ValueError):
            declaratie.code_voor(0)


class WerklijstTests(unittest.TestCase):
    def setUp(self):
        self.agendas = {"Arjan": "Agenda Arjan", "Frank": "Agenda Frank"}
        self.koppeling = {"Anna A": "100", "Bert B": "101", "Cees C": "102"}

    def test_code_volgt_aantal_indicatie_in_les(self):
        rijen = [regel("Anna A"), regel("Bert B")]
        werk, _ = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual({w["code"] for w in werk}, {"1316"})
        self.assertEqual({w["aantal_in_les"] for w in werk}, {2})

    def test_rittenkaart_telt_mee(self):
        rijen = [regel("Anna A"), regel("Bert B", product=RIT)]
        werk, _ = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual({w["code"] for w in werk}, {"1316"})

    def test_geel_wordt_niet_gedeclareerd(self):
        rijen = [regel("Anna A"), regel("Bert B", product=declaratie.GEEN_PRODUCT)]
        werk, geel = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual(len(werk), 1)
        self.assertEqual(werk[0]["code"], "1000")
        self.assertEqual(len(geel), 1)

    def test_zonder_patientnummer_is_wel_klaar(self):
        rijen = [regel("Onbekend Persoon")]
        werk, _ = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual(werk[0]["status"], "klaar")
        self.assertEqual(werk[0]["patient_nr"], "")

    def test_onbekende_trainer_krijgt_geen_agenda(self):
        rijen = [regel("Anna A", trainer="Trainer X")]
        werk, _ = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual(werk[0]["status"], "ontbreekt agenda voor trainer")
        self.assertTrue(werk[0]["agenda"].startswith("ONBEKEND"))

    def test_klaar_als_alles_bekend_is(self):
        rijen = [regel("Anna A")]
        werk, _ = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual(werk[0]["status"], "klaar")
        self.assertEqual(werk[0]["agenda"], "Agenda Arjan")
        self.assertEqual(werk[0]["patient_nr"], "100")

    def test_aparte_sessies_worden_apart_geteld(self):
        rijen = [regel("Anna A", tijd="14:00"), regel("Bert B", tijd="15:00")]
        werk, _ = declaratie.bouw_werklijst(rijen, self.koppeling, self.agendas)
        self.assertEqual({w["code"] for w in werk}, {"1000"})


if __name__ == "__main__":
    unittest.main()
