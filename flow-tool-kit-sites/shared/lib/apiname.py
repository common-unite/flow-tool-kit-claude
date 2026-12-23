"""The one rule for an API name made from words a person wrote: a form's name, a section's or component's title, a question (issue 712).

"2027 Household Garden Membership" gave its confirmation email the name 2027_Household_Garden_Membership_Confirmation, which
Salesforce refuses: an API name holds letters, digits and single underscores, starts with a letter and never ends in an underscore.

    import apiname
    apiname.make("2027 Garden Membership", ending="_Confirmation")   # Form_2027_Garden_Membership_Confirmation
    apiname.mend("2nd__Email_")                                      # Form_2nd_Email: a name somebody else wrote, made one Salesforce takes
    apiname.valid("Form_2027")                                       # True

The caller settles the words' capitals and which word goes before a digit (`lead`). Python 3 standard library only."""
from __future__ import annotations

import re
import unicodedata

VALID = re.compile(r"[A-Za-z](?:_?[A-Za-z0-9])*")
LIMIT = 80  # an email template, a flow, a permission set, an Asset File; a custom field's own name takes 40


def words(text) -> list[str]:
    """The words of a text in letters an API name takes: "Café & Bar" is Cafe, Bar."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.findall(r"[A-Za-z0-9]+", plain)


def make(text, lead: str = "Form", limit: int = LIMIT, ending: str = "") -> str:
    """The name for these words. `lead` goes before a name that would start with a digit, and is the name when there is no word.
    Too long: the end of the words goes, never the ending ("_Confirmation"), and never leaving an underscore before it."""
    name = "_".join(words(text)) or lead
    if not name[0].isalpha():
        name = f"{lead}_{name}"
    return name[:limit - len(ending)].rstrip("_") + ending


def valid(name) -> bool:
    return bool(VALID.fullmatch(str(name or "")))


def mend(name, lead: str = "Form", limit: int = LIMIT) -> str:
    """A name already written, as it is when Salesforce takes it, else made into one it takes."""
    return str(name) if valid(name) and len(str(name)) <= limit else make(name, lead, limit)


EMAIL_KEYS = {"confirmation": "Email_Template_Name_Confirmation__c", "saved": "Email_Template_Name_Saved__c", "resume": "Email_Template_Name_Resume_Form__c"}


def _whole(name) -> str:
    """A name with or without its package's prefix, mended: FlowToolKit__Receipt is one Salesforce takes. The name's own part holds 80
    characters, the prefix not counted; one cut to fit keeps its last word ("_Confirmation"), which says what it is for (issue 716)."""
    space, _, own = str(name).rpartition("__")
    if not valid(own) or space and not valid(space):
        space, own = "", make(name, limit=10 ** 4)
    if len(own) > LIMIT:
        words_, _, last = own.rpartition("_")
        own = make(words_, ending=f"_{last}") if words_ and len(last) < LIMIT // 2 else make(own)
    return f"{space}__{own}" if space else own


def plan_names(plan: dict) -> list[tuple[dict, str, str, str]]:
    """The names a plan holds that Salesforce would refuse: (where, key, the name it takes, the place in words). Its emails', the ones the
    form itself is saved with, and its flows'. The design settles them, and so does the build: the plan may be older than its design check.
    Two flows whose names are the same once cut stay two: the later one takes a number."""
    template, emails = plan.get("template") or {}, plan.get("emails") or {}
    held = [(e, "name", f"emails.{kind}.name") for kind, e in emails.items() if isinstance(e, dict)]
    held += [(template, key, f"template.{key}") for key in EMAIL_KEYS.values()]
    flows = [(s, "FlowApiName__c", "a section's FlowApiName__c") for page in plan.get("pages") or [] for s in page.get("sections") or [] if s.get("FlowApiName__c")]
    asked = dict.fromkeys(str(s[key]) for s, key, _ in flows)
    takes = {name: name for name in asked if _whole(name) == name}
    for name in asked:
        whole, n = _whole(name), 1
        while name not in takes and whole in takes.values():
            n += 1
            whole = _whole(name)
            whole = (whole if len(whole) + len(f"_{n}") <= LIMIT else whole[:-len(f"_{n}")].rstrip("_")) + f"_{n}"
        takes.setdefault(name, whole)
    return [(where, key, _whole(where[key]), place) for where, key, place in held if where.get(key) and _whole(where[key]) != where[key]] + \
           [(where, key, takes[str(where[key])], place) for where, key, place in flows if takes[str(where[key])] != where[key]]


def mend_plan(plan: dict) -> bool:
    """Each of them made one Salesforce takes, in place. True when one was."""
    found = plan_names(plan)
    for where, key, name, _ in found:
        where[key] = name
    return bool(found)
