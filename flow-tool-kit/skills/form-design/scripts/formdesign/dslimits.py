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
# form-type-rules.md, row 4: "Two pages (details, then a release or a second task)". "A page break needs a stated reason", so a split is said
CLOSING = "Agreement and Signature"

PICKLIST_WORDS = {"radio": "radio buttons", "radiobuttons": "a button group", "iconbuttons": "icon buttons", "surveybuttons": "survey buttons",
                  "visualpicker": "a visual picker"}


def fits(control: str, variant: str, choices: int, public: bool = False) -> bool:
    """Whether the component's own page allows this treatment for a question with this many choices."""
    if control == "Picklist":
        most = PICKLIST_MOST.get(variant)
        return most is None or choices <= most
    return not (control == "MultiPicklist" and public and variant in MULTI_STAFF_ONLY)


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
