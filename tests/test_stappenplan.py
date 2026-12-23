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

    def test_grens_van_30_procent(self):
        datums = [f"2026-{m:02d}-{d:02d}" for m, d in
                  [(10, 1), (10, 8), (10, 15), (10, 22), (10, 29), (11, 5), (11, 12), (11, 19), (11, 26), (12, 3)]]
        rijen = [rij("A", d) for d in datums] + [rij("Drie", d) for d in datums[::4]] + [rij("Twee", d) for d in datums[2:7:4]]
        telling = {}
        for s in stappenplan(rijen, {}):
            telling[(s["naam"], s["actie"])] = telling.get((s["naam"], s["actie"]), 0) + 1
        self.assertEqual(telling, {("A", "blok"): 10, ("Drie", "blok"): 3, ("Drie", "verwijderen"): 7,
                                   ("Twee", "toevoegen"): 2})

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
    DATUMS = ["2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22"]

    def tekst(self, rijen):
        from stappenplan import maak_instructie
        return maak_instructie(stappenplan(rijen, {}))

    def test_eruit_erbij_en_iedereen_per_dag(self):
        rijen = [rij("A", d) for d in self.DATUMS] + [rij("B", d) for d in self.DATUMS if d != "2026-12-08"]
        tekst = self.tekst(rijen + [rij("C", "2026-12-08")])
        self.assertIn("VASTE GROEP (2), bij elke training neerzetten:\n        A\n        B\n", tekst)
        self.assertIn("--- dinsdag 08-12-2026 ---\n   Eruit halen:\n      - B\n   Erbij zetten:\n      + C\n"
                      "   Iedereen die er moet staan (2):\n        A\n        C\n", tekst)

    def test_vaste_groep_pas_bij_meer_dan_twee(self):
        self.assertNotIn("VASTE GROEP", self.tekst([rij("A", d) for d in self.DATUMS[:2]]))
        self.assertIn("VASTE GROEP", self.tekst([rij("A", d) for d in self.DATUMS[:3]]))

    def test_zelfde_les_en_tijd_op_andere_weekdag_is_andere_groep(self):
        ma, do = ["2026-11-30", "2026-12-07", "2026-12-14"], ["2026-12-03", "2026-12-10", "2026-12-17"]
        plan = stappenplan([rij("A", d) for d in ma] + [rij("B", d) for d in do], {})
        self.assertEqual({s["actie"] for s in plan}, {"blok"})
        tekst = self.tekst([rij("A", d) for d in ma] + [rij("B", d) for d in do])
        self.assertIn("maandag 09:00 - Rug: 3 keer", tekst)
        self.assertIn("donderdag 09:00 - Rug: 3 keer", tekst)


class PeriodeTests(unittest.TestCase):
    VAST = {"A", "B", "C", "D", "E"}

    def verdeel(self, sessies):
        from stappenplan import verdeel_in_periodes
        return verdeel_in_periodes(sessies)

    def test_losse_uitzonderingen_geven_geen_nieuwe_periode(self):
        sessies = [set(self.VAST) for _ in range(10)]
        sessies[2] -= {"A"}
        sessies[5] = {"C"}
        sessies[7] |= {"X"}
        self.assertEqual(self.verdeel(sessies), [(0, 10)])

    def test_blijvende_wisseling_geeft_twee_periodes(self):
        sessies = [self.VAST | {"Oud1", "Oud2"}] * 5 + [self.VAST | {"Nieuw1", "Nieuw2"}] * 5
        self.assertEqual(self.verdeel(sessies), [(0, 5), (5, 10)])

    def test_korte_reeks_blijft_heel(self):
        self.assertEqual(self.verdeel([{"A"}, {"B"}]), [(0, 2)])
        self.assertEqual(self.verdeel([{"A"}] * 2 + [{"B"}] * 2), [(0, 4)])

    def test_instructie_toont_periodes_en_wijziging(self):
        from stappenplan import maak_instructie
        datums = [f"2026-10-{d:02d}" for d in (1, 8, 15, 22, 29)] + [f"2026-11-{d:02d}" for d in (5, 12, 19, 26)] + ["2026-12-03"]
        rijen = [rij(n, d) for i, d in enumerate(datums)
                 for n in ["A"] + (["Oud1", "Oud2"] if i < 5 else ["Nieuw1", "Nieuw2"])]
        plan = stappenplan(rijen, {})
        self.assertEqual({s["actie"] for s in plan}, {"blok"})
        tekst = maak_instructie(plan)
        self.assertIn("PERIODE 2: 05-11-2026 t/m 03-12-2026 (5 keer)", tekst)
        self.assertIn("Anders dan de vorige periode:\n      - Oud1\n      - Oud2\n      + Nieuw1\n      + Nieuw2\n", tekst)


class HeleDagenTests(unittest.TestCase):
    DATUMS = ["2026-12-03", "2026-12-10", "2026-12-17"]

    def maak(self, rijen):
        from stappenplan import maak_instructie
        plan = stappenplan(rijen, {}, hele_dagen=True)
        return plan, maak_instructie(plan, hele_dagen=True)

    def test_een_dag_onderverdeeld_per_uur(self):
        rijen = [rij("A", d) for d in self.DATUMS] + [dict(rij("B", d), tijd="10:00") for d in self.DATUMS[:2]]
        _, tekst = self.maak(rijen)
        self.assertIn("hele donderdag: 3 keer", tekst)
        self.assertIn("VASTE DAG (2), 1x neerzetten en dan de hele dag kopiëren:\n"
                      "   09:00 - Rug:\n        A\n   10:00 - Rug:\n        B\n", tekst)

    def test_blijvende_wisseling_in_een_groep_splitst_de_dag(self):
        from stappenplan import verdeel_in_periodes
        rest = {f"p{i}" for i in range(30)}
        self.assertEqual(verdeel_in_periodes([rest | {"Oud1", "Oud2"}] * 5 + [rest | {"Nieuw1", "Nieuw2"}] * 5),
                         [(0, 5), (5, 10)])

    def test_vervallen_les_moet_van_de_gekopieerde_dag_af(self):
        rijen = [rij("A", d) for d in self.DATUMS] + [dict(rij("B", d), tijd="10:00") for d in self.DATUMS[:2]]
        _, tekst = self.maak(rijen)
        self.assertIn("  [ 10:00 - Rug ]\n   Eruit halen:\n      - B\n", tekst[tekst.index("17-12-2026 ---"):])

    def test_zelfde_persoon_op_ander_uur_wordt_verplaatst(self):
        rijen = [rij("A", d) for d in self.DATUMS * 1] + [rij("B", d) for d in self.DATUMS]
        rijen += [rij("A", "2026-12-24"), dict(rij("B", "2026-12-24"), tijd="10:00")]
        plan, _ = self.maak(rijen)
        acties = {(s["tijd"], s["actie"]) for s in plan if s["naam"] == "B" and s["datum"] == "2026-12-24"}
        self.assertEqual(acties, {("09:00", "verwijderen"), ("10:00", "toevoegen")})


if __name__ == "__main__":
    unittest.main()
