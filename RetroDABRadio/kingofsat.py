"""Optional, rate-limited import of public technical tuning facts only.

No station directory, page, logos, programme material or native service IDs
are retained. The HTML adapter is intentionally strict and fails closed.
"""
import datetime
from html.parser import HTMLParser
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from . import online_lists as online

URL = "https://en.kingofsat.net/dab"
ROBOTS = "https://en.kingofsat.net/robots.txt"
UA = "RetroDABRadio/2.6.0"
CACHE = os.path.join(online.DIRECTORY, "kingofsat.xml")
SETTING = os.path.join(online.DIRECTORY, "kingofsat-enabled")
ATTEMPT = os.path.join(online.DIRECTORY, "kingofsat-last-attempt")
TTL = 86400
MAX_HTML = 8 * 1024 * 1024
POS = re.compile(r"^(\d{1,3}(?:\.\d)?)\s*°\s*([EW])$", re.I)
FREQ = re.compile(r"^(\d{4,5}(?:\.\d{1,3})?)\s*([HVLR])$", re.I)
PLS = re.compile(r"^PLS:\s*(Gold|Root|Combo)\s*\+\s*(\d+)$", re.I)
ISI = re.compile(r"\b(?:MIS|IS(?:I)?|Input Stream ID)\s*[:=+]?\s*(\d{1,3})\b", re.I)
PID = re.compile(r"^PID\s+(\d{1,5})\b.*?Transformation:\s*(\w+)\b", re.I)


def enabled():
    try:
        return online.read(SETTING).strip() == b"1"
    except OSError:
        return False


def set_enabled(value):
    online.atomic(SETTING, b"1\n" if value else b"0\n")


def normalize(value):
    return " ".join(value.split())


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.headers = 0
        self.current = None
        self.stream = None
        self.rows = {}
        self.dates = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.stack.append({"cells": [], "cell": None,
                               "header": "frequency-row" in dict(attrs).get("class", "").split()})
            if self.stack[-1]["header"]:
                self.current = None
                self.stream = None
        elif tag in ("td", "th") and self.stack:
            row = self.stack[-1]
            row["cell"] = []
        elif tag == "br" and self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"].append(" ")

    def handle_data(self, data):
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"].append(data)

    def handle_endtag(self, tag):
        if not self.stack:
            return
        row = self.stack[-1]
        if tag in ("td", "th") and row["cell"] is not None:
            row["cells"].append(normalize("".join(row["cell"])))
            row["cell"] = None
        elif tag == "tr":
            self.stack.pop()
            if row["header"]:
                self.header(row["cells"])
            else:
                self.detail(row["cells"])

    def header(self, cells):
        self.headers += 1
        if len(cells) != 11:
            return
        pos, freq = POS.fullmatch(cells[0]), FREQ.fullmatch(cells[2])
        if not pos or not freq:
            return
        try:
            orbit = int(round(float(pos[1]) * 10))
            khz = int(round(float(freq[1]) * 1000))
            sr = int(cells[7]) * 1000
            date = datetime.date.fromisoformat(cells[10])
        except ValueError:
            return
        system, mod, fec = cells[5], cells[6], cells[8]
        if not 0 <= orbit <= 1800 or not 3000000 <= khz <= 13500000 or not 100000 <= sr <= 70000000:
            return
        if system not in ("DVB-S", "DVB-S2") or mod not in ("QPSK", "8PSK") or fec not in online.FEC:
            return
        if system == "DVB-S" and mod != "QPSK":
            return
        pls = PLS.fullmatch(cells[9]) if cells[9] else None
        if cells[9] and not pls:
            return
        code, mode = (int(pls[2]), pls[1].lower().capitalize()) if pls else (0, "Gold")
        if not 0 <= code <= 262143:
            return
        orbit = (-orbit if pos[2].upper() == "W" else orbit) % 3600
        self.current = (orbit, khz, freq[2].upper(), sr, system, mod, fec, code, mode, bool(pls), date)
        self.stream = None

    def detail(self, cells):
        if not self.current or not cells:
            return
        first = cells[0]
        if first.startswith("Transport Stream"):
            # Never guess ISI from a PLS code, NID or TSID. A PLS-bearing
            # transport without explicit stream ID cannot be tuned safely.
            self.stream = None
            value = ISI.search(first)
            if value and 0 <= int(value[1]) <= 255 and self.current[4] == "DVB-S2":
                self.stream = int(value[1])
            elif re.search(r"\bSIS\b", first) and not self.current[9]:
                self.stream = -1
            return
        if self.stream is None:
            return
        pid = PID.match(first)
        if not pid or not any(c == "DAB" or c == "DAB+" for c in cells[1:]):
            return
        number, decoder = int(pid[1]), pid[2].lower()
        if not 0 < number < 8191 or decoder not in online.DECODERS:
            return
        key = self.current[:9] + (self.stream,)
        self.rows.setdefault(key, set()).add((number, decoder))
        self.dates.append(self.current[-1])


def parse_html(data):
    if not data or len(data) > MAX_HTML:
        raise ValueError("Invalid KingOfSat HTML size")
    page = Page()
    page.feed(data.decode("utf-8-sig"))
    page.close()
    if not page.headers or not page.rows:
        raise ValueError("No compatible, unambiguous DAB feeds")
    root = ET.Element("dabFeeds", version="2", updated=max(page.dates).isoformat())
    for key, feeds in sorted(page.rows.items()):
        orbit, khz, pol, sr, system, mod, fec, code, mode, isi = key
        sat = ET.SubElement(root, "satellite", orbitalPosition=str(orbit))
        tp = ET.SubElement(sat, "transponder", frequency=str(khz), polarization=pol,
                           symbolRate=str(sr), system=system, modulation=mod, fec=fec,
                           plsCode=str(code), plsMode=mode, inputStreamId=str(isi))
        for pid, decoder in sorted(feeds):
            ET.SubElement(tp, "feed", pid="%04x" % pid, decoder=decoder)
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    online.parse(xml)
    return xml


def download(url, limit):
    req = Request(url, headers={"User-Agent": UA, "Accept": "text/html,text/plain"})
    with urlopen(req, timeout=8) as response:
        target = urlparse(response.geturl())
        if target.scheme != "https" or target.hostname != "en.kingofsat.net":
            raise ValueError("Unexpected KingOfSat redirect")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("KingOfSat response too large")
    return data


def allowed():
    try:
        content = download(ROBOTS, 256 * 1024)
    except HTTPError as exc:
        # Even a missing robots file is not a licence; the user must opt in.
        if exc.code in (404, 410):
            return True
        raise
    from urllib.robotparser import RobotFileParser
    lines = content.decode("utf-8-sig").splitlines()
    if any(line.lstrip().startswith("<") for line in lines):
        raise ValueError("Unexpected robots.txt response")
    policy = RobotFileParser()
    policy.parse(lines)
    delay = policy.crawl_delay(UA) or 0
    return policy.can_fetch(UA, URL) and delay <= TTL


def load():
    if not enabled():
        return []
    try:
        data = online.read(CACHE)
        _, rows = online.parse(data)
        # Our cache contains only technical feed facts, not native service IDs.
        # A single known PID can prefill the editable manual scan screen.
        root = ET.fromstring(data)
        pids = {}
        for sat in root.findall("satellite"):
            for tp in sat.findall("transponder"):
                key = (int(sat.get("orbitalPosition")) % 3600, int(tp.get("frequency")),
                       tp.get("polarization"), int(tp.get("inputStreamId", "-1")))
                values = {int(f.get("pid", "0"), 16) for f in tp.findall("feed")}
                pids[key] = sorted(v for v in values if 0 < v < 8191)
        for row in rows:
            values = pids.get((row["orb"], row["khz"], row["pol_txt"], row["isi"]), [])
            row["pids"] = values
            if len(values) == 1:
                row["pid"] = values[0]
        return rows
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError):
        return []


def refresh():
    """Called under online_lists.LOCK. Cached data survive access/parse failure."""
    if not enabled():
        return False, False
    try:
        age = time.time() - os.path.getmtime(ATTEMPT)
        if 0 <= age < TTL:
            return bool(load()), False
    except OSError:
        pass
    try:
        online.atomic(ATTEMPT, b"1\n")
        if not allowed():
            raise ValueError("KingOfSat robots.txt disallows automatic retrieval")
        data = parse_html(download(URL, MAX_HTML))
        from_date, _ = online.parse(data)
        try:
            old = online.read(CACHE)
            old_date, _ = online.parse(old)
        except (OSError, KeyError, ValueError, ET.ParseError):
            old = b""
        else:
            if old_date > from_date:
                raise ValueError("Older KingOfSat page")
        if old != data:
            online.atomic(CACHE, data)
        return True, old != data
    except Exception as exc:
        print("[RetroDABRadio] KingOfSat update: %s" % exc)
        return False, False


def merge(rows, incoming):
    """Primary technical source, but never overwrite an ambiguous MIS/PLS row."""
    result = list(rows)
    for new in incoming:
        near = [(i, old) for i, old in enumerate(result)
                if old["orb"] == new["orb"] and old["pol"] == new["pol"]
                and abs(old["khz"] - new["khz"]) <= 4000]
        exact = [(i, old) for i, old in near
                 if old["isi"] == new["isi"] and tuple(old["pls"]) == tuple(new["pls"])
                 and (abs(old["khz"] - new["khz"]) <= 1000
                      or abs(old["sr"] - new["sr"]) <= max(1000, old["sr"] * 0.05))]
        if len(exact) == 1:
            i, old = exact[0]
            # Keep scan-file key stable; update displayed tuning name.
            result[i] = dict(old, **{k: v for k, v in new.items() if k != "chiave"})
        elif not near or (new["isi"] >= 0 and all(old["isi"] >= 0 and old["isi"] != new["isi"] for _, old in near)):
            result.append(new)
    return result
