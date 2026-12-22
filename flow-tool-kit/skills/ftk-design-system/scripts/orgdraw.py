"""Draw one org component for the org's component library: its folder by purpose, its tags, its README.md and its preview.html.

The preview is drawn with the FlowToolKit Forms components through form-design's own renderer: each field becomes the
control the canvas draws for it (formdesign.boards.control_node), the tree is the canvas's element tree (formdesign.nodes)
and the page mounts it with the same function the canvas's fallback page uses (formdesign.publish.STANDALONE). With
FlowToolKit Forms' files copied into the library (--forms-files copy) the Design System type loads them, as it does for
Forms' own previews; without them the page loads Forms from ds/ftk/ beside the library's own files.
Python 3.8 or later, standard library only (no backslash inside an f-string expression).
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys

SKILL = pathlib.Path(__file__).resolve().parents[1]
_SHARED_LIB = SKILL.parents[1] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import siblings  # noqa: E402

FORMS_TITLE, FORMS_NAMESPACE = "FlowToolKit Forms", "ftk"
# From components/<Component>/preview.html up to project/, then the Forms system's own folder
FORMS_BASE = "../../ds/" + FORMS_NAMESPACE + "/"
FORMS_CSS = ("tokens.css", "components/bundle.css")
FORMS_REACT = ("components/lib/react.production.min.js", "components/lib/react-dom.production.min.js")
FORMS_JS = ("components/lib/slds-icons-2.30.7.js", "components/lib/ftk-illustrations.js", "components/bundle.js")

# Folders by purpose, as our own components are filed. The first whose words match the component's name, label,
# description or org folder wins; then what its fields hold decides.
PURPOSES = (("Household", r"household|famil"), ("Signature", r"signature|sign here"), ("Address", r"address|mailing|street|postal"),
            ("Payment", r"payment|donat|gift|pledge|amount|fee"), ("Consent", r"consent|waiver|certif|attest|agreement|release"),
            ("Contact", r"contact|person|applicant|guardian|parent|participant|volunteer|people"),
            ("Organization", r"organi[sz]ation|account|company|employer"), ("Program", r"program|enrol|session|event|registration"))
OBJECT_PURPOSE = {"Contact": "Contact", "Account": "Organization", "Lead": "Contact"}
ADDRESS_FIELD = re.compile(r"(Street|City|State|PostalCode|Country)(Code)?$|Address$")


def renderer():
    """form-design's formdesign package (boards, nodes, publish), found beside this skill in any install layout."""
    folder = siblings.find(str(SKILL), "form-design", subdir="scripts", markers=["formdesign/nodes.py"], env="FORM_DESIGN_SCRIPTS")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    from formdesign import boards, built, nodes, publish  # noqa: E402
    return boards, built, nodes, publish


def mount_js(publish) -> str:
    """The canvas fallback page's mount function (styleObj, img, build), taken from form-design so the two never differ."""
    page = publish.STANDALONE
    start, end = page.find("function styleObj"), page.find("var root = document.getElementById")
    if start < 0 or end < start:
        raise SystemExit("form-design's fallback page has no mount function to draw with: update the plugin as a whole")
    return page[start:end].replace("{{", "{").replace("}}", "}")


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(text or "")).strip("_") or "Component"


def purpose(component: dict, controls: list) -> str:
    words = " ".join(str(component.get(k) or "") for k in ("name", "label", "description", "org_folder"))
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", words.replace("_", " "))
    for name, pattern in PURPOSES:
        if re.search(pattern, words, re.I):
            return name
    if "SignaturePad" in controls:
        return "Signature"
    names = [f.get("field") or "" for f in component.get("fields") or []]
    if names and sum(bool(ADDRESS_FIELD.search(n)) for n in names) * 2 >= len(names):
        return "Address"
    bare = re.sub(r"^FlowToolKit__", "", component.get("object") or "")
    return OBJECT_PURPOSE.get(bare, "General")


def field_info(fields_doc: dict, obj: str, name: str) -> dict:
    return (((fields_doc.get("objects") or {}).get(obj) or {}).get("fields") or {}).get(name) or {}


def plan_field(f: dict, info: dict) -> dict:
    """A component field as the plan's field shape, so form-design draws the control the canvas would."""
    t = str(info.get("type") or f.get("type") or "").lower()
    name = f.get("field") or ""
    out = {"label": f.get("label") or info.get("label") or name, "help": info.get("help")}
    values = info.get("values") or []
    options = [v if isinstance(v, str) else v.get("label") for v in values]
    if "signature" in name.lower():
        out["control"] = "SignaturePad"
    elif "picklist" in t and "multi" in t:
        out.update(control="MultiPicklist", options=options)
    elif "picklist" in t:
        out.update(control="Picklist", options=options)
    elif t.startswith("checkbox") or t == "boolean":
        out["control"] = "Checkbox"
    elif t.startswith("date/time") or t == "datetime":
        out.update(control="DateInput", field_type="DateTime")
    elif t.startswith("date"):
        out["control"] = "DateInput"
    elif t.startswith("time"):
        out.update(control="DateInput", field_type="Time")
    elif t.startswith(("email", "phone", "url")):
        out.update(control="FormattedInput", variant="email" if t.startswith("email") else "phone" if t.startswith("phone") else "url")
    elif t.startswith("currency"):
        out.update(control="NumberInput", variant="currency", field_type="Currency")
    elif t.startswith("percent"):
        out.update(control="NumberInput", field_type="Percent")
    elif t.startswith(("number", "double", "int", "long")):
        out["control"] = "NumberInput"
    elif "rich text" in t or t == "html":
        out["control"] = "RichTextInput"
    elif "text area" in t or t == "textarea":
        out["control"] = "TextArea"
    elif t.startswith(("lookup", "master-detail", "reference", "hierarchy")):
        target = re.search(r"\(([^)]+)\)", info.get("type") or "")
        out.update(control="Lookup", config={"referenceTo": target.group(1) if target else "Record"})
    elif t.startswith("address"):
        out["control"] = "Address"
    else:
        out["control"] = "TextInput"
    return out


def drawn(component: dict, fields_doc: dict, kit) -> tuple[dict, list, int]:
    """(the element tree, the controls drawn, an estimated height) for one component."""
    boards, _, nodes, _ = kit
    el = nodes.el
    by_section, order = {}, []
    for f in component.get("fields") or []:
        title = f.get("section") or ""
        if title not in by_section:
            by_section[title] = []
            order.append(title)
        by_section[title].append(f)
    for s in component.get("sections") or []:
        if s.get("title") and s["title"] not in by_section:
            by_section[s["title"]] = []
            order.append(s["title"])
    controls, sections, height = [], [], 120
    for title in order:
        kids = []
        for f in by_section[title]:
            shaped = plan_field(f, field_info(fields_doc, f.get("object"), f.get("field")))
            node = boards.control_node(shaped) or el("FTK.TextInput", {"label": shaped["label"]})
            controls.append(shaped["control"])
            kids.append(el("FTK.Column", {"large": 12, "medium": 12, "small": 12}, node))  # each field in its own row, as the canvas draws it
            height += 150 if shaped["control"] in ("Address", "SignaturePad", "TextArea", "RichTextInput") else 90
        used = [u["component"] for u in component.get("uses") or [] if u.get("where") == title]
        for name in used:
            kids.append(el("p", {"class": "oc-uses"}, f"Component placed here: {name}"))
            height += 40
        props = {"title": title, "frame": "box", "borderSize": 2} if title else {"frame": "clean", "showHeader": False}
        sections.append(el("FTK.Section", props, *kids))
        height += 70
    if not sections:
        sections.append(el("p", {"class": "oc-uses"}, "This component holds no fields the read could resolve."))
    tree = el("div", {"style": "display: flex; flex-direction: column; gap: 16px"}, *sections)
    return tree, controls, min(height, 4000)


def one_line(text, limit: int = 0) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    return t[:limit - 1].rstrip() + "…" if limit and len(t) > limit else t


def subtitle(component: dict) -> str:
    kind = "Record" if component["kind"] == "record" else "Metadata"
    # A mapped component says so first: the card list is ordered by folder, so the mark is what makes it stand out
    parts = (["Mapped to Form Submission"] if component.get("mapped") else []) + [
        f"{kind} component on {component.get('object') or 'Form Submission'}", one_line(component.get("description"), 140)]
    tags = ", ".join(component.get("tags") or [])
    return " · ".join(p for p in parts + ([f"Tags: {tags}"] if tags else []) if p)


def preview_html(component: dict, tree: dict, height: int, kit, copied: bool = True) -> str:
    _, _, nodes, publish = kit
    esc = lambda s: html.escape(one_line(s), quote=True)
    if copied:  # the Design System type loads the library's copy of Forms (tokens, bundle, libraries), as for Forms' own previews
        head = f"<!-- Drawn with {FORMS_TITLE}: its files are in this library, loaded by the Design System type -->\n"
    else:
        links = "".join(f'<link rel="stylesheet" href="{FORMS_BASE}{p}">\n' for p in FORMS_CSS)
        react = json.dumps("".join(f'<script src="{FORMS_BASE}{p}"></script>' for p in FORMS_REACT)).replace("</", "<\\/")
        scripts = "".join(f'<script src="{FORMS_BASE}{p}"></script>\n' for p in FORMS_JS)
        head = (f"<!-- Builds on {FORMS_TITLE}: its files load from the linked system, never copied here -->\n{links}"
                f"<script>window.React || document.write({react});</script>\n{scripts}")
    data = json.dumps(nodes.to_react(tree, "#0176d3"), ensure_ascii=False).replace("</", "<\\/")
    return (f'<!-- @dsCard group="{esc(component["folder"])}" height={height} width=900 subtitle="{esc(subtitle(component))}" -->\n'
            f"<!doctype html>\n<html>\n<head><meta charset=\"utf-8\"><title>{esc(component['label'])} preview</title>\n{head}"
            "<style>body{margin:0;background:var(--ftk-color-background,#fff)}.pv{padding:24px 28px 32px;font-family:var(--font-sans);"
            "box-sizing:border-box;max-width:900px}.oc-uses{margin:4px 0;font-size:13px;color:#444}</style></head>\n<body>\n"
            f"<div id=\"root\" class=\"pv\"></div>\n<script>\nvar TREE = {data};\nvar IMAGES = {{}};\n"
            "var F = window.FTK, h = React.createElement;\n" + mount_js(publish) +
            "ReactDOM.createRoot(document.getElementById('root')).render(build(TREE, 'oc'));\n</script>\n</body>\n</html>\n")


def md(text) -> str:
    """Org text made safe in Markdown: one line, no raw HTML, no table breaks."""
    return html.escape(one_line(text), quote=False).replace("|", "\\|")


def readme(component: dict, fields_doc: dict) -> str:
    kind = "Record component (Form Component record)" if component["kind"] == "record" else "Metadata component (Form custom metadata)"
    tags = ", ".join(component.get("tags") or [])
    rows = [("Kind", kind), ("API name", f"`{one_line(component['name'])}`"), ("Form object", md(component.get("object") or "")),
            ("Purpose folder", md(component["folder"])), ("Folder in the org", md(component.get("org_folder") or "unfiled")),
            ("Tags", md(tags or "none")), ("Active", "yes" if component.get("active") else "no"),
            ("Last change in the org", md(component.get("last_change") or "not read")), ("Record Id", md(component.get("id") or "")),
            ("Mapped to Form Submission", ("yes, on every conversion" if component.get("lookup_field") in (None, "ALL") else
                                           f"yes, through the lookup `{one_line(component['lookup_field'])}`") if component.get("mapped") else "")]
    out = [f"# {md(component['label'])}", "", md(component.get("description") or "No description in the org."), "",
           f"**Tags:** {md(tags or 'none')}", "", "| | |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in rows if v]
    out += ["", "## Fields", "", "| Section | Label | Field | Type |", "|---|---|---|---|"]
    for f in component.get("fields") or []:
        info = field_info(fields_doc, f.get("object"), f.get("field"))
        out.append(f"| {md(f.get('section') or '')} | {md(f.get('label') or '')} | {md(f.get('object'))}.{md(f.get('field'))} | "
                   f"{md(info.get('type') or f.get('type') or '')} |")
    uses = component.get("uses") or []
    if uses:
        out += ["", "## Components placed inside", ""] + [f"- {md(u.get('component'))} ({md(u.get('via') or 'placed')}"
                                                          f"{', ' + md(u['where']) if u.get('where') else ''})" for u in uses]
    out += ["", "## Reusing it", "", "Name it by its API name in the form's plan as a reused component: the build places the org's own "
            "component and never copies its fields. The preview draws it with FlowToolKit Forms; the live form comes from the org."]
    return "\n".join(out) + "\n"
