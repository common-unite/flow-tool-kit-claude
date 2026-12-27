"""The plan of a site page, settled before it is drawn and checked again before it is built (issue 834).

A page's plan is four facts: one page or one per record, who sees it, the site type, and the states of a record. Then its
sections, each by what it does first and the feature that does it second. start_site.py writes it, and this reads it:

  site.json   siteType; pages[]: recordObject (null for one page) and audience
  page.json   _design.states: {"id", "title", "record": {field: value}, "viewer": "visitor" | "member"}, one for each state of a
              record, or _design.oneState true when every record looks the same
              each section's _design: does (records, input or copy), job (what for) and with (the feature)

* ``problems(site, entry, page)``: what of the plan is still open. A page with an open plan is not drawn.
* ``prepare(site, pages)``: for the canvas: raises Unplanned, else gives each record state the sections it shows.
* ``limits(site, entry, page)``: what the live page will not do as designed, to settle before the build.
* ``done(site, entry, page)``: the checks that finish a built page.

Python 3 standard library only.
"""
import copy
import json
import re

import repeaterquery
import visibility

FEATURES = ("block", "record card", "repeater", "form", "flow", "component", "html")
DOES = {"records": ("repeater", "record card", "block", "component"), "input": ("form", "flow", "component", "record card", "block"), "copy": ("block", "html")}
# A block's or card's button that opens a form, a record or a flow (siteprops MODAL_BUTTONS)
OPENS = ("formTemplate", "formSubmission", "flow", "recordForm")
# What the package's 5.11 blocks cannot do, said when a record page is planned
RECORD_PAGE_LIMITS = ("A Visibility rule reads the page's own record only, never a field through a lookup: put the parent's value in a formula field.",
                      "A Facts row keeps its label when its value is blank: use a text formula that always says something, or its own block with a rule.",
                      "No button jumps to a place on the page.",
                      "A Repeater filters on this record ({!recordId}) or a plain value, never on the signed-in person: use a checkbox formula field with isTrue.")
ONE_PAGE_PER_OBJECT = {"lwr": "An LWR site has one record page for each object and no page variations: the states differ by the blocks' Visibility rules.",
                       "aura": "An Aura site takes this as the object's page in Experience Builder, which can have variations: the states still differ by the blocks' Visibility rules."}


# Seen in Experience Builder and by deploy on a scratch org, API 68.0. An LWR object page takes Requires Login from its route
AURA_RECORD_ACCESS = ("An Aura record page has no Page Access of its own, in Experience Builder or in a deploy: on a public site anyone opens it, and only the record's "
                      "sharing keeps its details from a visitor. For members only, share no record of the object with the site's guest, and put no private text in the blocks.")


class Unplanned(ValueError):
    """The page is not drawn: the message says what is open and how to give it"""


def feature(item):
    kind = item.get("kind")
    if kind == "block":
        return "record card" if (item.get("props") or {}).get("sectionType") == "recordCard" else "block"
    if kind == "formSlot":
        return "flow" if str(item.get("formKind")).lower() == "flow" else "form"
    return {"repeater": "repeater", "component": "component", "htmlEditor": "html", "tabs": None}.get(kind, "block")


def buttons(item):
    listed = ((item.get("props") if item.get("kind") == "block" else item.get("card")) or {}).get("buttons") or []
    if isinstance(listed, str):
        try:
            listed = json.loads(listed)
        except ValueError:
            return []
    return [b for b in listed if isinstance(b, dict)]


def section_problem(section):
    """What of one section's plan is open, or None"""
    design, found = section.get("_design") or {}, list(visibility.items(section))
    does, uses = design.get("does"), design.get("with")
    if does not in DOES:
        return "what it does is not settled: _design.does is records, input or copy, and _design.with the feature that does it"
    if uses not in DOES[does]:
        return f"does {does} with {uses!r}: _design.with is one of {', '.join(DOES[does])}"
    mine = [item for item in found if feature(item) == uses]
    if not mine:
        return f"is planned with a {uses} and holds none yet" if found else f"is planned ({does}, with a {uses}) and not written yet"
    if does == "copy" and any(feature(item) in ("repeater", "form", "flow") for item in found):
        return "is planned as copy and holds a Repeater or a form: say records or input"
    if does == "records" and uses == "block" and not any(repeaterquery.tokens(item.get("props")) for item in mine):
        return "shows records with a block that names no field: typed text is not a record. Write {{Field}}, or use a Repeater"
    if does == "input" and uses in ("block", "record card") and not any(b.get("type") in OPENS for item in mine for b in buttons(item)):
        return f"takes input with a {uses} that has no button opening a form or a flow"
    return None


def record_states(page):
    return [s for s in (page.get("_design") or {}).get("states") or [] if isinstance(s.get("record"), dict)]


def rule_fields(page):
    return sorted({c["fieldApiName"] for _, _, rule in visibility.rules(page) if isinstance(rule, dict) for c in rule.get("conditions") or []
                   if isinstance(c, dict) and c.get("fieldApiName") and c["fieldApiName"] not in visibility.CONTEXT})


def problems(site, entry, page):
    """What of this page's plan is still open, one line each"""
    found, design = [], page.get("_design") or {}
    if site.get("siteType") not in ("lwr", "aura"):
        found.append('the site type is not settled: site.json "siteType" is "lwr" or "aura"')
    if "recordObject" not in entry:
        found.append('one page or one per record is not settled: site.json pages "recordObject" is null for one page, or the object')
    if not (entry.get("audience") or site.get("audiences")):
        found.append('who sees it is not settled: site.json pages "audience" is ["guest"] for a visitor, ["portal"] for a member, or both')
    states = record_states(page)
    if entry.get("recordObject") and not states and not design.get("oneState"):
        found.append('the states of a record are not settled: page.json _design.states has {"id": "open", "title": "Open", "record": {"Status__c": "Open"}} '
                     'for each state, or _design.oneState is true when every record looks the same')
    fields = rule_fields(page)
    for state in states:
        known = {**(design.get("sampleRecord") or {}), **state["record"]}
        missing = [name for name in fields if name not in known]
        if missing or not state["record"]:
            found.append(f"the state {state.get('id')} does not give {', '.join(missing) or 'the values that make it that state'}: add them to its record in _design.states")
    named = [(visibility.section_name(section, number), section_problem(section)) for number, section in enumerate(page.get("sections") or [], 1)]
    for wrong in dict.fromkeys(wrong for _, wrong in named if wrong):
        found.append(f"{', '.join(name for name, mine in named if mine == wrong)}: {wrong}")
    return found


def fill(value, record):
    """The state's values in a block's {{Field}} text"""
    if isinstance(value, str):
        return repeaterquery.TOKEN.sub(lambda m: str(record[m.group(1)] if record[m.group(1)] is not None else "") if m.group(1) in record else m.group(0), value)
    if isinstance(value, dict):
        return {k: v if k == "visibility" else fill(v, record) for k, v in value.items()}
    return [fill(v, record) for v in value] if isinstance(value, list) else value


def as_seen(sections, record, visitor):
    """The sections with only what shows for this record and this person, and the record's values in the blocks"""
    def keep(listed):
        out = []
        for item in listed or []:
            if not visibility.shows(visibility.of(item), record, visitor):
                continue
            item = dict(item)
            if item.get("kind") == "block":
                item["props"] = fill(item.get("props") or {}, record)
            if item.get("tabs"):
                item["tabs"] = [dict(tab, items=keep(tab.get("items"))) for tab in item["tabs"]]
            out.append(item)
        return out

    drawn = [dict(s, columns=[dict(c, items=keep(c.get("items"))) for c in s.get("columns") or []]) for s in copy.deepcopy(sections or [])]
    return [s for s in drawn if any(c["items"] for c in s["columns"])]


def visitor_first(site, entry):
    return "guest" in (entry.get("audience") or site.get("audiences") or ["guest"])


def with_states(site, entry, page):
    """The page with every record state carrying the sections it shows, which is how the canvas draws a state"""
    design = page.get("_design") or {}
    states = []
    for state in design.get("states") or []:
        if isinstance(state.get("record"), dict) or state.get("viewer"):
            visitor = state["viewer"] == "visitor" if state.get("viewer") else visitor_first(site, entry)
            record = {**(design.get("sampleRecord") or {}), **(state.get("record") or {})}
            state = dict(state, sections=as_seen(state.get("sections") or page.get("sections"), record, visitor))
        states.append(state)
    return dict(page, _design=dict(design, states=states)) if states else page


def prepare(site, pages):
    """[(entry, page)] ready to draw. Raises Unplanned with every open part of every page's plan"""
    found = [f"{entry['urlName']}: {line}" for entry, page in pages for line in problems(site, entry, page)]
    if found:
        raise Unplanned("The plan is not settled, so nothing was drawn. Ask the person only what is not known, write it, then run again:\n  " + "\n  ".join(found))
    return [(entry, with_states(site, entry, page)) for entry, page in pages]


# ---- What the live page will not do as designed --------------------------------------------------------------------------

HEX = re.compile(r"#(?!ffffff|000000)[0-9a-f]{6}\b", re.I)  # plain white and black follow no theme
RECORD_ID = re.compile(r"\b(?=[A-Za-z]*\d[A-Za-z]*\d)[a-zA-Z0-9]{15}(?:[A-Z0-5]{3})?\b")
COUNTED = re.compile(r"\b\d{1,3}\b(?!\s*[%-])")


def items_named(page):
    for number, section in enumerate(page.get("sections") or [], 1):
        for item in visibility.items(section):
            yield visibility.section_name(section, number), section, item


def item_list(props):
    listed = props.get("items") or []
    if isinstance(listed, str):
        try:
            listed = json.loads(listed)
        except ValueError:
            listed = []
    return [i for i in listed if isinstance(i, dict)]


def limits(site, entry, page):
    """What the live page will not do as designed, one line each: settle it in the design, or say it with the question that asks for the yes"""
    found, record, rebuilt = [], entry.get("recordObject"), (page.get("_design") or {}).get("rebuild")
    seen_records = False
    for where, section, item in items_named(page):
        props = item.get("props") or {}
        if item.get("kind") == "block":
            for row in item_list(props) if props.get("sectionType") == "facts" else []:
                value = str(row.get("value") or "")
                if repeaterquery.TOKEN.fullmatch(value.strip()):
                    found.append(f"{where}: the Facts row \"{row.get('title') or row.get('label') or value}\" keeps its label when {value.strip()} is blank: use a text formula that always says something")
            heading = str(props.get("heading") or "")
            if (section.get("_design") or {}).get("does") == "records" and COUNTED.search(repeaterquery.TOKEN.sub("", heading)):
                found.append(f"{where}: the heading \"{heading}\" types a number over live records, which will be wrong: take it out, or use a count field")
            if props.get("sectionType") == "callout" and seen_records and buttons(item):
                found.append(f"{where}: a Callout with a button sits under a Repeater: put the button in the heading above the list or on the cards")
        for button in buttons(item):
            if str(button.get("url") or "").startswith("#") and len(str(button["url"])) > 1:
                found.append(f"{where}: the button \"{button.get('label') or 'no label'}\" jumps to {button['url']}, and a block has no place to jump to: open a page, or take it off")
        if item.get("kind") == "repeater":
            seen_records = True
            typed = {str(v) for v in RECORD_ID.findall(str(item.get("card") or {}))}
            if typed:
                found.append(f"{where}: the card holds a record Id ({', '.join(sorted(typed))}), which is another record in every other org: use {{{{Id}}}} or a field")
    if record and site.get("siteType") == "aura" and entry.get("audience") and "guest" not in entry["audience"]:
        found.append(AURA_RECORD_ACCESS)
    blocks = [(where, item.get("props") or {}) for where, _, item in items_named(page) if item.get("kind") == "block"]
    fixed = sorted({where for where, props in blocks if HEX.search(str(props))})
    if fixed and not rebuilt:
        found.append(f"{', '.join(fixed)}: fixed colours that do not follow the site's theme: leave the colour out where the theme's own is meant, else name a palette colour ($brand)")
    if record and blocks:
        where, first = blocks[0]
        if first.get("heading") and not repeaterquery.tokens(first["heading"]):
            found.append(f"{where}: the first heading is typed, so every {record} page says \"{first['heading']}\": write {{{{Name}}}}")
        photo = next((first[key] for key in ("backgroundImageAsset", "imageAsset") if first.get(key)), None)
        if photo:
            found.append(f"{where}: {photo} is the same photo on every {record} page: use a photo field, with this one for a record that has none")
        states = record_states(page)
        shown = [as_seen(page.get("sections"), {**((page.get("_design") or {}).get("sampleRecord") or {}), **s["record"]}, visitor_first(site, entry)) for s in states]
        if len(shown) > 1 and all(one == shown[0] for one in shown):
            found.append(f"the states {', '.join(str(s.get('title') or s.get('id')) for s in states)} look the same: give the blocks that differ a Visibility rule")
    return list(dict.fromkeys(found))


def done(site, entry, page, lwr):
    """The checks that finish this page: one line for each record state and each person, at both widths"""
    audience = entry.get("audience") or site.get("audiences") or ["guest"]
    people = [name for name, on in (("a visitor (logged out)", "guest" in audience), ("a signed-in member", any(a != "guest" for a in audience))) if on]
    states = record_states(page)
    what = [f"a {entry['recordObject']} record that is {s.get('title') or s.get('id')}" for s in states] or \
           [f"one {entry['recordObject']} record" if entry.get("recordObject") else f"/{entry.get('urlName')}"]
    lines = [f"[ ] {one}, as {person}, at 1440 px and 390 px, beside its artboard on the canvas" for one in what for person in people]
    if people == ["a signed-in member"]:
        lines.append("[ ] logged out, the page's address lands on the login page" if lwr or not entry.get("recordObject")
                     else "[ ] logged out, the page shows nothing of the record: an Aura record page opens for anyone")
    if any(item.get("kind") == "repeater" for _, _, item in items_named(page)):
        lines.append("[ ] each list with no records: its empty message shows, and no heading or number sits over nothing")
    if any(feature(item) in ("form", "flow") for _, _, item in items_named(page)):
        lines.append("[ ] each form submitted once: the record is made and the confirmation shows")
    return [*lines, "[ ] all of it on the published site, after the last publish"]
