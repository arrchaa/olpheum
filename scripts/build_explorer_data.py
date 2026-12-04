"""Build data/explorer.json for the material explorer.

Sources:
  - perfume_chemistry_deepdive.md (molecule tables, animal materials, ingredient categories)
  - data/ifra.json (restriction status, matched by name / alias)

Usage:
  python3 scripts/build_explorer_data.py [path/to/perfume_chemistry_deepdive.md]
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NOTES = Path.home() / "olpheum_old_ideas/.claude/perfume_chemistry_deepdive.md"
IFRA_FILE = ROOT / "data/ifra.json"
OUT_FILE = ROOT / "data/explorer.json"

# Free-text "found in" names that refer to the same material as a canonical entry.
MATERIAL_CANON = {
    "musk deer secretion": "Musk (deer)",
    "musk (deer)": "Musk (deer)",
    "agarwood (oud)": "Agarwood (oud)",
    "oakmoss (lichen)": "Oakmoss",
    "cedar": "Cedarwood",
    "vanilla bean": "Vanilla",
    "angelica root": "Angelica",
    "benzoin resin": "Benzoin",
}

# "Found in" entries that are broad sources, not perfumery materials.
GENERAL_SOURCES = {
    "all-green-plants", "leaves", "many-flowers", "many-herbs", "human-body", "fermented-fruits",
    "stone-fruits", "unripe-fruit", "conifer-woods", "leather", "woodsmoke", "whisky",
}

# Extra names to try when matching molecules against IFRA entries.
MOLECULE_IFRA_ALIASES = {
    "neral-geranial": ["citral"],
    "geraniol-citronellol": ["geraniol", "citronellol"],
    "ionones-alpha-beta": ["alpha-ionone", "beta-ionone"],
    "damascone": ["alpha-damascone", "beta-damascone", "delta-damascone"],
    "damascenone": ["beta-damascenone"],
    "c10-c12-aliphatic-aldehydes": ["decanal", "undecanal", "dodecanal"],
}

# Suffixes IFRA uses for natural extracts ("oakmoss extracts", "cassia oil").
EXTRACT_SUFFIXES = ("oil", "root oil", "oils", "extract", "extracts", "absolute", "resinoid")


def slug(text: str) -> str:
    text = text.lower().replace("α", "alpha").replace("β", "beta").replace("γ", "gamma").replace("δ", "delta")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def split_list(cell: str) -> list[str]:
    return [p.strip() for p in cell.split(",") if p.strip()]


def table_rows(line: str) -> list[str] | None:
    if not line.startswith("|") or set(line.replace("|", "").strip()) <= {"-"}:
        return None
    return [c.strip() for c in line.strip().strip("|").split("|")]


def canon_material(raw: str) -> str:
    raw = raw.split(";")[0].strip()
    key = raw.lower()
    if key in MATERIAL_CANON:
        return MATERIAL_CANON[key]
    stripped = re.sub(r"\s*\(.*$", "", raw).strip()
    if stripped.lower() in MATERIAL_CANON:
        return MATERIAL_CANON[stripped.lower()]
    return stripped[:1].upper() + stripped[1:]


def parse_notes(path: Path):
    molecules: dict[str, dict] = {}
    materials: dict[str, dict] = {}

    def material(name: str) -> dict:
        mid = slug(name)
        if mid not in materials:
            materials[mid] = {
                "id": mid, "name": name, "category": None, "origin": None,
                "smell": [], "status": None, "molecules": [], "ifra": None,
            }
        return materials[mid]

    part = None
    family = note = None
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            part = line[3:]
            continue
        m = re.match(r"### \d+\.\d+ (.+?)(?: — (.+))?$", line)
        if m and part and part.startswith("Part 2"):
            family, note = m.group(1), m.group(2)
            continue

        row = table_rows(line)
        if part and part.startswith("Part 2") and row and len(row) == 3 and row[0] != "Molecule":
            name, smell, found = row
            mid = slug(name)
            found_ids = []
            for raw in split_list(found):
                mat = material(canon_material(raw))
                mat["molecules"].append(mid)
                found_ids.append(mat["id"])
            molecules[mid] = {
                "id": mid, "name": name, "family": family, "note": note,
                "smell": [s.lower() for s in split_list(smell)],
                "foundIn": found_ids, "ifra": None,
            }
        elif part and part.startswith("Part 3") and row and len(row) == 4 and row[0] != "Material":
            name, origin, smell, status = row
            mat = material(canon_material(name))
            mat.update(category="Animal", origin=origin, smell=[s.lower() for s in split_list(smell)], status=status)
        elif part and part.startswith("Appendix A"):
            m = re.match(r"\*\*(.+?):\*\* (.+)", line)
            if m and not m.group(1).startswith("Animal"):
                category = m.group(1)
                for raw in split_list(m.group(2)):
                    mat = material(canon_material(raw))
                    mat["category"] = mat["category"] or category

    return molecules, materials


def ifra_index(path: Path) -> dict[str, dict]:
    standards = json.loads(path.read_text())["standards"]
    index = {}
    for entry in standards.values():
        summary = {
            "name": entry["name"],
            "status": entry["status"],
            "reason": entry.get("restriction_reason"),
            "fineFragrance": (entry.get("limits") or {}).get("cat_5b"),
            "cas": [entry["cas"]] if isinstance(entry.get("cas"), str) else (entry.get("cas") or []),
        }
        for n in [entry["name"], *entry.get("aliases", [])]:
            index.setdefault(n.lower().strip(), summary)
    return index


def match_ifra(names: list[str], index: dict, allow_extract: bool) -> list[dict]:
    hits = []
    for n in names:
        n = n.lower().strip()
        cands = [n]
        if allow_extract:
            cands += [f"{n} {s}" for s in EXTRACT_SUFFIXES]
        for c in cands:
            if c in index and index[c] not in hits:
                hits.append(index[c])
    return hits


def molecule_names(mol: dict) -> list[str]:
    raw = mol["name"]
    names = [raw]
    names += [p.strip() for p in re.sub(r"\(.*?\)", "", raw).split("/")]
    names += re.findall(r"\((.*?)\)", raw)
    return [*names, *MOLECULE_IFRA_ALIASES.get(mol["id"], [])]


def main():
    notes = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NOTES
    molecules, materials = parse_notes(notes)
    index = ifra_index(IFRA_FILE)

    for mol in molecules.values():
        mol["ifra"] = match_ifra(molecule_names(mol), index, allow_extract=False) or None
    for mat in materials.values():
        if not mat["category"]:
            mat["category"] = "General source" if mat["id"] in GENERAL_SOURCES else "Other"
        names = [mat["name"], re.sub(r"\s*\(.*?\)", "", mat["name"])]
        mat["ifra"] = match_ifra(names, index, allow_extract=True) or None

    OUT_FILE.write_text(json.dumps({
        "_note": f"Generated by scripts/build_explorer_data.py from {notes.name} and ifra.json",
        "materials": dict(sorted(materials.items())),
        "molecules": dict(sorted(molecules.items())),
    }, indent=2, ensure_ascii=False))

    print(f"{len(materials)} materials, {len(molecules)} molecules -> {OUT_FILE.relative_to(ROOT)}")
    for kind, coll in (("material", materials), ("molecule", molecules)):
        for item in coll.values():
            if item["ifra"]:
                print(f"  IFRA {kind}: {item['name']} -> {[h['name'] + ' (' + h['status'] + ')' for h in item['ifra']]}")


if __name__ == "__main__":
    main()
