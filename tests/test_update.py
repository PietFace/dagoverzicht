import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

import update

PREFIX = update.DOWNLOAD_PREFIX


def maak_zip(versie="0.2.0", met_dagweb=True, extra=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        if met_dagweb:
            z.writestr("Dagoverzicht/dagweb.py", "nieuwe code\n")
        z.writestr("Dagoverzicht/VERSIE", versie + "\n")
        for naam, inhoud in (extra or {}).items():
            z.writestr(naam, inhoud)
    return buf.getvalue()


def sha(data):
    return hashlib.sha256(data).hexdigest() + "  Dagoverzicht.zip\n"


class ReleaseTests(unittest.TestCase):
    def rel(self, tag="v0.2.0", zip_url=None, sha_url=None):
        zip_url = zip_url or PREFIX + "v0.2.0/Dagoverzicht.zip"
        sha_url = sha_url or PREFIX + "v0.2.0/Dagoverzicht.zip.sha256"
        return {"tag_name": tag, "assets": [
            {"name": "Dagoverzicht.zip", "browser_download_url": zip_url},
            {"name": "Dagoverzicht.zip.sha256", "browser_download_url": sha_url}]}

    def test_nieuwere_versie_is_beschikbaar(self):
        info = update.lees_release(self.rel(), "0.1.0")
        self.assertTrue(info["beschikbaar"])
        self.assertEqual(info["nieuw"], "0.2.0")

    def test_gelijke_versie_is_niet_beschikbaar(self):
        self.assertFalse(update.lees_release(self.rel(), "0.2.0")["beschikbaar"])

    def test_ongeldig_versienummer(self):
        info = update.lees_release(self.rel(tag="v-x"), "0.1.0")
        self.assertFalse(info["beschikbaar"])
        self.assertIn("versienummer", info["fout"])

    def test_link_van_andere_bron_geweigerd(self):
        info = update.lees_release(self.rel(zip_url="https://evil.example/Dagoverzicht.zip"), "0.1.0")
        self.assertFalse(info["beschikbaar"])
        self.assertIn("geldige download", info["fout"])

    def test_zonder_controlesom_geweigerd(self):
        rel = self.rel()
        rel["assets"] = rel["assets"][:1]
        self.assertIn("controle-som", update.lees_release(rel, "0.1.0")["fout"])


class PasToeTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.doel = Path(self.d.name)
        (self.doel / "dagweb.py").write_text("oude code\n", encoding="utf-8")
        (self.doel / "VERSIE").write_text("0.1.0\n", encoding="utf-8")

    def tearDown(self):
        self.d.cleanup()

    def test_goede_update_wordt_geinstalleerd(self):
        data = maak_zip()
        resultaat = update.pas_update_toe(data, sha(data), "0.2.0", self.doel)
        self.assertTrue(resultaat.get("ok"))
        self.assertEqual((self.doel / "dagweb.py").read_text(encoding="utf-8"), "nieuwe code\n")
        self.assertEqual(list(self.doel.glob("*.nieuw")), [])

    def test_verkeerde_controlesom_verandert_niets(self):
        data = maak_zip()
        resultaat = update.pas_update_toe(data, "0" * 64, "0.2.0", self.doel)
        self.assertIn("fout", resultaat)
        self.assertEqual((self.doel / "dagweb.py").read_text(encoding="utf-8"), "oude code\n")

    def test_onvolledige_zip_verandert_niets(self):
        data = maak_zip(met_dagweb=False)
        resultaat = update.pas_update_toe(data, sha(data), "0.2.0", self.doel)
        self.assertIn("niet compleet", resultaat["fout"])
        self.assertEqual((self.doel / "dagweb.py").read_text(encoding="utf-8"), "oude code\n")

    def test_onverwachte_versie_verandert_niets(self):
        data = maak_zip(versie="0.9.9")
        resultaat = update.pas_update_toe(data, sha(data), "0.2.0", self.doel)
        self.assertIn("onverwachte versie", resultaat["fout"])
        self.assertEqual((self.doel / "dagweb.py").read_text(encoding="utf-8"), "oude code\n")

    def test_pad_buiten_programma_wordt_overgeslagen(self):
        data = maak_zip(extra={"Dagoverzicht/../../kwaad.txt": "x"})
        update.pas_update_toe(data, sha(data), "0.2.0", self.doel)
        self.assertFalse((self.doel.parent / "kwaad.txt").exists())

    def test_geen_zip_verandert_niets(self):
        data = b"geen zip"
        resultaat = update.pas_update_toe(data, sha(data), "0.2.0", self.doel)
        self.assertIn("fout", resultaat)


if __name__ == "__main__":
    unittest.main()
