"""The merge fields of the organization's Lightning Email Templates, drawn on the canvas before anything is built. The letterhead itself is
the shared lib's emaillook.py, the one build-email-templates puts in the org.

An email in plan.json (emails.confirmation, emails.saved, emails.resume):

    {"name": "Volunteer_Confirmation", "subject": "We received your application, {{FlowToolKit__Contact1_First_Name__c}}",
     "heading": "Thank you for applying", "body": ["<p>...</p>", ...], "button": {"label": "Visit our site", "url": "https://..."}}

Merge fields are written {{Field__c}}. In the template they become Lightning merges on the Form Submission
({{{FlowToolKit__Form_Submission__c.Field__c}}}); on the canvas they show the plan's sample values. Lightning templates
cannot follow a relationship (Form_Template__r.Name), so the copy uses direct Form Submission fields only.
"""
from __future__ import annotations

import html as _html
import re

from . import built  # noqa: F401  puts the plugin's shared lib on the path
from emaillook import DEFAULT_STYLE, html, inner_body, organization  # noqa: E402,F401  the one letterhead

OBJ = "FlowToolKit__Form_Submission__c"
RESUME_LINK = "{{FlowToolKit__Internal_Resume_Link__c}}"
MERGE = re.compile(r"\{\{(\w+__c)\}\}")


def merge_lightning(text: str) -> str:
    """{{Field__c}} -> {{{FlowToolKit__Form_Submission__c.Field__c}}}, for the template that is deployed."""
    return MERGE.sub(lambda m: "{{{" + OBJ + "." + m.group(1) + "}}}", text)


def merge_sample(text: str, sample: dict) -> str:
    """{{Field__c}} -> its sample value, for the canvas; an unknown field shows as [Field label]."""
    def value(m):
        name = m.group(1)
        if name in sample:
            return _html.escape(str(sample[name]))
        words = re.sub(r"^FlowToolKit__|__c$", "", name).replace("_", " ")
        return f"[{words}]"
    return MERGE.sub(value, text)


# A page, section or template merge field as a page header, a page section or the template header writes it
# ({{$Page.FlowToolKit__Page_Label__c}}, {{$Page.Number}}, {{$Template.Name}}; flowFormHelper.buildMergeContext), and the
# template header's own unprefixed template fields ({{Name}})
CONTEXT_MERGE = re.compile(r"\{\{\s*\$(Page|Section|Template)\.(\w+)\s*\}\}")
TEMPLATE_MERGE = re.compile(r"\{\{\s*(Name|\w+__c)\s*\}\}")


def context_sample(text: str, page: dict | None = None, template: dict | None = None, number: int | None = None,
                   count: int | None = None, section: dict | None = None, template_header: bool = False) -> str:
    """The merge_sample pattern for $Page, $Section and $Template merge fields: each shows the plan's own value for this page,
    section or template (a packaged field by its name without the namespace), Number and Count the page's place, and an
    unknown field [Field label]. template_header: the template header's own unprefixed template fields ({{Name}}) too. For the
    canvas only: the build writes the merge fields as they are."""
    records = {"Page": page or {}, "Section": section or {}, "Template": template or {}}

    def value(m):
        scope, name = m.group(1), m.group(2)
        if scope == "Page" and name in ("Number", "Count"):
            got = number if name == "Number" else count
            return str(got) if got else ""  # blank where the package leaves it blank (review, payment, the overview)
        record, bare = records[scope], re.sub(r"^FlowToolKit__", "", name)
        found = record.get(name, record.get(bare))
        if found not in (None, "") and not isinstance(found, (dict, list)):
            return _html.unescape(re.sub(r"<[^>]+>", " ", str(found))).strip()
        return f"[{re.sub(r'__c$', '', bare).replace('_', ' ')}]"
    out = CONTEXT_MERGE.sub(value, str(text or ""))
    if not template_header:
        return out
    return TEMPLATE_MERGE.sub(lambda m: str((template or {}).get(m.group(1)) or f"[{m.group(1).removesuffix('__c').replace('_', ' ')}]"), out)


# An email has no Form Theme: with no brand asked, build-email-templates builds it in the letterhead's own default
DEFAULT_BRAND = DEFAULT_STYLE["brand"]
