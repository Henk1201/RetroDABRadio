"""Compose the original van HUNEN cabinet asset into an Enigma2 background.

Requires Inkscape and Pillow. The cabinet picture is unmodified; only the full-screen
layout around it is drawn here. Output dimensions match radio_skin.py.
"""
from pathlib import Path
from PIL import Image
import base64
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
cabinet = base64.b64encode((ROOT / "design/radio-cabinet.png").read_bytes()).decode()
for name, bg, panel, border, accent in (
    ("radio_bg_photo.png", "#101010", "#17252d", "#46535a", "#75bbc7"),
    ("radio_bg_full.png", "#151310", "#29251e", "#6a5945", "#e7bb78"),
):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1920" height="1080" viewBox="0 0 1920 1080">
    <rect width="1920" height="1080" fill="{bg}"/>
    <rect x="60" y="106" width="1800" height="2" fill="{border}"/>
    <image x="60" y="140" width="1110" height="740" xlink:href="data:image/png;base64,{cabinet}" />
    <rect x="1190" y="140" width="670" height="870" rx="22" fill="{panel}" stroke="{border}" stroke-width="2"/>
    <rect x="1220" y="221" width="610" height="2" fill="{accent}" opacity=".8"/>
    <rect x="60" y="897" width="1110" height="113" rx="12" fill="{panel}" stroke="{border}" stroke-width="2"/>
    </svg>'''
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/"background.svg"
        src.write_text(svg)
        subprocess.run(["inkscape", str(src), "--export-type=png", "--export-filename="+str(ROOT/"RetroDABRadio"/name)],check=True)
    # Version 2.6.0: the approved replacement name plaque, same position in both skins.
    target = ROOT / "RetroDABRadio" / name
    with Image.open(target) as source, Image.open(ROOT / "design/retrodabsat-plaque.png") as plaque:
        composed = source.convert("RGBA")
        composed.paste(plaque.convert("RGBA"), (91, 390))
    composed.save(target, optimize=True)
