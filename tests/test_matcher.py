import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matcher  # noqa: E402

PATIENTEN = [
    {"patient_nr": "1", "naam": "Jan de Vries", "geboortedatum": "1958-03-14"},
    {"patient_nr": "2", "naam": "Fatima El Amrani", "geboortedatum": "1971-11-02"},
    {"patient_nr": "3", "naam": "Ilse Smits", "geboortedatum": "1982-02-17"},
    {"patient_nr": "4", "naam": "Ilse Smit", "geboortedatum": "1979-12-04"},
]


class ZoekPatientTests(unittest.TestCase):
    def test_exacte_naam_en_geboorte_is_zeker(self):
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Jan de Vries", "geboortedatum": "1958-03-14"}, PATIENTEN)
        self.assertEqual(status, "zeker")
        self.assertEqual(p["patient_nr"], "1")

    def test_titel_en_accenten_worden_genegeerd(self):
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Mw. Fatimá El Amrani", "geboortedatum": "1971-11-02"}, PATIENTEN)
        self.assertEqual(status, "zeker")
        self.assertEqual(p["patient_nr"], "2")

    def test_andere_datumnotatie_geeft_zelfde_resultaat(self):
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Jan de Vries", "geboortedatum": "14-03-1958"}, PATIENTEN)
        self.assertEqual(status, "zeker")
        self.assertEqual(p["patient_nr"], "1")

    def test_zonder_geboortedatum_is_controleren(self):
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Jan de Vries", "geboortedatum": ""}, PATIENTEN)
        self.assertEqual(status, "controleren")

    def test_meerdere_vergelijkbare_namen_is_controleren(self):
        status, _, _, _ = matcher.zoek_patient(
            {"naam": "Ilse Smits", "geboortedatum": ""}, PATIENTEN)
        self.assertEqual(status, "controleren")

    def test_dubbele_naam_met_eigen_geboortedatum_is_zeker(self):
        # 'Ilse Smit' heeft een andere geboortedatum, dus is geen kandidaat
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Ilse Smits", "geboortedatum": "1982-02-17"}, PATIENTEN)
        self.assertEqual(status, "zeker")
        self.assertEqual(p["patient_nr"], "3")

    def test_geboortedatum_verschilt_is_controleren(self):
        status, p, _, toelichting = matcher.zoek_patient(
            {"naam": "Piet Janssen", "geboortedatum": "1949-07-30"},
            PATIENTEN + [{"patient_nr": "5", "naam": "Piet Janssen", "geboortedatum": "1949-07-03"}])
        self.assertEqual(status, "controleren")
        self.assertIn("geboortedatum", toelichting)

    def test_toevallig_gelijke_geboortedatum_verdringt_naamsmatch_niet(self):
        # Regressietest: een patiënt met andere naam maar dezelfde datum mag niet winnen
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Piet Janssen", "geboortedatum": "1949-07-30"},
            PATIENTEN + [
                {"patient_nr": "5", "naam": "Piet Janssen", "geboortedatum": "1949-07-03"},
                {"patient_nr": "9", "naam": "Klaas Visser", "geboortedatum": "1949-07-30"},
            ])
        self.assertEqual(status, "controleren")
        self.assertEqual(p["patient_nr"], "5")

    def test_onbekende_naam_is_geen_match(self):
        status, p, _, _ = matcher.zoek_patient(
            {"naam": "Onbekende Persoon", "geboortedatum": "1990-01-01"}, PATIENTEN)
        self.assertEqual(status, "geen_match")
        self.assertIsNone(p)

    def test_lege_naam_is_geen_match(self):
        status, _, _, _ = matcher.zoek_patient({"naam": "", "geboortedatum": ""}, PATIENTEN)
        self.assertEqual(status, "geen_match")


class DatumTests(unittest.TestCase):
    def test_notaties(self):
        self.assertEqual(matcher.normaliseer_datum("14-03-1958"), "1958-03-14")
        self.assertEqual(matcher.normaliseer_datum("14/03/1958"), "1958-03-14")
        self.assertEqual(matcher.normaliseer_datum("1958-03-14"), "1958-03-14")

    def test_tweecijferig_jaar_blijft_ongewijzigd(self):
        self.assertEqual(matcher.normaliseer_datum("14-03-58"), "14-03-58")


class InvoerTests(unittest.TestCase):
    def test_alleen_goedgekeurde_regels_gaan_door(self):
        with tempfile.TemporaryDirectory() as tmp:
            voorstel_pad = Path(tmp) / "voorstel.csv"
            uit_pad = Path(tmp) / "klaar.csv"
            rijen = [
                {"status": "zeker", "patient_nr": "1", "goedgekeurd": "ja"},
                {"status": "zeker", "patient_nr": "2", "goedgekeurd": ""},
                {"status": "geen_match", "patient_nr": "", "goedgekeurd": "ja"},
            ]
            matcher.schrijf_csv(voorstel_pad, rijen, matcher.VOORSTEL_KOLOMMEN)
            matcher.main(["invoer", "--voorstel", str(voorstel_pad), "--uit", str(uit_pad)])
            klaar = matcher.lees_csv(uit_pad)
        self.assertEqual([r["patient_nr"] for r in klaar], ["1"])


class CsvTests(unittest.TestCase):
    def test_cp1252_bestand_uit_excel_wordt_gelezen(self):
        with tempfile.TemporaryDirectory() as tmp:
            pad = Path(tmp) / "v.csv"
            pad.write_bytes("groep_id;toelichting\nG1;patiënten met vergelijkbare naam\n".encode("cp1252"))
            rijen = matcher.lees_csv(pad)
        self.assertEqual(rijen[0]["toelichting"], "patiënten met vergelijkbare naam")

    def test_komma_in_naam_breekt_puntkomma_bestand_niet(self):
        with tempfile.TemporaryDirectory() as tmp:
            pad = Path(tmp) / "g.csv"
            pad.write_text("groep_id;deelnemer_naam\nG1;Janssen, Piet\n", encoding="utf-8")
            rijen = matcher.lees_csv(pad)
        self.assertEqual(rijen[0]["deelnemer_naam"], "Janssen, Piet")


if __name__ == "__main__":
    unittest.main()
