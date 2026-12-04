#!/usr/bin/env python3
"""
vocs.py — Perfume Material VOC Reference Data Tool

Usage:
  vocs.py lookup material <query>
  vocs.py lookup molecule <query>
  vocs.py lookup molecules <name-or-id> [name-or-id ...]
  vocs.py insert molecule '<json>'
  vocs.py insert material '<json>'
  vocs.py insert molecules '<json-array>'
  vocs.py insert materials '<json-array>'
  vocs.py pubchem '<json-array>'
  vocs.py fetch-annotations <heading> [--max-pages N] [--dump-first-page]
  vocs.py goodscents <name>
  vocs.py ifra <name>
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

# ── File paths ────────────────────────────────────────────────────────────────
# Script lives at .claude/skills/material-lookup-vocs/vocs.py → 3 parents up = project root

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
MATERIALS_FILE = DATA / "materials.json"
MOLECULES_FILE = DATA / "molecules.json"
IFRA_FILE      = DATA / "ifra.json"

ANNOTATIONS_DIR = DATA / "pubchem_annotations"

PUBCHEM_MIN_INTERVAL = 5.0  # 1 req/5s, well under PubChem's documented 5 req/s cap

# ── Helpers ───────────────────────────────────────────────────────────────────

def normalize(s: str) -> str:
    return s.strip().lower()

GREEK = {
    "α": "alpha", "β": "beta",  "γ": "gamma",   "δ": "delta",
    "ε": "epsilon","ζ": "zeta", "η": "eta",      "θ": "theta",
    "ι": "iota",  "κ": "kappa", "λ": "lambda",   "μ": "mu",
    "ν": "nu",    "ξ": "xi",    "ο": "omicron",  "π": "pi",
    "ρ": "rho",   "σ": "sigma", "τ": "tau",      "υ": "upsilon",
    "φ": "phi",   "χ": "chi",   "ψ": "psi",      "ω": "omega",
}

_GREEK_TABLE = str.maketrans(
    {k: v for k, v in GREEK.items()} | {k.upper(): v for k, v in GREEK.items()}
)

def to_molecule_id(name: str) -> str:
    s = name.translate(_GREEK_TABLE)
    s = re.sub(r"\([^)]*\)", "", s)               # strip parentheticals like (Z)-, (±)-
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s.lower())
    s = s.strip("-")
    return re.sub(r"-+", "-", s)

def _search_collection(collection: dict, query: str) -> dict | None:
    q = normalize(query)
    if q in collection:
        return collection[q]
    by_alias = by_cas = by_sub = None
    for entry in collection.values():
        name_n = normalize(entry.get("name", ""))
        if name_n == q:
            return entry
        if by_alias is None and any(normalize(a) == q for a in entry.get("aliases", [])):
            by_alias = entry
        if by_cas is None and normalize(entry.get("cas", "") or "") == q:
            by_cas = entry
        if by_sub is None and q in name_n:
            by_sub = entry
    return by_alias or by_cas or by_sub

def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path) as f:
        return json.load(f)

def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")

# ── lookup ────────────────────────────────────────────────────────────────────

def cmd_lookup(args: list[str]) -> None:
    if len(args) < 2:
        print("Usage: vocs.py lookup material|molecule|molecules <query...>", file=sys.stderr)
        sys.exit(2)

    sub, *rest = args
    query = " ".join(rest)

    if sub == "material":
        collection = _read_json(MATERIALS_FILE).get("materials", {})
        entry = _search_collection(collection, query)
        if entry:
            print(json.dumps(entry))
            sys.exit(0)
        sys.exit(1)

    elif sub == "molecule":
        collection = _read_json(MOLECULES_FILE).get("molecules", {})
        entry = _search_collection(collection, query)
        if entry:
            print(json.dumps(entry))
            sys.exit(0)
        sys.exit(1)

    elif sub == "molecules":
        queries = rest
        collection = _read_json(MOLECULES_FILE).get("molecules", {})
        found, missing = {}, []
        for q in queries:
            entry = _search_collection(collection, q)
            if entry:
                found[q] = entry
            else:
                missing.append(q)
        print(json.dumps({"found": found, "missing": missing}))
        sys.exit(0)

    else:
        print(f"Unknown lookup subcommand: {sub!r}", file=sys.stderr)
        sys.exit(2)

# ── insert ────────────────────────────────────────────────────────────────────

def _insert_batch(file: Path, collection_key: str, entries: list[dict], data: dict | None = None) -> None:
    if data is None:
        data = _read_json(file)
    collection = data.get(collection_key, {})
    inserted = skipped = 0
    for entry in entries:
        eid = entry.get("id")
        if not eid:
            print(f"Warning: entry missing 'id', skipping: {entry.get('name', '?')}", file=sys.stderr)
            continue
        if eid in collection:
            skipped += 1
        else:
            collection[eid] = entry
            inserted += 1
    data[collection_key] = collection
    _write_json(file, data)
    print(f"Inserted {inserted}, skipped {skipped} (already exist) into {file.name}.")

def cmd_insert(args: list[str]) -> None:
    if len(args) < 2:
        print("Usage: vocs.py insert molecule|material|molecules|materials '<json>'", file=sys.stderr)
        sys.exit(2)

    sub, *rest = args
    try:
        payload = json.loads(" ".join(rest))
    except json.JSONDecodeError as e:
        print(f"Invalid JSON: {e}", file=sys.stderr)
        sys.exit(2)

    if isinstance(payload, dict):
        payload = [payload]

    if sub == "molecule":
        data = _read_json(MOLECULES_FILE)
        if len(payload) == 1:
            eid = payload[0].get("id")
            if eid and eid in data.get("molecules", {}):
                print(f"Error: '{eid}' already exists in molecules.json.", file=sys.stderr)
                sys.exit(1)
        _insert_batch(MOLECULES_FILE, "molecules", payload, data)

    elif sub == "material":
        data = _read_json(MATERIALS_FILE)
        if len(payload) == 1:
            eid = payload[0].get("id")
            if eid and eid in data.get("materials", {}):
                print(f"Error: '{eid}' already exists in materials.json.", file=sys.stderr)
                sys.exit(1)
        _insert_batch(MATERIALS_FILE, "materials", payload, data)

    elif sub == "molecules":
        _insert_batch(MOLECULES_FILE, "molecules", payload)

    elif sub == "materials":
        _insert_batch(MATERIALS_FILE, "materials", payload)

    else:
        print(f"Unknown insert subcommand: {sub!r}", file=sys.stderr)
        sys.exit(2)

# ── pubchem ───────────────────────────────────────────────────────────────────

class PubChemBlocked(RuntimeError):
    """PubChem keeps refusing requests for reasons a client can't fix by retrying.

    PubChem reports two independent things on every response: the rolling usage-window
    status (X-Throttling-Control header, Green/Yellow/Red) and whether the request
    actually succeeded. PubChem also enforces a separate temporary IP block for bursty
    clients — that shows a Fault body while the header still reports all-Green, because
    the block isn't part of the rolling window at all. Retrying doesn't help in that
    case, so callers should stop and surface this rather than loop.
    """


class PubChemCongested(RuntimeError):
    """Raised the moment X-Throttling-Control reports Yellow/Red, even on a successful request.

    Waiting for an actual failure before backing off risks tipping into PubChem's harder
    temporary IP block (see PubChemBlocked). So rather than sleeping and retrying, we stop
    as soon as the header shows rising congestion and let the caller report progress so far.
    """


_last_pubchem_request_at = 0.0


def _pubchem_throttle_wait() -> None:
    global _last_pubchem_request_at
    now = time.monotonic()
    wait = _last_pubchem_request_at + PUBCHEM_MIN_INTERVAL - now
    if wait > 0:
        time.sleep(wait)
    _last_pubchem_request_at = time.monotonic()


def _parse_throttle_header(header_value: str) -> dict[str, str]:
    """'Request Count status: Green (0%), Service status: Green (0%), ...' -> {'Request Count': 'Green', ...}"""
    out = {}
    for part in header_value.split(","):
        m = re.search(r"(.+?) status:\s*(Green|Yellow|Red)", part.strip(), re.I)
        if m:
            out[m.group(1).strip()] = m.group(2).capitalize()
    return out


def _pubchem_get(url: str, max_retries: int = 3) -> dict | list | None:
    """Fetch a PubChem PUG-REST/PUG-View URL with self-throttling and backoff.

    Raises PubChemBlocked (rather than retrying forever) when the throttle header
    reports all-Green but the request still fails — see PubChemBlocked docstring.
    Raises PubChemCongested immediately when the header reports Yellow/Red.
    """
    backoff = 1.0
    for attempt in range(max_retries + 1):
        _pubchem_throttle_wait()
        req = urllib.request.Request(url, headers={"User-Agent": "perfume-material-vocs-skill/1.0"})
        header_val = ""
        body = None
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                header_val = r.headers.get("X-Throttling-Control", "")
                body = json.loads(r.read())
        except urllib.error.HTTPError as e:
            # PubChem sends busy/blocked faults as HTTP 503 on some endpoints (raises
            # HTTPError) and as a 200-with-Fault-body JSON on others — normalize both.
            header_val = e.headers.get("X-Throttling-Control", "") if e.headers else ""
            try:
                body = json.loads(e.read())
            except Exception:
                body = {"Fault": {"Message": f"HTTP {e.code}: {e.reason}"}}
        except Exception as e:
            if attempt >= max_retries:
                raise
            print(f"  [pubchem] request error (attempt {attempt + 1}/{max_retries + 1}): {e}", file=sys.stderr)
            time.sleep(backoff)
            backoff = min(backoff * 2, 30)
            continue

        is_fault = isinstance(body, dict) and "Fault" in body
        fault_msg = body.get("Fault", {}).get("Message", "") if is_fault else ""
        is_busy = is_fault and ("busy" in fault_msg.lower() or "too many requests" in fault_msg.lower())

        if not is_busy:
            status = _parse_throttle_header(header_val)
            if status and any(v != "Green" for v in status.values()):
                raise PubChemCongested(
                    f"PubChem throttle status is {header_val!r} — stopping now instead of "
                    f"continuing to hammer a congested endpoint. Wait before retrying."
                )
            return body

        status = _parse_throttle_header(header_val)
        if status and all(v == "Green" for v in status.values()):
            raise PubChemBlocked(
                f"PubChem returned {fault_msg!r} while throttle status was all-Green "
                f"({header_val!r}) — this is PubChem's separate temporary IP block, "
                f"not rate congestion. Retrying will not help; wait and try again later."
            )

        if attempt >= max_retries:
            raise PubChemBlocked(
                f"PubChem still busy after {max_retries + 1} attempts (throttle status: {header_val!r})."
            )

        print(f"  [pubchem] throttled ({header_val or 'no header'}), retrying in {backoff:.1f}s "
              f"(attempt {attempt + 1}/{max_retries + 1})", file=sys.stderr)
        time.sleep(backoff)
        backoff = min(backoff * 2, 30)

    return None


def _load_annotation_cache(slug: str) -> dict[str, list[str]]:
    f = ANNOTATIONS_DIR / f"{slug}.json"
    if f.exists():
        return json.loads(f.read_text())
    return {}


def _extract_l3(data: dict | None, heading: str) -> list[str]:
    if not data:
        return []
    vals = []
    for s1 in data.get("Record", {}).get("Section", []):
        for s2 in s1.get("Section", []):
            for s3 in s2.get("Section", []):
                if s3.get("TOCHeading") != heading:
                    continue
                for info in s3.get("Information", []):
                    for item in info.get("Value", {}).get("StringWithMarkup", []):
                        text = item.get("String", "").strip()
                        if text:
                            vals.append(text)
    return vals

def _parse_bp(vals: list[str]) -> tuple[float | None, str | None]:
    for v in vals:
        # Skip reduced-pressure readings (anything that isn't 760 mmHg)
        if re.search(r"\d+\s*mm\s*[Hh]g", v) and not re.search(r"760\s*mm\s*[Hh]g", v):
            return None, f"{v.strip()} (reduced pressure — atmospheric BP unknown)"
        m = re.search(r"([-–]?\d+\.?\d*)\s*°?\s*C", v)
        if m:
            bp_c = float(m.group(1).replace("–", "-"))
            bp_f = bp_c * 9 / 5 + 32
            return bp_c, f"BP {bp_c}°C ({bp_f:.1f}°F)"
    return None, None

def _bp_to_volatility(bp_c: float | None, bp_str: str | None) -> str:
    prefix = f"{bp_str}; " if bp_str else ""
    if bp_c is None:
        return "—"
    if bp_c < 60:
        return f"{prefix}extremely volatile — dissipates rapidly at room temperature"
    if bp_c < 100:
        return f"{prefix}very volatile — top-note character, significant loss above 40°C"
    if bp_c < 150:
        return f"{prefix}volatile — top-to-middle range, notable evaporation on skin warmth"
    if bp_c < 200:
        return f"{prefix}moderately volatile — mid-note range, some loss on warmer skin"
    return f"{prefix}low volatility — base-note anchor, heat-stable in most applications"

def cmd_pubchem(args: list[str]) -> None:
    if not args:
        print("Usage: vocs.py pubchem '<json-array>'", file=sys.stderr)
        sys.exit(2)

    try:
        molecules = json.loads(" ".join(args))
    except json.JSONDecodeError as e:
        print(f"Invalid JSON: {e}", file=sys.stderr)
        sys.exit(2)

    if isinstance(molecules, dict):
        molecules = [molecules]

    # Bulk-harvested local cache (see `fetch-annotations`) takes priority over live
    # per-molecule boiling-point calls — skips the network entirely for cached CIDs.
    bp_cache = _load_annotation_cache("boiling-point")

    total = len(molecules)
    print(
        f"[pubchem] {total} molecule(s) queued — self-throttling to 1 request/"
        f"{PUBCHEM_MIN_INTERVAL:.0f}s per PubChem call, so large batches take a while",
        file=sys.stderr,
    )

    results = []

    try:
        for idx, mol in enumerate(molecules, start=1):
            name         = mol.get("name") or mol.get("common_name", "Unknown")
            cas          = mol.get("cas")
            cid          = mol.get("pubchem_cid") or mol.get("pubchem_id")
            odor_desc    = mol.get("odor_description")
            olf_family   = mol.get("olfactive_family")

            print(f"[pubchem] ({idx}/{total}) {name}...", file=sys.stderr)

            entry = {
                "id":               to_molecule_id(name),
                "name":             name,
                "aliases":          [],
                "cas":              cas,
                "pubchem_cid":      cid,
                "smiles":           None,
                "odor_description": odor_desc or "—",
                "olfactive_family": olf_family,
                "ifra_status":      None,
                "ifra_limits":      None,
                "logp":             None,
                "boiling_point_c":  None,
                "volatility_note":  "—",
                "sources":          [],
            }

            # Look up CID from name or CAS if not provided
            if not cid:
                for identifier in filter(None, [name, cas]):
                    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{urllib.parse.quote(identifier)}/cids/JSON"
                    data = _pubchem_get(url)
                    if data:
                        cids = data.get("IdentifierList", {}).get("CID", [])
                        if cids:
                            cid = cids[0]
                            entry["pubchem_cid"] = cid
                            break

            if cid:
                cid_str = str(cid)

                # Canonical SMILES + XLogP3 in one call
                props_data = _pubchem_get(
                    f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/property/CanonicalSMILES,XLogP/JSON"
                )
                if props_data:
                    props = props_data.get("PropertyTable", {}).get("Properties", [])
                    if props:
                        p = props[0]
                        entry["smiles"] = p.get("CanonicalSMILES") or p.get("ConnectivitySMILES") or p.get("IsomericSMILES")
                        entry["logp"] = p.get("XLogP")

                # Boiling point (proxy for volatility / note character)
                if cid_str in bp_cache:
                    bp_vals = bp_cache[cid_str]
                    print("  [pubchem] boiling point: cache hit", file=sys.stderr)
                else:
                    bp_data = _pubchem_get(
                        f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON?heading=Boiling+Point"
                    )
                    bp_vals = _extract_l3(bp_data, "Boiling Point")
                bp_c, bp_str = _parse_bp(bp_vals)
                entry["boiling_point_c"]  = bp_c
                entry["volatility_note"]  = _bp_to_volatility(bp_c, bp_str)

                # CAS is in synonyms, not properties
                if not entry["cas"]:
                    syn_data = _pubchem_get(
                        f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/synonyms/JSON"
                    )
                    if syn_data:
                        syns = syn_data.get("InformationList", {}).get("Information", [{}])[0].get("Synonym", [])
                        for syn in syns:
                            if re.fullmatch(r"\d{2,7}-\d{2}-\d", syn):
                                entry["cas"] = syn
                                break

                entry["sources"] = [f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}"]

            results.append(entry)
    except (PubChemBlocked, PubChemCongested) as e:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        remaining = molecules[len(results):]
        print(
            f"\nStopped after {len(results)}/{total} molecule(s) — {e}\n"
            f"{len(remaining)} molecule(s) not yet fetched: "
            f"{[m.get('name') or m.get('common_name') for m in remaining]}",
            file=sys.stderr,
        )
        sys.exit(1)

    print(json.dumps(results, indent=2, ensure_ascii=False))
    sys.exit(0)

def cmd_fetch_annotations(args: list[str]) -> None:
    if not args:
        print(
            "Usage: vocs.py fetch-annotations <heading> [--max-pages N] [--dump-first-page]\n"
            "  heading: e.g. 'Boiling Point' (the only heading `pubchem` currently reads from cache)\n"
            "  --dump-first-page: write the raw page-1 JSON to _raw_sample_<slug>.json for\n"
            "    schema inspection before trusting the parser on a full harvest — this endpoint's\n"
            "    exact response shape has not been live-verified against this parser yet.",
            file=sys.stderr,
        )
        sys.exit(2)

    heading = args[0]
    max_pages = None
    if "--max-pages" in args:
        i = args.index("--max-pages")
        max_pages = int(args[i + 1])
    dump_first = "--dump-first-page" in args

    slug = to_molecule_id(heading)
    ANNOTATIONS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = ANNOTATIONS_DIR / f"{slug}.json"

    heading_q = urllib.parse.quote(heading)
    page = 1
    total_pages = None
    completed = False
    # Merge into whatever's already cached — a partial harvest interrupted by a
    # block and resumed later should accumulate, not stomp prior progress.
    index: dict[str, list[str]] = _load_annotation_cache(slug)

    while True:
        url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/annotations/heading/JSON?heading={heading_q}&page={page}"
        try:
            data = _pubchem_get(url)
        except (PubChemBlocked, PubChemCongested) as e:
            print(f"Stopped at page {page}/{total_pages or '?'}: {e}", file=sys.stderr)
            break

        if dump_first and page == 1:
            raw_out = ANNOTATIONS_DIR / f"_raw_sample_{slug}.json"
            raw_out.write_text(json.dumps(data, indent=2))
            print(f"Dumped raw page 1 to {raw_out} for schema inspection.", file=sys.stderr)

        ann_root = (data or {}).get("Annotations", {})
        if total_pages is None:
            total_pages = ann_root.get("TotalPages") or ann_root.get("TotalPage")
        annotations = ann_root.get("Annotation", [])
        if not annotations:
            print(
                f"No 'Annotation' list found on page {page} — response schema may differ from "
                f"what this parser expects. Top-level keys seen: {list((data or {}).keys())}. "
                f"Re-run with --dump-first-page and inspect the raw JSON before retrying. Stopping.",
                file=sys.stderr,
            )
            break

        for entry in annotations:
            cids = (entry.get("LinkedRecords") or {}).get("CID") or []
            texts = []
            for d in entry.get("Data", []):
                for v in d.get("Value", {}).get("StringWithMarkup", []):
                    s = v.get("String", "").strip()
                    if s:
                        texts.append(s)
            for cid in cids:
                index.setdefault(str(cid), []).extend(texts)

        eta_str = ""
        if total_pages:
            eta = (total_pages - page) * PUBCHEM_MIN_INTERVAL
            eta_str = f", ETA ~{eta:.0f}s remaining"
        print(
            f"  page {page}/{total_pages or '?'}: {len(annotations)} annotations, "
            f"{len(index)} unique CIDs so far{eta_str}",
            file=sys.stderr,
        )

        if max_pages and page >= max_pages:
            print(f"Stopping at --max-pages {max_pages} (of {total_pages or '?'} total).", file=sys.stderr)
            break
        if total_pages and page >= total_pages:
            completed = True
            break
        page += 1

    if not index:
        print(f"No annotations collected — leaving {out_file} untouched.", file=sys.stderr)
        sys.exit(1)

    out_file.write_text(json.dumps(index, indent=2))
    status = "complete" if completed else "PARTIAL (interrupted — re-run to continue)"
    print(f"Wrote {len(index)} CIDs to {out_file} [{status}]")
    if not completed:
        sys.exit(1)

# ── goodscents ────────────────────────────────────────────────────────────────

def _fetch_html(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None

class _LinkParser(HTMLParser):
    """Collect (href, text) pairs for <a> tags matching a path prefix."""
    def __init__(self, prefix: str):
        super().__init__()
        self.prefix = prefix
        self.links: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._buf = ""

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            if self.prefix in href:
                self._current_href = href
                self._buf = ""

    def handle_data(self, data):
        if self._current_href is not None:
            self._buf += data

    def handle_endtag(self, tag):
        if tag == "a" and self._current_href is not None:
            text = self._buf.strip()
            if text:
                self.links.append((self._current_href, text))
            self._current_href = None
            self._buf = ""

def _goodscents_search(query: str) -> dict:
    url = f"https://www.thegoodscentscompany.com/search3.php?qm=product&qc=all&q={urllib.parse.quote(query)}"
    html = _fetch_html(url)
    if not html:
        return {"status": "not_found"}

    parser = _LinkParser("/data/rm/")
    parser.feed(html)
    results = parser.links  # [(href, name), ...]

    if not results:
        return {"status": "not_found"}

    q = normalize(query)
    for href, name in results:
        if normalize(name) == q:
            return {"status": "single", "href": href, "name": name}

    if len(results) == 1:
        return {"status": "single", "href": results[0][0], "name": results[0][1]}

    return {
        "status": "multiple",
        "matches": [{"name": name, "href": href} for href, name in results[:10]],
    }

def _goodscents_material_page(html: str) -> dict:
    """Extract odor descriptors and listed constituent molecules from a material page."""
    odor_parser = _LinkParser("/odor/")
    odor_parser.feed(html)
    odor_descriptors = list(dict.fromkeys(name for _, name in odor_parser.links))

    mol_parser = _LinkParser("/data/ch/")
    mol_parser.feed(html)
    seen: set[str] = set()
    molecules = []
    for href, name in mol_parser.links:
        slug = re.search(r"/data/ch/([^\"']+)\.html", href)
        if slug and slug.group(1) not in seen:
            seen.add(slug.group(1))
            molecules.append({"goodscents_slug": slug.group(1), "name": name})

    return {"odor_descriptors": odor_descriptors, "molecules": molecules}

def _goodscents_molecule_page(html: str) -> dict:
    """Extract odor descriptors and CAS from an individual molecule page."""
    odor_parser = _LinkParser("/odor/")
    odor_parser.feed(html)
    descriptors = list(dict.fromkeys(name for _, name in odor_parser.links))

    cas = None
    m = re.search(r"\b(\d{2,7}-\d{2}-\d)\b", html)
    if m:
        cas = m.group(1)

    return {
        "odor_description": ", ".join(descriptors) if descriptors else None,
        "cas": cas,
    }

def cmd_goodscents(args: list[str]) -> None:
    if not args:
        print("Usage: vocs.py goodscents <material-name-or-href>", file=sys.stderr)
        sys.exit(2)

    query = " ".join(args)

    # Allow re-runs with a direct href after user picks from multiple
    if query.startswith("/data/rm/") or query.startswith("http"):
        url = query if query.startswith("http") else f"https://www.thegoodscentscompany.com{query}"
        html = _fetch_html(url)
        if not html:
            print(json.dumps({"status": "not_found"}))
            sys.exit(0)
        parsed = _goodscents_material_page(html)
        print(json.dumps({"status": "found", "url": url, **parsed}, indent=2, ensure_ascii=False))
        sys.exit(0)

    result = _goodscents_search(query)

    if result["status"] in ("not_found", "multiple"):
        print(json.dumps(result, indent=2))
        sys.exit(0)

    # Single result — fetch material page then enrich each molecule
    href = result["href"]
    mat_url = href if href.startswith("http") else f"https://www.thegoodscentscompany.com{href}"
    html = _fetch_html(mat_url)
    if not html:
        print(json.dumps({"status": "not_found"}))
        sys.exit(0)

    parsed = _goodscents_material_page(html)

    enriched = []
    for mol in parsed.get("molecules", [])[:20]:  # cap to avoid hammering site
        time.sleep(0.3)
        mol_url = f"https://www.thegoodscentscompany.com/data/ch/{mol['goodscents_slug']}.html"
        mol_html = _fetch_html(mol_url)
        if mol_html:
            mol.update(_goodscents_molecule_page(mol_html))
        enriched.append(mol)

    print(json.dumps({
        "status": "found",
        "material_meta": {
            "name": result["name"],
            "url": mat_url,
            "odor_descriptors": parsed.get("odor_descriptors", []),
        },
        "molecules": enriched,
    }, indent=2, ensure_ascii=False))
    sys.exit(0)

# ── ifra ──────────────────────────────────────────────────────────────────────

def cmd_ifra(args: list[str]) -> None:
    if not args:
        print("Usage: vocs.py ifra <name>", file=sys.stderr)
        sys.exit(2)

    query = " ".join(args)
    collection = _read_json(IFRA_FILE).get("standards", {})
    entry = _search_collection(collection, query)
    if entry:
        print(json.dumps(entry))
        sys.exit(0)
    sys.exit(1)

# ── entry point ───────────────────────────────────────────────────────────────

COMMANDS = {
    "lookup":             cmd_lookup,
    "insert":             cmd_insert,
    "pubchem":            cmd_pubchem,
    "fetch-annotations":  cmd_fetch_annotations,
    "goodscents":         cmd_goodscents,
    "ifra":               cmd_ifra,
}

def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    COMMANDS[sys.argv[1]](sys.argv[2:])

if __name__ == "__main__":
    main()
