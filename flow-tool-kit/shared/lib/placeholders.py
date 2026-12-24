"""The words a design still has in brackets, waiting for the person's answer: "[program contact]", "[two business days]" (issue 740).

A first reply asked who parents should contact, the yes came without an answer, and the form was built with "[program contact]" on its thank-you page. The
build's question now names each one and where it shows, and so does the first line after the build. One rule for the canvas and the build.
Python 3 standard library only."""
from __future__ import annotations

import html
import re

PLACEHOLDER = re.compile(r"\[[^\[\]<>{}]{2,60}\](?!\()")  # never a link's own words, [our site](https://...)
# Words a form shows in brackets on purpose
MEANT = re.compile(r"\[\s*(?:optional|required|if (?:any|applicable|known|needed)|\W*|\d[\d\s.,/-]*|(?:e\.g|i\.e)\b.*|(?-i:eg|ie)\b.*|yes|no|y/n|n/a|x)\s*\]", re.I)
WHERE = {"Confirmation_Page_Message__c": "the thank-you message", "Confirmation_Page_Label__c": "the thank-you page's title", "Offline_Message__c": "the message while the form is closed",
         "Email_Template_Body_Confirmation__c": "the confirmation email", "Form_Template_Subtitle__c": "the form's subtitle", "Template_Header_Text__c": "the text above the form",
         "Template_Footer_Text__c": "the text under the form", "Review_Page_Label__c": "the review page", "Review_Page_Subtitle__c": "the review page"}
# What a page, a section or a question says to the person filling it in, by the end of its key
SHOWN = re.compile(r"(?:^|_)(?:title|subtitle|text|lead|kicker|footer|label|description|details|message|tags|button|rich_text|help|help_text|helpText|tooltip|placeholder|content)"
                   r"(?:_long|__c)?$", re.I)


def left(text) -> list[str]:
    """The placeholders in one text, in order, once each."""
    found = [html.unescape(x) for x in PLACEHOLDER.findall(str(text or ""))]
    return [x for x in dict.fromkeys(found) if not MEANT.fullmatch(x)]


def _texts(value, key: str = ""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _texts(v, str(k))
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v, key if key in ("options", "rich_text", "text", "tags") else "")
    elif isinstance(value, str) and (SHOWN.search(key) or key == "options"):
        yield value


def _banner(own, template: dict) -> dict:
    """The banner's words as the builder writes them: the plan's own over the template's (header_choice), and a text the template names itself over both
    (header.template_fields)."""
    said = {k.rsplit("FlowToolKit__", 1)[-1] for k in template}
    over = {"subtitle": "Form_Template_Subtitle__c", "tags": "Header_Tags__c"}
    return {k: v for k, v in {**(template.get("banner") or {}), **(own or {})}.items() if over.get(k) not in said}


def _as_built(section: dict, component: dict) -> dict:
    """A section with the questions the build gives it: a reused component's are its own, not the plan's, and a shared record component is made from its own design."""
    if component.get("decision") == "reuse":
        return {k: v for k, v in section.items() if k != "fields"}
    if component.get("decision") == "shared-record":
        return {**{k: v for k, v in section.items() if k != "fields"}, "design": component.get("section") or {}}
    return section


def on_form(plan: dict) -> dict[str, list[str]]:
    """{a placeholder: the places that show it}, in the order the form does."""
    out: dict = {}

    def add(text, place: str) -> None:
        for words in left(text):
            places = out.setdefault(words, [])
            places.append(place) if place not in places else None

    template = plan.get("template") or {}
    for key, value in template.items():
        if isinstance(value, str) and (key in WHERE or SHOWN.search(key)):
            add(value, WHERE.get(key, "the form's own words"))
    [add(x, "the banner") for x in _texts(_banner(plan.get("banner"), template))]
    components = {c.get("key"): c for c in plan.get("components") or [] if isinstance(c, dict)}
    for n, page in enumerate(plan.get("pages") or [], 1):
        where = f"page {n}" + (f", {page['Page_Label__c']}" if page.get("Page_Label__c") else "")
        [add(x, where) for x in _texts({k: v for k, v in page.items() if k != "sections"})]
        for section in page.get("sections") or []:
            section = _as_built(section, components.get(section.get("component")) or {})
            [add(x, where) for x in _texts(section)]
    return out


def listed(plan: dict) -> str:
    """Each placeholder with where it shows, as one line's words; "" when the design has none."""
    return "; ".join(f"{words}, in {' and in '.join(places[:3])}{' and more places' if len(places) > 3 else ''}" for words, places in on_form(plan).items())


def before(plan: dict) -> list[str]:
    """The line of the build's own question."""
    said = listed(plan)
    return [f"These stay as placeholders until you tell me: {said}."] if said else []


def after(plan: dict) -> str:
    """The first line once the form is built."""
    said = listed(plan)
    return f"Before you share the form: it still shows a placeholder where your words go: {said}. Tell me what each should say and I change it." if said else ""
