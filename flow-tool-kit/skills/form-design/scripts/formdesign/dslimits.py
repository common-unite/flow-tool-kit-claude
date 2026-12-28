"""What the FlowToolKit Forms design system says of its own components and layout, in one table (issue 754).

An org's design principle says which of the design system's treatments its forms use. It never stretches one past what the component's
own page allows: "choices are radios" made a grade list of 14 radio circles, and "one field a row" a page 4,900 px tall. consistency.py asks
this table before it follows a principle; no count or width of the design system is written anywhere else.

Each row says the page it was read in (`design-system/components/<name>/README.md`, `design-system/patterns/`, or
`shared/standards/form-type-rules.md`). Python 3 standard library only.
"""
from __future__ import annotations

import re

# Picklist/README.md, the variant table: the most choices each treatment is for, None where the page sets none. Over it the page's own answer is
# "standard: long lists, or tight space". surveybuttons and visualpicker give no number ("friendly", "a few"), so they take radio's
PICKLIST_MOST = {"radio": 6,            # "Two to six short options people should see at once"
                 "radiobuttons": 5,     # "Two to five short, parallel options"
                 "iconbuttons": 5,      # "Ratings, usually 1 to 5"
                 "surveybuttons": 6, "visualpicker": 6,
                 "separatedbuttons": None, "pathbuttons": None, "standard": None}
LONG_LIST = "standard"
HOUSE_RADIO = 5  # the run's own default when the org has no preference: radio circles up to here, inside the page's six
# MultiPicklist/README.md: "Staff-facing forms; avoid on public forms"
MULTI_STAFF_ONLY = {"standard"}

# patterns/common-sections.json (contact, emergency_contact) and Section/README.md ("half rows for pairs ..., 5/7 for first and last name"): the short
# related questions that share a row, in either order, by [large, medium, small]. City, State and ZIP share theirs inside the Address component
# (Address/README.md), so they are no row here
PAIRS = (({"first name": [5, 6, 12], "last name": [7, 6, 12]}),
         ({"email": [7, 6, 12], "phone": [5, 6, 12]}),
         ({"relationship": [6, 6, 12], "phone": [5, 6, 12]}))
FULL = 12

# patterns/common-forms.json: no page of a form of two or more pages holds more titled sections than this
# (one signature that closes a page is not counted, pagesplit._at)
PAGE_SECTIONS = 5
# The same file, each page as the canvas measures it (boards.page_height): the tallest page of a form of two or more (Member details, 2,706 px), and
# the tallest form of one page (Your request, 3,393 px). A page over it is broken in two (pagesplit.tall)
PAGE_HEIGHT, ONE_PAGE_HEIGHT = 2720, 3400
# form-type-rules.md, row 4: "Two pages (details, then a release or a second task)". "A page break needs a stated reason", so a split is said
CLOSING = "Agreement and Signature"

PICKLIST_WORDS = {"radio": "radio buttons", "radiobuttons": "a button group", "iconbuttons": "icon buttons", "surveybuttons": "survey buttons",
                  "visualpicker": "a visual picker", "separatedbuttons": "separate buttons", "pathbuttons": "path buttons", "standard": "a dropdown"}
MULTI_WORDS = {"standard": "the two-list picker", "multiselectcheckbox": "check boxes", "selectallmultiselectcheckbox": "check boxes with Select all"}


# The controls a question takes, as a plan writes them
CONTROLS = ("TextInput", "TextArea", "FormattedInput", "NumberInput", "DateInput", "Picklist", "MultiPicklist", "Checkbox", "Address", "Repeater", "SignaturePad", "FileUpload", "ImageUpload", "Lookup",
            "RichTextInput")
# A control said in one word, and the (control, variant) the plan writes
CONTROL_WORDS = {
    "text": ("TextInput", "standard"), "long": ("TextArea", "standard"), "textarea": ("TextArea", "standard"),
    "email": ("FormattedInput", "email"), "phone": ("FormattedInput", "phone"), "url": ("FormattedInput", "url"),
    "number": ("NumberInput", "standard"), "currency": ("NumberInput", "currency"), "date": ("DateInput", "standard"),
    "select": ("Picklist", "standard"), "dropdown": ("Picklist", "standard"), "radio": ("Picklist", "radio"),
    "buttons": ("Picklist", "radiobuttons"), "multi": ("MultiPicklist", "multiselectcheckbox"),
    "checkboxes": ("MultiPicklist", "multiselectcheckbox"), "checkbox": ("Checkbox", "standard"),
    "consent": ("Checkbox", "attestation"), "file": ("FileUpload", "standard"), "image": ("ImageUpload", "standard"),
    "signature": ("SignaturePad", "standard"),
}


def controls(given, near: str = "") -> str:
    """What to write in place of a control that is none (issue 828). `near`: the component with nearly that name, said when no word of a person's is one."""
    word = re.sub(r"[^a-z]", "", str(given or "").casefold())
    word = {"radiobuttons": "radio", "radiobutton": "radio"}.get(word, word)  # the variant of that name is a button group, and nobody means one by it
    found = CONTROL_WORDS.get(word) or (("Picklist", word) if word in PICKLIST_MOST else None)
    return (f"; it is control {found[0]!r} with variant {found[1]!r}" if found else near) + f". A question takes: {', '.join(CONTROLS)}"


def words(control: str, variant: str) -> str:
    """What a choice question's control is called in a reply."""
    return (PICKLIST_WORDS if control == "Picklist" else MULTI_WORDS).get(variant, variant)


def limits() -> list[str]:
    """One line for each control of a choice question with the most choices its page gives it, for a design before its first draw (issue 798: a chat read three scripts for
    them). From the table the draw's own check reads, by the name a spec writes."""
    said = lambda name, called: name if called in (name, f"a {name}") else f"{name} ({called})"  # noqa: E731
    return ["How many choices each control takes, by the design system (a draw holds one past it until the person asks for it by name):",
            *(f"  Picklist {said(name, PICKLIST_WORDS[name])}: {'any number' if most is None else f'up to {most}'}" for name, most in PICKLIST_MOST.items()),
            *(f"  MultiPicklist {said(name, called)}: any number{', on a form your staff fill in, never a public one' if name in MULTI_STAFF_ONLY else ''}" for name, called in MULTI_WORDS.items())]


def page_height(pages: int) -> int:
    """The most px a page of a form with this many pages is tall."""
    return PAGE_HEIGHT if pages > 1 else ONE_PAGE_HEIGHT


def fits(control: str, variant: str, choices: int, public: bool = False) -> bool:
    """Whether the component's own page allows this treatment for a question with this many choices."""
    if control == "Picklist":
        most = PICKLIST_MOST.get(variant)
        return most is None or choices <= most
    return not (control == "MultiPicklist" and public and variant in MULTI_STAFF_ONLY)


def instead(control: str) -> str:
    """The treatment the component's own page gives a question its asked one is past the limit for."""
    return LONG_LIST if control == "Picklist" else "multiselectcheckbox"


def part(field: dict) -> str | None:
    """Which half of a pair a question is, by its control and its own words; None for any other."""
    control, words = field.get("control"), " ".join(re.findall(r"[a-z]+", str(field.get("label") or "").lower()))
    if control == "FormattedInput":
        return field.get("variant") if field.get("variant") in ("email", "phone") else None
    if control not in ("TextInput", "Picklist"):
        return None
    found = re.search(r"\b(first|last) name$", words)
    if found and control == "TextInput":
        return found[0]
    return "relationship" if words.startswith("relationship") else None


def pairs(fields: list) -> dict[int, list]:
    """{the question's place: its widths} for each two neighbours the design system draws on one row. A pair higher in the table goes first, so an
    email under a phone keeps it from the relationship above."""
    out: dict[int, list] = {}
    asked = [part(f) for f in fields]
    for pair in PAIRS:
        for n in range(len(fields) - 1):
            if n not in out and n + 1 not in out and {asked[n], asked[n + 1]} == set(pair):
                out.update({n: list(pair[asked[n]]), n + 1: list(pair[asked[n + 1]])})
    return out
