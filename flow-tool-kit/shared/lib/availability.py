"""The form's availability window and its answers' format checks: only a source or the person's words set them.

The package opens and closes a Form Template by its Start Date and Close Date (formTemplate.isNotActive: before the
start or after the close it shows the closed message, Offline_Message__c, in place of the form), and checks an answer
against a field's Field Format, a pattern matched whole, with its Format Alert Message (validationFormat__c and
customValidationMessage__c on the field). So the plan carries:

    template.Start_Date__c, template.Close_Date__c   ISO 8601 date and time with its zone ("2027-01-15T09:00:00-05:00")
    template.window_from                           "source" (the original states it) or "said: <the person's words>"
    field.format_check                             {"pattern", "message", "from"}: from as window_from

A brief never invents either: each needs its `from`, and a brief's `from` is the person's words, never "source". A
source's format check comes across as it is (form-design's starter_plan copies it; its source check says a difference).
form-design draws it as one line on the For you to decide board, never a question, and checks it; build-template refuses
a plan these problems name, writes the keys and reads them back in its round trip.

Python 3 standard library only.
"""
from __future__ import annotations

import datetime

WINDOW = ("Start_Date__c", "Close_Date__c")
LIMIT = 255  # validationFormat__c and customValidationMessage__c are Text(255)


def when(value) -> datetime.datetime | None:
    """The date and time a window key holds, with its zone; None when it is not ISO 8601 with a zone."""
    try:
        moment = datetime.datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def from_ok(value, brief: bool) -> bool:
    """A source or the person's words: "source" (never on a brief), or "said: " and their words."""
    text = str(value or "").strip()
    if text == "source":
        return not brief
    return text.startswith("said:") and bool(text[5:].strip())


def checked(plan: dict) -> list[tuple[str, dict]]:
    """(where, field) for every question with a format check."""
    return [(f"pages[{p}].sections[{s}].fields[{n}]", f)
            for p, page in enumerate(plan.get("pages") or []) for s, section in enumerate(page.get("sections") or [])
            for n, f in enumerate(section.get("fields") or []) if isinstance(f, dict) and f.get("format_check")]


def is_brief(plan: dict) -> bool:
    return str((plan.get("source") or {}).get("platform") or "").lower() == "brief"


def problems(plan: dict) -> list[str]:
    """What stops a window or a format check being built as planned: each an error."""
    errors, brief = [], is_brief(plan)
    template = plan.get("template") or {}
    set_ = [k for k in WINDOW if template.get(k)]
    for key in set_:
        if when(template[key]) is None:
            errors.append(f"template.{key} {template[key]!r} is not a date and time with its zone (2027-01-15T09:00:00-05:00)")
    if set_ and not from_ok(template.get("window_from"), brief):
        errors.append("template.window_from is missing: the availability window comes only from the source (\"source\") or the "
                      "person's words (\"said: ...\"); never invent one" + (" (a brief has no source window)" if brief else ""))
    opens, closes = when(template.get("Start_Date__c")), when(template.get("Close_Date__c"))
    if opens and closes and closes <= opens:
        errors.append("template.Close_Date__c is not after Start_Date__c: the form would never open")
    for where, field in checked(plan):
        check = field["format_check"] if isinstance(field["format_check"], dict) else {}
        pattern = str(check.get("pattern") or "")
        if not pattern:
            errors.append(f"{where}.format_check has no pattern")
        elif len(pattern) > LIMIT:
            errors.append(f"{where}.format_check.pattern is {len(pattern)} characters; the package's Field Format holds {LIMIT}")
        if len(str(check.get("message") or "")) > LIMIT:
            errors.append(f"{where}.format_check.message is over {LIMIT} characters")
        if not from_ok(check.get("from"), brief):
            errors.append(f"{where}.format_check.from is missing: a format check comes only from the source or the person's "
                          "words; never invent one")
    return errors


def shown(moment: datetime.datetime) -> str:
    return moment.strftime("%d %b %Y %H:%M").lstrip("0") + " " + (moment.strftime("%z")[:3] + ":" + moment.strftime("%z")[3:]
                                                                 if moment.utcoffset() else "UTC")


def line(plan: dict) -> str:
    """The board's one line for the window and the format checks; "" when the plan has neither."""
    template, parts = plan.get("template") or {}, []
    opens, closes = when(template.get("Start_Date__c")), when(template.get("Close_Date__c"))
    if opens or closes:
        span = (f"from {shown(opens)} to {shown(closes)}" if opens and closes else
                f"from {shown(opens)}" if opens else f"until {shown(closes)}")
        said = "your original" if template.get("window_from") == "source" else "what you said"
        parts.append(f"Open {span} (from {said}); outside it the closed message shows")
    fields = checked(plan)
    if fields:
        names = ", ".join(str(f.get("label") or f.get("field")) for _, f in fields)
        parts.append(f"format checked as given: {names}")
    text = "; ".join(parts)
    return text[:1].upper() + text[1:] + "." if text else ""
