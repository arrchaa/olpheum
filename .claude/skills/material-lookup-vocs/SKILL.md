---
name: material-lookup-vocs
description: Given any perfumery raw material, identifies its key aroma molecule constituents, looks up each molecule's odor description, logP, and IFRA status, and documents handling considerations. Checks local reference data first; saves new findings after external lookup. Ends with IFRA compliance summary per product category and any constituent-level restriction triggers.
---

# Material Lookup: VOCs

## When to Use

- User asks "what's in Rose Absolute?" or "look up [material]"
- User wants to populate the Material Library with constituent data
- User wants to know a material's IFRA status or which constituent triggers a restriction
- User invokes `/material-lookup-vocs`
- Material entry in library is missing `gcms_summary`, `constituents[]`, or `handlingNotes`
- User is building out the Aroma Molecule Database for a set of materials

---

## Scripts

All data operations use a single unified script:

```
python3 .claude/skills/material-lookup-vocs/vocs.py <command> [args]
```

| Command                                                           | What it does                                                                                                                                  |
| ----------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `lookup material <query>`                                         | Exits 0 + JSON if found, 1 if not                                                                                                             |
| `lookup molecule <query>`                                         | Exits 0 + JSON if found, 1 if not. Matches name, alias, or CAS                                                                                |
| `lookup molecules <n1> [n2 ...]`                                  | Always exits 0; prints `{"found": {...}, "missing": [...]}`                                                                                   |
| `insert molecule '<json>'`                                        | Single insert; exits 1 if id already exists                                                                                                   |
| `insert material '<json>'`                                        | Single insert; exits 1 if id already exists                                                                                                   |
| `insert molecules '<json-array>'`                                 | Batch insert; skips existing ids; prints summary                                                                                              |
| `pubchem '<json-array>'`                                          | Batch-fetch PubChem data; outputs molecule entry array                                                                                        |
| `fetch-annotations <heading> [--max-pages N] [--dump-first-page]` | One-time bulk harvest of a PubChem annotation heading (e.g. `Boiling Point`) into a local cache that `pubchem` reads before making live calls |
| `goodscents <name>`                                               | Scrape Good Scents for odor descriptors + constituent molecules                                                                               |
| `ifra <name>`                                                     | Look up in local bundled IFRA data; exits 0 + JSON or 1 if not found                                                                          |

---

## Step 1 — Identify the material

Extract the specific material from the user's message. If ambiguous (e.g. "rose" → Rose Absolute vs. Rose Otto vs. Rose CO₂ extract), ask one clarifying question before proceeding.

Note the intended product category if given — it affects which IFRA limits apply. If not given, default to reporting Fine Fragrance (IFRA Category 5b).

---

## Step 2 — Check local reference data first

```
python3 .claude/skills/material-lookup-vocs/vocs.py lookup material "<material>"
```

- **Exit 0 (found):** the JSON output is the material entry. Collect all `molecule_id` values from `constituents[]` and batch-check them:

  ```
  python3 .claude/skills/material-lookup-vocs/vocs.py lookup molecules <id1> <id2> ...
  ```

  All should be in `found`. **Skip Steps 3–5.** Still do Step 6.

- **Exit 1 (not found):** continue to Step 3.

---

## Step 3 — Check local IFRA data

```
python3 .claude/skills/material-lookup-vocs/vocs.py ifra "<material>"
```

- **Exit 0:** captures restriction status and per-category limits. Save for Step 6.
- **Exit 1:** material is either unrestricted or not in the bundled IFRA dataset. Note as "No IFRA standard found — assumed unrestricted unless constituent molecules trigger limits."

Then continue to Step 4.

---

## Step 4 — Look up constituent molecules on Good Scents

```
python3 .claude/skills/material-lookup-vocs/vocs.py goodscents "<material>"
```

Handle each status:

**`not_found`** → proceed to Step 4-Fallback.

**`found`** → proceed to Step 5 with the output (contains `material_meta` and `molecules`).

**`multiple`** → present the match list to the user, e.g.:

```
Multiple matches on Good Scents for "jasmine":
1. Jasmine Absolute (Jasminum grandiflorum)
2. Jasmine Sambac Absolute (Jasminum sambac)
3. Jasmine CO₂ Extract
Which did you mean? (enter a number, or "none" to search manually)
```

Wait for the user's reply. If "none", proceed to Step 4-Fallback. Otherwise re-run with the chosen result.

---

## Step 4-Fallback — Web search for primary aroma constituents

Run a **WebSearch** for:

```
"[material]" GC/MS analysis key aroma constituents perfumery
```

If that yields thin results, also try:

```
"[material]" volatile compounds aroma chemistry site:pubs.acs.org OR site:sciencedirect.com
```

Prefer sources in this order:

1. **PubChem** — pubchem.ncbi.nlm.nih.gov (authoritative chemical properties)
2. **The Good Scents Company** — thegoodscentscompany.com (odor descriptors per molecule)
3. **OlfactionBase** — olfactionbase.com (odor classification, ~4,000 odorant molecules)
4. **Peer-reviewed journals** — _Journal of Agricultural and Food Chemistry_, _Flavour and Fragrance Journal_, _Perfumer & Flavorist_
5. **Leffingwell ESO 2000** — if cited by other sources (essential oils GC/MS data)

Identify **all aroma-significant molecules** — aim for full coverage to enable the Ingredient Network's shared-molecule edges. Include dominant and secondary constituents; only exclude molecules with no odor significance.

Then proceed to Step 5-PubChem.

---

## Step 5 — Batch-check molecule cache and fetch missing

### Batch-check which molecules are already local:

```
python3 .claude/skills/material-lookup-vocs/vocs.py lookup molecules <name1> <name2> ...
```

Use the `found` entries directly. For `missing`, proceed to PubChem.

### Fetch missing molecules from PubChem:

```
python3 .claude/skills/material-lookup-vocs/vocs.py pubchem '<json-array>'
```

Each array element:

```json
[
  {
    "name": "<common name>",
    "cas": "<CAS number or null>",
    "odor_description": "<from Good Scents or null>",
    "olfactive_family": "<Floral/Citrus/Wood/Musk/etc. or null>"
  }
]
```

The script fetches: PubChem CID, canonical SMILES, molecular formula, XLogP3, and boiling point for each molecule. It self-throttles to PubChem's rate limit and checks the local `pubchem_annotations/` boiling-point cache (see `fetch-annotations`) before each live call.

**If the script exits 1 with a "temporary IP block" message:** stop — do not re-run in a loop or retry aggressively, that's what causes the block in the first place. Report the block to the user and wait; there's no client-side fix for an active block. Any molecules already fetched are still printed before the error, so nothing already-cached is lost.

**Review the output before inserting.** Check:

- `logp` is XLogP3 (fat affinity proxy), not a different scale
- `boiling_point_c` is the atmospheric BP, not a reduced-pressure value
- `odor_description` looks right — the script passes through whatever was given, so correct any misattributions from Step 4

Correct any misinterpretations before proceeding to Step 7.

---

## Step 6 — Check constituent IFRA status

For each molecule in the material's `constituents[]`, run:

```
python3 .claude/skills/material-lookup-vocs/vocs.py ifra "<molecule_name>"
```

Flag any molecule with `ifra_status: "restricted"` or `"banned"`. These become constituent-level restriction triggers on the material — e.g., "Rose Absolute restricted in Fine Fragrance due to Geraniol (Category 5b limit: 0.5%)."

---

## Step 7 — Save to reference data

**Only applies when data came from Good Scents or web search — skip if all data came from local files.**

### New molecules (from Step 5-PubChem)

```
python3 .claude/skills/material-lookup-vocs/vocs.py insert molecules '<json-array>'
```

Each entry must match the molecule schema:

```json
{
  "id": "<kebab-case-id>",
  "name": "<display name>",
  "aliases": [],
  "cas": "<CAS number or null>",
  "pubchem_cid": "<integer or null>",
  "smiles": "<canonical SMILES or null>",
  "odor_description": "<sensory notes>",
  "olfactive_family": "<Floral | Citrus | Wood | Musk | Spice | Green | Amber | Animalic | Aquatic | Gourmand>",
  "ifra_status": null,
  "ifra_limits": null,
  "logp": "<XLogP3 value or null>",
  "boiling_point_c": "<number or null>",
  "sources": ["<url>"]
}
```

- `ifra_status`: `null` | `"restricted"` | `"banned"` — populate from Step 6
- `ifra_limits`: only present if restricted; keyed by IFRA category (see reference table below)
- Molecule sources = chemical property pages (PubChem, Good Scents individual compound page). GC/MS study citations go on the material, not the molecule.

### New material

```
python3 .claude/skills/material-lookup-vocs/vocs.py insert material '<json>'
```

Entry schema:

```json
{
  "id": "<kebab-case-id>",
  "name": "<display name>",
  "scientific_name": "<binomial or null>",
  "variety": "<absolute | CO₂ extract | essential oil | synthetic | etc. or null>",
  "olfactive_family": "<family>",
  "note": "<Top | Middle | Base>",
  "ifra_status": "<null | 'restricted' | 'banned'>",
  "ifra_limits": {
    "cat_1": null,
    "cat_2": null,
    "cat_3": null,
    "cat_4": null,
    "cat_5a": null,
    "cat_5b": 0.23,
    "cat_5c": null,
    "cat_5d": null,
    "cat_6": null,
    "cat_7a": null,
    "cat_7b": null,
    "cat_8": null,
    "cat_9": null,
    "cat_10a": null,
    "cat_10b": null,
    "cat_11a": null,
    "cat_11b": null,
    "cat_12": null
  },
  "gcms_summary": "<free-text narrative of dominant molecules and their sensory roles>",
  "constituents": [
    {
      "molecule_id": "<string>",
      "percentage_low": 0.2,
      "percentage_high": 0.4,
      "notes": "<null or specific caveat, e.g. 'restricted in Cat 5b'>"
    }
  ],
  "handling_notes": "<phototoxicity, sensitization threshold, oxidation risk, or null>",
  "sources": ["<GC/MS literature URLs>"]
}
```

- `percentage_low` / `percentage_high` are decimal fractions (0.0–1.0). Convert source strings:
  - `"25–40%"` → `0.25` / `0.40`
  - `"~20%"` → `0.20` / `0.20`
  - `"up to 15%"` → `null` / `0.15`
  - `"trace"` → `null` / `null`
- `gcms_summary` should read as a narrative sentence, not a bullet list: "Citronellol (20–40%) gives the dewy rose character; geraniol (10–20%) adds sweetness and depth…"
- If a constituent has an IFRA restriction, add a note: e.g. `"Geraniol — restricted in Cat 5b; see molecule entry for limits"`

Confirm to the user: **"Saved [Material] to materials.json; added [N] new molecule(s) to molecules.json."**

---

## IFRA Category Reference

| Key       | Typical product type                   |
| --------- | -------------------------------------- |
| `cat_1`   | Lip products                           |
| `cat_2`   | Deodorant / antiperspirant (non-spray) |
| `cat_3`   | Eye products                           |
| `cat_4`   | Rinse-off face, body, genital          |
| `cat_5a`  | Body lotion, hand cream (leave-on)     |
| `cat_5b`  | **Fine fragrance**                     |
| `cat_5c`  | Facial moisturizer (leave-on)          |
| `cat_5d`  | Hand sanitizer / hydroalcoholic        |
| `cat_6`   | Mouthwash / gargle                     |
| `cat_7a`  | Rinse-off hair products                |
| `cat_7b`  | Leave-on hair products                 |
| `cat_8`   | Bleach / color treatment               |
| `cat_9`   | Rinse-off hand dishwashing             |
| `cat_10a` | Household care (rinse-off)             |
| `cat_10b` | Household care (leave-on)              |
| `cat_11a` | Air care (sprays)                      |
| `cat_11b` | Air care (non-spray)                   |
| `cat_12`  | Professional use products              |

---

## Common Mistakes

| Mistake                                                                 | Fix                                                                                                                                |
| ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Stopping at dominant molecules only                                     | Include all aroma-significant constituents — the Ingredient Network needs full overlap coverage to draw shared-molecule edges      |
| Forgetting constituent IFRA triggers                                    | A material can be "restricted" solely because one constituent molecule exceeds a threshold — always run Step 6                     |
| Writing `percentage_low`/`percentage_high` as whole numbers             | These are decimal fractions: `25%` → `0.25`, not `25`                                                                              |
| Skipping logP                                                           | logP is the primary indicator of how a molecule will behave in a fragrance base (alcohol vs. oil carrier) — always record it       |
| Writing gcms_summary as a bullet list                                   | It should be a readable narrative — the app displays it as prose in the Material Library                                           |
| Leaving `ifra_limits` null on a restricted material                     | Populate all known category limits; use `null` per-category only if genuinely unspecified in the standard                          |
| Running one PubChem call per molecule                                   | Pass the full missing array in one batch call                                                                                      |
| Putting a GC/MS source URL on the molecule entry                        | Molecule sources = chemical property pages (PubChem, Good Scents). GC/MS study citations go on the material                        |
| Retrying `pubchem`/`fetch-annotations` repeatedly after a block message | It's a temporary IP-level block, not congestion — retrying doesn't clear it faster and risks extending it. Stop and tell the user. |
