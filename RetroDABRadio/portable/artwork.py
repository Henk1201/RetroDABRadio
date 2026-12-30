"""Portable artwork lookup: metadata and JPEG only, never audio."""
import json
import os
import re
from functools import lru_cache
from urllib.parse import urlencode
from .. import visuals


def track_from_event(event):
    if event.get("ev") == "dlplus":
        if not event.get("item_running"):
            return ("", "", "")
        tags = {t.get("type"): t.get("text", "").strip() for t in event.get("tags", [])}
        if tags.get("ITEM.ARTIST") and tags.get("ITEM.TITLE"):
            return tags["ITEM.ARTIST"], tags["ITEM.TITLE"], tags.get("ITEM.ALBUM", "")
    elif event.get("ev") == "dls":
        parts = re.split(r"\s+[-–—]\s+", event.get("text") or "", maxsplit=1)
        if len(parts) == 2 and all(1 < len(v.strip()) < 100 for v in parts):
            return parts[0].strip(), parts[1].strip(), ""
    return None


def traffic_from_event(event):
    if event.get("ev") != "dlplus": return ""
    return " ".join(str(t.get("text") or "").strip() for t in event.get("tags", [])
                    if t.get("type") == "INFO.TRAFFIC")[:240]


@lru_cache(maxsize=12)
def _fetch(artist, title, album):
    norm=visuals.norm
    try:
        url = "https://itunes.apple.com/search?" + urlencode(
            {"term": artist + " " + title + (" " + album if album else ""), "entity": "song", "limit": 12})
        data = json.loads(visuals.read_url(url,160000,timeout=7))
        for item in data.get("results", []):
            if norm(artist) != norm(item.get("artistName", "")) or norm(title) != norm(item.get("trackName", "")):
                continue
            if album and norm(album) != norm(item.get("collectionName","")):
                continue
            url = item.get("artworkUrl100", "").replace("100x100bb", "300x300bb")
            if not url.startswith("https://"):
                continue
            raw = visuals.read_url(url,400000,timeout=7)
            if len(raw) <= 400000 and visuals.valid_image(raw)=="jpg":
                return raw
    except Exception as error:
        print("[RetroDAB] album:", error)
    return None


def fetch(artist,title,album=""):
    if not visuals.online() or not artist or not title:
        return None
    return _fetch(artist,title,album)


def album_path(directory,track):
    raw=fetch(*track)
    if not raw: return None
    path=os.path.join(directory,visuals.digest(*track)+".jpg")
    # Directory was created by the screen. If it has closed, do not recreate it.
    try:
        with open(path,"wb") as stream:
            stream.write(raw)
        # Keep the temporary directory bounded during long radio sessions.
        files=[os.path.join(directory,x) for x in os.listdir(directory) if x.endswith(".jpg")]
        for old in sorted(files,key=os.path.getmtime)[:-12]:
            try: os.unlink(old)
            except OSError: pass
        return path
    except OSError:
        return None
