import json
import tempfile
import threading
import unittest
import http.client
from pathlib import Path

import openpyxl

import dagweb


class WebTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        base = Path(self.d.name)
        self.invoer = base / "invoer"
        self.invoer.mkdir()
        self.uit = base / "dagen"
        self.uit.mkdir()
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Sessie starttijd", "Sessie eindtijd", "Voornaam", "Achternaam", "Sessie",
                   "Trainer", "Deelnemers aanwezig", "Klantgroep"])
        ws.append(["2026-12-17 09:00:00", "2026-12-17 10:00:00", "Anna", "Test", "Rugschool",
                   "Frank", 1, "Indicatie"])
        wb.save(self.invoer / "sessies.xlsx")
        (self.invoer / "koppeling.csv").write_text("naam;patient_nr\nAnna Test;999001\n", encoding="utf-8")
        (self.invoer / "agendas.csv").write_text("trainer;agenda\nFrank;Agenda Test\n", encoding="utf-8")
        self.server, self.token, self.ping = dagweb.maak_server(self.invoer, self.uit, token="testtoken")
        self.poort = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.d.cleanup()

    def vraag(self, methode, pad, body=None, token="testtoken"):
        c = http.client.HTTPConnection("127.0.0.1", self.poort, timeout=10)
        headers = {"X-Token": token, "Content-Type": "application/json"} if token else {}
        c.request(methode, pad, body=json.dumps(body) if body is not None else None, headers=headers)
        r = c.getresponse()
        data = r.read().decode("utf-8")
        c.close()
        return r.status, data

    def test_pagina_zonder_token_geweigerd(self):
        status, _ = self.vraag("GET", "/")
        self.assertEqual(status, 403)

    def test_pagina_met_token_toont_bestanden(self):
        status, data = self.vraag("GET", "/?t=testtoken")
        self.assertEqual(status, 200)
        self.assertIn("sessies.xlsx", data)
        self.assertIn("koppeling.csv", data)

    def test_draai_werkt(self):
        status, data = self.vraag("POST", "/api/draai", {
            "koppeling": "koppeling.csv", "agendas": "agendas.csv",
            "datum": "2026-12-17", "formaat": "sessie"}, token="testtoken")
        self.assertEqual(status, 200)
        antwoord = json.loads(data)
        self.assertTrue(antwoord["gelukt"])
        self.assertIn("Klaar voor invoer: 1", antwoord["tekst"])

    def test_vinkje_hele_dagen(self):
        opdracht = {"koppeling": "", "agendas": "agendas.csv", "datum": "2026-12-17", "formaat": "sessie"}
        for aan, kop in [(True, "GEVONDEN DAGEN"), (False, "GEVONDEN GROEPEN")]:
            _, data = self.vraag("POST", "/api/draai", {**opdracht, "hele_dagen": aan}, token="testtoken")
            self.assertIn(kop, json.loads(data)["tekst"])

    def test_bestand_buiten_lijst_geweigerd(self):
        status, data = self.vraag("POST", "/api/draai", {
            "koppeling": "../geheim.csv", "agendas": "agendas.csv",
            "datum": "2026-12-17", "formaat": "sessie"}, token="testtoken")
        self.assertEqual(status, 400)

    def test_post_zonder_token_geweigerd(self):
        status, _ = self.vraag("POST", "/api/ping", {}, token=None)
        self.assertEqual(status, 403)

    def test_ping_werkt_bij(self):
        voor = self.ping["t"]
        self.vraag("POST", "/api/ping", {}, token="testtoken")
        self.assertGreaterEqual(self.ping["t"], voor)


class StandaardAgendaTests(unittest.TestCase):
    def test_agendas_wordt_aangemaakt_als_het_ontbreekt(self):
        with tempfile.TemporaryDirectory() as d:
            dagweb.INVOER = Path(d) / "invoer"
            dagweb.UIT = Path(d) / "dagen"
            dagweb.zorg_voor_mappen()
            tekst = (dagweb.INVOER / "agendas.csv").read_text(encoding="utf-8")
            self.assertEqual(tekst.strip(), "trainer;agenda")
            self.assertTrue((dagweb.UIT).is_dir())

    def test_bestaand_agendas_wordt_niet_overschreven(self):
        with tempfile.TemporaryDirectory() as d:
            dagweb.INVOER = Path(d) / "invoer"
            dagweb.UIT = Path(d) / "dagen"
            dagweb.INVOER.mkdir()
            (dagweb.INVOER / "agendas.csv").write_text("trainer;agenda\nX;Y\n", encoding="utf-8")
            dagweb.zorg_voor_mappen()
            self.assertIn("X;Y", (dagweb.INVOER / "agendas.csv").read_text(encoding="utf-8"))


class MeerdereExportsTests(unittest.TestCase):
    def test_koppeling_en_agendas_zijn_geen_export(self):
        with tempfile.TemporaryDirectory() as d:
            m = Path(d)
            for naam in ["dag1.xlsx", "dag2.csv", "koppeling.csv", "agendas.csv"]:
                (m / naam).write_text("x", encoding="utf-8")
            self.assertEqual(dagweb._export_bestanden(m), ["dag1.xlsx", "dag2.csv"])


class UploadTests(unittest.TestCase):
    def test_export_wordt_opgeslagen(self):
        with tempfile.TemporaryDirectory() as d:
            m = Path(d)
            r = dagweb._sla_export_op(m, "dag 17-12.xlsx", b"inhoud")
            self.assertTrue(r["ok"])
            self.assertEqual((m / "dag 17-12.xlsx").read_bytes(), b"inhoud")

    def test_pad_in_naam_wordt_weggehaald(self):
        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / "invoer"
            dagweb._sla_export_op(m, "../../kwaad.csv", b"x")
            self.assertTrue((m / "kwaad.csv").exists())
            self.assertFalse((Path(d) / "kwaad.csv").exists())

    def test_verkeerd_type_geweigerd(self):
        with tempfile.TemporaryDirectory() as d:
            r = dagweb._sla_export_op(Path(d), "script.exe", b"x")
            self.assertFalse(r["ok"])

    def test_koppeling_en_agendas_niet_overschreven(self):
        with tempfile.TemporaryDirectory() as d:
            for naam in ["koppeling.csv", "Agendas.csv"]:
                self.assertFalse(dagweb._sla_export_op(Path(d), naam, b"x")["ok"])

    def test_upload_via_server(self):
        with tempfile.TemporaryDirectory() as d:
            inv = Path(d) / "invoer"
            server, token, _ = dagweb.maak_server(inv, Path(d) / "dagen", token="upl")
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
                c.request("POST", "/api/upload", body=b"a;b\n1;2\n",
                          headers={"X-Token": "upl", "X-Naam": "dag1.csv"})
                antwoord = json.loads(c.getresponse().read().decode("utf-8"))
                c.close()
                self.assertTrue(antwoord["ok"])
                self.assertEqual((inv / "dag1.csv").read_bytes(), b"a;b\n1;2\n")
            finally:
                server.shutdown()
                server.server_close()


class KeuzelijstTests(unittest.TestCase):
    def test_lege_export_toont_kop_zonder_bestand(self):
        opties = dagweb._opties([], None)
        self.assertIn("kies een bestand", opties)
        self.assertNotIn("agendas.csv", opties)

    def test_agendas_is_vooraf_gekozen(self):
        opties = dagweb._opties(["agendas.csv", "koppeling.csv"], "agendas.csv")
        self.assertIn('value="agendas.csv" selected', opties)
        self.assertNotIn('value="koppeling.csv" selected', opties)


class SnelkoppelingTests(unittest.TestCase):
    def test_lnk_heeft_juiste_kop_en_naam(self):
        data = dagweb._lnk_bytes(r"C:\\Python\\pythonw.exe", '"C:\\x\\start.pyw"', r"C:\\x", r"C:\\Python\\pythonw.exe", "Dagoverzicht")
        self.assertEqual(data[:4], b"L\x00\x00\x00")
        self.assertIn("Dagoverzicht".encode("utf-16-le"), data)
        self.assertGreater(len(data), 76)


class SnelkoppelingBijwerkenTests(unittest.TestCase):
    def test_verouderde_snelkoppeling_wordt_bijgewerkt(self):
        with tempfile.TemporaryDirectory() as d:
            pad = Path(d) / "Dagoverzicht.lnk"
            oud = dagweb._lnk_bytes(r"C:\oud\pythonw.exe", '"C:\\oud\\start.pyw"', r"C:\oud", "x", "Dagoverzicht")
            nieuw = dagweb._lnk_bytes(r"C:\nieuw\pythonw.exe", '"C:\\nieuw\\start.pyw"', r"C:\nieuw", "x", "Dagoverzicht")
            for inhoud in (oud, nieuw, nieuw):
                self.assertEqual(dagweb._schrijf_als_anders(str(pad), inhoud), str(pad))
                self.assertEqual(pad.read_bytes(), inhoud)


if __name__ == "__main__":
    unittest.main()
