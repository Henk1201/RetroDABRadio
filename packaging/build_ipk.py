"""Rebuild the universal IPK from the checked-out source."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

repo = Path(__file__).resolve().parents[1]
output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else repo
output.mkdir(parents=True, exist_ok=True)
name = "enigma2-plugin-extensions-retrodabradio_2.5.5-r0_all.ipk"
with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp)
    data = stage / "data"
    control = stage / "control"
    plugin = data / "usr/lib/enigma2/python/Plugins/Extensions/RetroDABRadio"
    shutil.copytree(repo / "RetroDABRadio", plugin,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".gitkeep"))
    control.mkdir()
    shutil.copy2(repo / "packaging/preinst", control / "preinst")
    (control / "preinst").chmod(0o755)
    size = (sum(p.stat().st_size for p in data.rglob("*") if p.is_file()) + 1023) // 1024
    meta = (repo / "packaging/control").read_text()
    meta = "\n".join(f"Installed-Size: {size}" if x.startswith("Installed-Size:") else x for x in meta.splitlines()) + "\n"
    (control / "control").write_text(meta)
    for folder in ("data", "control"):
        subprocess.run(["tar", "--owner=0", "--group=0", "--numeric-owner", "-czf",
                        str(stage / (folder + ".tar.gz")), "-C", str(stage / folder), "."], check=True)
    (stage / "debian-binary").write_text("2.0\n")
    package = output / name
    if package.exists():
        package.unlink()
    subprocess.run(["ar", "rc", str(package), "debian-binary", "control.tar.gz", "data.tar.gz"], cwd=stage, check=True)
    print(package)
