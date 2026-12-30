"""Small standard GNU MO writer for this project's singular gettext catalogs.
GNU msgfmt remains preferred, particularly for plurals or contexts.
"""
import argparse
import ast
import struct
from pathlib import Path

def compile_catalog(source, target):
    entries = {}
    key = value = None
    section = None
    fuzzy = False
    def flush():
        if key is not None and value is not None and not fuzzy and (value or key == ""):
            if key in entries:
                raise ValueError("Duplicate msgid: " + key)
            entries[key] = value
    for raw in source.read_text(encoding="utf-8").splitlines() + [""]:
        line = raw.strip()
        if not line:
            flush()
            key = value = section = None
            fuzzy = False
        elif line.startswith("#"):
            if line.startswith("#,") and "fuzzy" in [f.strip() for f in line[2:].split(",")]:
                fuzzy = True
        elif line.startswith(("msgctxt ", "msgid_plural ", "msgstr[")):
            raise ValueError("Use GNU msgfmt for contexts or plurals")
        elif line.startswith("msgid "):
            if key is not None:
                flush()
                fuzzy = False
            key, value, section = ast.literal_eval(line[6:]), None, "id"
        elif line.startswith("msgstr "):
            value, section = ast.literal_eval(line[7:]), "str"
        elif line.startswith('"'):
            value_part = ast.literal_eval(line)
            if section == "id": key += value_part
            elif section == "str": value += value_part
            else: raise ValueError("Unexpected continuation")
        else:
            raise ValueError("Unrecognised PO line: " + line)
    pairs = sorted((k.encode("utf-8"), v.encode("utf-8")) for k,v in entries.items())
    n = len(pairs)
    start = 28 + n * 16
    orig = trans = b""
    a, b = [], []
    for k,v in pairs:
        a.append((len(k), start+len(orig)))
        orig += k+b"\0"
    for k,v in pairs:
        b.append((len(v), start+len(orig)+len(trans)))
        trans += v+b"\0"
    target.write_bytes(struct.pack("<7I",0x950412de,0,n,28,28+8*n,0,0) +
                       b"".join(struct.pack("<2I",*x) for x in a+b) + orig + trans)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, required=True)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    compile_catalog(args.source, args.o)
