import importlib.machinery
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

PAD = str(Path(__file__).resolve().parent.parent / "start_dagoverzicht.pyw")


def laad():
    lader = importlib.machinery.SourceFileLoader("start_dagoverzicht", PAD)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("start_dagoverzicht", lader))
    lader.exec_module(mod)
    return mod


class StartTests(unittest.TestCase):
    def setUp(self):
        self.m = laad()

    def test_ontbrekend_onderdeel_wordt_na_ja_geinstalleerd_in_deze_python(self):
        with mock.patch.dict(sys.modules, {"openpyxl": None}), \
             mock.patch.object(self.m, "melding", return_value=True), \
             mock.patch.object(self.m.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(self.m.zorg_voor_openpyxl())
        self.assertEqual(run.call_args[0][0], [sys.executable, "-m", "pip", "install", "openpyxl"])

    def test_nee_installeert_niets(self):
        with mock.patch.dict(sys.modules, {"openpyxl": None}), \
             mock.patch.object(self.m, "melding", return_value=False), \
             mock.patch.object(self.m.subprocess, "run") as run:
            self.assertFalse(self.m.zorg_voor_openpyxl())
        run.assert_not_called()

    def test_fout_bij_starten_wordt_getoond(self):
        def stuk():
            raise RuntimeError("poort bezet")
        with mock.patch.dict(sys.modules, {"dagweb": types.SimpleNamespace(start=stuk)}), \
             mock.patch.object(self.m, "melding") as melding:
            self.m.main()
        self.assertIn("poort bezet", melding.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
