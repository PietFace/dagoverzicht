import tempfile
import unittest
from pathlib import Path

from sessie import lees_sessie_export

KOP = "Sessie starttijd\tSessie eindtijd\tVoornaam\tAchternaam\tSessie\tTrainer\tDeelnemers aanwezig\tKlantgroep\n"


def schrijf(tekst):
    d = tempfile.TemporaryDirectory()
    pad = Path(d.name) / "s.csv"
    pad.write_text(tekst, encoding="utf-8")
    return d, pad


class SessieTests(unittest.TestCase):
    def test_alleen_aanwezig_en_indicatie(self):
        d, pad = schrijf(KOP +
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tAnna\tTest\tRG24 Fitness\tFrank\t1\tIndicatie\n"
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tBen\tTest\tRG24 Fitness\tFrank\t0\tIndicatie\n"
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tCas\tTest\tRG24 Fitness\tFrank\t1\t\n")
        with d:
            mee, aantallen, overgeslagen = lees_sessie_export(pad)
        self.assertEqual([m["naam"] for m in mee], ["Anna Test"])
        self.assertEqual(overgeslagen, 1)
        self.assertEqual(list(aantallen.values()), [2])  # Anna + Cas (abonnement telt mee voor de code)

    def test_tijd_en_datum(self):
        d, pad = schrijf(KOP +
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tAnna\tTest\tRG24 Fitness\tFrank\t1\tIndicatie\n")
        with d:
            mee, _, _ = lees_sessie_export(pad)
        self.assertEqual((mee[0]["datum"], mee[0]["tijd"]), ("2026-12-17", "09:00"))
        self.assertEqual(mee[0]["trainer"], "Frank")

    def test_lege_regels_worden_genegeerd(self):
        d, pad = schrijf(KOP + "\t\t\t\t\t\t\t\n")
        with d:
            mee, aantallen, overgeslagen = lees_sessie_export(pad)
        self.assertEqual((mee, aantallen, overgeslagen), ([], {}, 0))


if __name__ == "__main__":
    unittest.main()


class SamenvoegenTests(unittest.TestCase):
    def test_zelfde_regel_in_twee_bestanden_telt_een_keer(self):
        from sessie import combineer_sessie, lees_sessie_sets
        d = tempfile.TemporaryDirectory()
        base = Path(d.name)
        regel = ("2026-12-17 09:00:00\t2026-12-17 10:00:00\tAnna\tTest\tRug\tFrank\t1\tIndicatie\n")
        (base / "a.csv").write_text(KOP + regel, encoding="utf-8")
        (base / "b.csv").write_text(KOP + regel + regel.replace("Anna", "Ben"), encoding="utf-8")
        with d:
            res = combineer_sessie([lees_sessie_sets(base / "a.csv"), lees_sessie_sets(base / "b.csv")])
        rijen, aantallen, _ = res
        self.assertEqual(sorted(r["naam"] for r in rijen), ["Anna Test", "Ben Test"])
        self.assertEqual(list(aantallen.values()), [2])


class CreditproductTests(unittest.TestCase):
    def test_alleen_indicatie_in_creditproduct_wordt_gedeclareerd(self):
        kop = "Sessie starttijd\tSessie eindtijd\tVoornaam\tAchternaam\tSessie\tTrainer\tDeelnemers aanwezig\tKlantgroep\tCreditproduct\n"
        d, pad = schrijf(kop +
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tAnna\tTest\tRG24\tFrank\t1\tIndicatie\tRG24 Sporten op indicatie | 1x per week\n"
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tBen\tTest\tRG24\tFrank\t1\tIndicatie\tRG24 Abonnement | 1 keer per week\n"
            "2026-12-17 09:00:00\t2026-12-17 10:00:00\tCas\tTest\tRG24\tFrank\t1\t\tRG24 Abonnement | 2 keer per week\n")
        with d:
            mee, aantallen, _ = lees_sessie_export(pad)
        self.assertEqual([m["naam"] for m in mee], ["Anna Test"])
        self.assertEqual(list(aantallen.values()), [3])  # alle aanwezigen tellen voor de code
