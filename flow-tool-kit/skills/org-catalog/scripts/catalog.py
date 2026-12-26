#!/usr/bin/env python3
"""org-catalog: read an org's Flow Tool Kit components and templates into catalog.json, and match a design against it.

Claude Code (Salesforce CLI):
    python3 catalog.py collect --target-org <org-alias> [--out <dir>] [--config flow-tool-kit.json] [--skip-placements]
        [--fields <plan.json | objects>] [--detail <components>] [--templates <templates>] [--refresh]
    A fresh catalog of the same org is reused after one change probe; --fields adds the field read (mapping step);
    --detail and --templates read those components' JSON and those templates' sections (names, labels or Ids).

claude.ai chat with a Salesforce connector (no CLI): run the queries through the connector, every query listed in one round.
    python3 catalog.py next-queries raw.json            # the first read still needed (or its next pages), as JSON; [] when done
    python3 catalog.py next-queries raw.json --detail "Household Contact,Org_Details" --templates "Volunteer Intake"
    python3 catalog.py next-queries raw.json --fields _forms/<slug>/plan.json   # the field read, at the mapping step
    python3 catalog.py add raw.json --key <key> --records-file rows.json   # or --error "<message>"
    python3 catalog.py add-placements raw.json --dir <folder of retrieved metadata>             # optional
    python3 catalog.py build raw.json [--out <dir>] [--config flow-tool-kit.json] [--my-domain <address>] [--customer <name>]

No org connected:
    python3 catalog.py empty [--out <dir>]

Reading a catalog (never write a script for it):
    python3 catalog.py find <catalog.json>                                 # what the org has, in a few lines
    python3 catalog.py find <catalog.json> "address"                       # everything that asks for it, copies grouped
        [--object Contact] [--shape metadata|record|json] [--limit 12] [--json]
    python3 catalog.py check <catalog.json> [--org-id <Id>] [--my-domain <address>] [--max-age-hours 24]
        # exit 0 fresh, 2 stale (or taken from another environment of the same customer), 3 another customer or org
    python3 catalog.py check <catalog.json> --org-id <Id> --probe components=c.json --probe templates=t.json   # 2 when changed
    python3 catalog.py look <catalog.json> [--plan plan.json] [--edits]    # the org's look as plan.json edits
    python3 catalog.py match <catalog.json> <plan.json> [--out match.json] [--threshold 0.8]
    python3 catalog.py meaning-check <catalog.json> --object Form_Submission__c --label "Preferred language" --type picklist
    python3 catalog.py meaning-check <catalog.json> --plan plan.json       # every new field a plan proposes
    python3 catalog.py name-check <catalog.json> --object Form_Submission__c --field Submitted_By__c

Writes catalog.json and catalog.md into --out (default ftk-catalog/<customer>: the My Domain name production and every
sandbox share, occustomer.py; the org Id when no My Domain was read; ftk-catalog/no-org). Python 3 standard library only;
reads configuration, never a respondent's answers.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import pathlib
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))

import fieldmeaning  # noqa: E402
import occustomer  # noqa: E402
from ocbuild import DEFAULT_THEME, HEADING_BACKGROUND, build, empty, markdown, now  # noqa: E402
from ocfind import find, find_text, summary_text  # noqa: E402
from ocmatch import THRESHOLD, match_design, match_markdown  # noqa: E402
from ocplaces import KINDS, scan_folder  # noqa: E402
from ocqueries import CLI_PAGE_CHARS, MISSING_COLUMN, ftk_present, next_queries, store, without_missing_column  # noqa: E402
from ocutil import FTK_OBJECTS, NS, bare, canonical_object  # noqa: E402
import siblings  # noqa: E402

MAX_AGE_HOURS = 24
API_VERSION = "v61.0"


# ---- files -----------------------------------------------------------------------------------------------------------

def load(path, default=None):
    p = pathlib.Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def save(path, data):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def edition_from(config_path, org_id):
    config = load(config_path, {}) if config_path else {}
    return (((config or {}).get("orgs") or {}).get(org_id) or {}).get("edition")


def with_customer(catalog, raw, my_domain=None, customer=None):
    """The catalog's org with which customer it belongs to (its My Domain name, else None) and which environment it is."""
    if catalog.get("org"):
        row = ((raw.get("queries", {}).get("org") or {}).get("records") or [{}])[0]
        env = occustomer.environment(row, my_domain, customer, (raw.get("queries", {}).get("my_domain") or {}).get("records"))
        catalog["org"].update(customer=env["customer"], my_domain=env["my_domain"], environment=env["name"])
    return catalog


def write_catalog(catalog, out):
    org = catalog.get("org") or {}
    folder = pathlib.Path(out or f"ftk-catalog/{org.get('customer') or org.get('id') or 'no-org'}")
    save(folder / "catalog.json", catalog)
    (folder / "catalog.md").write_text(markdown(catalog), encoding="utf-8")
    return folder


def one_line(catalog, folder):
    """The line Claude repeats to the person."""
    if catalog["status"] == "no org":
        return f"No Salesforce org is connected, so the catalog is empty and marked no org ({folder / 'catalog.json'})."
    if catalog["status"] == "no package":
        return f"{catalog['status_note']} ({folder / 'catalog.json'})"
    c = catalog["counts"]
    return (f"Catalog of {catalog['org']['name']}: {c['components']} Form Components ({c['metadata_components']} metadata, "
            f"{c['record_components']} record), {c['templates']} Form Templates, {c['repeated_sections']} repeated sections, "
            f"{c['mapped_forms']} mapped forms, {c.get('places_outside_templates', 0)} places outside templates (flows, Lightning "
            f"pages, site pages, wrapper components)" + ("" if (catalog.get("placements") or {}).get("complete") else
                                                        " [not every kind of place was read: see catalog.md]")
            + f". Brand in the org's styles: {catalog['brand_kit']['found']}. Status {catalog['status']}, "
            f"{len(catalog['problems'])} problems. Saved to {folder / 'catalog.json'} and catalog.md.")


# ---- the Salesforce CLI runner ---------------------------------------------------------------------------------------

def sf(args, cwd=None):
    """Run the sf CLI with --json; (ok, result or error message)."""
    try:
        done = subprocess.run(["sf", *args, "--json"], capture_output=True, text=True, timeout=600, cwd=cwd)
    except FileNotFoundError:
        return False, "the Salesforce CLI (sf) is not installed"
    except subprocess.TimeoutExpired:
        return False, "timed out"
    try:
        data = json.loads(done.stdout or "{}")
    except ValueError:
        return False, (done.stderr or done.stdout or "no output").strip()[:400]
    if data.get("status") not in (0, None) or done.returncode:
        return False, str(data.get("message") or data.get("name") or done.stderr)[:400]
    return True, data.get("result")


def run_query(query, org):
    """Run one query. A tooling query falls back to the data API; a column an older package lacks is dropped and the
    query rerun, and the dropped columns are recorded."""
    soql, dropped = query["soql"], []
    for _ in range(10):
        args = ["data", "query", "--query", soql, "--target-org", org]
        ok, result = sf(args + (["--use-tooling-api"] if query.get("tooling") else []))
        if not ok and query.get("tooling"):
            ok, result = sf(args)  # FieldDefinition also answers through the data API
        if ok:
            entry = {"records": (result or {}).get("records") or []}
            return dict(entry, dropped_columns=dropped) if dropped else entry
        retry = without_missing_column(soql, result)
        if retry is None:
            return dict({"error": result}, dropped_columns=dropped) if dropped else {"error": result}
        dropped.append(MISSING_COLUMN.search(str(result)).group(1))
        soql = retry
    return {"error": "too many missing columns", "dropped_columns": dropped}


# Metadata types holding the places a form is used outside Form Templates. SOQL cannot read them; a retrieve can.
RETRIEVE = {"flows": ["Flow"], "lightning_pages": ["FlexiPage"], "site_pages": ["ExperienceBundle", "DigitalExperienceBundle"],
            "wrapper_components": ["LightningComponentBundle"]}


def short_read(result, out):
    """The retrieve's own list of files against the files that reached the folder: {"listed", "arrived"} when fewer
    arrived (seen with several retrieves against one org at the same time), else None. package.xml is not counted."""
    listed = (result or {}).get("fileProperties") or []
    listed = [listed] if isinstance(listed, dict) else listed
    names = {str(p.get("fileName") or "") for p in listed if isinstance(p, dict)}
    names = {n for n in names if n and not n.endswith("package.xml")}
    out = pathlib.Path(out)
    arrived = sum(1 for n in names if (out / n).exists() or (out / "unpackaged" / n).exists())
    return {"listed": len(names), "arrived": arrived} if arrived < len(names) else None


def read_placements(raw, org):
    """Retrieve flows, Lightning pages, site pages and the org's own Lightning web components into a temporary folder
    (Metadata API format, read only; nothing is deployed) and keep only the places that name a form."""
    placements = raw.setdefault("placements", {})
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        (base / "sfdx-project.json").write_text(json.dumps({"packageDirectories": [{"path": "force-app", "default": True}],
                                                            "sourceApiVersion": API_VERSION.lstrip("v")}))
        for kind, types in RETRIEVE.items():
            entry, errors = {"files": 0, "items": [], "unreadable": []}, []
            for mtype in types:
                out = base / "retrieved" / mtype
                ok, result = sf(["project", "retrieve", "start", "--metadata", mtype, "--target-metadata-dir", str(out), "--unzip",
                                 "--target-org", org], cwd=str(base))
                if not ok:
                    errors.append(f"{mtype}: {result}")
                    continue
                short = short_read(result, out)
                if short:
                    entry.setdefault("short", []).append({"type": mtype, **short})
                found = scan_folder(out).get(kind) or {}
                entry["files"] += found.get("files", 0)
                entry["items"] += found.get("items", [])
                entry["unreadable"] += found.get("unreadable", [])
            if len(errors) == len(types):
                placements[kind] = {"error": "; ".join(errors)}
            else:
                entry["unreadable"] += [f"not retrieved, {e}" for e in errors]
                placements[kind] = entry


def run_all(queries, org):
    """Every query of one round at once, as a connector in chat sends them together."""
    def one(query):
        if query["key"].startswith(("fields:", "fields_in:")):  # descriptions help the meaning check; a connector's rows stay short without them
            query = dict(query, soql=query["soql"].replace("DataType, DurableId", "DataType, DurableId, Description"))
        return query["key"], run_query(query, org)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(one, queries))


def reusable_raw(folder, org_id, org, refresh, my_domain=None):
    """The raw.json of a fresh catalog of this org whose change probe finds nothing changed, else None."""
    old, old_raw = load(folder / "catalog.json"), load(folder / "raw.json")
    if refresh or not old or not old_raw or not old.get("probe") or freshness(old, org_id, my_domain=my_domain)[0]:
        return None
    results = {key: entry.get("records") for key, entry in run_all(old["probe"].get("queries") or [], org)}
    changed, _ = probe_changed(old, results)
    return old_raw if changed is False else None


def collect(args):
    ok, info = sf(["org", "display", "--target-org", args.target_org] if args.target_org else ["org", "display"])
    if not ok:
        catalog = empty("no org", f"No Salesforce org could be reached ({info}), so this catalog is empty and every section is new.")
        folder = write_catalog(catalog, args.out)
        print(one_line(catalog, folder))
        return 0
    org = args.target_org or (info or {}).get("alias") or (info or {}).get("username")
    org_id = (info or {}).get("id")
    my_domain = (info or {}).get("instanceUrl")  # the My Domain address; never print the rest of org display
    folder = pathlib.Path(args.out or f"ftk-catalog/{occustomer.folder_key(occustomer.environment({'Id': org_id}, my_domain)) or 'no-org'}")
    fields = parse_fields(args.fields)
    detail = parse_names(args.detail) + plan_components(args.fields)
    raw = reusable_raw(folder, org_id, org, args.refresh, my_domain) if org_id else None
    reused = raw is not None
    raw = raw or {"source": "sf-cli", "taken_at": now(), "queries": {}}
    while True:
        todo = next_queries(raw, fields, detail, parse_names(args.templates), page_chars=CLI_PAGE_CHARS)
        if not todo:
            break
        for key, entry in run_all(todo, org):
            store(raw, key, entry, page_chars=CLI_PAGE_CHARS)
    if ftk_present(raw) and not args.skip_placements and "placements" not in raw:
        read_placements(raw, org)
    org_row = ((raw["queries"].get("org") or {}).get("records") or [{}])[0]
    catalog = with_customer(build(raw, edition_from(args.config, org_row.get("Id"))), raw, my_domain)
    folder = write_catalog(catalog, args.out)
    save(folder / "raw.json", raw)
    print(("Reused the catalog taken " + catalog["taken_at"] + ": nothing changed since. " if reused else "") + one_line(catalog, folder))
    return 0


def plan_objects(plan):
    """Every object a plan.json names (components, sections, fields, intake), as org-catalog spells it."""
    found = set()

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "object" and isinstance(value, str):
                    found.add(value)
                elif key == "objects" and isinstance(value, list):
                    found.update(v for v in value if isinstance(v, str))
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
    walk(plan)
    out = set()
    for name in found:
        name = name.strip().replace("*__", NS)
        if not name or not all(ch.isalnum() or ch == "_" for ch in name):
            continue
        if not name.endswith("__c") and bare(name) + "__c" in FTK_OBJECTS:
            name += "__c"  # intake.objects writes Form_Submission
        out.add(canonical_object(name))
    return sorted(out)


def parse_names(value):
    """--detail / --templates: names, labels or Ids separated by commas."""
    return [part.strip() for part in str(value or "").split(",") if part.strip()]


def plan_components(value):
    """The org components a plan.json reuses, extends or updates: their detail (JSON and map) is read with the field read."""
    out = []
    for part in (p.strip() for p in str(value or "").split(",")):
        if part.endswith(".json") and pathlib.Path(part).is_file():
            plan = load(part, {}) or {}
            for component in plan.get("components") or [] if isinstance(plan, dict) else []:
                if isinstance(component, dict) and component.get("decision") in ("reuse", "extend", "update") and component.get("name"):
                    out.append(str(component["name"]))
    return out


def parse_fields(value):
    """--fields: a plan.json (its target objects) or object names with commas. Only Form Submission and the form's target
    objects are ever read, so there is no "every object the org uses". None when not given: the first read only."""
    if value is None:
        return None
    names = []
    for part in (p.strip() for p in str(value).split(",")):
        if part.lower() == "used":
            raise SystemExit("--fields used is gone: only Form Submission and the objects this form creates or updates are read. "
                             "Pass the plan.json (its intake.objects) or name those objects.")
        if part.endswith(".json") and pathlib.Path(part).is_file():
            names += plan_objects(load(part, {}))
        elif part:
            names.append(part)
    return names


# ---- the connector path (chat) ---------------------------------------------------------------------------------------

def rows_from(data):
    """Rows from whatever a connector returned: a list, {records: [...]}, or {result: {records: [...]}}."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("records", "result", "data"):
            if key in data:
                return rows_from(data[key])
    return []


def more_rows(data):
    """True when a connector's result says rows are left behind (done false, or a nextRecordsUrl): a page cut short."""
    if isinstance(data, dict):
        if data.get("done") is False or data.get("nextRecordsUrl"):
            return True
        return any(more_rows(data[k]) for k in ("result", "data") if k in data)
    return False


def cmd_next(args):
    raw = load(args.raw, {"queries": {}})
    detail = parse_names(args.detail) + plan_components(args.fields)
    print(json.dumps(next_queries(raw, parse_fields(args.fields), detail, parse_names(args.templates)), indent=1))
    return 0


def cmd_add(args):
    raw = load(args.raw, None) or {"source": "connector", "taken_at": now(), "queries": {}}
    data = None if args.error else load(args.records_file, [])
    if data is not None and more_rows(data):
        # The connector cut the page short: asked again at half the size, never taken as the last page
        store(raw, args.key, {"error": "the connector returned part of the page (done false)"})
    else:
        store(raw, args.key, {"error": args.error} if args.error else {"records": rows_from(data)})
    save(args.raw, raw)
    left = next_queries(raw)
    print(f"added {args.key}; {len(left)} queries left in this pass (run next-queries for the next pages)" if left
          else f"added {args.key}; all reads done, run build")
    return 0


def cmd_add_placements(args):
    """Places a form is used outside Form Templates, from a folder of retrieved metadata (flows, flexipages, site
    bundles, lwc): for a connector that can retrieve metadata, or a project's source pulled from the org. Only the kinds
    of place whose files are in the folder count as read."""
    raw = load(args.raw, None) or {"source": "connector", "taken_at": now(), "queries": {}}
    found = scan_folder(args.dir)
    placements = raw.setdefault("placements", {})
    for kind in KINDS:
        if kind in found:
            placements[kind] = found[kind]
    save(args.raw, raw)
    read = [f"{kind} ({len(found[kind]['items'])} places in {found[kind]['files']} files)" for kind in KINDS if kind in found]
    unread = [kind for kind in KINDS if kind not in placements]
    print(("read " + ", ".join(read) if read else "no flows, Lightning pages, site pages or Lightning web components in that folder")
          + (f"; not read: {', '.join(unread)}" if unread else ""))
    return 0


def cmd_build(args):
    raw = load(args.raw)
    if raw is None:
        print(f"{args.raw} not found", file=sys.stderr)
        return 1
    left = [q["key"] for q in next_queries(raw)]
    if left:
        print("not finished: still to run " + ", ".join(left), file=sys.stderr)
        return 1
    org_row = ((raw.get("queries", {}).get("org") or {}).get("records") or [{}])[0]
    catalog = with_customer(build(raw, edition_from(args.config, org_row.get("Id"))), raw, args.my_domain, args.customer)
    folder = write_catalog(catalog, args.out)
    if pathlib.Path(args.raw).resolve() != (folder / "raw.json").resolve():
        save(folder / "raw.json", raw)  # beside the catalog, for the field read at the mapping step
    print(one_line(catalog, folder))
    return 0


def cmd_empty(args):
    catalog = empty("no org", "No Salesforce org is connected, so this catalog is empty and every section is new. "
                              "Salesforce targets in the design are marked verify until an org is connected.")
    folder = write_catalog(catalog, args.out)
    print(one_line(catalog, folder))
    return 0


# ---- reading a catalog -----------------------------------------------------------------------------------------------

def freshness(catalog, org_id=None, max_age_hours=MAX_AGE_HOURS, my_domain=None):
    """(exit code, sentence). 0 fresh, 2 stale or taken from another environment of the same customer (its record Ids
    differ: take it again here, in the same folder), 3 taken from another customer or org (or no org while one is connected)."""
    taken = datetime.fromisoformat(catalog["taken_at"].replace("Z", "+00:00"))
    age = (datetime.now(timezone.utc) - taken).total_seconds() / 3600
    org = catalog.get("org") or {}
    caught, mine, theirs = org.get("id"), org.get("customer"), (occustomer.parse(my_domain) or {}).get("customer")
    if org_id and catalog.get("status") == "no org":
        return 3, "The catalog was taken with no org connected; an org is connected now, so run org-catalog again."
    if org_id and caught and caught[:15] != org_id[:15]:
        if mine and theirs == mine:
            return 2, (f"The catalog was taken from {mine}'s {org.get('environment') or 'other'} environment, and this is another of "
                       f"{mine}'s environments; run org-catalog against this one.")
        if mine and theirs:
            return 3, f"The catalog is of another customer (My Domain {mine}, and this org is on {theirs}); run org-catalog against this one."
        return 3, f"The catalog is of another org ({caught}); run org-catalog against this one."
    if age > max_age_hours:
        return 2, f"The catalog is {age:.0f} hours old (limit {max_age_hours}); run org-catalog again before designing."
    return 0, f"The catalog is fresh ({age:.1f} hours old, status {catalog.get('status')})."


def _probe_values(rows):
    """(count, last change) from the probe's one row, whatever the connector called the two values."""
    row = (rows or [{}])[0] if isinstance(rows, list) else {}
    count, last = None, None
    for value in (row or {}).values():
        if isinstance(value, bool):
            continue
        if count is None and isinstance(value, (int, float)):
            count = int(value)
        elif last is None and isinstance(value, str) and len(value) >= 19 and value[4] == "-" and value[10] in "T ":
            last = value
    return count, last


def _same_moment(a, b):
    """Two Salesforce times as the API or a connector writes them (+0000, Z, milliseconds or not), to the second."""
    return str(a or "")[:19].replace(" ", "T") == str(b or "")[:19].replace(" ", "T")


PROBE_WORDS = {"components": "Form Components", "templates": "Form Templates"}


def probe_changed(catalog, results):
    """(changed, sentence) from the probe's rows by query key ({"components": rows, "templates": rows}): False when both are
    as the catalog saw them, True when either is not, None when the probe could not be compared."""
    base = catalog.get("probe") or {}
    keys = [q["key"] for q in base.get("queries") or []]
    if not keys:
        return None, "The change probe could not be compared; run org-catalog again."
    for key in keys:
        count, last = _probe_values((results or {}).get(key))
        then = base.get(key) or {}
        if count is None:
            return None, "The change probe could not be compared; run org-catalog again."
        if count != then.get("count") or not _same_moment(last, then.get("last_modified")):
            return True, (f"The org's {PROBE_WORDS.get(key, key)} changed since the catalog was taken ({then.get('count')} then, {count} now, "
                          f"last change {last}); run org-catalog again.")
    return False, "Nothing changed in the org's Form Components or Form Templates since the catalog was taken: reuse it."


def probe_results(pairs):
    """--probe components=<rows file> --probe templates=<rows file> as {key: rows}."""
    out = {}
    for pair in pairs or []:
        key, _, path = str(pair).partition("=")
        out[key.strip()] = rows_from(load(path.strip(), []))
    return out


def cmd_check(args):
    catalog = load(args.catalog)
    if catalog is None:
        print("No catalog file: run org-catalog first.")
        return 2
    code, sentence = freshness(catalog, args.org_id, args.max_age_hours, args.my_domain)
    probe = catalog.get("probe")
    if code == 0 and probe and args.probe:
        changed, said = probe_changed(catalog, probe_results(args.probe))
        print(f"{sentence} {said}")
        return 0 if changed is False else 2
    if code == 0 and probe:
        sent = "; ".join(f"{q['key']}: {q['soql']}" for q in probe.get("queries") or [])
        sentence += (f" Before reusing it, send its change probe's queries together ({sent}) and check again with "
                     "--probe components=<rows file> --probe templates=<rows file>.")
    print(sentence)
    return code


def look_edits(catalog, plan=None):
    """(sentence, edits): the org's look as plan.json edits for form-design's draw: the Form Style defaults' brand color and
    fonts as style.inherited (drawn, never saved: the form inherits them), and the Form Theme most of the org's templates
    wear (template.Theme__c and its row in style.theme, a real choice of the template's). With the plan,
    a plan with no style (or no template) yet gets it whole, since an edit sets a key only in a place that exists."""
    style = (catalog.get("brand_kit") or {}).get("style_defaults") or {}
    values, said = {"style": {}, "template": {}}, []
    inherited = {}
    for key, at in (("color_primary", "brand"), ("font_family", "font"), ("font_family_heading", "heading_font")):
        if style.get(key):
            inherited[at] = style[key]
            said.append(f"{at.replace('_', ' ')} {style[key]}")
    if inherited:
        # Drawn, never saved on the form: it inherits the org's defaults (form-design planrules.style, build-template brandstyles)
        values["style"]["inherited"] = inherited
    look_ = catalog.get("look") or {}
    top = next((t for t in look_.get("themes") or [] if t["name"] == look_.get("theme")), None)
    if top:
        row = top["row"]
        if row.get(NS + "headingBackgroundImage__c"):
            said.append(f"not the theme {top['label']}: it puts a picture behind headings, which the canvas cannot draw")
        elif top["name"] != DEFAULT_THEME:
            values["template"]["Theme__c"] = top["name"]
            values["style"]["theme"] = row
            said.append(f"the Form Theme {top['label']} ({top['templates']} template(s))")
        elif any(row.get(NS + f) for f in HEADING_BACKGROUND):
            values["style"]["theme"] = row
            said.append("the Form Default theme with the heading background an admin gave it")
    edits = []
    for place in ("style", "template"):
        if not values[place]:
            continue
        if plan is not None and not isinstance(plan.get(place), dict):
            edits.append({"at": place, "set": values[place]})
        else:
            edits += [{"at": f"{place}.{key}", "set": value} for key, value in values[place].items()]
    if not said:
        return "The org's forms wear the package defaults; the draw keeps its own look.", []
    return "The org's look: " + "; ".join(said) + ".", edits


def cmd_look(args):
    catalog = load(args.catalog)
    if catalog is None:
        print("No catalog file: run org-catalog first.")
        return 2
    sentence, edits = look_edits(catalog, load(args.plan, {}) if args.plan else None)
    text = json.dumps(edits, indent=1, ensure_ascii=False)
    print(text if args.edits else f"{sentence}\n{text}")
    return 0


def cmd_find(args):
    if not args.json:
        print(siblings.version_line())  # said once in this chat's first reply (issue 793)
    catalog = load(args.catalog)
    if catalog is None:
        print("No catalog file: run org-catalog first.")
        return 2
    if "components" not in catalog:
        print(f"{args.catalog} is not a catalog: pass the catalog.json that collect or build wrote.")
        return 2
    if catalog.get("status") in ("no org", "no package"):
        print(f"Catalog status is {catalog['status']}: nothing was read, so there is nothing to reuse yet.")
        return 0
    words = " ".join(args.words).strip()
    if not (words or args.object or args.shape):
        print(summary_text(catalog, args.limit))
        return 0
    groups = find(catalog, words, args.object, args.shape)
    print(json.dumps(groups[:args.limit], indent=1, ensure_ascii=False) if args.json else find_text(catalog, words, groups, args.limit))
    return 0


def cmd_match(args):
    catalog, design = load(args.catalog), load(args.design)
    if catalog is None or design is None:
        print("catalog or design file not found", file=sys.stderr)
        return 1
    code, sentence = freshness(catalog, None, args.max_age_hours)
    if code and not args.allow_stale:
        print(sentence)
        return code
    if catalog["status"] in ("no org", "no package"):
        print(f"Catalog status is {catalog['status']}: no existing components to match, so every section is new.")
    result = match_design(catalog, design, args.threshold)
    if args.out:
        save(args.out, result)
    print(match_markdown(result))
    return 0


def name_check(catalog, obj, field):
    """Whether a field name is free on an object: exists, would sit beside a packaged twin, or is free."""
    obj = canonical_object(obj)
    info = (catalog.get("fields_index") or {}).get(obj)
    if not info or not info.get("read") or info.get("fields") is None:
        return "unknown", (f"{obj} fields are not in the catalog yet: run the field read for it (catalog.py next-queries raw.json "
                           f"--fields {obj}, or collect --fields {obj}), never a describe: a describe leaves out fields you cannot read.")
    fields = info["fields"]
    name = field.replace("*__", NS)
    if not name.startswith(NS) and NS + name in fields:
        state = "already sits" if name in fields else "would sit"
        return "twin", (f"{name} {state} beside the packaged {NS}{name}. The Conversion Setup action leaves your field out of the "
                        f"record it hands a flow, because inside the package the bare name means the packaged field. "
                        f"Never create it; read an existing one with your own Get Records.")
    if name in fields:
        return "exists", f"{obj}.{name} already exists ({fields[name].get('label')}, {fields[name].get('type')}). Reuse it."
    if name.startswith(NS) and bare(name) in fields:
        return "exists", f"Your own {bare(name)} already sits beside the packaged {name}; read it with your own Get Records."
    return "free", f"{obj}.{name} does not exist (checked against every field, including ones hidden from your profile)."


def cmd_name_check(args):
    catalog = load(args.catalog)
    if catalog is None:
        print("No catalog file: run org-catalog first.")
        return 2
    verdict, sentence = name_check(catalog, args.object, args.field)
    print(sentence)
    return {"free": 0, "exists": 4, "twin": 5, "unknown": 6}[verdict]


def cmd_meaning_check(args):
    return fieldmeaning.run(args, args.stop)


def main(argv=None):
    parser = argparse.ArgumentParser(description="org-catalog: a reuse map of the org's Flow Tool Kit components and templates")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("collect", help="read the org with the Salesforce CLI and write the catalog")
    p.add_argument("--target-org")
    p.add_argument("--out")
    p.add_argument("--config", help="the project's flow-tool-kit.json, to copy the edition answer into the catalog")
    p.add_argument("--fields", help="also the field read: a plan.json (its target objects) or objects separated by commas")
    p.add_argument("--detail", help="also the detail read (JSON, map, where used) of these components: names, labels or Ids")
    p.add_argument("--templates", help="also the detail read (pages, sections with their JSON) of these templates: names or Ids")
    p.add_argument("--refresh", action="store_true", help="read the org again even when a fresh catalog's probe finds nothing changed")
    p.add_argument("--skip-placements", action="store_true",
                   help="do not retrieve flows, Lightning pages, site pages and components (used_in is then templates only)")
    p.set_defaults(fn=collect)
    p = sub.add_parser("next-queries", help="the queries raw.json still needs (connector path)")
    p.add_argument("raw")
    p.add_argument("--fields", help="the field read too: a plan.json (its target objects) or objects separated by commas")
    p.add_argument("--detail", help="the detail read of these components too: names, labels or Ids separated by commas")
    p.add_argument("--templates", help="the detail read of these templates too: names or Ids separated by commas")
    p.set_defaults(fn=cmd_next)
    p = sub.add_parser("add", help="put one query's rows (or its error) into raw.json")
    p.add_argument("raw")
    p.add_argument("--key", required=True)
    p.add_argument("--records-file")
    p.add_argument("--error")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("add-placements", help="put the flows, pages and components in a folder of retrieved metadata into raw.json (optional)")
    p.add_argument("raw")
    p.add_argument("--dir", required=True)
    p.set_defaults(fn=cmd_add_placements)
    p = sub.add_parser("build", help="write the catalog from a finished raw.json")
    p.add_argument("raw")
    p.add_argument("--out")
    p.add_argument("--config")
    p.add_argument("--my-domain", help="the connected org's address (the connector's instance URL, or a page the person pasted): names its customer")
    p.add_argument("--customer", help="the customer's My Domain name the person confirmed, when no address can be read")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("empty", help="write an empty catalog marked no org")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_empty)
    p = sub.add_parser("check", help="is the catalog fresh, and of this org?")
    p.add_argument("catalog")
    p.add_argument("--org-id")
    p.add_argument("--my-domain", help="the connected org's address: another environment of the catalog's customer is stale, not another org")
    p.add_argument("--max-age-hours", type=float, default=MAX_AGE_HOURS)
    p.add_argument("--probe", action="append", help="key=file: the rows each change probe query returned (components=, templates=)")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("look", help="the org's look (Form Style defaults, the theme its templates wear) as plan.json edits")
    p.add_argument("catalog")
    p.add_argument("--plan", help="the plan.json the edits are for (a plan with no style yet gets it whole)")
    p.add_argument("--edits", action="store_true", help="print only the edits, for draw_plan.py --edits")
    p.set_defaults(fn=cmd_look)
    p = sub.add_parser("find", help="what does the org already have like this? no words: a summary of the whole catalog")
    p.add_argument("catalog")
    p.add_argument("words", nargs="*", help="what the piece is for: address, emergency contact, date of birth")
    p.add_argument("--object", help="only blocks on this object")
    p.add_argument("--shape", choices=["metadata", "record", "json"])
    p.add_argument("--limit", type=int, default=12)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_find)
    p = sub.add_parser("match", help="candidates for each section of a design (plan.json)")
    p.add_argument("catalog")
    p.add_argument("design")
    p.add_argument("--out")
    p.add_argument("--threshold", type=float, default=THRESHOLD)
    p.add_argument("--max-age-hours", type=float, default=MAX_AGE_HOURS)
    p.add_argument("--allow-stale", action="store_true")
    p.set_defaults(fn=cmd_match)
    p = sub.add_parser("meaning-check", help="does a field that means the same already exist? Run it before name-check")
    p.add_argument("catalog")
    p.add_argument("--object")
    p.add_argument("--label", help="the question's words")
    p.add_argument("--intent", default="", help="what the answer is for, in a few words")
    p.add_argument("--type", dest="kind", help="text, longtext, number, picklist, multipicklist, checkbox, yes/no, date, email, phone, url, lookup")
    p.add_argument("--options", help="the question's choices, separated by semicolons")
    p.add_argument("--person", choices=["1", "2"], help="which person a Form Submission question is about (default: from its words, else 1)")
    p.add_argument("--used", default="", help="Form Submission fields this form already saves other answers in, separated by commas")
    p.add_argument("--plan", help="check every new field this plan.json proposes")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_meaning_check, stop=p.error)
    p = sub.add_parser("name-check", help="is a field name free on an object?")
    p.add_argument("catalog")
    p.add_argument("--object", required=True)
    p.add_argument("--field", required=True)
    p.set_defaults(fn=cmd_name_check)
    args = parser.parse_args(argv)
    if args.command == "add" and not (args.records_file or args.error):
        parser.error("add needs --records-file or --error")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
