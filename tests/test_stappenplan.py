import unittest

from stappenplan import stappenplan


def rij(naam, datum):
    return {"naam": naam, "datum": datum, "tijd": "09:00", "les": "Rug", "trainer": "Frank"}


class StappenplanTests(unittest.TestCase):
    def setUp(self):
        # 4 sessies. A,B,C,D altijd aanwezig; E in 2 van de 4 (50%); F in 1 van de 4 (25%)
        self.rijen = []
        for datum in ["2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22"]:
            for naam in ["A", "B", "C", "D"]:
                self.rijen.append(rij(naam, datum))
        self.rijen += [rij("E", "2026-12-01"), rij("E", "2026-12-15"), rij("F", "2026-12-08")]
        self.koppeling = {"A": "1", "B": "2"}

    def _acties(self, datum):
        return {(s["actie"], s["naam"]): s for s in stappenplan(self.rijen, self.koppeling) if s["datum"] == datum}

    def test_vaste_kern_wordt_blok(self):
        s = self._acties("2026-12-01")
        self.assertIn(("blok", "A"), s)
        self.assertIn(("blok", "D"), s)

    def test_afwezige_kern_wordt_verwijderd(self):
        # B is in 3 van de 4 sessies (75%): vast, maar op 12-08 afwezig
        datums = ["2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22"]
        rijen = [rij("A", d) for d in datums] + [rij("B", d) for d in datums if d != "2026-12-08"]
        stap = stappenplan(rijen, {})
        self.assertIn(("verwijderen", "B", "2026-12-08"), [(s["actie"], s["naam"], s["datum"]) for s in stap])
        self.assertNotIn(("blok", "B", "2026-12-08"), [(s["actie"], s["naam"], s["datum"]) for s in stap])

    def test_kandidaat_voor_kern_bij_vaak_toevoegen(self):
        s = self._acties("2026-12-01")
        self.assertEqual(s[("toevoegen", "E")]["opmerking"], "kandidaat voor kern")

    def test_zeldzaam_toevoegen_geen_kandidaat(self):
        s = self._acties("2026-12-08")
        self.assertEqual(s[("toevoegen", "F")]["opmerking"], "")

    def test_patient_nr_uit_koppeling(self):
        s = self._acties("2026-12-01")
        self.assertEqual(s[("blok", "A")]["patient_nr"], "1")
        self.assertEqual(s[("blok", "D")]["patient_nr"], "")


if __name__ == "__main__":
    unittest.main()


class ToonStappenTests(unittest.TestCase):
    def test_toon_stappen_geeft_drie_kopjes(self):
        import io
        from contextlib import redirect_stdout
        from dagrun import toon_stappen
        plan = stappenplan([rij("A", "2026-12-01"), rij("A", "2026-12-08")], {"A": "1"})
        buf = io.StringIO()
        with redirect_stdout(buf):
            toon_stappen(plan, "2026-12-01")
        tekst = buf.getvalue()
        self.assertIn("Plakken in één keer: 1", tekst)
        self.assertIn("Uit de agenda halen: 0", tekst)
        self.assertIn("Los toevoegen: 0", tekst)


class InstructieTests(unittest.TestCase):
    def test_groep_over_meerdere_weken(self):
        from stappenplan import maak_instructie
        datums = ["2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22"]
        rijen = [rij(n, d) for d in datums for n in ["A", "B"]]
        tekst = maak_instructie(stappenplan(rijen, {}))
        self.assertIn("4 keer, 2026-12-01 t/m 2026-12-22", tekst)
        self.assertIn("VASTE GROEP (2): A, B", tekst)
        self.assertIn("A, B", tekst)

    def test_weghalen_en_toevoegen_per_datum(self):
        from stappenplan import maak_instructie
        datums = ["2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22"]
        rijen = [rij("A", d) for d in datums] + [rij("B", d) for d in datums if d != "2026-12-08"]
        rijen.append(rij("C", "2026-12-08"))
        tekst = maak_instructie(stappenplan(rijen, {}))
        self.assertIn("2026-12-08\n   Iedereen (2): A, C\n   Weghalen: B\n   Erbij:    C", tekst)
        self.assertIn("2026-12-01\n   Iedereen (2): A, B\n   Weghalen: niemand\n   Erbij:    niemand", tekst)


class ReeksDrempelTests(unittest.TestCase):
    def test_twee_keer_geen_vaste_groep(self):
        from stappenplan import maak_instructie
        rijen = [rij("A", "2026-12-01"), rij("A", "2026-12-08")]
        tekst = maak_instructie(stappenplan(rijen, {}))
        self.assertIn("losse trainingen", tekst)
        self.assertNotIn("VASTE GROEP", tekst)

    def test_drie_keer_wel_vaste_groep(self):
        from stappenplan import maak_instructie
        datums = ["2026-12-01", "2026-12-08", "2026-12-15"]
        rijen = [rij("A", d) for d in datums]
        tekst = maak_instructie(stappenplan(rijen, {}))
        self.assertIn("VASTE GROEP (1): A", tekst)
