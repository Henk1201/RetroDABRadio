"""Compile the standard gettext catalogs into an installation locale directory."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys


def build(destination, python_msgfmt=None):
    if python_msgfmt is None:
        tool = shutil.which("msgfmt")
        if not tool:
            raise SystemExit("GNU msgfmt is required; install gettext on the build host.")
        command = [tool, "--check"]
    else:
        # Singular-only compiler (CPython helper or bundled compile_singular.py),
        # explicitly requested when GNU tools are not installed on the build host.
        command = [sys.executable, str(python_msgfmt)]
    for po in sorted(Path(__file__).resolve().parent.glob("*.po")):
        if python_msgfmt is not None and any(
                line.startswith("msgid_plural ")
                for line in po.read_text(encoding="utf-8").splitlines()):
            raise SystemExit(f"{po.name}: plural messages require GNU msgfmt")
        target = Path(destination) / po.stem / "LC_MESSAGES" / "RetroDABRadio.mo"
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(command + ["-o", str(target), str(po)], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--python-msgfmt", type=Path)
    args = parser.parse_args()
    build(args.destination, args.python_msgfmt)
