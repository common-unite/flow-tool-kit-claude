"""The merge fields and the contrast of an organization's Lightning Email Templates. The letterhead itself is the shared lib's
emaillook.py, the one form-design draws on the review canvas, so what the person reviewed is what is deployed.

Merge fields are written {{Field__c}} in plan.json. In the template they become Lightning merges:
    {{Field__c}}              -> {{{FlowToolKit__Form_Submission__c.Field__c}}}   (a Form Submission field, direct only)
    {{Name}}                  -> {{{FlowToolKit__Form_Submission__c.Name}}}       (the submission number)
    {{Recipient.FirstName}}   -> {{{Recipient.FirstName}}}                        (the Contact or Lead the email renders against)
A relationship ({{Form_Template__r.Name}}) is refused: a Lightning template cannot follow one, and the render fails.
"""
from __future__ import annotations

import html as _html
import re

from emaillook import DEFAULT_STYLE, html, inner_body  # noqa: F401  the shared lib (on the path through emailbuild): the one letterhead

SUBMISSION = "FlowToolKit__Form_Submission__c"
RESUME_LINK_FIELD = "FlowToolKit__Internal_Resume_Link__c"
RESUME_LINK = "{{" + RESUME_LINK_FIELD + "}}"
MERGE = re.compile(r"\{\{\s*([A-Za-z][A-Za-z0-9_.]*)\s*\}\}")
GLOBAL_PREFIXES = ("Recipient.", "Organization.", "Sender.")


class MergeError(ValueError):
    pass


def merges(text: str) -> list:
    """Every merge name in the text, in order, as written ({{X}} -> X)."""
    return [m.group(1) for m in MERGE.finditer(text or "")]


def lightning_token(name: str) -> str:
    if name.startswith(GLOBAL_PREFIXES):
        return "{{{" + name + "}}}"
    if "." in name:
        raise MergeError(f"{{{{{name}}}}} follows a relationship; a Lightning template can merge only direct Form Submission "
                         "fields (copy the value onto the submission, or write the words into the email)")
    return "{{{" + SUBMISSION + "." + name + "}}}"


def merge_lightning(text: str) -> str:
    """{{Field__c}} -> {{{FlowToolKit__Form_Submission__c.Field__c}}}, for the template that is deployed."""
    return MERGE.sub(lambda m: lightning_token(m.group(1)), text or "")


def label_for(name: str) -> str:
    words = re.sub(r"^FlowToolKit__|__c$", "", name.split(".")[-1]).replace("_", " ")
    return words.strip() or name


def merge_sample(text: str, sample: dict) -> str:
    """{{Field__c}} -> its sample value, for the preview; an unknown field shows as [Field label]."""
    def value(m):
        name = m.group(1)
        if name in (sample or {}):
            return _html.escape(str(sample[name])).replace("\n", "<br/>")  # an answer shown one choice on each line
        return f"[{_html.escape(label_for(name))}]"
    return MERGE.sub(value, text or "")


# ---- contrast (WCAG 2): white text sits on the brand bar, the button and the footer ----

def _channel(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", h):
        raise ValueError(f"not a #rrggbb color: {hex_color!r}")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
