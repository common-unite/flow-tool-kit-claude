"""What does the org already have like this? Answers from catalog.json alone, so nobody has to write a script to read it.

find(catalog, "address") groups everything that asks for an address: Form Components and JSON sections whose name, title,
filing or fields mean it, with copies of the same block (same label, shape, object and fields) as one group. summary()
is the question with no words: what is there, what is used most, and what needs attention.

Pure: no org access. It finds and groups; it never decides reuse, extend or new.
"""
from __future__ import annotations

import fieldmeaning
from ocmatch import answers, where_used
from ocutil import SUBMISSION, bare, canonical_object, norm_label

# A block named by one word whose fields carry other words: (the parts, how many of them make the block).
PARTS = {
    "address": ([{"street"}, {"city"}, {"state", "province"}, {"postal", "zip", "postcode"}, {"country"}], 2),
    "name": ([{"first"}, {"last"}], 2),
    "signature": ([{"signature"}, {"signed"}], 1),
}
SHAPES = {"metadata": "metadata component", "record": "record component", "json": "JSON on the section"}
BLOCK_WORDS = {"block", "section", "component", "piece", "part", "group", "set", "detail", "info", "reusable", "shared"}


def query_words(text):
    words = fieldmeaning.label_words(text)
    return (words - BLOCK_WORDS) or words


def field_words(field):
    return fieldmeaning.name_words(field.get("field") or "") | fieldmeaning.label_words(field.get("label"))


def meant_fields(query):
    """{bare field name: the query words it answers}, from the meaning check's concepts ("date of birth" is Birthdate)."""
    out = {}
    for _, phrases, targets in fieldmeaning.CONCEPTS:
        for phrase in phrases:
            if phrase <= query:
                for names in targets.values():
                    for name in names:
                        for person in "12":
                            out.setdefault(name.replace("{p}", person), set()).update(phrase)
    return out


def blocks(catalog):
    """Every block a person could reuse: the components, and the questions built in place on a template's section."""
    for c in catalog.get("components") or []:
        yield {"shape": c.get("shape") or c.get("kind"), "label": c.get("label") or c["name"], "name": c["name"],
               "object": c.get("object"), "packaged": bool(c.get("packaged")), "active": c.get("active", True),
               "fields": answers(c.get("fields") or []), "map": c.get("submission_map"),
               "description": c.get("description") or "", "folder": c.get("folder") or "", "tags": c.get("tags") or [],
               "titles": [s.get("title") or "" for s in c.get("sections") or []], "places": where_used(c),
               "templates": c.get("templates") or 0}
    for t in catalog.get("templates") or []:
        for page in t.get("pages") or []:
            for s in page.get("sections") or []:
                if s.get("source") != "custom" or not s.get("fields"):
                    continue
                yield {"shape": "json", "label": s.get("title") or "Untitled section", "name": None, "object": s.get("object"),
                       "packaged": False, "active": t.get("active", True), "fields": answers(s["fields"]), "map": s.get("map"),
                       "description": "", "folder": "", "tags": [], "titles": [f.get("section") or "" for f in s["fields"]],
                       "places": [f"{t.get('name')} p{page.get('position')} '{s.get('title') or 'Untitled section'}'"], "templates": 1}


def fit(block, query, meant):
    """How a block answers the words: (named, matched fields), or None. Named: its label, title, name or filing says it."""
    title_words = fieldmeaning.label_words(block["label"])
    for text in block["titles"]:
        title_words |= fieldmeaning.label_words(text)
    if block["name"] and not block["packaged"]:  # a packaged component's name is a generated Id
        title_words |= fieldmeaning.name_words(block["name"])
    filing = set()
    for text in [block["description"], block["folder"], *block["tags"]]:
        filing |= fieldmeaning.label_words(text)
    matched, covered = [], set()
    part_hits = {word: set() for word in query if word in PARTS}
    for field in block["fields"]:
        words = field_words(field)
        hit = words & query
        hit |= meant.get(bare(field.get("field") or ""), set())
        for word in part_hits:
            for n, part in enumerate(PARTS[word][0]):
                if words & part:
                    part_hits[word].add(n)
                    hit.add(word)
        if hit:
            matched.append(field)
        covered |= hit - set(part_hits)
    for word, parts in part_hits.items():
        if len(parts) >= PARTS[word][1]:
            covered.add(word)
    if query <= covered | title_words | filing and (matched or query <= title_words):
        return query <= title_words, matched
    return None


def find(catalog, words, obj=None, shape=None):
    """Groups of blocks that answer the words, the likeliest to reuse first. No words: every block (of that object or shape)."""
    query = query_words(words)
    meant = meant_fields(query)
    wanted = canonical_object(obj) if obj else None
    groups = {}
    for block in blocks(catalog):
        if (wanted and canonical_object(block["object"] or "") != wanted) or (shape and block["shape"] != shape):
            continue
        hit = fit(block, query, meant)
        if hit is None:
            continue
        key = (block["shape"], block["packaged"], norm_label(block["label"]), block["object"],
               tuple(sorted(bare(f.get("field") or "").lower() for f in block["fields"])))
        group = groups.setdefault(key, {"label": block["label"], "shape": block["shape"], "object": block["object"],
                                        "packaged": block["packaged"], "named": hit[0], "copies": 0, "names": [], "templates": 0,
                                        "used_in": [], "matched": [f.get("label") or f.get("field") for f in hit[1]],
                                        "fields": [f.get("label") or f.get("field") for f in block["fields"]], "map": block["map"]})
        group["copies"] += 1
        group["templates"] += block["templates"]
        group["used_in"] += block["places"]
        if block["name"]:
            group["names"].append(block["name"])

    def order(g):
        other = len(g["fields"]) - len(g["matched"])
        exact = query_words(g["label"]) == query
        return (not exact, not g["named"], g["shape"] == "json", other > 2, not g["packaged"], -g["templates"], -len(g["matched"]),
                g["copies"], g["label"])
    return sorted(groups.values(), key=order)


def some(items, n):
    items = list(items)
    return ", ".join(items[:n]) + (f" and {len(items) - n} more" if len(items) > n else "")


def said(group):
    shape = SHAPES.get(group["shape"], group["shape"])
    whose = " that ships with the package" if group["packaged"] else ""
    copies = f", {group['copies']} copies" if group["copies"] > 1 else ""
    uses = sorted(set(group["used_in"]))
    used = f"used in {len(group['used_in'])} place(s): {some(uses, 3)}" if uses else "placed nowhere yet"
    mapped = ""
    if group["map"] and group["object"] != SUBMISSION:
        mapped = " Mapped to the Form Submission."
    name = f" Name: {some(group['names'], 2)}." if group["names"] else ""
    return (f"{group['label']} ({shape}{whose}{copies}) on {bare(group['object'] or 'no object')}: "
            f"{some(group['fields'], 10) or 'asks no questions'}. {used[0].upper() + used[1:]}.{mapped}{name}")


def not_read(catalog):
    placements = catalog.get("placements") or {}
    if placements.get("complete"):
        return []
    return ["'Used in' is not every place: " + (placements.get("note") or "flows, Lightning pages or site pages were not read").rstrip(".") + "."]


def heading(catalog):
    org = catalog.get("org") or {}
    return f"{org.get('name') or 'No org'}, catalog taken {catalog.get('taken_at')}, status {catalog.get('status')}"


def find_text(catalog, words, groups, limit):
    shared = sum(1 for g in groups if g["shape"] != "json")
    lines = ["What the org has" + (f" for \"{words}\"" if words else "") + f" ({heading(catalog)})"]
    if not groups:
        lines.append("Nothing in the catalog has that name or asks for it, so it would be new.")
    else:
        lines.append(f"{shared} component design(s) and {len(groups) - shared} block(s) built in place, the likeliest to reuse first. "
                     "Copies of the same block are one line.")
    lines += [f"{n}. {said(g)}" for n, g in enumerate(groups[:limit], 1)]
    if len(groups) > limit:
        lines.append(f"{len(groups) - limit} more: --limit {len(groups)} lists them, --object and --shape narrow them.")
    if groups:
        lines.append("Reuse, extend or new is the person's choice: name the best match, its fields and where it is used.")
    return "\n".join(lines + not_read(catalog))


def summary_text(catalog, limit):
    counts = catalog.get("counts") or {}
    lines = [f"What the org has ({heading(catalog)})",
             f"{counts.get('components', 0)} Form Components ({counts.get('metadata_components', 0)} metadata, "
             f"{counts.get('record_components', 0)} record; {counts.get('packaged_components', 0)} ship with the package), "
             f"{counts.get('templates', 0)} Form Templates, {counts.get('repeated_sections', 0)} sections repeated across templates, "
             f"{counts.get('mapped_forms', 0)} mapped forms."]
    grouped = {}
    for b in blocks(catalog):
        if b["shape"] == "json":
            continue
        key = (norm_label(b["label"]), b["shape"], b["object"], b["packaged"])
        g = grouped.setdefault(key, {"label": b["label"], "shape": b["shape"], "object": b["object"], "copies": 0, "places": 0})
        g["copies"] += 1
        g["places"] += len(b["places"])
    used = sorted((g for g in grouped.values() if g["places"]), key=lambda g: (-g["places"], g["label"]))
    if used:
        lines.append("Most used:")
        lines += [f"- {g['label']} ({SHAPES.get(g['shape'], g['shape'])}" + (f", {g['copies']} copies" if g["copies"] > 1 else "")
                  + f") on {bare(g['object'] or 'no object')}: {g['places']} place(s)" for g in used[:limit]]
    packaged = sorted({b["label"] for b in blocks(catalog) if b["packaged"]})
    if packaged:
        lines.append("Ships with the package: " + some(packaged, 12) + ".")
    repeated = sorted(catalog.get("repeated_sections") or [], key=lambda r: -(r.get("templates") or 0))
    if repeated:
        lines.append("Built in place on several templates: "
                     + some([f"{r.get('title') or 'Untitled section'} ({r.get('templates')} templates)" for r in repeated], 5) + ".")
    for title, key in (("Needs attention", "problems"), ("Warnings", "warnings")):
        items = catalog.get(key) or []
        if items:
            lines.append(f"{title} ({len(items)}): " + "; ".join(" ".join(str(i).split())[:200] for i in items[:5]))
    lines.append("For one piece: catalog.py find <catalog.json> \"<what it is for>\".")
    return "\n".join(lines + not_read(catalog))
