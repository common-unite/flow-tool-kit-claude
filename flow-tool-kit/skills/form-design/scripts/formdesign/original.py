"""The original look adds no content: the one rule, its one switch, and the one place it is enforced (issue 452).

Two sources of truth, each for its own thing:

- **The source form decides the content**: every question, statement, section, title, number, label and choice, whether
  a question is required, their order and the section each sits in. With the original look nothing of these is invented,
  dropped, reworded or moved out of its section, on the first draw or any later one.
- **The design system decides the component and the look** (FlowToolKit Forms: README.md and components/*/README.md):
  which control asks a question and how a section, a page and the banner are drawn. Where it defines the component, it
  wins over copying the source's drawing. COMPONENTS is that list, each entry citing the page that defines it; what a
  component carries by its own definition (the Address component's five parts) is how Flow Tool Kit asks that item, said
  once, and never a difference. PATTERNS is the same for the design system's common sections that shape another
  person's details (an emergency contact on Contact 2, references as one Repeater; issue 456).

**The switch.** Every piece of code that could add or reshape content asks `may_add(plan, name)` before it does, and
nothing else: never a test of its own on the look. With the optimised look, or a brief, it answers yes. With the original
look it answers no, unless the person asked for that one thing by name (`plan["additions"]`, the names in ADDITIONS).
`starter_plan.py` builds the pages before a plan exists, so it asks `adds(look, platform, additions)`, the same rule.

**The enforcement point.** `enforce(plan, ir)` runs once, as the last step of the draw's normalisation (draw_plan.py), so
no step after it can put anything back. It compares the plan with the source (sourcecheck.py, a general comparison with
no exemptions of its own), applies the fix of every content difference a script can decide (a label, a required mark, a
choice list, a number beside a title, a subtitle), records each one in `plan["corrected"]` for the reply, and leaves the
rest as DIFFERENCE lines for the same turn to correct through `--edits` (references/correcting.md).

**WEB** is the short list of what an online form cannot do the source's way, whatever the design system. Each entry is
recognised by the comparison, counted, and said to the person in one line. A new entry needs its reason and a test.

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import addressparts  # noqa: E402  the Address component's parts, one copy for every skill
import originallook  # noqa: E402  the look's own test, shared with build-template

# What the person may ask for by name with the original look, and how the reply offers each (said once, as one line).
# Each is content the source does not have, so the run never adds it on its own
# A recognised common-form section (the address, the signature with its printed name and date, a guardian who co-signs in
# a section of their own, the consent card, the questions of a page with no headings grouped by what they ask) is never one of these: it is the design system's trained pattern, drawn in
# either look, and COMPONENTS names it
ADDITIONS = {
    "section_numbers": "numbered sections",
    "page_headers": "a heading at the top of each page",
}

# What the design system defines, so it is used with either look. code: (the control, the page that defines it under
# design-system/components/, its own words there, the parts the component carries beyond what the source asks, and what
# the reply says once). tests/skills/form-design/test_original_adds_nothing.py reads each page and fails when the words go.
COMPONENTS = {
    "address": ("Address", "Address/README.md", "Always draw an address with this component", addressparts.PARTS,
                "An address is asked with Flow Tool Kit's Address component: address search over Street, City, State and ZIP, and Country only when the source asks it."),
    "consent": ("Checkbox", "Checkbox/README.md", "Consent and authorization belong in `attestation`", (),
                "An agreement line is Flow Tool Kit's consent card, with your statement's exact words."),
    "signature": ("SignaturePad", "SignaturePad/README.md",
                  "if a design needs a printed name or signing date, add them as their own TextInput and DateInput fields beside the pad",
                  ("print", "date", "pad"),
                  "A signature line is Flow Tool Kit's signature section: Printed Name, Date and the signature pad, and a parent or "
                  "guardian who co-signs signs in a section of their own."),
}

# What the design system's common sections (design-system/patterns/) shape about another person, so it is used with
# either look (issue 456, Q52). code: (the common sections, the page under design-system/patterns/ that says so, its own
# words there, what the reply says once). Which questions are a part of each is read from the patterns file itself
# (../../shared/lib/patterns.py), never listed here.
PATTERNS = {
    "people": (("emergency_contact", "references"), "README.md",
               "A part of a common section is never a content difference",
               "An emergency contact is asked on Flow Tool Kit's Contact 2 fields, a name on one line as First and Last name, "
               "and numbered references are one Repeater, a row each."),
}

# (code, what the reply says): what an online form cannot do the source's way, whatever the component
WEB = (
    ("date", "A date asked as separate Month, Day and Year lists is one date question, because the form saves one date."),
    ("boxes", "Check boxes that are the choices of one question are one question that still shows a box for each choice, "
              "because the form saves one answer for the question."),
    ("pages", "A page your original does not name is called by its number, because each step of an online form needs a name."),
    # plan-format.md, changes_from_source: "the office-use strip is removed"; named, never silent (issue 474)
    ("office", "The office-use box your original prints is left out, because your staff fill it in after the form comes in, "
               "never the person filling in the form."),
    # spec_plan.split_off: before the first canvas, never after the yes (issue 652)
    ("one_record", "Questions whose answers do not go on the same record as the rest of their section are in a box right under it, "
                   "because one section saves to one record."),
    # form-type-rules, A second address used only when it is different (issue 476, Q54)
    ("second_address", "The second address has a section of its own, shown by one tick box between the two addresses that is "
                       "saved nowhere, because the form shows and hides whole sections."),
)
SAID = {**{code: entry[4] for code, entry in COMPONENTS.items()}, **{code: entry[3] for code, entry in PATTERNS.items()},
        **dict(WEB)}


def said(code: str, ir: dict | None = None) -> str:
    """What the reply says once for a known change, as printed. The office-use box names its parts, as the board does:
    the reply said the box without them (issue 477)."""
    text = SAID[code]
    parts = ((ir or {}).get("form") or {}).get("office_use") or {}
    parts = ", ".join(str(p) for p in parts.get("parts") or []) if isinstance(parts, dict) else ""
    if code == "office" and parts:
        text = text.replace("your original prints is left out", f"your original prints ({parts}) is left out")
    return text

ROUNDS = 6  # the correcting loop's safety ceiling (issue 423, Q30): tuned from real runs


def additions(plan: dict) -> set:
    """The additions the person asked for by name, with the original look."""
    return {str(a).strip() for a in plan.get("additions") or [] if str(a).strip() in ADDITIONS}


def adds_nothing(plan: dict) -> bool:
    """True for a source form the person said should look like the original: the run adds no content of its own."""
    return originallook.is_original(plan)


def may_add(plan: dict, name: str) -> bool:
    """The one question every adder asks. Yes with the optimised look or a brief; with the original look only for an
    addition the person asked for by name."""
    if name not in ADDITIONS:
        raise KeyError(f"{name!r} is not an addition the original look knows: one of {', '.join(ADDITIONS)}")
    if name == "section_numbers" and _is_brief(plan):
        # A plain description asks for no numbers: "1 About You ... 7 Signature" was printed on a brief's headings that
        # nobody asked for (issue 461). Numbers on a brief only when the person names them
        return name in additions(plan)
    return not adds_nothing(plan) or name in additions(plan)


def _is_brief(plan: dict) -> bool:
    """A form drawn from a plain description, not from a source form."""
    return str((plan.get("source") or {}).get("platform") or "").lower() == "brief"


def adds(look: str | None, platform: str | None, asked: list | None = None):
    """`may_add` for a builder that has no plan yet (starter_plan.build): the same rule from the look, the source's
    platform and the additions asked for. Returns the function to ask: adds(...)("section_numbers")."""
    plan = {"source": {"platform": platform or "source"}, "intake": {"source_fidelity": look}, "additions": list(asked or [])}
    return lambda name: may_add(plan, name)


def enforce(plan: dict, ir: dict | None, settle=None) -> list[str]:
    """The one enforcement point, run after the draw's last normalisation step. With the original look, every content
    difference from the source that a script can decide is corrected in the plan, in place, through the plan's own edit
    route (edits.py), and recorded in `plan["corrected"]` so the reply can say it. Returns one line per correction. What
    is left is the source check's DIFFERENCE lines, for the same turn to correct. A source that cannot be read, or a
    plan handed to the build, is left as it is: the check then says the form was not compared. `settle` is the draw's
    own last normalisation, run again after a correction so what it derives (a page heading from a page's name) follows
    the corrected plan, and the plan is checked once more after it: the next draw then finds nothing to change."""
    from . import edits, sourcecheck  # here: sourcecheck reads this module's lists

    if not adds_nothing(plan) or not ir or plan.get("build"):
        return []
    lines, tried = [], set()
    for _ in range(ROUNDS):
        try:
            findings, _ = sourcecheck.compare(plan, ir)
        except Exception:  # a read the check cannot follow never stops a draw (sourcecheck.said says so)
            return lines
        todo = [f for f in findings if f.severity == sourcecheck.ERROR and f.edits and f.key not in tried]
        if not todo:
            break
        for finding in todo:
            tried.add(finding.key)  # one try each: a fix that does not hold is left for the reply, never looped on
            try:
                fixed, _ = edits.apply(plan, list(finding.edits))
            except edits.EditError:
                continue
            if json.dumps(fixed, sort_keys=True) == json.dumps(plan, sort_keys=True):
                continue  # the fix changes nothing, so it corrects nothing: the finding is left for the turn, never said as fixed
            plan.clear()
            plan.update(fixed)
            record = {"code": finding.key, "what": finding.text}
            if record not in plan.setdefault("corrected", []):
                plan["corrected"].append(record)
            lines.append(f"corrected to match the original ({finding.key}): {finding.text}")
        if settle:
            lines += settle()
    return lines
