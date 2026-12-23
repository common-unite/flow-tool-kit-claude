"""Section matching: which existing components and template sections look like a section of a new design.

The measure: the fields two sections share, divided by the larger field set, counted twice.
- "exact": a field counts when object, field and label all agree.
- "fields": labels ignored, so a relabelled field still counts.
A pair is a candidate at 80% on either count, and both numbers are reported so the person sees why.

A generic answer slot on Form Submission (Text Question 1, Yes No Question 3) holds a different question on every form,
so its label stays part of its identity even when labels are ignored.

A design field with no Salesforce field yet (a new field still to create) counts in the larger set and never matches.
Layout and styling are never scored: a design is never changed to force a match.

Nothing here decides. Each candidate says what the component has that the design lacks and the reverse, so the person
can choose reuse, extend or new.
"""
from __future__ import annotations

import re

from ocutil import FTK_OBJECTS, NS, SUBMISSION, bare, canonical_object, norm_label

THRESHOLD = 0.8
GENERIC_SLOT = re.compile(r"^(?:Text|Long_Text|Number|Yes_No|Boolean|Date|Picklist|Currency)_Question_\d+__c$", re.I)


def field_key(field, twins=None):
    """(object, field) compared without the package prefix, unless the org has a twin pair for that name: then the
    subscriber field and the packaged one stay apart. None for a design field with no Salesforce field yet."""
    name = (field.get("field") or "").replace("*__", NS).strip()
    if not name:
        return None
    obj = canonical_object(field.get("object") or SUBMISSION)
    twin_names = {t.lower() for t in (twins or {}).get(obj, [])}
    short = bare(name)
    key_field = name.lower() if short.lower() in twin_names else short.lower()
    return bare(obj).lower(), key_field


def _keys(fields, twins, with_label):
    keys = []
    for field in fields:
        key = field_key(field, twins)
        label = norm_label(field.get("label"))
        if key is None:
            keys.append(("unplaced", id(field)))  # never equal to anything in the other list
        elif with_label or GENERIC_SLOT.match(bare(field.get("field") or "")):
            keys.append(key + (label,))
        else:
            keys.append(key)
    return keys


def answers(fields):
    """The fields that hold answers: a hidden record Id field is plumbing, not part of a section's design."""
    return [f for f in fields if (f.get("field") or "").strip().lower() != "id"]


def score(a, b, twins=None):
    """(exact, fields) for two field lists: shared fields over the larger set, with labels, then without."""
    a, b = answers(a), answers(b)
    if not a or not b:
        return 0.0, 0.0
    larger = max(len(a), len(b))
    exact = len(set(_keys(a, twins, True)) & set(_keys(b, twins, True))) / larger
    loose = len(set(_keys(a, twins, False)) & set(_keys(b, twins, False))) / larger
    return round(exact, 3), round(loose, 3)


def is_candidate(scores, threshold=THRESHOLD):
    return max(scores) >= threshold


def differences(design, existing, twins=None):
    """What the design adds (extend puts these in a new version of the component) and what the existing component has that the design does not."""
    design, existing = answers(design), answers(existing)
    design_keys = {field_key(f, twins) for f in design} - {None}
    existing_keys = {field_key(f, twins) for f in existing} - {None}
    adds = [f.get("label") or f.get("field") or "?" for f in design if field_key(f, twins) not in existing_keys]
    extra = [f.get("label") or f.get("field") for f in existing if field_key(f, twins) not in design_keys]
    relabelled = []
    by_key = {field_key(f, twins): f for f in existing}
    for f in design:
        other = by_key.get(field_key(f, twins))
        if other and norm_label(other.get("label")) != norm_label(f.get("label")):
            relabelled.append({"field": f.get("field"), "design": f.get("label"), "existing": other.get("label")})
    return {"design_adds": adds, "existing_only": extra, "relabelled": relabelled}


# ---- the same questions in meaning (issue 635) ------------------------------------------------------------------------
# A section from a PDF asks "Full Name" on a field of its own; the org's component asks First Name and Last Name on Contact 2
# fields. score() never meets them: it compares API names. meaning() compares what each question asks, from its label and
# its API name (fieldmeaning's words and concepts, Contact1_ and Contact2_ dropped), on the same object.

# A person's name, asked whole or in parts
FIRST, LAST, FULL = "first name", "last name", "full name"
# The words a whole-name question may carry besides "name"
NAME_ONLY = {"name", "full", "legal", "printed", "print", "complete", "referral", "reference", "emergency", "your"}
# Concepts fieldmeaning has no entry for, asked of another person on a form
EXTRA_CONCEPTS = [("relationship", [{"relationship"}, {"relation"}])]
# The words an address part's label may use; any other word (a country of birth) makes it another question
ADDRESS_WORDS = set("address street line 1 2 city town state province region county zip postal post code postcode country mailing home "
                    "current residential billing shipping other apt unit apartment suite".split())


def _fm():
    import fieldmeaning  # the plugin's shared folder, on the path wherever this runs (catalog.py, form-design's matcher)
    return fieldmeaning


def address_part(field) -> str | None:
    """The part of an address a field holds ("address:PostalCode"), so a form's ZIP Code on Mailing_Postal_Code__c is the packaged
    Address component's Postal Code on Postal_Code__c (issue 674). A billing, shipping or other address stays its own; a mailing
    address is the person's one address, as the package's conversion reads the plain fields."""
    import addressparts
    part = addressparts.loose_part({"field": field.get("field")})
    if not part or set(_fm().label_words(field.get("label"))) - ADDRESS_WORDS:
        return None
    whose = re.match(r"(?:Person)?(Billing|Shipping|Other)", bare(field.get("field") or ""))
    return f"address:{whose[1] + ' ' if whose else ''}{part}"


def concepts(field) -> frozenset:
    """What one question asks, as a set of concepts: a person's first, last or full name, a fieldmeaning concept (email,
    phone, job title, organization...), relationship, or else its own words. A generic answer slot (Text Question 7)
    says nothing by its API name, so only its label counts."""
    fm = _fm()
    name = bare(field.get("field") or "")
    said = set(fm.label_words(field.get("label")))
    if name and not GENERIC_SLOT.match(name) and name.lower() != "id":
        said |= fm.name_words(name)
    said.discard("c")
    part = address_part(field)
    found = {part} if part else set()
    if "name" in said or {"surname", "firstname", "lastname"} & said:
        if {"first", "given", "firstname"} & said:
            found.add(FIRST)
        if {"last", "surname", "family", "lastname"} & said:
            found.add(LAST)
        if not found and not (said - NAME_ONLY):
            found.add(FULL)
        elif {FIRST, LAST} <= found:
            found -= {FIRST, LAST}  # one field that asks first and last name together asks the whole name (critic round 1 on 2.2.74)
            found.add(FULL)
    for concept, phrases, *_ in list(fm.CONCEPTS) + EXTRA_CONCEPTS:
        if concept in ("status", "total", "quantity", "amount", "close date"):
            continue  # a record's own state or money: matched only on the same field
        if any(p <= said for p in phrases):
            found.add(concept)
    return frozenset(found) if found else frozenset({"words:" + " ".join(sorted(said))})


# The assignment: one field per question (two, a First and a Last, for a whole name asked on one field), as many questions
# held as can be, the same field preferred to a field that only means the same. Critic rounds on 2.2.72, 2.2.73 and 2.2.74
# each found a greedy pass that gave a field to one question for good and lost a complete component in another order, so
# there is no pass order any more: one maximum bipartite matching (a minimum-cost flow), solved on the questions and fields
# sorted by what they are, so the same section and component give the same answer in any order.
SPLIT_LIMIT = 8  # whole-name questions in one section that may be split into First and Last: 2^n matchings, and no form asks more


def _matching(slots, n_fields):
    """The cheapest set of (slot, field) edges, one field per slot and one slot per field: `slots[s]` is (weight, {field: cost}),
    a slot held is worth `weight` less the edge's cost and an empty one nothing. Successive shortest paths (Bellman-Ford, the
    residual graph has negative edges), stopped when no path gains: the result is the best of every matching, never of one
    pass order. Returns {slot: field}."""
    source, sink = 0, 1 + len(slots) + n_fields
    slot_node = lambda s: 1 + s
    field_node = lambda i: 1 + len(slots) + i
    graph = [[] for _ in range(sink + 1)]  # edge: [to, capacity, cost, index of the reverse edge]

    def edge(a, b, cost):
        graph[a].append([b, 1, cost, len(graph[b])])
        graph[b].append([a, 0, -cost, len(graph[a]) - 1])

    for s, (weight, edges) in enumerate(slots):
        edge(source, slot_node(s), -weight)
        for i, cost in sorted(edges.items()):
            edge(slot_node(s), field_node(i), cost)
    for i in range(n_fields):
        edge(field_node(i), sink, 0)
    while True:
        dist, back = [None] * (sink + 1), [None] * (sink + 1)
        dist[source] = 0
        for _ in range(sink):
            moved = False
            for a in range(sink + 1):
                if dist[a] is None:
                    continue
                for k, (b, cap, cost, _) in enumerate(graph[a]):
                    if cap and (dist[b] is None or dist[a] + cost < dist[b]):
                        dist[b], back[b], moved = dist[a] + cost, (a, k), True
            if not moved:
                break
        if dist[sink] is None or dist[sink] >= 0:
            break
        b = sink
        while b != source:
            a, k = back[b]
            graph[a][k][1] -= 1
            graph[b][graph[a][k][3]][1] += 1
            b = a
    out = {}
    for s in range(len(slots)):
        for b, cap, cost, _ in graph[slot_node(s)]:
            if not cap and cost >= 0 and b != source:
                out[s] = b - 1 - len(slots)
    return out


def _identity(field):
    return (canonical_object(field.get("object") or SUBMISSION).lower(), (field.get("field") or "").lower(), norm_label(field.get("label")))


def meaning(design, existing, twins=None) -> dict:
    """How much of a design section a component holds in meaning. Each question of the design is held when the component has
    the same field (score's own key), or a field on the same object that asks the same thing: a whole-name question is held by
    one field that asks the whole name, or by a First Name and a Last Name (two distinct fields), and a component label that
    asks two things ("Organization and relationship to you") holds either, never both. Every field holds one design question
    at most: one assignment over every path (_matching), the most questions held first, then the most held on the same field,
    then the fewest names split, so the result is the same in any question or field order. `score` is the smaller of the share
    of the design's questions held and the share of the component's fields the design uses, so a component that holds
    everything but adds fields the source never asks scores lower."""
    design, existing = answers(design), answers(existing)
    out = {"score": 0.0, "asked": len(design), "held": 0, "fields": len(existing), "used": 0, "missing": [], "unused": [], "pairs": [], "on": []}
    if not design or not existing:
        return out
    q_order = sorted(range(len(design)), key=lambda q: _identity(design[q]))
    f_order = sorted(range(len(existing)), key=lambda i: _identity(existing[i]))
    loose = [_keys([existing[i]], twins, False)[0] for i in f_order]
    meant = [concepts(existing[i]) for i in f_order]
    obj_of = [canonical_object(existing[i].get("object") or SUBMISSION) for i in f_order]
    single, split = [], {}  # single[n]: {field rank: cost} for the n-th question in q_order; split[n]: (first, last) candidates
    for q in q_order:
        d = design[q]
        key, want, obj = _keys([d], twins, False)[0], concepts(d), canonical_object(d.get("object") or SUBMISSION)
        whole = FULL in want
        edges = {}
        for r in range(len(f_order)):
            if loose[r] == key:
                edges[r] = 0  # the same field
            elif obj_of[r] == obj and (FULL in meant[r] if whole else meant[r] & want):
                edges[r] = 1  # a field that asks the same thing
        single.append(edges)
        if whole:
            parts = [{r: 1 for r in range(len(f_order)) if obj_of[r] == obj and part in meant[r]} for part in (FIRST, LAST)]
            if all(parts):
                split[len(single) - 1] = parts
    splittable = sorted(split)[:SPLIT_LIMIT]
    best = None
    for mask in range(1 << len(splittable)):
        halves = {n for b, n in enumerate(splittable) if mask >> b & 1}
        owners, slots = [], []
        big = 10 * (len(single) + 1)
        for n, edges in enumerate(single):
            for edges_ in (split[n] if n in halves else [edges]):
                owners.append(n)
                slots.append((big * big if n in halves else big, edges_))
        got = _matching(slots, len(f_order))
        fields_of = {}
        for s, r in got.items():
            fields_of.setdefault(owners[s], []).append(r)
        if any(len(fields_of.get(n, [])) != 2 for n in halves):
            continue  # a split name holds only with both its parts
        same = sum(1 for s, r in got.items() if slots[s][1][r] == 0)
        rank = (len(fields_of), same, -len(halves), len(got))
        if best is None or rank > best[0]:
            best = (rank, fields_of)
    fields_of = best[1] if best else {}
    held = {q_order[n]: rs for n, rs in fields_of.items()}  # a split name's fields in slot order: First, then Last
    used = {f_order[r] for rs in held.values() for r in rs}
    for q, d in enumerate(design):
        if q not in held:
            out["missing"].append(d.get("label") or d.get("field") or "?")
            out["on"].append([])
            continue
        out["held"] += 1
        out["on"].append([existing[f_order[r]] for r in held[q]])  # per question of the design, in its order: the component's own fields that hold it
        out["pairs"].append({"design": d.get("label") or d.get("field"),
                             "component": [existing[f_order[r]].get("label") or existing[f_order[r]].get("field") for r in held[q]]})
    out["used"] = len(used)
    out["unused"] = [existing[i].get("label") or existing[i].get("field") for i in range(len(existing)) if i not in used]
    out["score"] = round(min(out["held"] / len(design), len(used) / len(existing)), 3)
    return out


def library_candidate(row, fields_doc):
    """A component library row as meaning() reads a component: its fields, each with the component's own label when the library
    carries it, else the org's."""
    objects, own, fields = (fields_doc or {}).get("objects") or {}, row.get("field_labels") or {}, []
    for text in row.get("field_names") or []:
        obj, _, name = str(text).rpartition(".")
        info = ((objects.get(obj) or {}).get("fields") or {}).get(name) or {}
        fields.append({"object": obj, "field": name, "label": own.get(text) or info.get("label") or name})
    smap = row.get("submission_map") or {}
    return {"name": row["name"], "fields": fields, "submission_map": {"fields": smap, "lookup_field": row.get("lookup_field") or "ALL"} if smap else None}


def library_components(index, fields_doc):
    """(row, candidate) for every active component the org's component library lists with its fields; an older row lists none."""
    return [(row, library_candidate(row, fields_doc)) for row in (index or {}).get("components") or [] if row.get("field_names") and row.get("active") is not False]


def on_same_words(design, fields):
    """A question with no field yet that a component asks in the very same words, put on that component's field: the field's API name
    may say more ("Which garden?" on Which_Rent_A_Plot_Garden__c), and the question is the same one."""
    by_words = {(canonical_object(f.get("object") or SUBMISSION), norm_label(f.get("label"))): f["field"] for f in reversed(fields) if f.get("field") and norm_label(f.get("label"))}  # a label with no letter in it says nothing
    return [f if f.get("field") else {**f, "field": by_words.get((canonical_object(f.get("object") or SUBMISSION), norm_label(f.get("label"))))} for f in design]


def closest(design, candidates, limit=3):
    """[(row, meaning)] of the components nearest to a block's questions, the best score first, whatever the score: a block nothing
    fits still has a nearest one, and saying it with its score is what lets a person disagree (issue 679). Among equal scores the
    one that shares more words with the questions comes first."""
    said = lambda text: set(re.findall(r"[a-z]{4,}", str(text or "").lower()))
    asked, ranked = set().union(set(), *(said(f.get("label")) for f in design)), []
    for row, candidate in candidates:
        fit = max((meaning(on_same_words(design, fields), fields) for _, fields in component_views(candidate, {})), key=lambda m: (m["score"], m["held"]))
        words = said(" ".join([str(row.get("label") or ""), str(row.get("description") or ""), *(str(f["label"]) for f in candidate["fields"])]))
        ranked.append(((-fit["score"], -fit["held"], -len(asked & words), str(row.get("label") or row["name"])), row, fit))
    return [(row, fit) for _, row, fit in sorted(ranked, key=lambda r: r[0])[:limit]]


def pct(value):
    return f"{round(value * 100)}%"


# ---- a design against the catalog ------------------------------------------------------------------------------------

def design_sections(design):
    """Sections of a design: form-design's plan.json (pages[].sections[].fields[] with object, field, label), or
    {"sections": [{"id", "title", "object", "fields": [...]}]}. Each comes back as {id, title, page, position, fields}."""
    out = []
    if isinstance(design.get("pages"), list):
        for p, page in enumerate(design["pages"], 1):
            for s, section in enumerate(page.get("sections") or [], 1):
                title = section.get("Header_Title__c") or section.get("title") or section.get("Divider_Title__c") or f"Section {s}"
                fields = [{"object": f.get("object") or section.get("object"), "field": f.get("field"), "label": f.get("label")}
                          for f in section.get("fields") or []]
                out.append({"id": section.get("id") or f"p{p}.s{s}", "title": title, "page": p, "position": s, "fields": fields,
                            "component": section.get("component")})
        return out
    for n, section in enumerate(design.get("sections") or [], 1):
        fields = [{"object": f.get("object") or section.get("object"), "field": f.get("field"), "label": f.get("label")}
                  for f in section.get("fields") or []]
        out.append({"id": section.get("id") or f"s{n}", "title": section.get("title") or f"Section {n}",
                    "page": section.get("page"), "position": section.get("position") or n, "fields": fields,
                    "component": section.get("component")})
    return out


def component_views(component, by_name, depth=0, seen=None):
    """The field lists a component can be compared on: its own fields with the components placed inside it, and,
    when it carries a Form Template Mapping, the Form Submission fields the map writes."""
    seen = set(seen or ()) | {component["name"]}
    fields = list(component.get("fields") or [])
    if depth < 3:
        for use in component.get("uses") or []:
            inner = by_name.get(use["component"])
            if inner and inner["name"] not in seen:
                fields += component_views(inner, by_name, depth + 1, seen)[0][1]
    views = [("own", fields)]
    smap = component.get("submission_map")
    if smap:
        label_of = {f["field"]: f["label"] for f in fields}
        views.append(("mapped", [{"object": SUBMISSION, "field": sub, "label": label_of.get(src, src)} for sub, src in smap["fields"].items()]))
    return views


def where_used(component):
    out = []
    for use in component.get("used_in") or []:
        if not use.get("template_id"):  # a flow, Lightning page, site page or wrapper component
            out.append(f"{use['role']} {use.get('label') or use.get('place')}" + (" (a copy of its JSON)" if use.get("copy") else ""))
            continue
        out.append(f"{use['template']} p{use['page']} '{use['section']}'" + (f" ({use['role']})" if use.get("role") not in (None, "section") else ""))
    for use in component.get("used_by_components") or []:
        out.append(f"inside {use['component']} ({use['via']})")
    return out


def targets(design):
    """The objects the form creates or updates (plan.json intake.objects) with Form Submission; empty when none are named."""
    named = (design.get("intake") or {}).get("objects") if isinstance(design.get("intake"), dict) else None
    if not named:
        return set()
    out = {SUBMISSION}
    for name in named:
        name = str(name).strip()
        if name:
            out.add(canonical_object(name + "__c" if not name.endswith("__c") and bare(name) + "__c" in FTK_OBJECTS else name))  # Form_Submission
    return out


def match_design(catalog, design, threshold=THRESHOLD, limit=3):
    """For each design section, the existing components (and repeated template sections) that look like it.
    Never a decision: each section gets candidates, the fit of each, and a question for the person. A component on one
    of the form's target objects comes first: the org already built it for the records this form writes."""
    twins = {obj: info.get("twins") or [] for obj, info in (catalog.get("fields_index") or {}).items()}
    aims = targets(design)
    components = catalog.get("components") or []
    by_name = {c["name"]: c for c in components}
    results = []
    sections = design_sections(design)
    for section in sections:
        candidates = []
        for component in components:
            best = None
            for view, fields in component_views(component, by_name):
                scores = score(section["fields"], fields, twins)
                if is_candidate(scores, threshold) and (best is None or (scores[1], scores[0]) > (best[1][1], best[1][0])):
                    best = (view, scores, fields)
            if best is None:
                continue
            view, scores, fields = best
            diff = differences(section["fields"], fields, twins)
            candidates.append({"component": component["name"], "kind": component["kind"], "packaged": component.get("packaged", False),
                               "label": component.get("label"), "object": component["object"], "compared_on": view,
                               "on_target": component["object"] in aims,
                               "by_field": scores[1], "exact": scores[0],
                               "fit": "covers" if not diff["design_adds"] else "extend",
                               "fields": [f.get("label") for f in answers(fields)], **diff,
                               "lookup_field": (component.get("submission_map") or {}).get("lookup_field"),
                               "templates": component.get("templates", 0), "places": component.get("places") or {},
                               "inside_components": len({u["component"] for u in component.get("used_by_components") or []}),
                               "where_used": where_used(component)})
        candidates.sort(key=lambda c: (bool(aims) and not c["on_target"], c["fit"] != "covers", -c["by_field"], -c["exact"], -c["templates"],
                                       c["packaged"], c["component"]))
        similar = []
        for group in catalog.get("repeated_sections") or []:
            scores = score(section["fields"], group["fields"], twins)
            if is_candidate(scores, threshold):
                similar.append({"group": group["id"], "title": group["title"], "templates": group["templates"],
                                "by_field": scores[1], "exact": scores[0],
                                "where": [f"{s['template']} p{s['page']} '{s['section']}'" for s in group["sections"]]})
        also_here = places_in_design(section, sections, twins, threshold)
        shape = recommend_shape(section, candidates[:limit], similar, also_here)
        results.append({"id": section["id"], "title": section["title"], "page": section["page"], "position": section["position"],
                        "fields": len(section["fields"]), "candidates": candidates[:limit], "more": max(0, len(candidates) - limit),
                        "similar_sections": similar, "also_in_design": [o["title"] for o in also_here], "decision": None, "shape": shape,
                        "question": question(section, candidates[:limit], similar, shape)})
    # Components listed by the slim first read without their JSON cannot be compared: the ones on the form's objects are
    # named so their detail is read (catalog.py next-queries raw.json --detail ...), never taken as "no match"
    unread = sorted((c for c in components if c.get("detail") and not c.get("fields") and (not aims or c["object"] in aims)),
                    key=lambda c: (-(c.get("templates") or 0), c["name"]))
    return {"threshold": threshold, "catalog_taken_at": catalog.get("taken_at"), "catalog_status": catalog.get("status"),
            "org": (catalog.get("org") or {}).get("name"), "sections": results,
            "detail_needed": [{"component": c["name"], "label": c.get("label"), "object": c["object"], "templates": c.get("templates", 0)}
                              for c in unread[:DETAIL_NEEDED]], "detail_needed_more": max(0, len(unread) - DETAIL_NEEDED)}


def places_in_design(section, sections, twins, threshold):
    """The other sections of the same design that ask this block of questions: the plan points them at the same component
    key, or their fields match at the threshold (a section and a Repeater of the same Contact block, say). Reuse known at
    design time."""
    out = []
    for other in sections:
        if other is section:
            continue
        same_key = section.get("component") and other.get("component") == section["component"]
        if same_key or (section["fields"] and other["fields"] and is_candidate(score(section["fields"], other["fields"], twins), threshold)):
            out.append(other)
    return out


SHAPE_WORDS = {"metadata": "a metadata component", "record": "a record component", "json": "JSON on this section"}


def recommend_shape(section, candidates, similar, also_here=()):
    """The shape to recommend if the person extends or builds new, with the reason (the component shapes standard).

    Taken as the default on a single first form (`answer` is the recommendation, `question` empty) and stated in one plan
    line as `note`; the person is asked about sharing only when several related forms are coming (the component shapes
    standard). Reuse keeps the component's own shape. An extended
    component stays in the original's shape. A new section whose reuse is known at design time (the design asks the same
    questions in another section or a Repeater, or the org already has them built in place on other templates) is one
    record component, built now and referenced by every place. Anything else is JSON on the section: the default. Metadata
    is never recommended for new work; it comes later through convert-to-metadata, or when the person asks."""
    top = candidates[0] if candidates else None
    if top and top["fit"] == "extend":
        recommended = top["kind"]
        why = (f"a new version stays in {top['component']}'s shape" + (", so one deployed update still reaches every form that uses it"
               if recommended == "metadata" else ", built in the org with no deploy"))
    elif also_here:
        recommended = "record"
        names = ", ".join(f"'{o['title']}'" for o in also_here[:3])
        why = (f"this design asks the same questions in {names} too, so one record component built now and referenced by "
               "each keeps them in step")
    elif similar:
        recommended = "record"
        why = (f"the same questions already sit on {similar[0]['templates']} templates, so one record component built now can be "
               "referenced by each")
    else:
        recommended = "json"
        why = ("only this section asks these questions; JSON is the simplest and cannot conflict with a shared component, and if "
               "other forms ask them later they can be merged into one shared component then")
    note = f"Built as {SHAPE_WORDS[recommended]} ({why})."
    if top and top["fit"] == "covers":
        note = f"Reuse keeps it {SHAPE_WORDS[top['kind']]}. If built new: {SHAPE_WORDS[recommended]} ({why})."
    elif recommended == "json":
        note += " Metadata can come later through convert-to-metadata."
    return {"recommended": recommended, "why": why, "question": "", "answer": recommended, "note": note}


def choices(options):
    """A multiple-choice question body (the asking standard): lettered options, the recommended first, then Other and an
    optional Additional information line."""
    lines = [f"   {chr(65 + n)}. {o}" for n, o in enumerate(options)]
    return "\n" + "\n".join(lines + ["   Other: ...", "   Additional information (optional): ..."])


def question(section, candidates, similar, shape=None):
    """The reuse, extend or new question for one section, multiple choice, naming the component, its fields and where it
    is used. The shape is not part of it: the recommended shape is the default (recommend_shape)."""
    if not candidates:
        if similar:
            group = similar[0]
            return (f"'{section['title']}' is new: no component matches. The same section already sits on {group['templates']} "
                    f"templates ({'; '.join(group['where'][:3])}). How should it be built?"
                    + choices(["One shared component that all of them use (recommended)", "New, just on this form"]))
        return None
    top = candidates[0]
    used = [f"{top['templates']} template(s)" if top["templates"] else "no template yet"]
    elsewhere = [f"{top['places'][k]} {words}" for k, words in (("flows", "flow(s)"), ("lightning_pages", "Lightning page(s)"),
                 ("site_pages", "site page(s)"), ("wrapper_components", "wrapper component(s)")) if (top.get("places") or {}).get(k)]
    used += elsewhere
    if top["inside_components"]:
        used.append(f"inside {top['inside_components']} other component(s)")
    via = " through its Form Template Mapping" if top["compared_on"] == "mapped" else ""
    whose = "the package's" if top["packaged"] else "your"
    name = top["component"] if top.get("label") in (None, top["component"]) else f"{top['label']} ({top['component']})"
    text = (f"'{section['title']}' matches {whose} {top['kind']} component {name} on {bare(top['object'])}{via} "
            f"({pct(top['by_field'])} by field, {pct(top['exact'])} with labels; used in {', '.join(used)}). ")
    if top["fit"] == "covers":
        extra = f" It also has {', '.join(top['existing_only'][:4])}." if top["existing_only"] else ""
        text += f"It already has every field this section needs.{extra}"
        options = [f"Reuse {top['component']} as it is (recommended)", "Build this section new"]
    else:
        what = "those fields" if len(top["design_adds"]) > 1 else "that field"
        kept = "the original and every place it is used stay as they are" if top["templates"] or top["inside_components"] or elsewhere else "the original stays as it is"
        text += f"It lacks {', '.join(top['design_adds'][:4])}."
        options = [f"Extend it: a new version of {top['component']} with {what}; {kept} (recommended)",
                   "Reuse it as is", "Build this section new"]
    if len(candidates) > 1:
        text += " Other matches: " + ", ".join(f"{c['component']} ({pct(c['by_field'])})" for c in candidates[1:]) + "."
    if similar:
        text += f" The same section is also built in place on {similar[0]['templates']} templates."
    return text + " Use it here?" + choices(options)


DETAIL_NEEDED = 12


def match_markdown(result):
    lines = [f"## Reuse check against {result['org'] or 'no org'}", "",
             f"Catalog taken {result['catalog_taken_at']}. A section is a match at {pct(result['threshold'])} of shared fields over the "
             "larger set, with labels or without. Nothing is reused until you choose reuse, extend or new for each line. The shape column is the default for anything extended or new, stated in the plan, not asked.", "",
             "| Section | Best match | By field | With labels | Fit | Used in | Shape if new or extended |", "|---|---|---|---|---|---|---|"]
    for s in result["sections"]:
        top = (s["candidates"] or [None])[0]
        if top:
            lines.append(f"| {s['id']} {s['title']} | {top['component']} ({top['kind']}, {bare(top['object'])}) | {pct(top['by_field'])} | "
                         f"{pct(top['exact'])} | {top['fit']} | {top['templates']} template(s) | {s['shape']['recommended']} (recommended) |")
        else:
            lines.append(f"| {s['id']} {s['title']} | none | | | new | | {s['shape']['recommended']} (recommended) |")
    if result.get("detail_needed"):
        names = ",".join(d["component"] for d in result["detail_needed"])
        lines += ["", f"Not compared yet, their fields not read: {', '.join(d['label'] or d['component'] for d in result['detail_needed'])}"
                  + (f" and {result['detail_needed_more']} more" if result.get("detail_needed_more") else "")
                  + f". Read them in detail (catalog.py next-queries raw.json --detail \"{names}\", then build) and match again."]
    asks = [s["question"] for s in result["sections"] if s["question"]]
    if asks:
        lines += ["", "### Questions", ""]
        lines += [f"{n}. {q}" for n, q in enumerate(asks, 1)]
    return "\n".join(lines) + "\n"
