import ast
import csv
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL = ROOT / ".venv27" / "Lib" / "site-packages"
NYREV = ROOT / ".venv" / "Lib" / "site-packages"


def record_py_files(site, pattern):
    dist = next(site.glob(pattern))
    files = set()
    with (dist / "RECORD").open(newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row:
                continue
            rel = row[0].replace("\\", "/")
            if not rel.endswith(".py"):
                continue
            if rel.startswith("..") or not (site / rel).is_file():
                continue
            files.add(rel)
    return sorted(files)


def parse_all(site, files, label):
    errors = []
    parsed = 0
    for rel in files:
        path = site / rel
        try:
            with tokenize.open(path) as f:
                source = f.read()
            ast.parse(source, filename=str(path), type_comments=True)
            parsed += 1
        except Exception as exc:
            errors.append((rel, type(exc).__name__, str(exc)))
    print(f"parse {label}: ok={parsed} errors={len(errors)}")
    for rel, kind, msg in errors[:15]:
        print(f"  ERROR {rel}: {kind}: {msg}")


def top_group(rel):
    return rel.split("/", 1)[0]


official_files = record_py_files(OFFICIAL, "mc_netease_sdk-*.dist-info")
nyrev_files = record_py_files(NYREV, "mc_netease_sdk_nyrev-*.dist-info")
official_set, nyrev_set = set(official_files), set(nyrev_files)

print("official .py files:", len(official_files))
print("nyrev .py files:", len(nyrev_files))
print("shared .py files:", len(official_set & nyrev_set))
print("only official:", len(official_set - nyrev_set))
print("only nyrev:", len(nyrev_set - official_set))

from collections import Counter
print("\nofficial by top-level:")
for k, v in sorted(Counter(top_group(x) for x in official_files).items()):
    print(f"  {k}: {v}")
print("\nnyrev by top-level:")
for k, v in sorted(Counter(top_group(x) for x in nyrev_files).items()):
    print(f"  {k}: {v}")

only_official = sorted(official_set - nyrev_set)
only_nyrev = sorted(nyrev_set - official_set)
intentional = {"MC/", "Meta/", "Preset/"}
other_only_official = [x for x in only_official if not x.startswith(tuple(intentional))]
print("\nonly official excluding MC/Meta/Preset:", len(other_only_official))
for x in other_only_official:
    print("  ", x)
print("\nonly nyrev:", len(only_nyrev))
for x in only_nyrev:
    print("  ", x)

print("\nMC/Meta/Preset files removed in nyrev:", len(only_official) - len(other_only_official))
print("  MC:", sum(1 for x in only_official if x.startswith("MC/")))
print("  Meta:", sum(1 for x in only_official if x.startswith("Meta/")))
print("  Preset:", sum(1 for x in only_official if x.startswith("Preset/")))

parse_all(OFFICIAL, official_files, "official")
parse_all(NYREV, nyrev_files, "nyrev")
