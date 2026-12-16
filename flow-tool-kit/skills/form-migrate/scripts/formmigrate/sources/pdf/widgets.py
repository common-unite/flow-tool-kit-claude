"""Read a fillable PDF's form fields (AcroForm widgets) with pypdf, when it is installed.

pypdf is optional: nothing else in this skill needs it. ``read`` returns None
when pypdf is missing, so a caller says so plainly instead of guessing the
fields from the printed text. ``scan`` needs no package at all: it tells a
fillable PDF from a flat one, with a field count and split, before any read,
so a fillable PDF without pypdf stops for the install instead of being
designed from its printed text.

Each field comes back once, by its fully qualified name, however many widgets
draw it (a radio group is one field with one widget per choice):

    name       the field's full name (parent.child)
    label      the tooltip (/TU), which authoring tools fill with the question
               text; the name when there is none (label_source says which)
    kind       text, textarea, checkbox, radio, select, multiselect, list,
               signature or button
    required   the Required flag
    read_only  the ReadOnly flag (a calculated or prefilled box)
    choices    a drop-down or list's entries (display text), or a radio
               group's choice names, in widget order
    page       the page of its first widget
    boxes      every widget's rectangle on the page, [x0, y0, x1, y1] in points from the bottom left, with its
               page and, for a radio button or check box, its on state (layout.py lays them over the printed text)
"""

from __future__ import annotations

import re
import zlib

# Field flag bits (PDF 32000-1, table 221 onward), zero-based.
_READ_ONLY = 1 << 0
_REQUIRED = 1 << 1
_MULTILINE = 1 << 12
_RADIO = 1 << 15
_PUSHBUTTON = 1 << 16
_COMBO = 1 << 17
_MULTISELECT = 1 << 21


def _pypdf():
    try:
        import pypdf  # type: ignore
    except ImportError:
        return None
    return pypdf


def available() -> bool:
    """Whether pypdf is installed here."""
    return _pypdf() is not None


def _inherited(field, key):
    """A field attribute, taken from the nearest ancestor that has it."""
    node = field
    for _ in range(32):
        if node is None:
            return None
        if key in node:
            return node[key]
        parent = node.get("/Parent")
        node = parent.get_object() if parent is not None else None
    return None


def _full_name(field) -> str:
    parts = []
    node = field
    for _ in range(32):
        if node is None:
            break
        if "/T" in node:
            parts.append(str(node["/T"]))
        parent = node.get("/Parent")
        node = parent.get_object() if parent is not None else None
    return ".".join(reversed(parts))


def _on_states(widget) -> list[str]:
    appearance = widget.get("/AP")
    appearance = appearance.get_object() if appearance is not None else {}
    normal = appearance.get("/N") if appearance else None
    normal = normal.get_object() if normal is not None else {}
    keys = normal.keys() if hasattr(normal, "keys") else []
    return [str(key).lstrip("/") for key in keys if str(key) != "/Off"]


def _option_labels(options) -> list[str]:
    labels = []
    for option in (options.get_object() if options is not None else []) or []:
        option = option.get_object() if hasattr(option, "get_object") else option
        if isinstance(option, list):
            labels.append(str(option[-1]))
        else:
            labels.append(str(option))
    return labels


# The additional-action keys of a field or widget (PDF 32000-1, tables 194 and 196), by the name Acrobat shows
TRIGGERS = {"/K": "Keystroke", "/F": "Format", "/V": "Validate", "/C": "Calculate", "/U": "Mouse Up", "/D": "Mouse Down",
            "/E": "Mouse Enter", "/X": "Mouse Exit", "/Fo": "On Focus", "/Bl": "On Blur", "/PO": "Page Open", "/PC": "Page Close"}


def _js_text(value) -> str:
    """A /JS entry: a text string or a stream (UTF-16 when it starts with the byte order mark)."""
    value = value.get_object() if hasattr(value, "get_object") else value
    if hasattr(value, "get_data"):
        data = value.get_data()
        return data.decode("utf-16") if data[:2] in (b"\xfe\xff", b"\xff\xfe") else data.decode("latin-1")
    return str(value)


def _scripts_of(action, depth: int = 0) -> list[str]:
    """Every JavaScript in one action and the actions chained after it (/Next)."""
    action = action.get_object() if hasattr(action, "get_object") else action
    if not hasattr(action, "get") or depth > 8:
        return []
    found = [_js_text(action["/JS"])] if action.get("/S") == "/JavaScript" and "/JS" in action else []
    chained = action.get("/Next")
    chained = chained.get_object() if hasattr(chained, "get_object") else chained
    for following in (chained if isinstance(chained, list) else [chained] if chained is not None else []):
        found += _scripts_of(following, depth + 1)
    return found


def _actions(node, name: str) -> list[dict]:
    """A field's or widget's JavaScript, one ``{"field", "trigger", "js"}`` per script."""
    found = []
    extra = node.get("/AA")
    extra = extra.get_object() if extra is not None else {}
    for key, trigger in TRIGGERS.items():
        if key in extra:
            found += [{"field": name, "trigger": trigger, "js": js} for js in _scripts_of(extra[key])]
    if "/A" in node:
        found += [{"field": name, "trigger": "Mouse Up", "js": js} for js in _scripts_of(node["/A"])]
    return found


def _name_tree(node, depth: int = 0) -> list:
    """The values of a name tree (the document's /JavaScript scripts)."""
    node = node.get_object() if hasattr(node, "get_object") else node
    if not hasattr(node, "get") or depth > 16:
        return []
    names = node.get("/Names") or []
    values = [names[i + 1] for i in range(0, len(names) - 1, 2)]
    for kid in node.get("/Kids") or []:
        values += _name_tree(kid, depth + 1)
    return values


def _document_actions(root) -> list[dict]:
    """Document-level scripts and the open action."""
    found = []
    names = root.get("/Names")
    names = names.get_object() if names is not None else {}
    if names and "/JavaScript" in names:
        for action in _name_tree(names["/JavaScript"]):
            found += [{"field": "", "trigger": "Document", "js": js} for js in _scripts_of(action)]
    opening = root.get("/OpenAction")
    opening = opening.get_object() if opening is not None else None
    if hasattr(opening, "get"):
        found += [{"field": "", "trigger": "Open", "js": js} for js in _scripts_of(opening)]
    return found


def read(path: str) -> dict | None:
    """``{"pages": n, "fields": [...], "scripts": n, "actions": [...]}``, or None when pypdf is not installed.

    ``actions`` is every JavaScript on the fields and in the document, ``{"field", "trigger", "js"}`` (``field`` ""
    for the document's own), and ``scripts`` their count: show-and-hide rules and calculations in a fillable PDF live
    there, and ``scripts.py`` reads them.
    """
    pypdf = _pypdf()
    if pypdf is None:
        return None
    reader = pypdf.PdfReader(path)
    fields: dict[str, dict] = {}
    actions: list[dict] = []
    seen: set = set()
    for number, page in enumerate(reader.pages, 1):
        for annotation in page.get("/Annots") or []:
            widget = annotation.get_object()
            if widget.get("/Subtype") != "/Widget":
                continue
            # A widget is its own field when it carries a name; otherwise its parent is the field.
            field = widget if "/T" in widget else (widget["/Parent"].get_object() if "/Parent" in widget else widget)
            name = _full_name(field)
            if not name:
                continue
            for node in (widget, field):
                if id(node) not in seen:  # a field's own actions once, however many widgets draw it
                    seen.add(id(node))
                    actions += _actions(node, name)
            kind_name = str(_inherited(field, "/FT") or "")
            flags = int(_inherited(field, "/Ff") or 0)
            entry = fields.get(name)
            if entry is None:
                tooltip = str(field.get("/TU") or "").strip()
                entry = {
                    "name": name,
                    "label": tooltip or name,
                    "label_source": "tooltip" if tooltip else "name",
                    "kind": _kind(kind_name, flags),
                    "required": bool(flags & _REQUIRED),
                    "read_only": bool(flags & _READ_ONLY),
                    "choices": [],
                    "page": number,
                }
                if kind_name == "/Ch":
                    entry["choices"] = _option_labels(_inherited(field, "/Opt"))
                fields[name] = entry
            rect = widget.get("/Rect")
            if rect is not None:
                x0, y0, x1, y1 = (float(value) for value in rect)
                entry.setdefault("boxes", []).append({
                    "page": number, "rect": [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)],
                    "state": next(iter(_on_states(widget)), "")})
            if entry["kind"] == "radio":
                for state in _on_states(widget):
                    if state not in entry["choices"]:
                        entry["choices"].append(state)
    actions += _document_actions(reader.trailer["/Root"].get_object())
    return {"pages": len(reader.pages), "fields": list(fields.values()), "scripts": len(actions), "actions": actions}


def _kind(field_type: str, flags: int) -> str:
    if field_type == "/Tx":
        return "textarea" if flags & _MULTILINE else "text"
    if field_type == "/Btn":
        if flags & _PUSHBUTTON:
            return "button"
        return "radio" if flags & _RADIO else "checkbox"
    if field_type == "/Ch":
        if flags & _COMBO:
            return "select"
        return "multiselect" if flags & _MULTISELECT else "list"
    if field_type == "/Sig":
        return "signature"
    return field_type.lstrip("/").lower() or "unknown"


# What a field kind counts as in the split shown to the person before designing.
_SPLIT = {
    "text": "text", "textarea": "text",
    "checkbox": "choices", "radio": "choices", "select": "choices", "multiselect": "choices", "list": "choices",
    "signature": "signatures", "button": "buttons",
}


def split(fields: list[dict]) -> dict:
    """The count and split of a field list (``read``'s or ``scan``'s): text, choices, signatures and required.
    Push buttons are counted apart and left out of ``fields``: they are never questions."""
    counts = {"fields": 0, "text": 0, "choices": 0, "signatures": 0, "other": 0, "required": 0, "buttons": 0}
    for field in fields:
        group = _SPLIT.get(field["kind"], "other")
        if group == "buttons":
            counts["buttons"] += 1
            continue
        counts[group] += 1
        counts["fields"] += 1
        counts["required"] += bool(field.get("required"))
    return counts


def describe(counts: dict) -> str:
    """``43 fillable fields (26 text, 15 choices, 2 signatures; 9 required)``."""
    choices, signatures = counts["choices"], counts["signatures"]
    parts = [f"{counts['text']} text", f"{choices} choice{'' if choices == 1 else 's'}",
             f"{signatures} signature{'' if signatures == 1 else 's'}"]
    if counts["other"]:
        parts.append(f"{counts['other']} other")
    line = f"{counts['fields']} fillable fields ({', '.join(parts)}; {counts['required']} required)"
    if counts["buttons"]:
        line += f", plus {counts['buttons']} push button(s), which are not questions"
    return line


# The standard-library scan: no pypdf, no poppler. It finds the form's field objects in the file itself, those
# packed in compressed object streams included, so a fillable PDF is told from a flat one on any machine.
_OBJECT_RE = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.S)
_STREAM_RE = re.compile(rb"\bstream\r?\n(.*)", re.S)
_FIELD_TYPE_RE = re.compile(r"/FT\s*/(Tx|Btn|Ch|Sig)\b")
_FLAGS_RE = re.compile(r"/Ff\s+(\d+)")
_FIELDS_RE = re.compile(r"/Fields\s*\[([^\]]*)\]")


def _object_stream(head: bytes, data: bytes) -> list[tuple[int, str]]:
    """The objects packed in one compressed object stream (/Type /ObjStm), as (number, text)."""
    if b"/FlateDecode" not in head:
        raise ValueError("not a Flate stream")
    raw = zlib.decompressobj().decompress(data)
    count = int(re.search(rb"/N\s+(\d+)", head).group(1))
    first = int(re.search(rb"/First\s+(\d+)", head).group(1))
    numbers = [int(n) for n in raw[:first].split()]
    pairs = list(zip(numbers[0::2], numbers[1::2]))[:count]
    objects = []
    for index, (number, offset) in enumerate(pairs):
        end = pairs[index + 1][1] if index + 1 < len(pairs) else len(raw) - first
        objects.append((number, raw[first + offset:first + end].decode("latin-1")))
    return objects


def scan(path: str) -> dict:
    """Whether a PDF has fillable fields, read with the standard library alone.

    ``{"form": "AcroForm" | "XFA" | "none" | "unknown", "fields": [{"kind", "required"}, ...],
    "tagged": bool, "read_by": "file scan"}``. ``unknown`` means part of the file could not be read (an
    encrypted or unusually compressed object stream) and no field was found elsewhere: treat it as possibly
    fillable. Kinds are :func:`read`'s. The count can differ from a full read in rare files (a field that
    takes its type from a parent), so pypdf's count is the one the person confirms.
    """
    with open(path, "rb") as handle:
        data = handle.read()
    objects: dict[int, str] = {}
    unreadable = 0
    for match in _OBJECT_RE.finditer(data):
        number, body = int(match.group(1)), match.group(3)
        stream = _STREAM_RE.search(body)
        head = body[:stream.start()] if stream else body
        if stream and b"/ObjStm" in head:
            try:
                for packed_number, text in _object_stream(head, stream.group(1)):
                    objects[packed_number] = text
            except (ValueError, AttributeError, zlib.error):
                unreadable += 1
            continue
        objects[number] = head.decode("latin-1")  # a later revision of an object replaces the earlier one
    text = "\n".join(objects.values())
    fields = []
    for body in objects.values():
        kind = _FIELD_TYPE_RE.search(body)
        if not kind:
            continue
        flags_match = _FLAGS_RE.search(body)
        flags = int(flags_match.group(1)) if flags_match else 0
        fields.append({"kind": _kind("/" + kind.group(1), flags), "required": bool(flags & _REQUIRED)})
    listed = any(group.strip() for group in _FIELDS_RE.findall(text))
    if "/XFA" in text:
        form = "XFA"
    elif fields or ("/AcroForm" in text and listed):
        form = "AcroForm"
    elif unreadable:
        form = "unknown"
    else:
        form = "none"
    return {"form": form, "fields": fields, "tagged": "/StructTreeRoot" in text, "read_by": "file scan"}


INSTALL = "pip install pypdf"


def check(path: str) -> dict:
    """The fillable check every PDF read starts with: ``{"form", "stop", "message", "counts", "read_by"}``.

    ``form`` is ``scan``'s, or ``none`` when a full read finds no fields. ``stop`` is True when the read must
    not go on yet: fillable (or unreadable without pypdf) with pypdf missing, or an XFA form. ``message`` is
    the plain line for the person, the install offer included. ``counts`` is :func:`split`'s, from pypdf when
    it is installed, else from the file scan.
    """
    found = scan(path)
    form, read_by, fields = found["form"], found["read_by"], found["fields"]
    if form in ("AcroForm", "unknown") and available():
        fields, read_by = read(path)["fields"], "pypdf"
        form = "AcroForm" if fields else "none"
    counts = split(fields)
    if form == "XFA":
        message = ("This PDF is an XFA (LiveCycle) form, which neither this skill nor pypdf reads: ask for the "
                   "original form or a flattened print. Design nothing from it yet.")
        return {"form": form, "stop": True, "message": message, "counts": counts, "read_by": read_by}
    if form == "none":
        message = ("This PDF has no fillable boxes, so I'm reading the printed text. Say so in the first reply "
                   "and in the capture's findings.")
        return {"form": form, "stop": False, "message": message, "counts": counts, "read_by": read_by}
    if read_by == "pypdf":
        # Never a count of its own in the reply: the READ line printed next counts the asterisks too (issue 469)
        message = (f"Fillable PDF: {describe(counts)}, read by pypdf. Say no count from this line: read the boxes now "
                   "(first_pass.py without --read-confirmed) and say its READ line, the one count, for the person to confirm "
                   "before designing.")
        return {"form": form, "stop": False, "message": message, "counts": counts, "read_by": read_by}
    boxes = f"{counts['fields']} fillable boxes" if counts["fields"] else "fillable boxes"
    if form == "unknown":
        boxes = "what may be fillable boxes (part of the file cannot be read without pypdf)"
    detail = f" (file scan: {describe(counts)})" if counts["fields"] else ""
    message = (f"STOP: This PDF has {boxes}{detail}; reading them needs the pypdf package, which isn't "
               f"installed. Ask the person in one line: \"This PDF has {boxes}; reading them needs the pypdf "
               f"package, which isn't installed. Install it with `{INSTALL}`?\" and end the turn. On a yes, "
               f"install it and run the read again. Design nothing from the printed text unless they decline; "
               "then say the questions will come from the printed text and the boxes' types, choices and "
               "required flags won't be read, and go on only on their word (pdf_text.py --printed-text-only, "
               "or the adapter's printed_text_only=True).")
    return {"form": form, "stop": True, "message": message, "counts": counts, "read_by": read_by}
