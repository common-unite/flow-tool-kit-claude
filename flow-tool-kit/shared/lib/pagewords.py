"""The words a Form Template shows around a page's sections: one copy for the drawing and the check of the built form.

As the package draws them, in the same components on a Lightning page, in a Flow and on a site:

    Page_Title__c, Details__c    under the page heading, above the sections (formTemplatePage.html)
    Page_Footer__c               under the sections
    Description__c               on the stages overview's cards only, never on a page
    the footer                   the component FormQualifiedApiName_Footer__c names, under every page and the review screen,
                                 never on the stages overview (formTemplate.html). With none named the form has no footer,
                                 and Template_Footer_Text__c is printed in the PDF only

The packaged footer, Form_Footer_Demo, draws a line and Template_Footer_Text__c. The line is a divider section, 2px, in the
saved `--ftk-divider-rule-color`, else the saved `--ftk-color-border-muted`, else the Form Theme's border color (header.js
dividerBorderColor). The packaged Form Default yields to the saved styles; any other theme comes before them. The form's
primary color is never read. Neither the footer's words nor a page's follow the form's Text size: they are 13px, or the
saved `--ftk-font-size`, except where the words carry a size of their own. Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

import headings

N = "FlowToolKit__"
ABOVE, BELOW = ("Page_Title__c", "Details__c"), ("Page_Footer__c",)
FOOTER_FORM, FOOTER_TEXT = "FormQualifiedApiName_Footer__c", "Template_Footer_Text__c"
PACKAGED_FOOTER = N + "Form_Footer_Demo"
RULE_TOKENS = ("--ftk-divider-rule-color", "--ftk-color-border-muted")
RULE_DEFAULT = "#c9c7c5"  # the SLDS border color, when neither the form nor its theme has one
SIZE = 13.0


def value(record: dict, key: str) -> str:
    return str(record.get(key) or record.get(N + key) or "")


def plain(markup) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(markup or ""))).split())


def around(page: dict, keys: tuple) -> list[tuple[str, str]]:
    """(field, markup) for each of a page's texts the form shows, in order; one with no words is left out."""
    return [(k, value(page, k)) for k in keys if plain(value(page, k))]


def line(plan: dict, tokens: dict) -> dict:
    """The color of a divider's line, the footer's and a section's own, and whose it is: {"color", "source"}. source: "design"
    (a style the form saves), "theme" (its Form Theme's border color), "host" (neither has one, so the page it sits on
    gives it) or "unknown" (a theme the plan names and does not hold: no color is given)."""
    worn, mine = headings.theme(plan), next((str(tokens[t]) for t in RULE_TOKENS if tokens.get(t)), None)
    if worn["own"] and not worn["held"]:
        return {"color": None, "source": "unknown"}
    theirs = worn.get("borderColor__c") if worn["held"] else headings.THEME_RULE  # the packaged default's, when nobody read another
    if mine and not (worn["own"] and theirs):
        return {"color": mine, "source": "design"}
    return {"color": theirs, "source": "theme"} if theirs else {"color": RULE_DEFAULT, "source": "host"}


def footer(plan: dict, tokens: dict) -> dict | None:
    """The packaged footer under every page: its text and its line. None when the form names no footer, or another one."""
    template = plan.get("template") or {}
    if value(template, FOOTER_FORM) != PACKAGED_FOOTER:
        return None
    return {"text": value(template, FOOTER_TEXT), **line(plan, tokens)}


def line_note(plan: dict, tokens: dict) -> str | None:
    """A line's color the design did not choose, or that nobody can know here."""
    foot = footer(plan, tokens)
    ruled = any(s.get("Field_Set_Show_Divider__c") for page in plan.get("pages") or [] for s in page.get("sections") or [])
    if not (foot or ruled):
        return None
    drawn, worn = line(plan, tokens), headings.theme(plan)
    what = "the line above the footer" + (", and of a section's own divider," if ruled else "") if foot else "the line of a section's own divider"
    theme, instead = f"the form's theme ({worn['name'].removeprefix(N)})", "a divider color in your org's style defaults would show instead"
    if drawn["source"] == "unknown":
        return f"The color of {what} depends on {theme}, which this design does not hold, so it is not known here."
    if drawn["source"] == "host":
        return (f"The color of {what} is the border color of the page the form sits on: neither this design nor {theme} has one. "
                f"It is drawn here in {drawn['color']}, what the package falls back to; a site shows its own border color, and {instead}.")
    if drawn["source"] == "theme":  # nothing comes before a theme's own color; the packaged default's yields
        return (f"The color of {what} is {drawn['color']}, which comes from {theme}. This design did not choose it"
                + ("." if worn["own"] else f", and {instead}."))
    return None


def footer_note(plan: dict) -> str | None:
    """A footer nobody can draw, or footer words no page shows."""
    template = plan.get("template") or {}
    named, words = value(template, FOOTER_FORM), plain(value(template, FOOTER_TEXT))
    if named:
        return None if named == PACKAGED_FOOTER else f"The form ends every page with its own footer component ({named}), which is not drawn here."
    return f"Footer text, kept on the template and not shown on the form (it is printed in the PDF only): {words}" if words else None


def bar_note(plan: dict) -> str | None:
    """The bar beside an instruction is the host page's brand (flowFormRichText.css .highlight-rule), which no design knows."""
    if not any(s.get("rich_text") and s.get("rich_text_variant") == "highlight" for page in plan.get("pages") or [] for s in page.get("sections") or []):
        return None
    return ("The bar beside an instruction is drawn in Salesforce's blue. The form takes it from the brand color of the page it sits on, so a site with a "
            "brand of its own can show another.")


def notes(plan: dict, tokens: dict) -> list[str]:
    """What the canvas says once, above the first page, because the form shows something the design does not decide."""
    return [note for note in (line_note(plan, tokens), footer_note(plan), bar_note(plan)) if note]


def scale(tokens: dict) -> float:
    """The size of the words a page or the footer holds, against the kit's 13px."""
    return round((headings._px(tokens.get("--ftk-font-size")) or SIZE) / SIZE, 4)
