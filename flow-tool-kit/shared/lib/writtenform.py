"""What a plan's rules, template switches and page headers are written as in Salesforce: one copy for the skill that
draws a form (form-design) and the skill that builds it (build-template), so a drawing cannot show another form.

    record_rule   a page, section or payment rule, the JSON of Conditional_Logic__c and Payment_Conditions__c
    field_rule    a field's rule inside a component's JSON (conditionalLogic__r)
    template_settings   the form-type switches the build adds for the template keys a plan leaves out
    page_header   a page's own header fields, a Stacked header's kicker, body, badges and footer included
    stacked       the Stacked page header that fills itself from the page's merge fields
    header_request   whether a review request asks for a page header, a page title or page numbering
    says_label, same_words   whether a statement already opens with its question's words, or repeats another text's

Field names pass through `name`, so the build can resolve them in the org and the drawing can leave them as the plan
writes them. Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

import rulelogic

STAR = "*__"
NO_VALUE = ("TRUE", "FALSE", "BLANK", "NOTBLANK")  # operators the package evaluates with no value


def spoken(markup) -> list[str]:
    """The words a reader hears, in order and lower case: no tags, no punctuation, no spacing. A link inside a sentence is only its own
    words, so "our <a ...>Privacy Policy</a>. Text STOP" and "our Privacy Policy. Text STOP" read the same (issue 705)."""
    text = re.sub(r"</?(?:a|b|i|u|em|strong|span|small|mark)\b[^>]*>", "", str(markup or ""), flags=re.I)
    return re.findall(r"\w+", html.unescape(re.sub(r"<[^>]+>", " ", text)).lower())


def says_label(statement, label) -> bool:
    """Whether the statement opens with the label's words, so a bold title of them above it would say it twice."""
    words = spoken(label)
    return bool(words) and spoken(statement)[:len(words)] == words


def same_words(one, other) -> bool:
    return spoken(one) == spoken(other)


def _as_is(name: str) -> str:
    return name


def rule_type(condition: dict) -> str:
    return (condition.get("type") or "AND").upper()


def rows(condition: dict, name=_as_is) -> list[dict]:
    """A rule's conditions in order: {"field", "operator", "value"}; the operator is == when the plan gives none."""
    return [{"field": name(c["field"]), "operator": c.get("operator", "=="), "value": c.get("value")} for c in condition.get("conditions") or []]


def record_rule(condition: dict, object_name: str, name=_as_is, payment: bool = False) -> dict:
    """A page, section or payment rule, in the shape the package evaluates. LogicError when its logic cannot be read (rulelogic.problem says so before any question)."""
    condition = rulelogic.written(condition, payment)
    return {"objectApiName": object_name,
            "ruleMode": "hideWhen" if condition.get("mode") == "hideWhen" else "showWhen",
            "conditionType": rule_type(condition),
            **({"customLogic": condition["custom"]} if rule_type(condition) == "CUSTOM" and condition.get("custom") else {}),
            "conditions": [{"fieldApiName": c["field"], "operator": c["operator"], "value": c["value"], "position": i + 1, **({"fieldType": given["fieldType"]} if given.get("fieldType") else {})}
                           for i, (c, given) in enumerate(zip(rows(condition, name), condition.get("conditions") or []))]}


def field_rule(condition: dict, qualified_name: str, name=_as_is) -> dict:
    """A field rule inside a component's JSON: the field points at it with conditionalLogic__c and displayType SHOW, so it
    only ever shows the field, whatever the plan's mode."""
    condition = rulelogic.written(condition)
    entry = {"QualifiedApiName": qualified_name, "Label": condition["label"], f"{STAR}conditionType__c": rule_type(condition),
             f"{STAR}conditions__r": [{"QualifiedApiName": f"{qualified_name}_C{i + 1}", f"{STAR}position__c": i + 1,
                                       f"{STAR}fieldName__c": c["field"], f"{STAR}operation__c": c["operator"],
                                       **({f"{STAR}value__c": str(c["value"])} if c["operator"] not in NO_VALUE else {})}
                                      for i, c in enumerate(rows(condition, name))]}
    if rule_type(condition) == "CUSTOM" and condition.get("custom"):
        entry[f"{STAR}customLogic__c"] = condition["custom"]
    return rulelogic.numbered(entry)


def counted_long(plan: dict) -> bool:
    pages = plan.get("pages") or []
    minutes = sum(float(p.get("Estimated_Time__c") or 0) for p in pages)
    return len(pages) >= 3 and (str(plan.get("form_kind") or "").lower() in ("application", "grant") or minutes >= 10)


def review_subtitle(plan: dict) -> str:
    """The line under the review page's title when the plan writes none: never the package's own ("Please review the
    information below."), which nobody saw on the design. It names the form's own submit button."""
    return f"Check your answers below, then choose {(plan.get('template') or {}).get('Submit_Button_Label__c') or 'Submit'}."


def template_settings(plan: dict) -> tuple[dict, list[str]]:
    """The form-type rules' template switches, for keys the plan does not set (form-design normally writes them all).

    Long (form_type "long"): stages mode, Save Progress, the review screen, and the answers PDF when a confirmation email
    is sent. The Save Progress email serves ordinary pages only: a stages template never sends it, and the stages
    'Email me a resume link' button has its own email, so it is never turned on in stages mode."""
    template = plan.get("template") or {}
    long_form = (plan.get("form_type") or "").lower() == "long" or (not plan.get("form_type") and counted_long(plan))
    stages = template.get("Stages_Mode__c", long_form)
    save = template.get("Allow_Save_Progress__c", long_form)
    out = {"Stages_Mode__c": stages, "Allow_Save_Progress__c": save, "Enable_Review_Screen__c": long_form,
           "Send_Save_Progress_Email__c": bool(save) and not stages,
           "Attach_PDF_Confirmation__c": long_form and bool((plan.get("emails") or {}).get("confirmation"))}
    notes = []
    if stages and template.get("Send_Save_Progress_Email__c"):
        notes.append("Send_Save_Progress_Email__c was on in stages mode, where the package never sends it; it is built off. "
                     "The stages 'Email me a resume link' button sends Email_Template_Name_Resume_Form__c instead.")
    settings = {k: v for k, v in out.items() if k not in template}
    if template.get("Review_Page_Subtitle__c") is None:
        settings["Review_Page_Subtitle__c"] = review_subtitle(plan)
    if stages:
        settings["Send_Save_Progress_Email__c"] = False
    return settings, notes


# A page header's parts as the plan writes them (page["header"]) and the Form Template Page fields the build writes them to
HEADER_FIELDS = {"title": "Header_Title__c", "subtitle": "Header_Subtitle__c", "icon": "Header_Icon_Name__c", "style": "Header_Style__c",
                 "kicker": "Header_Kicker__c", "lead": "Header_Lead__c", "tags": "Header_Tags__c", "tags_position": "Header_Tags_Position__c",
                 "footer": "Header_Footer__c"}
STACKED = "hero"  # Header_Style__c's value for the package's Stacked header (label "Stacked")
TAG_POSITIONS = ("belowLead", "aboveEyebrow", "aboveKicker", "aboveTitle")
# The page's own merge fields (flowFormHelper.buildMergeContext): packaged fields keep their namespace, and Number and Count
# are the page's place among the visible pages
PAGE_LABEL, PAGE_DESCRIPTION = "{{$Page.FlowToolKit__Page_Label__c}}", "{{$Page.FlowToolKit__Description__c}}"
PAGE_TIME = "{{$Page.FlowToolKit__Estimated_Time__c}} min"
PAGE_OF = "Page {{$Page.Number}} of {{$Page.Count}}"
NUMBERED_FROM = 3  # Page n of m only on a form of three or more pages, and only as a Stacked header's kicker
# The template header and footer read page fields only from the Flow Tool Kit release that gives them page context. Until
# then a plan whose banner carries the page's title (page_headings pattern "banner") is built with a Stacked header on each
# page instead, and the build says so (fallback)
PAGE_CONTEXT_IN_TEMPLATE_HEADER = False


def stacked(page: dict, count: int, stages: bool = False) -> dict:
    """The Stacked page header (Header_Style__c hero) that fills itself in: the page's label as its title, Page n of m as its
    kicker on a form of three or more pages, the page's description as its body when it has one, and in stages mode the
    page's minutes as a badge. Plan keys (page["header"]). A page whose banner carries its title keeps the line of the first
    section folded under it as its own (page["subtitle"], form-design normalize, issue 514): the Stacked header put in the
    banner's place shows it as its subtitle, so the build never loses it."""
    out = {"style": STACKED, "title": PAGE_LABEL}
    if str(page.get("subtitle") or "").strip():
        out["subtitle"] = str(page["subtitle"]).strip()
    if count >= NUMBERED_FROM:
        out["kicker"] = PAGE_OF
    if str(page.get("Description__c") or "").strip():
        out["lead"] = PAGE_DESCRIPTION
    if stages and page.get("Estimated_Time__c"):
        out["tags"] = PAGE_TIME
    return out


def page_header(page: dict, plan: dict | None = None) -> dict:
    """A page's own header, as Form Template Page fields; {} when it has none. With the plan (the build), a page whose header
    the plan puts in the banner gets the Stacked header while the template header cannot read the page (fallback)."""
    head = page.get("header") or {}
    if not head and plan is not None and fallback(plan):
        head = stacked(page, len(plan.get("pages") or []), bool((plan.get("template") or {}).get("Stages_Mode__c")))
    if not head:
        return {}
    out = {field: head.get(key) for key, field in HEADER_FIELDS.items()}
    tags = out["Header_Tags__c"]
    if isinstance(tags, (list, tuple)):
        out["Header_Tags__c"] = "; ".join(str(t) for t in tags if str(t).strip()) or None
    if out["Header_Style__c"] != STACKED:  # the package draws a kicker and a body only in the Stacked header
        out["Header_Kicker__c"] = out["Header_Lead__c"] = out["Header_Tags_Position__c"] = None
    out["Show_Header__c"] = True if head.get("title") else None
    return {k: v for k, v in out.items() if v is not None and v != ""}


def pattern(plan: dict) -> str | None:
    """Where a multi-page form outside stages mode names its page (form-type rules, Page headings): "banner" (the Compact
    banner's subtitle is the page's title, no page headers) or "page" (a Stacked header on each page)."""
    return ((plan.get("page_headings") or {}).get("pattern")) or None


def fallback(plan: dict) -> bool:
    """The build writes the Stacked header on each page in place of the banner's page title: the plan chose the banner, and
    the template header cannot read the page yet."""
    return pattern(plan) == "banner" and not PAGE_CONTEXT_IN_TEMPLATE_HEADER


FALLBACK_NOTE = ("Page titles: the design shows each page's title as the banner's subtitle, but the template header cannot read the "
                 "page until a later Flow Tool Kit release, so the build gives each page a Stacked page header with its title instead.")

# Plain review requests that ask for a page's own heading ("switch out the header", "add a page title and numbering here")
_ASKS = ("header", "heading", "page title", "title on each page", "title on every page", "page number", "numbering",
         "page n of m", "page 1 of", "which page", "where they are")


def header_request(text: str) -> bool:
    """Whether a review request asks for a page header, a page title or page numbering. Such a request is answered with the
    Stacked page header filled by merge fields (stacked), never a title typed into one page or a "Page n of m" title."""
    said = " ".join(str(text or "").lower().split())
    return any(ask in said for ask in _ASKS) and "banner" not in said  # a banner request changes the template header
