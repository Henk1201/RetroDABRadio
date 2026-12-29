"""Verify actual GNU MO catalogs and language selection without Enigma2."""
import ast
import gettext
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from RetroDABRadio import i18n

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"nl", "en", "de", "fr", "es", "it", "cs", "pl"}


def source_messages():
    messages = set()
    for path in (ROOT / "RetroDABRadio").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("tr", "N_") and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                messages.add(node.args[0].value)
    return messages


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = os.environ.get("RETRODABRADIO_PYTHON_MSGFMT")
        if not compiler and not shutil.which("msgfmt"):
            raise unittest.SkipTest("GNU gettext msgfmt is not installed")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.locale = Path(cls.temp.name) / "locale"
        command = [sys.executable, str(ROOT / "po/build.py"), str(cls.locale)]
        if compiler:
            command += ["--python-msgfmt", compiler]
        subprocess.run(command, check=True)

    def setUp(self):
        i18n.catalog.cache_clear()
        self.addCleanup(i18n.catalog.cache_clear)
        local = tempfile.TemporaryDirectory()
        self.addCleanup(local.cleanup)
        locale_patch = patch.object(i18n, "LOCALE", str(self.locale))
        settings_patch = patch.object(i18n, "SETTINGS", str(Path(local.name) / "language"))
        locale_patch.start()
        self.addCleanup(locale_patch.stop)
        settings_patch.start()
        self.addCleanup(settings_patch.stop)

    def test_all_catalogs_cover_source_and_have_valid_placeholders(self):
        self.assertEqual(LANGUAGES, set(i18n.SUPPORTED))
        self.assertEqual(LANGUAGES, {p.parent.parent.name for p in self.locale.glob("*/LC_MESSAGES/*.mo")})
        messages = source_messages()
        self.assertGreaterEqual(len(messages), 176)
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                catalog = i18n.catalog(lang)
                self.assertIsInstance(catalog, gettext.GNUTranslations)
                self.assertEqual(catalog.info()["language"], lang)
                self.assertEqual(set(catalog._catalog) - {""}, messages)
                for message in messages:
                    translation = catalog.gettext(message)
                    self.assertTrue(translation)
                    spec = re.findall(r"%[sd]", message)
                    if spec:
                        args = tuple(5 if x == "%d" else "test" for x in spec)
                        self.assertIsInstance(translation % args, str)

    def test_manual_language_switch_and_unicode(self):
        for lang, expected in {
            "en": "Select a DAB station",
            "nl": "Kies een DAB-zender",
            "de": "DAB-Sender wählen",
        }.items():
            i18n.save_selection(lang)
            self.assertEqual(i18n.active_language(), lang)
            self.assertEqual(i18n.tr("Kies een DAB-zender"), expected)

    def test_auto_receiver_language(self):
        language = types.SimpleNamespace(getLanguage=lambda: "cs_CZ")
        components = types.ModuleType("Components")
        mod = types.ModuleType("Components.Language")
        mod.language = language
        with patch.dict(sys.modules, {"Components": components, "Components.Language": mod}):
            self.assertEqual(i18n.selection(), "auto")
            self.assertEqual(i18n.active_language(), "cs")
            self.assertNotEqual(i18n.tr("Kies een DAB-zender"), "Kies een DAB-zender")
            language.getLanguage = lambda: "cz-CZ"
            self.assertEqual(i18n.active_language(), "cs")
            language.getLanguage = lambda: "sv_SE"
            self.assertEqual(i18n.active_language(), "en")
            i18n.save_selection("fr")
            self.assertEqual(i18n.active_language(), "fr")
            i18n.save_selection("auto")
            self.assertEqual(i18n.active_language(), "en")

    def test_missing_catalog_and_unknown_message_fallback(self):
        self.assertEqual(i18n.catalog("xx").gettext("Missing"), "Missing")
        self.assertEqual(i18n.catalog("it").gettext("Unknown source"), "Unknown source")
        i18n.catalog.cache_clear()
        with patch.object(i18n, "LOCALE", "/unavailable/no-catalog-here"):
            self.assertEqual(i18n.catalog("en").gettext("Missing"), "Missing")

    def test_source_data_and_gettext_domain_remain_separate(self):
        old_domain = gettext.textdomain()
        i18n.save_selection("en")
        self.assertEqual(i18n.tr("Auto"), "Automatic")
        self.assertEqual(i18n.N_("Auto"), "Auto")
        self.assertEqual(gettext.textdomain(), old_domain)
        self.assertFalse(list((ROOT / "RetroDABRadio/locale").glob("*.json")))


if __name__ == "__main__":
    unittest.main()
