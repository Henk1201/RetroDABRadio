"""Synthetic HTML fixtures: no third-party station directory is redistributed."""
import datetime
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from RetroDABRadio import kingofsat as kos, online_lists as online


def row(*cells, header=False):
    return '<tr%s>%s</tr>' % (' class="frequency-row"' if header else "",
                             "".join("<td>%s</td>" % c for c in cells))


def frequency(pos="42.0°E", freq="12010.25 H", sr="21000", mod="8PSK",
              pls="", stream="Transport Stream - SIS - CCM", decoder="fedi2eti",
              pid="601", system="DVB-S2", date="2026-12-29"):
    return ('<table class="frequencies-table">' +
            row(pos, "Satellite A", freq, "A1", "Beam", system, mod, sr, "3/4", pls, date, header=True) +
            '</table><div class="frequency-details"><table>' +
            row(stream, "n/a", "", "NID 17 - TSID 25", date) +
            row('PID '+pid+' (MPE) - Transformation: '+decoder, "", "DAB", "Synthetic", "EID: 0x1234") +
            row("", "Identification", "Audio mode", "Ch ID", "SID", "Bitrate", "Update") +
            row("", "Test radio", "DAB+", "1", "123", "96 kbps", date) +
            '</table></div>')


def parsed(*parts):
    return online.parse(kos.parse_html("".join(parts).encode("utf-8")))[1]


class KingOfSatTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for name in ("CACHE", "SETTING", "ATTEMPT"):
            p = patch.object(kos, name, str(Path(self.temp.name) / name))
            p.start()
            self.addCleanup(p.stop)

    def test_all_orbital_positions_east_and_west_no_whitelist(self):
        rows = parsed(frequency(), frequency(pos="34.5°W", freq="11100 V"),
                      frequency(pos="157.0°E", freq="4000 R"))
        self.assertEqual({r["orb"] for r in rows}, {420, 3255, 1570})
        self.assertEqual(rows[0]["khz"], 12010250)
        self.assertEqual(rows[0]["sr"], 21000000)

    def test_technical_facts_only(self):
        xml = kos.parse_html(frequency().encode())
        self.assertIn(b'pid="0259"', xml)
        self.assertNotIn(b"Synthetic", xml)
        self.assertNotIn(b"Test radio", xml)
        self.assertNotIn(b"TSID", xml)

    def test_ambiguous_mis_pls_and_unknown_decoders_are_excluded(self):
        rows = parsed(frequency(), frequency(pos="5.0°W", pls="PLS: Gold+131070"),
                      frequency(pos="0.8°W", decoder="GSE"),
                      frequency(pos="13.0°E", stream="Transport Stream - MIS - CCM"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["orb"], 420)

    def test_explicit_mis(self):
        rows = parsed(frequency(pos="5.0°W", pls="PLS: Gold+131070",
                                stream="Transport Stream - MIS 11 - CCM"))
        self.assertEqual(rows[0]["isi"], 11)
        self.assertEqual(rows[0]["pls"], (131070, 1))
        self.assertEqual(rows[0]["orb"], 3550)

    def test_duplicate_feed_rows_and_no_station_rows(self):
        rows = parsed(frequency(), frequency(pid="602"))
        self.assertEqual(len(rows), 1)
        with self.assertRaises(ValueError):
            parsed("<html><h1>Access denied</h1></html>")

    def test_merged_key_stays_stable_and_ambiguous_mis_is_kept(self):
        new = parsed(frequency())[0]
        old = dict(new, chiave="old-file-key", nome="old name", khz=new["khz"]-500, sr=22000000)
        self.assertEqual(kos.merge([old], [new])[0]["chiave"], "old-file-key")
        self.assertEqual(kos.merge([old], [new])[0]["sr"], new["sr"])
        mis = dict(old, isi=12, pls=(131070, 1))
        self.assertEqual(kos.merge([mis], [new]), [mis])
        self.assertEqual(len(kos.merge([old], parsed(frequency(pos="34.5°W")))), 2)

    def test_disabled_no_network_or_import(self):
        with patch.object(kos, "download") as download:
            self.assertEqual(kos.refresh(), (False, False))
            self.assertEqual(kos.load(), [])
            download.assert_not_called()

    def test_daily_refresh_and_offline_cache(self):
        kos.set_enabled(True)
        with patch.object(kos, "allowed", return_value=True), patch.object(kos, "download", return_value=frequency().encode()) as download:
            self.assertEqual(kos.refresh(), (True, True))
            self.assertEqual(kos.refresh(), (True, False))
            self.assertEqual(download.call_count, 1)
        os.utime(kos.ATTEMPT, (0, 0))
        with patch.object(kos, "allowed", return_value=True), patch.object(kos, "download", side_effect=OSError("offline")):
            self.assertEqual(kos.refresh(), (False, False))
        self.assertEqual(len(kos.load()), 1)
        self.assertEqual(kos.load()[0]["pid"], 601)
        kos.set_enabled(False)
        self.assertEqual(kos.load(), [])

    def test_robots_disallows(self):
        kos.set_enabled(True)
        with patch.object(kos, "download", return_value=b"User-agent: *\nDisallow: /dab\n") as download:
            self.assertEqual(kos.refresh(), (False, False))
            download.assert_called_once_with(kos.ROBOTS, 256*1024)
        self.assertFalse(Path(kos.CACHE).exists())

    def test_openatv_fallback_does_not_require_kingofsat(self):
        with patch.object(online, "CACHE", str(Path(self.temp.name)/"missing")), patch.object(kos, "enabled", return_value=False):
            rows = parsed(frequency())
            self.assertEqual(online.merge(rows), rows)

    def test_invalid_page_does_not_replace_cache(self):
        kos.set_enabled(True)
        online.atomic(kos.CACHE, kos.parse_html(frequency().encode()))
        before = Path(kos.CACHE).read_bytes()
        with patch.object(kos, "allowed", return_value=True), patch.object(kos, "download", return_value=b"<html>not a list</html>"):
            self.assertEqual(kos.refresh(), (False, False))
        self.assertEqual(Path(kos.CACHE).read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
