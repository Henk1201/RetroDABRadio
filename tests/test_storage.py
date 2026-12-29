"""Regression tests for the storage split, with no Enigma2 runtime required."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from RetroDABRadio import storage, i18n, online_lists
from RetroDABRadio.portable import canali_dab, bouquets, manual_tuning

ROOT = Path(__file__).resolve().parents[1]
PREINST = ROOT / "packaging/preinst"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding="utf-8")
    return path


def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.etc = self.root / "etc/enigma2"
        self.data = self.etc / "RetroDABRadio"
        self.portable = self.root / "usr/lib/enigma2/python/Plugins/Extensions/RetroDABRadio/portable"
        self.disabled = self.root / "usr/lib/enigma2/RetroDABRadio.disabled/portable"
        self.seed = write(self.portable / "defaults/elenchi/19.2E_11604V.json", '{"seed": 1}')
        self.listfile = self.data / "elenchi/19.2E_11604V.json"

    def initialize(self):
        storage.initialize(str(self.data), str(self.portable), str(self.etc), str(self.disabled))

    def preinst(self):
        subprocess.run(["sh", str(PREINST)],
                       env=dict(os.environ, IPKG_INSTROOT=str(self.root)), check=True)

    def test_fresh_install_and_delete_after_seed(self):
        self.preinst()
        self.assertFalse(self.data.exists())
        self.initialize()
        self.assertEqual(self.listfile.read_text(), self.seed.read_text())
        self.listfile.unlink()
        self.initialize()
        self.preinst()
        self.assertFalse(self.listfile.exists())

    def test_upgrade_copies_before_package_replacement_then_preserves_edits(self):
        old = write(self.portable / "elenchi/19.2E_11604V.json", '{"custom": 9}')
        write(self.portable / "elenchi/28.2E_11425H.json", '{"scan": 1}')
        write(self.portable / "impostazioni.txt", "lista=radio\n")
        write(self.portable / "bouquet_radio.map", '{"map": 1}')
        previous = self.etc / "vhretrodab-online"
        for name in storage.ONLINE_FILES:
            write(previous / name, name)
        self.preinst()
        self.assertEqual(self.listfile.read_text(), old.read_text())
        shutil.rmtree(self.portable / "elenchi")  # simulate opkg unpack/removal
        write(self.disabled / "elenchi/5.0W_12564V.json", '{"stale": 1}')
        self.initialize()
        self.assertFalse((self.data / "elenchi/5.0W_12564V.json").exists())
        self.assertEqual((self.data / "elenchi/28.2E_11425H.json").read_text(), '{"scan": 1}')
        for name in storage.ONLINE_FILES:
            self.assertEqual((self.data / name).read_text(), name)
        self.assertEqual((self.data / "impostazioni.txt").read_text(), "lista=radio\n")
        self.assertEqual((self.data / "bouquet_radio.map").read_text(), '{"map": 1}')
        self.listfile.write_text('{"new": 4}')
        write(self.portable / "elenchi/19.2E_11604V.json", '{"stale": 2}')
        self.preinst()
        self.initialize()
        self.assertEqual(self.listfile.read_text(), '{"new": 4}')

    def test_empty_legacy_lists_stay_empty(self):
        (self.portable / "elenchi").mkdir()
        self.preinst()
        shutil.rmtree(self.portable / "elenchi")
        self.initialize()
        self.assertEqual(list((self.data / "elenchi").iterdir()), [])

    def test_fallback_disabled_install(self):
        write(self.disabled / "elenchi/5.0W_12564V.json", '{"old": 1}')
        self.preinst()
        self.initialize()
        self.assertTrue((self.data / "elenchi/5.0W_12564V.json").exists())
        self.assertFalse(self.listfile.exists())

    def test_previous_upgrade_backup(self):
        write(self.etc / "vhretrodab-upgrade-backup/19.2E_11604V.json", '{"oldbackup": 1}')
        self.preinst()
        self.initialize()
        self.assertEqual(self.listfile.read_text(), '{"oldbackup": 1}')

    def test_source_only_update_without_preinst(self):
        old = write(self.portable / "elenchi/19.2E_11604V.json", '{"old": 1}')
        self.initialize()
        self.assertEqual(self.listfile.read_text(), old.read_text())

    def test_existing_new_data_wins(self):
        write(self.listfile, '{"already": 1}')
        write(self.portable / "elenchi/19.2E_11604V.json", '{"old": 1}')
        write(self.data / "language", "pl")
        write(self.etc / "vhretrodab-online/language", "nl")
        self.preinst()
        self.initialize()
        self.assertEqual(self.listfile.read_text(), '{"already": 1}')
        self.assertEqual((self.data / "language").read_text(), "pl")

    def test_older_root_level_scan_migrates(self):
        write(self.portable / "28.2E_11425H.json", '{"legacy": 1}')
        self.preinst()
        self.initialize()
        self.assertTrue((self.data / "elenchi/28.2E_11425H.json").exists())
        self.assertFalse(self.listfile.exists())

    def test_data_writes_real_bouquet_backend(self):
        # Real bundled list and tuning definitions; temporary dirs replace only the storage/Enigma2 paths.
        program = ROOT / "RetroDABRadio"
        before = hashes(program)
        shutil.copy2(program / "portable/defaults/elenchi/19.2E_11604V.json", self.seed)
        self.initialize()
        cache = self.root / "tmp" / "frequenze.cache"
        cache.parent.mkdir()
        write(self.etc / "lamedb", "eDVB services /4/\ntransponders\nend\nservices\nend\n")
        write(self.etc / "lamedb5", "eDVB services /5/\n")
        write(self.etc / "bouquets.radio", "#NAME User - Bouquets (Radio)\n")
        with patch.object(storage, "DATA_DIR", str(self.data)), \
             patch.object(storage, "FREQUENZE", str(cache)), \
             patch.object(storage, "initialize", return_value=None), \
             patch.object(i18n, "SETTINGS", str(self.data / "language")), \
             patch.object(manual_tuning, "PATH", str(self.data / "manual-transponders.json")):
            canali_dab.imposta_lista("radio")
            self.assertEqual(canali_dab.lista_canali(), "radio")
            i18n.save_selection("cs")
            self.assertEqual(i18n.selection(), "cs")
            row=manual_tuning.definition(192,11604000,22000,"V","S2","8PSK","Auto")
            manual_tuning.store(row)
            self.assertEqual(manual_tuning.load()[0]["khz"],11604000)
            self.assertTrue(canali_dab.prepara_frequenze(etc=str(self.etc))["ok"])
            self.assertTrue(cache.is_file())
            count=bouquets.publish(etc=str(self.etc))
            self.assertGreater(count,0)
            self.assertTrue((self.data / "bouquet_radio.map").is_file())
            self.assertTrue((self.etc / "bouquets.radio").is_file())
            self.assertEqual(hashes(program), before)
            self.assertTrue(json.loads(self.listfile.read_text())["sref"])


if __name__ == "__main__":
    unittest.main()
