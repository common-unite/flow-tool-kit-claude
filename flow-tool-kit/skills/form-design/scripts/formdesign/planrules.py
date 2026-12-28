"""The form-type rules, counted times, and the one place they are written into plan.json.

plan.json is the source of truth: a person (or Claude in chat) writes the design, and `normalize` fills in what the
rules decide so nobody types it by hand: each page's Estimated_Time__c counted from its questions, the form-type row's
template switches, the banner's layout and placement, the forward button label, section spacing, the Style Editor
tokens, rich text scaled to the form's Text size, a closed message when the plan has none, and the five parts of an
address row on a standard address field (MailingAddress and the like), without which the package draws no address, and a
long answer's taller box. It is idempotent: a second run changes nothing.

With the original look (`is_original`) the source's text is kept word for word: the banner's time ("About 20 minutes")
stays as the source prints it, and the counted page minutes are scaled so they add up to that stated total.

A value the user chose on purpose is listed in plan["keep"] (a Form Template field API name, "banner.layout",
"banner.placement", "Estimated_Time__c" or "Button_Label__c") and is never changed.
"""
from __future__ import annotations

import functools
import html
import importlib.util
import json
import pathlib
import re
import sys

from . import conditions, controller, requiredness, tokens

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import addressparts  # noqa: E402  the address rule, one copy for every skill
import apiname  # noqa: E402  the one rule for a name Salesforce takes
import rulelogic  # noqa: E402  how a rule's conditions are joined, read and written one way (issue 830)
import checked  # noqa: E402  the questions a row asks, one copy for the drawing, the check and the build
import conversionwords  # noqa: E402  what submissions create, in the build question's own words
import sectiontitles  # noqa: E402  a section's number written once, one copy for the read and the design
import headings  # noqa: E402  how the package draws a heading, one copy for the drawing and the build
import chatcreates  # noqa: E402  what a new field cannot be
import reusedcomponent  # noqa: E402  a reused component's questions as the plan holds them
import writtenform  # noqa: E402  a page header as the build writes it, one copy for the drawing and the build
from originallook import fidelity, has_source_form, is_original  # noqa: E402,F401  the original-look test, shared with build-template
import brandlook  # noqa: E402  whose look a form has, one copy for the drawing and the build
import patterns  # noqa: E402  the common sections, with where each part goes on its record (issue 719)
import otherparty  # noqa: E402  whose answer a question asks for (issue 666)
import sourcequestions  # noqa: E402
import cardstop  # noqa: E402,F401  the build's own stop, which the draw's check says first
import carddetails  # noqa: E402  a card's or a bank account's own detail, and what a payment page asks besides (issue 743)
import paymentstep  # noqa: E402  the payment step, one rule for the canvas, this check and the build (issue 626)
import repeating  # noqa: E402  what a row section does where the plan says nothing
import buildlist  # noqa: E402  the record's name and the title a visitor reads

LONG_KINDS = ("application", "grant")
FORM_KINDS = ("survey", "application", "grant", "registration", "intake", "release", "request", "feedback", "other")
PAGE_MARGIN_TOP = "slds-m-top_xx-large"   # 48px outside the frame plus its own 20px: frames sit 68px apart
FIRST_MARGIN_TOP = "slds-m-top_none"     # the first section of a page sits right under the banner or page header
PAGE_MARGIN_BOTTOM = "slds-m-bottom_none"  # a bottom margin lands inside a framed section, under its last field
# The brand is the packaged Form Default theme's, which a form with no brand of its own shows (issue 664)
DEFAULT_STYLE = {"brand": headings.THEME_BRAND, "heading_color": "#032d60", "accent": "#fe9339", "background": "#f3f3f3",
                 "font": "Arial", "font_css": "Arial, Helvetica, sans-serif", "heading_font_css": "Arial, Helvetica, sans-serif",
                 "Corner radius": "8px"}
FONT_SIZE = re.compile(r"font-size:\s*(\d+(?:\.\d+)?)px")


# A label that opens with one of these is a sentence or a question of its own. Boxes that share no more than that are not the choices of one question: "Did you harvest ...?" and
# "Did you eat ...?" were drawn as one question called "Did" (issue 753)
OPENS_A_SENTENCE = frozenset("did do does is are was were am has have had can could will would should shall may might must who whom whose what when where which why how i we my our you your he she they "
                             "his her their it its the a an this that these those any all each in on at for to of from with by if no not yes please".split())


def own_question(label) -> bool:
    """Whether a check box's words are a whole question or sentence, never one choice under words it shares with the box beside it."""
    words = str(label or "").strip()
    return words.endswith("?") or re.sub(r"[^a-z']", "", (words.lower().split() or [""])[0]).split("'")[0] in OPENS_A_SENTENCE


# ---------------------------------------------------------------- reading the plan
def pages(plan: dict) -> list:
    return plan.get("pages") or []


def kind(plan: dict) -> str:
    return (plan.get("form_kind") or "other").lower()


INHERITED = ("brand", "font", "heading_font")  # the org's Form Style defaults a form shows without saving them


def inherited(plan: dict) -> dict:
    """style.inherited: the org's Form Style defaults (org-catalog's `look`) the form inherits. Drawn when the plan sets none
    of its own; build-template never saves them (brandstyles.plan_tokens), so the form keeps following the org's defaults."""
    given = (plan.get("style") or {}).get("inherited")
    return {k: v for k, v in given.items() if k in INHERITED and v} if isinstance(given, dict) else {}


def style(plan: dict) -> dict:
    """The plan's style with defaults: a plan from a brief with no brand kit still draws in a neutral palette, or in the org's
    own defaults when the plan inherits them."""
    given = {**inherited(plan), **{k: v for k, v in brandlook.given(plan).items() if k != "inherited"}}
    s = {**DEFAULT_STYLE, "brand": brandlook.color(plan) or brandlook.worn_brand(plan), **{k: v for k, v in given.items() if k != "brand" or v}}
    if given.get("font") and not given.get("font_css"):
        s["font_css"] = f"'{s['font']}', Arial, sans-serif"
    if given.get("heading_font") and not given.get("heading_font_css"):
        s["heading_font_css"] = f"'{s['heading_font']}', Georgia, serif"
    s["form_style"] = {**tokens.DEFAULT_FORM_STYLE, **(s.get("form_style") or {})}
    s.setdefault("advanced", {"font-family-heading": s["heading_font_css"]})
    kit = {k.removeprefix("--ftk-"): v for k, v in brand_kit_tokens(plan).items() if k != "--ftk-header-title-color"}
    s["advanced"] = {**band_heading(plan), **kit, **s["advanced"]}  # drawn and saved; the title color is on each header
    return s


def section_brand(plan: dict) -> str:
    """The brand color the plan's style gives, or inherits from the org: it colors the section frames and titles too. "" for
    none, and then those are the Form Theme's own colors (headings.py), as on the form."""
    return str(brandlook.given(plan).get("brand") or inherited(plan).get("brand") or "")


def brand_asked(plan: dict) -> bool:
    """Whether the form's brand color is anybody's choice: the plan's, or one the org's Form Style defaults hold."""
    return bool(section_brand(plan) or brandlook.color(plan))


def brand_kit_tokens(plan: dict) -> dict:
    """A brand kit's own heading color, button corners and heading weight (brandkit.py plan-style sets style.brand_kit), the
    values build-template puts on the form (brandstyles.plan_tokens). Only what the kit sets, never DEFAULT_STYLE's, and a
    value set in the review (advanced) wins. A section band keeps its own title color."""
    given = plan.get("style") or {}
    if not given.get("brand_kit"):
        return {}
    in_review = {"--ftk-" + k.removeprefix("--ftk-").lstrip("-") for k in given.get("advanced") or {}}
    kit = {"--ftk-header-title-color": given.get("heading_color"), "--ftk-button-radius": given.get("button_radius"),
           "--ftk-font-weight-heading": given.get("heading_weight")}
    if section_band(plan):
        kit.pop("--ftk-header-title-color")
    return {k: str(v) for k, v in kit.items() if v and k not in in_review}


def band_heading(plan: dict) -> dict:
    """The source's own section headings, as the Style Editor's heading tokens (Advanced, Headings): square corners unless
    the source rounds them (style.section_band.radius, default 0px), and capitals and letter spacing when the source prints
    its headings that way (uppercase, letter_spacing). Only for a section band under the original look; Flow Tool Kit's
    Header corners otherwise fall back to the form's Corner radius, which rounds a band the paper draws square."""
    band = (plan.get("style") or {}).get("section_band")
    if not band or fidelity(plan) not in BANDED:
        return {}
    band = band if isinstance(band, dict) else {}
    out = {"header-radius": str(band.get("radius") or "0px")}
    if band.get("font_size"):
        # The heading size stays the theme's and Form Styles' (Classic: 1.25rem times the Text size) unless the source
        # prints its headings at another size
        out["font-size-heading"] = str(band["font_size"])
    if band.get("uppercase"):
        out["heading-text-transform"] = "uppercase"
    if band.get("letter_spacing"):
        out["heading-letter-spacing"] = str(band["letter_spacing"])
    return out


def text_scale(plan: dict) -> float:
    return tokens.percent(style(plan)["form_style"].get("Text size", "100%"))


def radius_px(plan: dict) -> int:
    return int(float(str(style(plan).get("Corner radius", "8px")).rstrip("px") or 8))


def kept(plan: dict, key: str) -> bool:
    return key in (plan.get("keep") or [])


def is_built(plan: dict) -> bool:
    """The form is in an org already, so a run changes on it what was asked and what that forces, and nothing else (issue 694)."""
    return bool((plan.get("build") or {}).get("template_id"))


def may_add(plan: dict, name: str) -> bool:
    """The one switch every adder asks (formdesign/original.py): the original look adds nothing the person did not ask for."""
    from . import original  # here: original.py is read after this module
    return original.may_add(plan, name)


def load_ir(plan: dict, base: pathlib.Path | None):
    """The source's ir.json (form-migrate) when the plan names one and it is there; None for a brief or a missing file."""
    path = (plan.get("source") or {}).get("ir")
    if not path or base is None:
        return None
    file = (base / path) if not pathlib.Path(path).is_absolute() else pathlib.Path(path)
    return json.loads(file.read_text()) if file.exists() else None


# ---------------------------------------------------------------- address source ids
# A source's own name for an address part, alone or after words that only say which address ("Mailing City", "Home ZIP"):
# "License State" or "Birth Country" is a question of its own
PART_LABEL = (r"(?:(?:your|the|mailing|home|physical|street|billing|shipping|residential|permanent|current|work|business|school|organization|"
              r"address)\W+)*(?:%s)\W*")
PART_LABELS = tuple((part, re.compile(PART_LABEL % names, re.I)) for part, names in (
    ("City", "city|town|city/town|city or town"), ("State", "state|province|state/province|state or province"),
    ("PostalCode", "zip|zip ?code|postal ?code|postcode|zip/postal code|zip or postal code"), ("Country", "country")))


def unplaced_after(plan: dict, ir: dict | None) -> dict:
    """Per source id, the source questions right after it, up to the first one the plan places or drops: where the rest of
    an address is (a source often puts an address's street and its city, state and ZIP line in different groups)."""
    if not ir:
        return {}
    placed = {f.get("source_id") for _, _, f in conditions.iter_fields(plan)} | {d.get("source_id") for d in plan.get("dropped") or []}
    placed |= {c.get("source_id") for _, _, f in conditions.iter_fields(plan) for c in (f.get("repeater") or {}).get("columns") or []}
    fields, out = ir.get("fields") or [], {}
    for i, first in enumerate(fields):
        run = []
        for field in fields[i + 1:]:
            if field.get("id") in placed:
                break
            run.append(field)
        out[first.get("id")] = run
    return out


def address_sources(fields: list, following: dict) -> list[str]:
    """An address is one component, so a plan places the source's Street (or Address) question on it and its City, State
    and ZIP questions are its parts. Each part without a source id takes the source question that follows the address's own
    in the source, when that question's label names the part. A follower that names no part ends the address, so a second
    address's questions are never taken. Returns one line per id written."""
    lines = []
    for kind, run in addressparts.groups(fields):
        ids = [f["source_id"] for f in run if f.get("source_id")]
        if kind != "address" or not ids:
            continue
        for source in following.get(ids[-1]) or []:
            part = next((name for name, label in PART_LABELS if label.fullmatch((source.get("label") or "").strip())), None)
            target = next((f for f in run if addressparts.plan_variant(f) == part and not f.get("source_id")), None)
            if target is None:
                break
            target["source_id"] = source["id"]
            lines.append(f"{target.get('field')}: source_id {source['id']} ({source.get('label')!r}, this address's {part})")
    return lines


# ---------------------------------------------------------------- counted time
def words(markup: str | None) -> int:
    return len(html.unescape(re.sub(r"<[^>]+>", " ", markup or "")).split())


def is_address_part(field: dict) -> bool:
    """An Address component is one row (variant Address) plus its bound parts, which draw and count as nothing."""
    return field.get("control") == "Address" and field.get("variant") != "Address"


def field_seconds(field: dict, in_matrix: bool = False) -> float:
    """A matrix row about 5 seconds, a checkbox 3, a picklist 6, short text or a number about 11, long text 55."""
    c, v = field.get("control"), field.get("variant")
    if in_matrix:
        return 5
    if c == "Address":
        return 25 if v == "Address" else 0
    if c == "Checkbox":
        return 3 + (words(field.get("attestation_text") or field.get("help")) / 4 if v == "attestation" else 0)
    if c == "Picklist":
        return 6
    if c == "MultiPicklist":
        return 8
    if c == "TextArea":
        return 55
    if c in ("FileUpload", "ImageUpload"):
        return 30
    if c == "SignaturePad":
        return 15
    if c == "Repeater":
        return 2 * 11 * len((field.get("repeater") or {}).get("columns") or [])
    return 11


def section_seconds(section: dict) -> float:
    matrix = section.get("inner_type") == "likertSection"
    own = section.get("condition")
    # A follow-up a field's own rule reveals ("Please specify") is rarely shown, so it is not counted
    seconds = sum(field_seconds(f, matrix) for f in section.get("fields") or [] if not (f.get("condition") and f.get("condition") != own))
    return seconds + words(section.get("rich_text")) / 4  # reading at about 240 words a minute


def branch_seconds(sections: list) -> float:
    """One path through these sections: unconditional ones add up; sections shown by different answers to one question
    are alternatives, so only the longest answer's set counts."""
    base, branches = 15.0, {}  # about 15 seconds a page to read its header and move on
    for section in sections:
        seconds = section_seconds(section)
        alt = conditions.alternatives(section.get("condition"))
        if not alt:
            base += seconds
            continue
        controller, values = alt
        for value in values:
            branches.setdefault(controller, {}).setdefault(value, 0)
            branches[controller][value] += seconds
    return base + sum(max(v.values()) for v in branches.values())


def page_minutes(page: dict) -> int:
    return max(1, round(branch_seconds(page.get("sections") or []) / 60))


def form_seconds(plan: dict) -> float:
    sections = [s for p in pages(plan) for s in p.get("sections") or []]
    return branch_seconds(sections) + 15 * (len(pages(plan)) - 1)


TIME = re.compile(r"(?:about |around )?\d+(?:\s*(?:to|-)\s*\d+)?\s*(?:minutes|mins|min)\b", re.I)


def banner_texts(plan: dict) -> list[str]:
    """The banner's subtitle and tags as the build writes them (tags joined with "; ")."""
    banner = (plan.get("template") or {}).get("banner") or {}
    tags = banner.get("tags")
    return [str(banner.get("subtitle") or ""), tags if isinstance(tags, str) else "; ".join(tags or [])]


def stated_minutes(plan: dict) -> int | None:
    """The total time the source states in its banner, with the original look only: "About 20 minutes" is 20, and a range
    ("10 to 15 minutes") counts as its larger number, so the pages never promise a quicker form than the source does."""
    if not is_original(plan):
        return None
    for text in banner_texts(plan):
        found = TIME.search(text)
        if found:
            return int(re.findall(r"\d+", found.group(0))[-1])
    return None


def scaled_minutes(counted: list[int], total: int) -> list[int]:
    """The counted page minutes scaled to add up to `total` (largest remainder), each page at least 1 minute. With fewer
    minutes than pages, every page gets 1, so the pages add up to more than the total."""
    if not counted:
        return []
    if total <= len(counted):
        return [1] * len(counted)
    weight = sum(counted)
    shares = [c * total / weight for c in counted]
    out = [max(1, int(share)) for share in shares]
    spare = total - sum(out)
    by_remainder = sorted(range(len(out)), key=lambda i: (-(shares[i] - int(shares[i])), i))
    for i in by_remainder[:max(spare, 0)]:
        out[i] += 1
    while spare < 0:  # a page raised to its 1 minute took a minute the others must give back: the most over its share gives
        i = max((i for i in range(len(out)) if out[i] > 1), key=lambda i: (out[i] - shares[i], -i))
        out[i] -= 1
        spare += 1
    return out


def page_times(plan: dict) -> list[int]:
    """Each page's Estimated_Time__c as normalize writes it: counted from its questions, scaled to the source's stated total
    with the original look, or the stored values when the plan keeps them. A form that is built keeps what each page says, whatever
    else changes on it (issue 694: 4 minutes went to 3 with no word); a page that says none is counted."""
    if kept(plan, "Estimated_Time__c") or is_built(plan):
        return [int(p["Estimated_Time__c"]) if isinstance(p.get("Estimated_Time__c"), (int, float)) else page_minutes(p) for p in pages(plan)]
    counted = [page_minutes(p) for p in pages(plan)]
    total = stated_minutes(plan)
    return scaled_minutes(counted, total) if total else counted


def form_minutes(plan: dict) -> int:
    """The pages' Estimated_Time__c added up, as the form-type rules (and build-template) count "long"."""
    return sum(page_times(plan))


def minutes_range(seconds: float) -> str:
    m = seconds / 60
    if m < 2:
        return "1 to 2 minutes"
    if m < 10:
        return f"{int(m)} to {int(m) + 2} minutes"
    lo = 5 * int(m // 5)
    return f"{lo} to {lo + 5} minutes"


def with_time(text: str | None, plan: dict) -> str:
    """'10 minutes' or 'about 40 minutes' in a banner subtitle or tag becomes the counted range. Optimised plans only:
    normalize never runs it with the original look, where the source's own time stays word for word."""
    return TIME.sub(lambda _: minutes_range(form_seconds(plan)), text or "")


# ---------------------------------------------------------------- the form-type rules
def form_row(plan: dict) -> int:
    """The row of the form-type rules table (../../shared/standards/form-type-rules.md) this form follows.

    1 survey, one page; 2 survey, two or more pages; 3 simple single page; 4 two pages; 5 three or more pages, not long;
    6 long: an application or grant with three or more pages, or any form with three or more pages and about 10 minutes
    or more. plan["stages"] (true or false) is the user's own choice and wins."""
    n = len(pages(plan))
    stages = plan.get("stages")
    if stages is True:
        return 6
    long_form = n >= 3 and (kind(plan) in LONG_KINDS or form_minutes(plan) >= 10)
    if long_form and stages is not False:
        return 6
    if kind(plan) == "survey":
        return 1 if n == 1 else 2
    return 3 if n == 1 else 4 if n == 2 else 5


def source_questions(ir: dict | None) -> list:
    """The source's questions a respondent sees: shown, not hidden, with a label. The one count of them the drawing and the
    reply use."""
    return sourcequestions.of(ir)


def facts(plan: dict, ir: dict | None) -> str:
    """What the reply may say about the form, counted from plan.json as it is now: its pages, the source's questions, the
    plan's (placed, dropped, added, new fields) and whether Save Progress is on. A count or a setting said from memory
    was wrong in a rehearsal twice; this line is the one to say."""
    placed = [f for _, _, f in conditions.iter_fields(plan)]
    template = plan.get("template") or {}
    parts = [f"{len(pages(plan))} page(s)"]
    asked, brief = source_questions(ir), str((plan.get("source") or {}).get("platform") or "").lower() == "brief"  # no document came with it, so nothing is called their original (issue 814)
    # One count that adds up (issue 465: "39, 37 + 2 folded, 41" read as three counts): the form's questions are the
    # source's own on it plus what the form's blocks add, each kind named
    if asked:
        ids = {f.get("id") for f in asked}
        here = on_form(plan) & ids
        dropped = {d.get("source_id") for d in plan.get("dropped") or []} & ids - here
        left = len(ids - here - dropped)
        # A Repeater or Table's columns are questions the person answers: the block counts as its columns, never as one more
        columns = {id(f): (f.get("repeater") or {}).get("columns") or [] for f in placed}
        extra = [f for f in placed if f.get("source_id") not in ids and not columns[id(f)]]
        own = sum(len(columns[id(f)]) or 1 for f in placed) - len(extra)
        kinds = [kind for kind in dict.fromkeys(added_kind(f) for f in extra)]
        unasked = {d.get("source_id") for d in plan.get("dropped") or [] if unasked_statement(plan, d)} & dropped if brief else set()
        parts.append(f"the form asks {own + len(extra)} question(s)"  # which of them the person named is nowhere: the chat chose the rest
                     + (f" and leaves out {dropped_names(plan, asked, unasked)}" if unasked else "") if brief else
                     f"the form asks {own + len(extra)} question(s): {own} of your original's {len(asked)}"
                     + (f" ({len(dropped)} left out or asked inside another question: {dropped_names(plan, asked, dropped)})" if dropped else "")
                     + (f", {left} not placed yet" if left else "")
                     + (f", and {len(extra)} the form adds ({', '.join(kinds)})" if extra else ""))
    else:
        parts.append(f"the form asks {len(placed)} question(s)" + (f", {sum(1 for f in placed if f.get('added'))} of them added" if any(f.get("added") for f in placed) else ""))
    # Proposed until the org is read: "needs 8 new fields" beside "I have not checked" was said in one reply (issue 461).
    # The org is read only after the first canvas (the component library check), and its build-time read is the checked count
    new = sum(1 for f in placed if f.get("new_field"))
    library = (plan.get("intake") or {}).get("library")  # a library with no field dictionary checked no field (issue 620)
    if isinstance(library, dict) and "fields" in library:
        # Said by the spec run: only the field dictionary checks a field; component matches and design principles from the
        # same library never do (issue 626), and only a build that met the org stands in for it
        checked = bool(library["fields"]) or bool(plan.get("build"))
    else:
        checked = "library_matches" in plan or "principles" in plan or bool(plan.get("build"))  # the org's library was read
    parts.append(f"{new} new field(s)" + ("" if checked or not new else
                 " proposed, not yet checked against your org (state it once in these words, never as a count it needs)")
                 + chatcreates.can_and_cannot([f for f in placed if f.get("new_field")]))
    # What submitting does, in the build question's words: the canvas said "submitting creates a Contact" and the build question
    # after its yes said the Conversion Type stays Bypass (chat test F1/C2). The build sets no conversion, so neither says it does
    conversion = conversionwords.not_built(plan) if not (plan.get("build") or {}).get("template_id") else ""
    if conversion:
        parts.append(f"what submitting does, the build question's own words: \"{conversion}\" Never say submitting creates or updates "
                     "a record before that step")
    from . import closing  # here: it reads this module
    parts += [line.rstrip(".") for line in closing.repeats(plan)]
    # A section the canvas shows only by a rule is said as drawn: the canvas showed the guardian's section only for
    # "No, I am 16 or 17" while the reply said it showed for everyone (issue 461)
    ruled = [f"{s.get('Header_Title__c') or s.get('Title__c') or 'an untitled section'} shows only when "
             f"{(s.get('condition') or {}).get('label') or 'its rule holds'}"
             for page in pages(plan) for s in page.get("sections") or [] if isinstance(s.get("condition"), dict)]
    if ruled:
        parts.append("; ".join(ruled))
    # One rule count in every reply, the READ line's (issue 467: "10", then "8 where your original had 9")
    rules = source_rule_count(ir)
    marked = canvas_rule_places(plan)
    from . import rulecount  # here: it reads this module
    told = rulecount.line(plan, ir)  # an original with no rules can get some here (issue 748)
    if told:  # some are left out or added: the reply's own line counts them, each kind apart (issue 748)
        parts.append(f"the rules, in these words alone: \"{told}\"")
    elif rules and marked and marked != rules:
        # One "when" on several questions is one rule and several tags: the canvas showed 8 tags beside "6 rules" (issue 467)
        parts.append(f"{rules} show-and-hide rule(s){'' if brief else ' from your original'}, tagged on {marked} questions or sections of the canvas: "
                     f"say \"{rules} rule{'' if rules == 1 else 's'} showing {marked} questions or sections\", the only rule count to say")
    elif rules:
        parts.append(f"{rules} show-and-hide rule(s){'' if brief else ' from your original'}, the read's count: the only rule count to say")
    parts.append("Save Progress " + ("on" if template.get("Allow_Save_Progress__c") else "off"))
    for assumed in (signature_assumption(plan), address_assumption(plan)):
        if assumed:
            parts.append(f"list with the assumptions: {assumed}")
    return "; ".join(parts)


def on_form(plan: dict) -> set:
    """The source ids the form asks, a Repeater's or Table's columns included."""
    placed = [f for _, _, f in conditions.iter_fields(plan)]
    return {f.get("source_id") for f in placed} | {c.get("source_id") for f in placed for c in (f.get("repeater") or {}).get("columns") or []}


def dropped_names(plan: dict, asked: list, dropped: set) -> str:
    """Each question the form does not ask on its own, by its words, with the plan's reason, one group per reason in the
    plan's order (issue 469: "4 questions were dropped" named none): "Reference 2 Name, Reference 2 Phone, asked as
    another row of the References Repeater"."""
    labels = {f.get("id"): str(f.get("label") or f.get("id")) for f in asked}  # the read's label: "Reference 2 Name", never "Full Name" twice
    groups: dict = {}
    for d in plan.get("dropped") or []:
        if d.get("source_id") in dropped and labels.get(d.get("source_id")) not in groups.get(d.get("reason"), []):
            groups.setdefault(d.get("reason"), []).append(labels[d["source_id"]])
    return "; ".join(", ".join(names) + (f", {str(why)[:1].lower() + str(why)[1:]}" if why else "") for why, names in groups.items())


def source_rule_count(ir: dict | None) -> int | None:
    """How many of them there are, or None when the read has none or form-migrate is not beside: the one count every reply says."""
    return len(source_rules(ir) or []) or None


def source_rules(ir: dict | None) -> list | None:
    """The source's show-and-hide rules as form-migrate's READ line counts them (formmigrate.ir.show_rules: one per distinct
    "when" that shows or hides a question, with the conditions it merges), or None when form-migrate is not beside."""
    if not ir:
        return None
    import starter_plan  # here: it puts form-migrate's scripts on the path, as it does for the date reader

    if starter_plan.dateparts() is None:
        return None
    from formmigrate import ir as read  # noqa: E402

    return read.show_rules(ir)  # a rule stated only in words counts too (issue 474)


def canvas_rule_places(plan: dict) -> int:
    """How many rule tags the canvas draws, as boards.py draws them: one per page and section with a rule, and one per
    question whose own rule differs from its section's (an address part is drawn by its Address row, never on its own)."""
    count = 0
    for page in pages(plan):
        count += bool(page.get("condition"))
        for section in page.get("sections") or []:
            count += bool(section.get("condition"))
            own = [f.get("condition") or f.get("component_rule") for f in section.get("fields") or [] if not is_address_part(f)]
            count += sum(1 for rule in own if rule and rule != section.get("condition"))
    return count


def added_kind(field: dict) -> str:
    """What a question the source does not ask is, in plain words, for the facts line's count."""
    if field.get("added"):
        return "suggestions you approved"
    if field.get("control") == "Address":
        return "an address's own parts"
    if str(field.get("source_id") or "").endswith("#last"):
        return "a name asked as first and last"
    if role(field) in set(SIGNATURE_FIELDS.values()) | set(GUARDIAN_FIELDS.values()):
        return "a signature's printed name and date"
    return "questions of the form's own"


def role(field: dict) -> str:
    """The standard field this one stands for: the org may hold one of that name for something else, and this form's then has a number after it (issue 776)."""
    return re.sub(r"_\d+__c$", "__c", _bare(str(field.get("field") or "")))


def renamed(before: dict, plan: dict, given: list) -> None:
    """The title and the closed message follow a new name while they were the old one's, and a title these edits set is kept as it was given, a number at its end included
    (issue 776: a form renamed on its canvas kept the old name in its banner)."""
    sets = lambda path, now, then: now != then or any("set" in e and e.get("at") == path for e in given)  # noqa: E731
    template, old = plan.get("template") or {}, before.get("template") or {}
    banner, keep = template.get("banner") or {}, [k for k in plan.get("keep") or [] if k != "banner.title"]
    was = {str(old.get("Name") or ""), buildlist.taken(before)} - {""}
    if banner.get("title") and sets("template.banner.title", banner["title"], (old.get("banner") or {}).get("title")):
        plan["keep"] = [*keep, "banner.title"]
    elif template.get("Name") != old.get("Name") and banner.get("title") in was:
        banner["title"] = buildlist.taken(plan) or template["Name"]
        plan.update({"keep": keep} if "keep" in plan else {})
    was |= {buildlist.visible_title(before)} - {""} if banner.get("title") != (old.get("banner") or {}).get("title") else set()  # a title of its own that stays keeps its message
    if not sets("template.Offline_Message__c", template.get("Offline_Message__c"), old.get("Offline_Message__c")) and template.get("Offline_Message__c") in {closed_message(x) for x in was}:
        template["Offline_Message__c"] = closed_message(buildlist.visible_title(plan))


def own_words_back(plan: dict) -> list[str]:
    """The visitor's title back over the record's numbered name, in the banner and the closed message (issue 776). Asked on the first draw and with an edit: a canvas the
    person has seen changes only when something is asked of it."""
    template, was = plan.get("template") or {}, buildlist.taken(plan)
    banner, lines = template.get("banner") or {}, []
    if kept(plan, "banner.title"):  # the title an edit gave
        return lines
    if was and banner.get("title") == template["Name"]:
        banner["title"] = was
        lines.append(f"template.banner.title: {was}, the title a visitor reads; the record is saved as {template['Name']}")
    if was and template.get("Offline_Message__c") == closed_message(template["Name"]):
        template["Offline_Message__c"] = closed_message(buildlist.visible_title(plan))
        lines.append("template.Offline_Message__c: names the form as a visitor knows it")
    return lines


def signature_assumption(plan: dict) -> str:
    """form-always-rules, Signatures: the signature is required, the guardian's included, as an assumption listed with the
    draft (issue 465: neither the reply nor the note board said it). "" when the form has no required signature pad.
    Read from the plan: a pad that is optional is named, and so are the printed name and date nobody has to fill in (issue 776)."""
    signed = [(section, f) for _, _, _, section, _ in _sections(plan) for f in section.get("fields") or [] if f.get("control") == "SignaturePad"]
    pads = [(section, f) for section, f in signed if f.get("required")]
    if not pads:
        return ""
    called = lambda f: str(f.get("label") or "the signature").strip(" :*")  # noqa: E731
    loose = [called(f) for _, f in signed if not f.get("required")]
    beside = []
    for section, pad in pads:
        own = next((names for names in (GUARDIAN_FIELDS, SIGNATURE_FIELDS) if role(pad) == names["pad"]), {})
        free = [called(f) for f in section.get("fields") or [] if role(f) in {own.get("print"), own.get("date")} - {None} and not f.get("required")]
        if free:
            beside.append(f"{reusedcomponent.named(free)} beside “{called(pad)}” {'is' if len(free) == 1 else 'are'} optional")
    rest = f" {'; '.join(beside)}." if beside else ""
    if loose:
        named = lambda names: reusedcomponent.named([f"“{n}”" for n in names])  # noqa: E731
        required = [called(f) for _, f in pads]
        return (f"{named(required)} {'is' if len(required) == 1 else 'are'} required: the standard for a signature, unless you tell me {'it is' if len(required) == 1 else 'one is'} optional. "
                f"{named(loose)} {'is' if len(loose) == 1 else 'are'} optional.{rest}")
    guardian = any(role(f) == GUARDIAN_FIELDS["pad"] or section.get("condition") for section, f in pads)
    return ("Every signature is required" + (", the parent or guardian's included when their section shows" if guardian else "")
            + ": the standard for a signature, unless you tell me one is optional." + rest)


def address_assumption(plan: dict) -> str:
    """One required decision for an address, said as the canvas draws it (issue 481: Country showed a required star and the
    reply called it optional). The design system's Address page: `required` true is every part
    (design-systems/ftk-forms/project/components/Address/README.md, Props, `required`), and the package takes every part's
    flag from the row (addressparts, The row decides). "" when the form has no Address block."""
    rows = [f for _, _, _, section, _ in _sections(plan) for f in section.get("fields") or []
            if f.get("control") == "Address" and (f.get("variant") or "Address") == "Address"]
    if not rows:
        return ""
    # Country is a part only when the source asks it (issue 632): "Country included" only then
    country = ", Country included" if any(f.get("control") == "Address" and f.get("variant") == "Country"
                                          for _, _, _, section, _ in _sections(plan) for f in section.get("fields") or []) else ""
    if all(f.get("required") for f in rows):
        return (f"The address is required, so every part of it is{country}: Flow Tool Kit's Address marks the whole address "
                "required, unless you tell me the address is optional.")
    if not any(f.get("required") for f in rows):
        return f"The address is optional, every part of it with it{country}: Flow Tool Kit's Address takes one setting for the whole address."
    return (f"Each address is required or optional as a whole{country}: Flow Tool Kit's Address takes one setting for the whole "
            "address, so a required address requires every part.")


def is_long(plan: dict) -> bool:
    return form_row(plan) == 6


def button_position(plan: dict) -> str:
    """A Footer bar on one or two pages; Docked on three or more, where pages are long and the bar should stay in reach."""
    return "Docked" if len(pages(plan)) > 2 else "Footer"


def submit_default(plan: dict) -> str:
    return {"survey": "Submit Survey", "application": "Submit Application", "grant": "Submit Application",
            "registration": "Submit Registration"}.get(kind(plan), "Submit")


def sends_confirmation(plan: dict) -> bool:
    return bool((plan.get("emails") or {}).get("confirmation"))


def plain_banner(plan: dict) -> bool:
    """A form kept in its source's own look gets no stock photo (#419): with the original look and no banner picture of
    the plan's own (the source's, a brand kit's or one the person named), the banner fills with the brand color
    (`banner.image` false, which the build writes as an empty Form Banner Image) in place of the package's photo. Never
    over what the plan already says of it, a kept setting, or a form that is built."""
    template = plan.get("template") or {}
    banner = template.get("banner") or {}
    own = ((plan.get("images") or {}).get("banner") or (plan.get("assets") or {}).get("banner") or banner.get("imageAsset")
           or template.get("Form_Banner_Image__c") or template.get("FlowToolKit__Form_Banner_Image__c"))
    return bool(is_original(plan) and has_source_form(plan) and "image" not in banner and not own
                and not kept(plan, "banner.image") and not plan.get("build"))


def template_settings(plan: dict) -> dict:
    """What the form-type row sets on the Form Template. Values listed in plan["keep"] are left alone by normalize."""
    template = plan.get("template") or {}
    long_form = is_long(plan)
    n = len(pages(plan))
    save = long_form or bool(template.get("Allow_Save_Progress__c") and kept(plan, "Allow_Save_Progress__c"))
    out = {
        "Stages_Mode__c": long_form,
        "Allow_Save_Progress__c": save,
        "Enable_Review_Screen__c": long_form,
        # The Save Progress email serves ordinary pages only; stages mode sends its own resume link from a button
        "Send_Save_Progress_Email__c": save and not long_form,
        "Attach_PDF_Confirmation__c": long_form and sends_confirmation(plan),
        "Buttons_Position__c": button_position(plan),
        "Button_Alignment__c": "center" if long_form else "spread",
        # The indicator belongs to stages mode. Without it, the page indicator is hidden and each page of a multi-page
        # form opens with its own page header (normalize), which reads better than the out-of-the-box base dots.
        "Hide_Stage_Indicator__c": not long_form,
    }
    if long_form:
        out["Stage_Indicator_Type__c"] = "vertical"
        out["Stage_Mode_Layout__c"] = "Display Template Header"
    return out


BANDED = ("original", "")  # "": a plan that records no look (a brief, or one written before it was asked) keeps the band it has


def section_band(plan: dict) -> dict | None:
    """style.section_band: the source's section headings drawn as colored bands ({"background", "text"}), or None.
    Only with the original look; optimised forms keep the house Title on Border headers."""
    band = (plan.get("style") or {}).get("section_band")
    if not band or fidelity(plan) not in BANDED:
        return None
    band = band if isinstance(band, dict) else {}
    # With no color given for it, the band is the brand asked for; the theme's own is too light for a band's white words
    return {"background": band.get("background") or (style(plan)["brand"] if brand_asked(plan) else DEFAULT_STYLE["heading_color"]), "text": band.get("text") or "#ffffff"}


def saved_tokens(plan: dict) -> dict:
    """Every style the build saves on the form, the plan's own Style_Overrides__c last (build-template merges them the
    same way): what the canvas draws a heading from, and what the contrast check measures."""
    return headings.style_tokens(style_tokens(plan), (plan.get("template") or {}).get("Style_Overrides__c"))


def style_tokens(plan: dict) -> dict:
    """plan.styleTokens, worked out from the plan's style."""
    s, brand = style(plan), section_brand(plan)
    # With no brand given, none is written: the form shows its Form Theme's colors, and so does the canvas (issue 664)
    form_style = {**({"Brand": brand} if brand else {}), "Field labels": tokens.FIELD_LABELS, "Input text": "#181818", "Corner radius": s["Corner radius"],
                  "Font": s["font_css"], **s["form_style"]}
    out = {**tokens.style_tokens(form_style, s["advanced"]), **(tokens.section_tokens(brand) if brand else {})}
    out.update(brand_kit_tokens(plan))
    band = section_band(plan)
    if band:
        # The source's colored section headings (a band with the section's name): the Style Editor's heading surface
        # and title color, so an admin changes every band at once. A band has no line of another color under it
        out.update({"--ftk-heading-background": band["background"], "--ftk-header-title-color": band["text"],
                    "--ftk-header-subtitle-color": band["text"], "--ftk-heading-border-color": band["background"]})
    return {**headings.pins(out), **brandlook.pins(), **out}  # what is behind a heading, and the brand: no org default shows there instead


def fit_heading(section: dict, plan: dict, ch, where: str) -> None:
    """A section heading the form can show. Title on Border paints no heading background, so on a form with one (a section
    band) it would put the band's text color on the card: the heading is Classic, on the band, the way the source prints
    it. A heading's icon is always in the brand color, so on a band in the brand it is left off: nobody could see it."""
    saved = saved_tokens(plan)
    worn = headings.theme(plan)
    look = {style: headings.section({**section, "Header_Style__c": style}, saved, worn) for style in ("classic", "outlined")}
    banded = headings.band(saved) is not None or bool(look["outlined"] and not headings.readable(look["outlined"]) and headings.readable(look["classic"]))
    if banded and section.get("Header_Style__c") in (None, "", "outlined") and not kept(plan, "Header_Style__c"):
        ch.set(section, "Header_Style__c", "classic", f"{where}.Header_Style__c")
    elif not section.get("Header_Style__c"):
        # A heading with no frame under it has no border to sit on
        ch.set(section, "Header_Style__c", "classic" if section.get("Section_Frame__c") == "clean" else "outlined", f"{where}.Header_Style__c")
    look = headings.section(section, saved, worn)
    if look and look["icon"] and headings.hides_icon(look) and not kept(plan, "Header_Icon_Name__c"):
        ch.drop(section, "Header_Icon_Name__c", f"{where}.Header_Icon_Name__c")


def banner_layout(plan: dict) -> str:
    """Compact on every form without the vertical indicator (outside stages mode); Overlay beside it."""
    return "overlay" if is_long(plan) else "compact"


# ---------------------------------------------------------------- page headings (form-type rules, Page headings)
SIMPLE_SECTIONS, SIMPLE_MINUTES = 2, 2  # a page this short says enough with its label alone
GENERIC_PAGE = re.compile(r"^\s*page \d+\s*$", re.I)  # a page named by its number: the source names none (original.FORCED, pages)


def page_headings(plan: dict) -> dict | None:
    """Where each page of a multi-page form says what it is, and why: {"pattern", "why"}; None on a one-page form.

    stages   stages mode: a Stacked page header on each step (title, Page n of m on three or more pages, the page's
             description as its body, its minutes as a badge), all merge fields
    banner   a very simple form outside stages mode: the template has no subtitle of its own and every page is short, so
             the Compact banner's subtitle is the page's title and no page has a header of its own
    page     any other multi-page form: a Stacked page header on each page (its label, what to know to fill it in, Page n
             of m on three or more pages)

    The model's choice, written with its reason so a reviewer can flip it: plan["page_headings"] with "page_headings" in
    keep is never changed."""
    n = len(pages(plan))
    if n < 2:
        return None
    if not may_add(plan, "page_headers") and all(GENERIC_PAGE.match(str(p.get("Page_Label__c") or "")) for p in pages(plan)):
        return None  # the original look: the source names no page, so no page gets a heading the source does not print
    if is_long(plan):
        return {"pattern": "stages", "why": "stages mode: each step opens with a Stacked page header that fills itself from the page"}
    banner = (plan.get("template") or {}).get("banner") or {}
    if str(banner.get("subtitle") or "").strip():
        return {"pattern": "page", "why": "the template has its own subtitle, so each page gets a Stacked page header with its title and what to know"}
    long_pages = [str(p.get("Page_Label__c") or f"page {i}") for i, p in enumerate(pages(plan), 1)
                  if len(p.get("sections") or []) > SIMPLE_SECTIONS or float(p.get("Estimated_Time__c") or 0) > SIMPLE_MINUTES or p.get("Details__c") or p.get("intro_in_banner")]
    if long_pages:
        return {"pattern": "page", "why": f"pages that need explaining ({'; '.join(long_pages)}), so each page gets a Stacked page header with its title and what to know"}
    return {"pattern": "banner", "why": "a very simple form: no template subtitle and short pages, so each page's title is the Compact banner's subtitle"}


def header_edits(plan: dict, request: str, page: int | None = None) -> list[dict]:
    """The draw_plan.py --edits for a plain review request about a page's heading ("can we switch out the header", "add a page
    title and numbering here"): the Stacked page header filled by merge fields, on the one page named (`page`, counted from
    0) or on every page (page_headings pattern "page", kept so the run does not change it back). [] for any other request."""
    if not writtenform.header_request(request) or len(pages(plan)) < 1:
        return []
    count = len(pages(plan))
    if page is not None:
        return [{"at": f"pages[{page}].header", "set": writtenform.stacked(pages(plan)[page], max(count, 1), is_long(plan))}]
    edits = [{"at": "page_headings", "set": {"pattern": "stages" if is_long(plan) else "page", "why": f"asked in review: {request.strip()[:120]}"}}]
    if "page_headings" not in (plan.get("keep") or []):
        edits.append({"at": "keep", "append": "page_headings"})
    return edits + [{"at": f"pages[{n}].header", "set": restacked(pg.get("header") or {}, pg, count, is_long(plan))}
                    for n, pg in enumerate(pages(plan)) if _run_written(pg.get("header") or {}, pg)]


def restacked(own: dict, page: dict, count: int, stages: bool) -> dict:
    """The Stacked page header written again (writtenform.stacked), keeping the subtitle a Stacked header already carries: the
    line of the first section folded into it (normalize, issue 510), so a second pass never loses it."""
    out = writtenform.stacked(page, count, stages)
    if own.get("style") == writtenform.STACKED and str(own.get("subtitle") or "").strip():
        out["subtitle"] = own["subtitle"]
    return out


def _old_page_header(page: dict) -> dict:
    """The classic header earlier runs wrote on every page of a multi-page form outside stages mode, so a plan drawn before the
    Stacked header gets it in its place."""
    first = re.split(r"(?<=[.!?])\s", (page.get("Description__c") or "").strip(), maxsplit=1)[0]
    return {k: v for k, v in {"title": page.get("Page_Label__c"), "subtitle": first or None, "style": "classic"}.items() if v}


def _run_written(own: dict, page: dict) -> bool:
    """A page header the run wrote (none, the old classic one, or the Stacked one with the run's own parts and a subtitle,
    which a rewrite keeps: restacked), which the run may write again; a header with anything else of a person's own stays as
    it is."""
    if not own or own == _old_page_header(page):
        return True
    return (own.get("style") == writtenform.STACKED and own.get("title") == writtenform.PAGE_LABEL
            and set(own) <= {"style", "title", "subtitle", "kicker", "lead", "tags"} and own.get("kicker", writtenform.PAGE_OF) == writtenform.PAGE_OF
            and own.get("lead", writtenform.PAGE_DESCRIPTION) == writtenform.PAGE_DESCRIPTION and own.get("tags", writtenform.PAGE_TIME) == writtenform.PAGE_TIME)


def _plain(text) -> str:
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(text or ""))).lower()).strip()


def titles_above(plan: dict, p: int) -> list[str]:
    """The titles shown right above page p's first section, merge fields filled in: the banner's title, its subtitle when it
    carries the page's title, and the page header's title."""
    page, template = pages(plan)[p], plan.get("template") or {}
    banner = template.get("banner") or {}
    fill = functools.partial(_context_sample, page=page, template=template, number=p + 1, count=len(pages(plan)))
    out = [banner.get("title") or template.get("Name")]
    if writtenform.pattern(plan) == "banner":
        out.append(page.get("Page_Label__c"))
    head = writtenform.page_header(page)
    if head.get("Header_Title__c"):
        out.append(fill(head["Header_Title__c"]))
    return [t for t in (_plain(x) for x in out) if t]


def repeated_title(plan: dict, p: int) -> str | None:
    """The first section's own title when a title shown right above it says the same words (titles_above), else None."""
    sections = pages(plan)[p].get("sections") or []
    first = sections[0] if sections else {}
    title = first.get("Header_Title__c") if first.get("Show_Header__c") is not False else None
    if is_original(plan) and not first.get("grouped_by_run"):
        return None  # the original look: a section keeps the title the source prints, whatever its page is called (452)
    return title if title and _plain(title) in titles_above(plan, p) else None


def _context_sample(text, **kw):
    from .letterhead import context_sample  # the canvas's own filling-in, so the rule and the drawing read one title
    return context_sample(text, **kw)


def banner_placement(plan: dict) -> str:
    """header only beside the vertical indicator (stages mode); any other form sits flush on the card, square bottom corners."""
    return "header" if is_long(plan) else "singleCardHeader"


SHORT_SET, SHORT_LABEL = 6, 30
BOOLEAN_LABELS = "booleanPicklistTypeOverride__c"
TEXTAREA_HEIGHT, LONG_ANSWER = "textAreaMinHeight__c", "120px"  # flowFormField: unset, a text area opens about two lines tall
COLUMNS = re.compile(r"^(auto|grow|none|[1-9]|1[0-2])$")


@functools.lru_cache(maxsize=1)
def _table_script():
    """build-table's table.py, which owns the Table defaults; read in place, never copied."""
    import siblings
    skill = pathlib.Path(__file__).resolve().parents[2]
    folder = siblings.find(str(skill), "build-table", subdir="scripts", markers=["table.py"])
    found = importlib.util.spec_from_file_location("ftk_build_table", pathlib.Path(folder) / "table.py")
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


def one_line(field: dict, section: dict) -> bool:
    """Whether the answer saves on a Text field, which the package draws as one line until its setting says a box of several (flowFormField.isStringAsTextArea, issue 810)."""
    from . import fieldfit
    return str(fieldfit.known(field, field.get("object") or section.get("object")).get("type") or "").lower() in ("text", "string")


def short_set(field: dict) -> bool:
    """Six or fewer options, each a few words: a short choice set, which sits side by side and wraps at content width."""
    options = conditions.options_of(field)
    return len(options) <= SHORT_SET and all(len(str(o["label"])) <= SHORT_LABEL for o in options)


def choice_columns(field: dict) -> str | int:
    """How a multi-select lays out its options (picklistColumnsSize__c), when the plan does not say: a short set side by
    side ("auto", the package's content-width wrap), a longer list one per row (1)."""
    return "auto" if short_set(field) else 1


def fixed_short_set(plan: dict, field: dict) -> bool:
    """A short choice set given a number of columns: a printed row copied as fixed-width columns, the original look
    included. It is always `auto`, unless the partner asked for set columns (keep `columns`, the reason in decisions)."""
    return (field.get("control") in ("MultiPicklist", "Picklist") and str(field.get("columns", "")).strip().isdigit()
            and bool(conditions.options_of(field)) and short_set(field) and not kept(plan, "columns"))


def columns_size(columns) -> str:
    """A plan's `columns` as the package stores it: auto (or none) wraps at content width, grow fills one row, a number
    is that many columns."""
    value = str(columns if columns is not None else "auto").strip().lower()
    if value in ("auto", "none", ""):
        return "none"
    if value == "grow":
        return "grow"
    return f"size_1-of-{int(value)}"


# ---------------------------------------------------------------- normalize
class Changes(list):
    def set(self, obj: dict, key: str, value, path: str):
        if obj.get(key) != value:
            self.append(f"{path}: {json.dumps(obj.get(key))} -> {json.dumps(value)}")
            obj[key] = value

    def drop(self, obj: dict, key: str, path: str):
        if key in obj:
            self.append(f"{path}: {json.dumps(obj[key])} -> (removed)")
            del obj[key]


def scale_markup(markup: str, factor: float) -> str:
    if not markup or factor == 1:
        return markup
    return FONT_SIZE.sub(lambda m: f"font-size: {round(float(m.group(1)) * factor, 2):g}px", markup)


def rich_text_targets(plan: dict):
    """Every stored rich text a respondent reads: section text and the confirmation message."""
    for page in pages(plan):
        for section in page.get("sections") or []:
            if section.get("rich_text"):
                yield section, "rich_text"
    template = plan.get("template") or {}
    if template.get("Confirmation_Page_Message__c"):
        yield template, "Confirmation_Page_Message__c"


def closed_message(name: str) -> str:
    """The closed message (Offline_Message__c) when the plan has none, in both modes: general, no promise. The package
    shows Offline_Message__c as it is stored, with no merge, so the form's name is written in."""
    return f"<p>{html.escape(name, quote=False)} is not currently accepting responses. Contact us if you have any questions.</p>"


# A MultiPicklist variant said in plain words, and the package's name for it
MULTI_ALIASES = {"checkbox": "multiselectcheckbox", "checkboxes": "multiselectcheckbox", "checkbox-group": "multiselectcheckbox",
                 "checkboxgroup": "multiselectcheckbox"}


def normalize(plan: dict, base: pathlib.Path | None = None) -> list[str]:
    """Write the rule-decided values into the plan in place. Returns what changed, one line each."""
    ch = Changes()
    ch += reusedcomponent.mend(plan)  # a form built before issue 705, whose reused questions no drawing took
    long_form = is_long(plan)
    multipage = len(pages(plan)) > 1
    template = plan.setdefault("template", {})
    source_fields = unplaced_after(plan, load_ir(plan, base))

    existing = {c.get("key") for c in plan.get("components") or [] if c.get("decision") in ("reuse", "update")}

    times = page_times(plan)
    chosen = plan.get("page_headings") if kept(plan, "page_headings") and plan.get("page_headings") else None
    if not chosen:
        for p, page in enumerate(pages(plan)):  # the minutes first: a page's length picks the pattern
            if not kept(plan, "Estimated_Time__c"):
                ch.set(page, "Estimated_Time__c", times[p], f"pages[{p}].Estimated_Time__c")
        chosen = page_headings(plan)
        if chosen:
            ch.set(plan, "page_headings", chosen, "page_headings")
        elif plan.get("page_headings"):
            ch.drop(plan, "page_headings", "page_headings")
    for p, page in enumerate(pages(plan)):
        where = f"pages[{p}]"
        if not kept(plan, "Estimated_Time__c"):
            ch.set(page, "Estimated_Time__c", times[p], f"{where}.Estimated_Time__c")
        if chosen and not kept(plan, "page_header") and page.get("Page_Label__c"):
            # Each page says what it is: a Stacked header filled by merge fields, or the banner's subtitle (page_headings)
            own = page.get("header") or {}
            ran = _run_written(own, page)
            if ran and chosen["pattern"] == "banner":
                if own:
                    ch.drop(page, "header", f"{where}.header")
            elif ran:
                ch.set(page, "header", restacked(own, page, len(pages(plan)), chosen["pattern"] == "stages"), f"{where}.header")
        look = headings.page({"Header_Title__c": (page.get("header") or {}).get("title"), "Header_Style__c": (page.get("header") or {}).get("style"),
                              "Header_Icon_Name__c": (page.get("header") or {}).get("icon")}, saved_tokens(plan), headings.theme(plan))
        if look and look["icon"] and headings.hides_icon(look) and not kept(plan, "Header_Icon_Name__c"):
            ch.drop(page["header"], "icon", f"{where}.header.icon")
        repeated = repeated_title(plan, p)
        if repeated:
            # Never the same title twice, one right under the other: the first section takes no header and a clean frame,
            # and keeps the title as its name in Form Builder. Its subtitle moves to the page header it folds into, when the
            # page header has none (issue 510, Q56: the section's context line still shows; the PageHeader's subtitle). The
            # line is only ever the source's own or one the run wrote with the optimised look, so the original adds nothing (Q58).
            # A page whose title the banner carries (pattern "banner") has no page header: the line is the page's own
            # (page["subtitle"]), drawn under the page's title in the banner's subtitle and written as the subtitle of the
            # Stacked header the build puts on the page in its place (writtenform.stacked; issue 514, Q68)
            first = page["sections"][0]
            moved, head = str(first.get("Header_Subtitle__c") or "").strip(), page.get("header")
            if moved and isinstance(head, dict) and head.get("title") and not str(head.get("subtitle") or "").strip():
                ch.set(head, "subtitle", moved, f"{where}.header.subtitle")
            elif moved and not (head or {}).get("title") and writtenform.pattern(plan) == "banner":
                ch.set(page, "subtitle", moved, f"{where}.subtitle")
            if not first.get("Title__c"):
                ch.set(first, "Title__c", repeated[:80], f"{where}.sections[0].Title__c")
            for key in ("Header_Title__c", "Header_Subtitle__c", "Header_Icon_Name__c", "Header_Style__c"):
                if key in first:
                    ch.drop(first, key, f"{where}.sections[0].{key}")
            ch.set(first, "Show_Header__c", False, f"{where}.sections[0].Show_Header__c")
            ch.set(first, "Section_Frame__c", "clean", f"{where}.sections[0].Section_Frame__c")
        if multipage and not long_form and p < len(pages(plan)) - 1 and not kept(plan, "Button_Label__c"):
            if page.get("Button_Label__c") in (None, "", "Next"):
                ch.set(page, "Button_Label__c", "Continue", f"{where}.Button_Label__c")
        for s, section in enumerate(page.get("sections") or []):
            here = f"{where}.sections[{s}]"
            titled = bool(section.get("Header_Title__c"))
            filled, lines = addressparts.completed(section.get("fields") or [])
            if lines:
                section["fields"] = filled
                ch += [f"{here}.fields: {line}" for line in lines]
            ch += [f"{here}.fields: {line}" for line in address_sources(section.get("fields") or [], source_fields)]
            fields = section.get("fields") or []
            admin = section.get("Header_Title__c") or (fields[0].get("label") if fields else None) or "Text block"
            if not section.get("Title__c"):
                ch.set(section, "Title__c", admin[:80], f"{here}.Title__c")
            if not titled:
                ch.set(section, "Show_Header__c", False, f"{here}.Show_Header__c")
            if not section.get("Section_Frame__c"):
                ch.set(section, "Section_Frame__c", "box" if titled else "clean", f"{here}.Section_Frame__c")
            if titled:
                fit_heading(section, plan, ch, here)
            if not section.get("Top_Margin__c") or (s == 0 and section.get("Top_Margin__c") == PAGE_MARGIN_TOP and not kept(plan, "Top_Margin__c")):
                # The first section sits as close to the banner (or the page header) as it can; the 68px gap is between
                # sections. Flow Tool Kit has no Form Styles setting for that gap yet, so it is a margin on each later section.
                ch.set(section, "Top_Margin__c", FIRST_MARGIN_TOP if s == 0 else PAGE_MARGIN_TOP, f"{here}.Top_Margin__c")
            if not section.get("Bottom_Margin__c"):
                ch.set(section, "Bottom_Margin__c", PAGE_MARGIN_BOTTOM, f"{here}.Bottom_Margin__c")
            if section.get("divider_above"):
                # A simple divider between groups of one block (contact details, address, language): the section's own
                # divider, drawn above its fields (Show Divider, Divider Position top, Divider Style)
                rule = section["divider_above"] if isinstance(section["divider_above"], str) else "line"
                for key, value in (("Field_Set_Show_Divider__c", True), ("Divider_Position__c", "top"), ("Divider_Style__c", rule)):
                    ch.set(section, key, value, f"{here}.{key}")
            if (titled and section.get("Header_Subtitle__c") and section.get("Header_Style__c") == "classic"
                    and section.get("Section_Frame__c") in ("box", "shadow") and headings.band(saved_tokens(plan)) is None
                    and not kept(plan, "Header_Style__c")):
                # A Classic header draws its subtitle above its title (the package's header); Title on Border draws it under
                ch.set(section, "Header_Style__c", "outlined", f"{here}.Header_Style__c")
            if section.get("component_type") == "Table":
                # Every Table, at any fidelity: build-table's own defaults, unless the plan says otherwise
                for key, value in _table_script().section_defaults(section).items():
                    ch.set(section, key, value, f"{here}.{key}")
            for key, value in repeating.row_defaults(section).items():  # adding and removing a row, said in the plan: the canvas and the build take it from there (issue 810)
                ch.set(section, key, value, f"{here}.{key}")
            for f, field in enumerate(section.get("fields") or []):
                alias = MULTI_ALIASES.get(str(field.get("variant") or "").lower()) if field.get("control") == "MultiPicklist" else None
                if alias:  # a group of check boxes said in plain words is the package's check box multi-select
                    ch.set(field, "variant", alias, f"{here}.fields[{f}].variant")
                if field.get("control") == "MultiPicklist" and "columns" not in field:
                    ch.set(field, "columns", choice_columns(field), f"{here}.fields[{f}].columns")
                elif fixed_short_set(plan, field):
                    ch.set(field, "columns", "auto", f"{here}.fields[{f}].columns")
                if (field.get("control") == "Checkbox" and field.get("variant") in conditions.CHOSEN_BOOLEANS and section.get("component") not in existing
                        and not (field.get("config") or {}).get(BOOLEAN_LABELS)):
                    # A yes or no question with no labels of its own reads True and False on the live form (flowFormCheckbox)
                    ch.set(field.setdefault("config", {}), BOOLEAN_LABELS, "Yes/No", f"{here}.fields[{f}].config.{BOOLEAN_LABELS}")
                if (field.get("control") == "TextArea" and section.get("component") not in existing
                        and not any(str(k).endswith(TEXTAREA_HEIGHT) for k in field.get("config") or {})):
                    # A long answer gets a taller box: the package's minimum height setting, which the build writes and the canvas draws
                    ch.set(field.setdefault("config", {}), TEXTAREA_HEIGHT, LONG_ANSWER, f"{here}.fields[{f}].config.{TEXTAREA_HEIGHT}")
                if field.get("control") == "TextArea" and "stringType__c" not in (field.get("config") or {}) and one_line(field, section):
                    ch.set(field.setdefault("config", {}), "stringType__c", "textarea", f"{here}.fields[{f}].config.stringType__c")

    ch.set(plan, "form_type", "long" if long_form else "short", "form_type")
    if not template.get("Submit_Button_Label__c"):
        ch.set(template, "Submit_Button_Label__c", submit_default(plan), "template.Submit_Button_Label__c")
    settings = template_settings(plan)
    for key, value in settings.items():
        if not kept(plan, key):
            ch.set(template, key, value, f"template.{key}")
    for key in ("Stage_Indicator_Type__c", "Stage_Mode_Layout__c"):
        if key not in settings and not kept(plan, key):
            ch.drop(template, key, f"template.{key}")

    emails = plan.get("emails") or {}
    for where, key, name, place in apiname.plan_names(plan):  # "2027_Garden_Confirmation" is no name Salesforce takes, whoever wrote it (issue 712)
        ch.set(where, key, name, place)
    if emails.get("confirmation", {}).get("name"):
        ch.set(template, "Email_Template_Name_Confirmation__c", emails["confirmation"]["name"], "template.Email_Template_Name_Confirmation__c")
        ch.set(template, "Send_Confirmation__c", True, "template.Send_Confirmation__c")
        if not template.get("Recipients_Confirmation_Email__c"):
            ch.set(template, "Recipients_Confirmation_Email__c", "Email", "template.Recipients_Confirmation_Email__c")
    if emails.get("saved", {}).get("name") and template.get("Send_Save_Progress_Email__c"):
        ch.set(template, "Email_Template_Name_Saved__c", emails["saved"]["name"], "template.Email_Template_Name_Saved__c")
    if emails.get("resume", {}).get("name") and template.get("Stages_Mode__c"):
        ch.set(template, "Email_Template_Name_Resume_Form__c", emails["resume"]["name"], "template.Email_Template_Name_Resume_Form__c")

    banner = template.setdefault("banner", {})
    if not kept(plan, "banner.layout") and banner.get("layout") != "split":
        # Section bands set the header title color to the band's text color, which Compact draws on white: use Overlay
        ch.set(banner, "layout", "overlay" if section_band(plan) else banner_layout(plan), "template.banner.layout")
    if not kept(plan, "banner.placement"):
        ch.set(banner, "placement", banner_placement(plan), "template.banner.placement")
    if not banner.get("height"):
        ch.set(banner, "height", "small", "template.banner.height")
    if not banner.get("title") and template.get("Name"):
        ch.set(banner, "title", buildlist.taken(plan) or template["Name"], "template.banner.title")
    if plain_banner(plan):
        ch.set(banner, "image", False, "template.banner.image")
    for key in ("subtitle", "tags") if not is_original(plan) and not is_built(plan) else ():  # the original look keeps the source's time word for word
        if banner.get(key) and with_time(banner[key], plan) != banner[key]:
            ch.set(banner, key, with_time(banner[key], plan), f"template.banner.{key}")
    if not template.get("Offline_Message__c") and template.get("Name") and not kept(plan, "Offline_Message__c"):
        ch.set(template, "Offline_Message__c", closed_message(buildlist.visible_title(plan)), "template.Offline_Message__c")
    assets = plan.get("assets") or {}
    for key, asset in (("imageAsset", assets.get("banner")), ("logoAsset", assets.get("logo"))):
        if asset and not banner.get(key):
            ch.set(banner, key, asset, f"template.banner.{key}")

    ch.set(plan, "styleTokens", style_tokens(plan), "styleTokens")

    # Stored rich text is scaled by the form's Text size: the package's font scale reaches labels and inputs but not an
    # inline size, so 16px is stored as 24px at 150%. The canvas divides it back. rich_text_scale records what is stored.
    target = text_scale(plan)
    stored = float(plan.get("rich_text_scale") or 1)
    if abs(target - stored) > 1e-9:
        for obj, key in rich_text_targets(plan):
            obj[key] = scale_markup(obj[key], target / stored)
        ch.set(plan, "rich_text_scale", target, "rich_text_scale")

    ir = load_ir(plan, base)
    ch += requiredness.assume_signatures(plan, ir)
    if ir:
        used = {f.get("source_id") for _, _, f in conditions.iter_fields(plan)}
        used |= {c.get("source_id") for _, _, f in conditions.iter_fields(plan) for c in (f.get("repeater") or {}).get("columns") or []}
        ch += propose(plan, ir)
        dropped = plan.setdefault("dropped", [])
        explained = {d.get("source_id") for d in dropped}
        for f in ir.get("fields") or []:
            if f.get("id") in used or f.get("id") in explained:
                continue
            if f.get("input_type") == "hidden" or f.get("present_in_rendered_form") is False:
                dropped.append({"source_id": f["id"], "label": f.get("label") or "", "reason": "hidden field in the source (platform plumbing)"})
                ch.append(f"dropped: + {f['id']} (hidden in the source)")
    return ch


def display_markup(markup: str | None, plan: dict) -> str:
    """Stored rich text at the size the canvas draws it: the stored sizes divided by rich_text_scale."""
    stored = float(plan.get("rich_text_scale") or 1)
    return scale_markup(markup or "", 1 / stored) if stored != 1 else (markup or "")


FIDELITY = ("original", "optimised")
LOOK_NAMES = {"look", "the look", "fidelity", "source fidelity", "source_fidelity"}  # as a gap list may name it
CHANGE_KINDS = ("web", "design")


def fidelity_problems(plan: dict) -> tuple[list[str], list[str]]:
    """The source-fidelity rule: with a source form the first reply asks "Do you want the form to look like your original
    (the PDF), or optimised for Flow Tool Kit?", unless the request says which, and nothing is drawn without the person's
    recorded answer (intake.source_fidelity), never a default taken. Every departure from the original is listed in
    changes_from_source with its reason; a Flow Tool Kit design change (kind design) only when the partner chose
    optimised. A change the web forces (kind web) is always allowed, and listed."""
    errors, warnings = [], []
    if not has_source_form(plan):
        return errors, warnings
    answer = (plan.get("intake") or {}).get("source_fidelity")
    if answer is None:
        errors.append('intake.source_fidelity is missing, and it decides the whole design: ask "Do you want the form to look like '
                      'your original (the PDF), or optimised for Flow Tool Kit?" (look like your original is recommended), naming '
                      "the real source, and record the person's answer (or what the request said) before drawing")
    elif str(answer).strip().lower() not in FIDELITY:
        errors.append(f"intake.source_fidelity {answer!r} is not one of {', '.join(FIDELITY)}")
    taken = ((plan.get("intake") or {}).get("gap") or {}).get("defaults_taken") or []
    if any(str(item).strip().lower() in LOOK_NAMES for item in taken):
        errors.append("intake.gap.defaults_taken lists the look: it is the person's answer, never a default taken. Ask it once, "
                      "before drawing, and take it out of the list")
    for n, change in enumerate(plan.get("changes_from_source") or [], 1):
        where = f"changes_from_source[{n}]"
        if not isinstance(change, dict) or not str(change.get("change") or "").strip():
            errors.append(f"{where}: say what changed from the original in `change`")
            continue
        if not str(change.get("why") or "").strip():
            errors.append(f"{where} ({change['change']}): give the reason in `why`; the partner reads every change and why")
        kind = str(change.get("kind") or "").strip().lower()
        if kind not in CHANGE_KINDS:
            errors.append(f"{where} ({change['change']}): kind must be web (the online form forces it) or design "
                          "(optimised for Flow Tool Kit)")
        elif kind == "design" and fidelity(plan) != "optimised":
            errors.append(f"{where} ({change['change']}): a Flow Tool Kit design change, but the partner wants the form to look "
                          "like the original; follow the original here, or ask and record source_fidelity optimised")
    return errors, warnings


# ---------------------------------------------------------------- signatures and the source's own header
SIGNATURE_WORDS = re.compile(r"\b(signature|signed|sign here|e-?signature)\b", re.I)
SIGNATURE_FIELDS = {"pad": "Electronic_Signature__c", "print": "Electronic_Signature_Print__c", "date": "Electronic_Signature_Date__c"}


# A parent or guardian beside the respondent signs on fields of their own (form-always-rules, A parent, guardian or co-signer).
GUARDIAN_FIELDS = {"pad": "Guardian_Signature__c", "print": "Guardian_Signature_Print__c", "date": "Guardian_Signature_Date__c"}
# The guardian's own fields, new ones named for the role (form-migrate's signers.GUARDIAN_FIELDS): never moved by the field
# ladder to a packaged field or slot, which would put the guardian's answer where the respondent's or another question's goes.
ROLE_FIELDS = set(GUARDIAN_FIELDS.values()) | {"Guardian_Consent__c", "Guardian_Liability_Waiver__c", "Guardian_Photo_Video_Consent__c"}
# One person's answer each: two questions on one of these and the second signer replaces the first one's answer.
ONE_SIGNER = set(SIGNATURE_FIELDS.values()) | ROLE_FIELDS | {
    "Agree_Consent__c", "Liability_Waiver_Agreement__c", "Photo_Video_Consent__c"}
BIRTHDATE = re.compile(r"Birthdate(__c)?$")
AGE = re.compile(r"Contact[12]_Age_Calculated__c$")


def _bare(field_name: str | None) -> str:
    return (field_name or "").split("__", 1)[1] if (field_name or "").startswith("FlowToolKit__") else (field_name or "")


def source_texts(ir: dict | None) -> list[str]:
    """Every word the source prints that form-migrate kept: its headings, labels, help, choices, text blocks, and what its
    reader says the source states (an age, "The source says 18 or older")."""
    ir = ir or {}
    out = [str(n.get("label") or n.get("id") or "") for n in ir.get("structure") or []]
    out += [str(b.get(k) or "") for b in (ir.get("form") or {}).get("content_blocks") or [] for k in ("title", "text")]
    for f in ir.get("fields") or []:
        out += [str(f.get(k) or "") for k in ("label", "label_as_printed", "help_text", "section_path")]
        out += [str(o.get("label") if isinstance(o, dict) else o) for o in f.get("options") or []]
    out += [str(f.get("message") or "") for f in ir.get("findings") or [] if f.get("source") == "age"]
    return out


AGE_SAID = re.compile(r"\b(?:under|below|over|above|(?:younger|older|less|more)\s+than|at\s+least|until|before|turn(?:s|ed)?|aged?)[\s-]+(?:they\s+(?:are|turn)\s+)?(?:the\s+)?(?:age\s+(?:of\s+)?)?(\d{1,3})\b"
                      r"|\b(\d{1,3})\s*(?:\+|(?:years?\s+(?:old\s+|of\s+age\s+)?)?(?:or|and)\s+(?:older|over|up|above|under|younger)\b)", re.I)


def persons_rule(rule: dict, ir: dict | None) -> bool:
    """Whether the person asked for this show rule in their own words: in a later message (`asked`, askedfor.rules), or an age their description gives. The one test of it: the check of the counts and what the
    reply says of them each had their own, so "a parent signs if the camper is under 18" was refused, lost, or said to them as a rule they never asked for."""
    if rule.get("asked"):
        return True
    years = {int(c["value"]) for c in rule.get("conditions") or [] if "_Age_Calculated__c" in str(c.get("field")) and str(c.get("value") or "").isdigit()}
    said = {int(a or b) + more for a, b in AGE_SAID.findall(str(((ir or {}).get("source") or {}).get("description") or "")) for more in (0, 1)}  # "17 or younger" is under 18
    return bool(years) and years <= said


def stated_rules(plan: dict, ir: dict | None) -> int:
    """The plan's show/hide rules that the source gives in words, and not as a rule of its own as well: a heading "If Under 18" beside an age question (each records those words in `source_stated`, and they
    must be the source's own), or what the person asked for."""
    text = " ".join(source_texts(ir)).casefold()
    theirs = sum(persons_rule(rule, ir) for _, rule in conditions.iter_rules(plan))
    written = sum(bool(c.get("age_rules")) for c in (ir or {}).get("conditions") or []) if theirs else 0
    return max(0, theirs - written) + sum(1 for _, rule in conditions.iter_rules(plan) if not persons_rule(rule, ir)
                                          and str(rule.get("source_stated") or "").strip() and str(rule["source_stated"]).strip().casefold() in text)


def signature_problems(plan: dict) -> list[str]:
    """A signature in the source (a signature line, "electronic signature", "type your name to sign") is Flow Tool Kit's
    built-in signature, all three parts in one section: Printed Name (Electronic_Signature_Print__c), Date
    (Electronic_Signature_Date__c) and the signature pad (Electronic_Signature__c, control SignaturePad). Never a typed
    name alone: the package draws a real signature pad."""
    problems = []
    for p, page in enumerate(pages(plan)):
        for s, section in enumerate(page.get("sections") or []):
            fields = section.get("fields") or []
            names = {_bare(f.get("field")) for f in fields}
            signs = [f for f in fields if _bare(f.get("field")) in SIGNATURE_FIELDS.values()
                     or SIGNATURE_WORDS.search(f"{f.get('source_id') or ''} {f.get('label') or ''}".replace("_", " "))]
            signs = [f for f in signs if f.get("variant") != "attestation"]
            guardian = [f for f in fields if _bare(f.get("field")) in GUARDIAN_FIELDS.values()]
            if guardian:
                held = {_bare(f.get("field")): f for f in guardian}
                gone = [part for part, name in GUARDIAN_FIELDS.items() if name not in held]
                if GUARDIAN_FIELDS["pad"] in held and held[GUARDIAN_FIELDS["pad"]].get("control") != "SignaturePad":
                    gone.append("pad drawn as SignaturePad")
                if gone:
                    problems.append(f"pages[{p}].sections[{s}]: a parent or guardian signs here on fields of their own: Printed Name "
                                    "(Guardian_Signature_Print__c), Date (Guardian_Signature_Date__c) and the signature pad "
                                    f"(Guardian_Signature__c, control SignaturePad); missing: {', '.join(gone)}")
                # The section is the guardian's: a question whose words say it signs is theirs, so the built-in signature's
                # check speaks only when the respondent's own parts are here too (one section that holds both signers).
                signs = [f for f in signs if f not in guardian]
                if not any(_bare(f.get("field")) in SIGNATURE_FIELDS.values() for f in fields):
                    signs = []
            if not signs:
                continue
            missing = [part for part, name in SIGNATURE_FIELDS.items() if name not in names]
            pad = next((f for f in fields if _bare(f.get("field")) == SIGNATURE_FIELDS["pad"]), None)
            if pad and pad.get("control") != "SignaturePad":
                missing.append("pad drawn as SignaturePad")
            if missing:
                problems.append(f"pages[{p}].sections[{s}] ({section.get('Header_Title__c') or section.get('Title__c') or 'untitled'}): "
                                "the source signs here, so use the built-in signature in this section: Printed Name "
                                "(Electronic_Signature_Print__c), Date (Electronic_Signature_Date__c) and the signature pad "
                                f"(Electronic_Signature__c, control SignaturePad); missing: {', '.join(missing)}")
    return problems


def second_signer_problems(plan: dict) -> list[str]:
    """Two questions never write one signature or consent field: a guardian signing on the applicant's field replaces the
    applicant's answer on the same submission. The guardian is Contact 2, with fields of their own."""
    asked: dict[str, list[str]] = {}
    for _, _, _, section, where in _sections(plan):
        for field in section.get("fields") or []:
            if _bare(field.get("field")) in ONE_SIGNER:
                asked.setdefault(_bare(field.get("field")), []).append(f"{where} {field.get('label')!r}")
    alone = []
    if GUARDIAN_FIELDS["pad"] in asked and SIGNATURE_FIELDS["pad"] not in asked:
        alone.append(f"{asked[GUARDIAN_FIELDS['pad']][0]} is the only signature, on {GUARDIAN_FIELDS['pad']}: a parent who is the only "
                     "person who signs uses the built-in signature (Electronic_Signature__c, its Printed Name and Date). The guardian's "
                     "own signature fields are only for one who signs beside the respondent")
    return alone + [f"{name} is written by {len(places)} questions ({'; '.join(places)}): the second signer would replace the first one's "
            "answer. A parent or guardian signs and consents on fields of their own, new ones named for the role "
            f"({GUARDIAN_FIELDS['pad']}, {GUARDIAN_FIELDS['print']}, {GUARDIAN_FIELDS['date']}, Guardian_Liability_Waiver__c, "
            "Guardian_Photo_Video_Consent__c)" for name, places in asked.items() if len(places) > 1]


def dropped_signature_problems(plan: dict, ir: dict | None) -> list[str]:
    """A signature in the source is in the plan as a signature pad, at any fidelity, whoever keys the form in."""
    marks = [f for f in (ir or {}).get("fields") or [] if (f.get("signature") or {}).get("part") == "pad"]
    pads = {_bare(f.get("field")) for _, _, _, section, _ in _sections(plan) for f in section.get("fields") or []
            if f.get("control") == "SignaturePad"}
    problems = []
    for who, name in (("respondent", SIGNATURE_FIELDS["pad"]), ("guardian", GUARDIAN_FIELDS["pad"])):
        signed = [f for f in marks if f["signature"].get("who") == who]
        if signed and name not in pads:
            problems.append(f"the source has a signature ({signed[0].get('id')} {signed[0].get('label')!r}) and the plan has no signature pad on "
                            f"{name}: a source signature is never dropped, and never a 'signed paper form received' box or an upload in its "
                            "place, whoever keys the form in")
    return problems


# Drop nothing (issue 622): a question a person sees in the source is on the form. Only these leave the plan's pages:
# a value no person sees (hidden, not rendered, no label); a part asked inside another question that the plan names and
# places (a date's Month, Day and Year, a box that is now one choice of a multi-select: "asked_in", its source id); a
# row of a Repeater or Table the plan places ("row_of", the source id of a question in that section); a certification
# statement a brief never asked for; and card details the payment step takes in their place. Words in a reason are never
# the evidence (issue 626: "Asked in a later application" passed as a part asked inside another question).
NOT_SEEN = ("hidden", "submit", "button", "reset", "image", "password")
# Card details only (issue 626): a membership expiry, a library card or a donation amount under Payment stays on the form.
# Named as a card's own wherever it is asked: its number, security code, name on the card, expiry and billing ZIP
CARD_OWN = re.compile(r"^\W*(?:(?:credit|debit|payment)\s+)?card\s*(?:number|no\b|#|expir|exp\b|billing\s+(?:zip|postal))|"
                      r"^\W*(?:credit|debit)\s+card\b|\bcvv2?\b|\bcvc2?\b|\bcard\s+(?:security|verification)\s+(?:code|number|value)\b|"
                      r"\bname\s+on\s+(?:the\s+)?card\b|\bcard\s*holder(?:'?s)?(?:\s+name)?\b", re.I)
# Named only by the part, so a card's only inside the source's payment or billing section: expiry, security code, billing ZIP
CARD_PART = re.compile(r"^\W*(?:expir(?:y|ation|es)(?:\s+date)?|exp\.?\s*date|mm(?:\s*/\s*yy(?:yy)?)?|yy(?:yy)?|(?:security\s+)?code|"
                       r"(?:billing\s+)?(?:zip|postal)(?:\s+code)?|card\s+number|number\s+on\s+(?:the\s+)?card)\W*$", re.I)
CARD_SECTION = re.compile(r"\b(billing|payment|credit card)\b", re.I)


def seen_in_source(field: dict) -> bool:
    """True when a person filling the source form sees this question: rendered, labelled and not a hidden or system value."""
    kind = str(field.get("input_type") or field.get("tag") or "").lower()
    return kind not in NOT_SEEN and field.get("present_in_rendered_form") is not False and bool(str(field.get("label") or "").strip())


def is_card_detail(field: dict) -> bool:
    """A card's number, expiry, security code, type, name on the card or billing ZIP, or a bank account's number: what Flow Tool Kit's payment step takes,
    never a form field (conversion-rules.md, Payments). A bare "Expiration Date" or "ZIP" counts only in the source's
    payment or billing section; any other question there is the form's own."""
    label = " ".join(str(field.get("label") or "").split())
    paying = bool(CARD_SECTION.search(str(field.get("section_path") or "")))
    return bool(CARD_OWN.search(label) or CARD_PART.search(label) and paying or carddetails.detail(label, paying))


BILLING = (re.compile(PART_LABEL % r"street(?: address)?|address(?:\W+(?:line\W*)?[12])?|(?:apt|apartment|suite|unit)(?: number)?", re.I), *(words for _, words in PART_LABELS))


def billing_part(field: dict) -> bool:
    """A part of an address by its own name: "Billing Street", "City", "ZIP"."""
    return any(words.fullmatch(str(field.get("label") or "").strip(" :*")) for words in BILLING)


def surely_ordinary(field: dict) -> bool:
    """On the closed list of what a payment page asks that is the form's own (conversion-rules.md, Payments): nothing else is put back by a script."""
    return billing_part(field) or bool(carddetails.ordinary(field.get("label"))) and not carddetails.detail(field.get("help_text"), True)


PAY = re.compile(r"\b(pay(?:ment|s|ing)?|card|billing|stripe|checkout|charge)\b", re.I)  # a reason that says the payment takes it


def in_payment(ir: dict | None) -> set:
    """The source ids under a section or a page that names the payment."""
    fields, nodes = (ir or {}).get("fields") or [], {n.get("id"): n for n in (ir or {}).get("structure") or []}

    def named(f: dict) -> bool:
        at, seen = f.get("section_id"), set()
        while at in nodes and at not in seen:
            seen.add(at)
            if CARD_SECTION.search(str(nodes[at].get("label") or "")):
                return True
            at = nodes[at].get("parent_id")
        return any(nodes.get(x) and CARD_SECTION.search(str(nodes[x].get("label") or "")) for x in str(f.get("section_path") or "").split("/")) or bool(
            CARD_SECTION.search(str(f.get("section_path") or "")))
    return {str(f.get("id")) for f in fields if named(f)}


def not_carried(plan: dict, ir: dict | None) -> list[dict]:
    """The questions of the payment part the design left out for the payment, that are neither a card's own nor surely ordinary: named in the reply for the person to
    decide, and put on the form by nobody else (issue 743: "Enter your card number" came back as a question)."""
    by_id, of_card = {str(f.get("id")): f for f in (ir or {}).get("fields") or []}, card_ids(ir)
    here, paying = on_form(plan), None
    out = []
    for drop in plan.get("dropped") or [] if payment_stands_in(plan) else []:
        i = str(drop.get("source_id")) if isinstance(drop, dict) else ""
        if i not in by_id or i in of_card or i in here or drop.get("row_of") or drop.get("left_off") or not PAY.search(str(drop.get("reason") or "")):
            continue
        paying = in_payment(ir) if paying is None else paying
        if i in paying and seen_in_source(by_id[i]) and not surely_ordinary(by_id[i]) and by_id[i] not in out:
            out.append(by_id[i])
    return out


def card_ids(ir: dict | None) -> set:
    """The source ids of a card's own details. A ZIP is the billing address's beside a street, a city or a state of its section (issue 743)."""
    fields = (ir or {}).get("fields") or []
    address = re.compile(PART_LABEL % r"street(?: address)?|address(?: line)?(?: 1)?|city|state(?:\W+province)?|province", re.I)
    beside = {f.get("section_path") for f in fields if f.get("section_path") and address.fullmatch(str(f.get("label") or "").strip(" :*"))}
    return {str(f.get("id")) for f in fields if is_card_detail(f)
            and not (f.get("section_path") in beside and re.search(r"\b(?:zip|postal)\b", str(f.get("label") or ""), re.I) and not CARD_OWN.search(str(f.get("label") or "")))}


def payment_stands_in(plan: dict) -> bool:
    """The plan has the payment step, by the one rule the canvas and the build use (paymentstep.step: an omitted required
    is true). A question about payment is no step: the build writes Payment Required only from plan.payment."""
    return paymentstep.step(plan) is not None


def _placed_in(plan: dict) -> dict:
    """{source id: the section it is placed in}, a Repeater or Table's columns included."""
    found = {}
    for _, section, field in conditions.iter_fields(plan):
        for f in [field] + list((field.get("repeater") or {}).get("columns") or []):
            if f.get("source_id"):
                found.setdefault(str(f["source_id"]), section)
    for page in pages(plan):
        for section in page.get("sections") or []:
            for f in repeat_columns(section) or []:
                if isinstance(f, dict) and f.get("source_id"):
                    found.setdefault(str(f["source_id"]), section)
    return found


def asked_inside(plan: dict, ir: dict | None) -> dict:
    """{a dropped question: the question that asks it now}, from each claim ("asked_in") the code that makes such merges says is its own. Only two do: the starter
    folds a date's Month, Day and Year into one question (starter_plan.is_one_date), and the ladder makes the boxes of one question its choices
    (ladder.is_choice). Any other claim is a question lost: a payment page's billing address was said to be "asked in" the home address (issue 743)."""
    claims: dict = {}
    for drop in plan.get("dropped") or []:
        if isinstance(drop, dict) and drop.get("asked_in") and str(drop["asked_in"]) != str(drop.get("source_id")):
            claims.setdefault(str(drop["asked_in"]), []).append(drop)
    if not claims:
        return {}
    import starter_plan  # here: both read this module
    from . import ladder
    by_id = {str(f.get("id")): f for f in (ir or {}).get("fields") or []}
    asks = {str(f["source_id"]): f for _, s, q in conditions.iter_fields(plan) for f in [q, *((q.get("repeater") or {}).get("columns") or []), *(repeat_columns(s) or [])]
            if isinstance(f, dict) and f.get("source_id")}
    out = {}
    for holder, drops in claims.items():
        parts = {i: by_id[i] for i in [holder, *(str(d.get("source_id")) for d in drops)] if i in by_id}
        if holder not in asks or holder not in by_id:
            continue
        date = starter_plan.is_one_date(asks[holder], list(parts.values()))  # all that says it is in there: a second Year is in no date
        out.update({i: holder for d in drops if (i := str(d.get("source_id"))) in parts and (date or ladder.is_choice(asks[holder], by_id[holder], d, by_id[i]))})
    return out


def held_by(plan: dict, drop: dict, inside: dict, placed: dict | None = None) -> bool:
    """True when a question the plan places really asks this dropped one: inside itself (asked_inside), or as another row ("row_of") of a Repeater or Table section."""
    if str(drop.get("source_id")) in inside:
        return True
    placed, row = _placed_in(plan) if placed is None else placed, drop.get("row_of")
    section = placed.get(str(row)) if row and str(row) != str(drop.get("source_id")) else None
    return bool(section is not None and (section.get("component_type") in REPEATING or section.get("Component_Type__c") in REPEATING
                                         or any((f.get("repeater") or {}).get("columns") for f in section.get("fields") or [])))


def unasked_statement(plan: dict, drop: dict) -> bool:
    """A certification statement a brief's description never asked for (suggestions.UNASKED): only on a brief."""
    from . import suggestions  # noqa: E402  suggestions imports this module
    return drop.get("reason") == suggestions.UNASKED and not has_source_form(plan)


def dropped_visible_problems(plan: dict, ir: dict | None) -> list[str]:
    """Each dropped entry a person saw in the source, refused: a visible question is placed, with its show rule when the
    rule's question is on the form, else asked of everyone and the old rule recorded as a decision. One the person asked to leave out, in a change of the
    design they have seen ("theirs", changes.py), is off. Card details dropped for payment need the payment step in their place."""
    by_id = {str(f.get("id")): f for f in (ir or {}).get("fields") or []}
    placed, inside, of_card = _placed_in(plan), asked_inside(plan, ir), card_ids(ir)
    problems, cards, asks = [], [], {str(f.get("id")) for f in not_carried(plan, ir)}
    boxes = {str(f.get("source_id")) for box in plan.get("left_off") or [] for f in box["section"].get("fields") or []}
    for drop in plan.get("dropped") or []:
        if not isinstance(drop, dict) or str(drop.get("source_id")) in asks:
            continue
        field = by_id.get(str(drop.get("source_id")))
        if str(drop.get("source_id")) in boxes:  # nobody could answer it (emptybox.py): the reply says where it went
            continue
        if field is None or not seen_in_source(field) or held_by(plan, drop, inside, placed) or unasked_statement(plan, drop) or drop.get("theirs"):
            continue
        if str(field.get("id")) in of_card:
            cards.append(field)
            continue
        problems.append(f"dropped {field.get('id')} {field.get('label')!r} ({drop.get('reason') or 'no reason'}): a question the person sees in "
                        "the source is never dropped, a conditional one included. Place it: with its show rule when the rule's question is "
                        "on the form, else asked of everyone (\"always\") or on a question the prefill fills, and the old rule recorded as a decision. "
                        "Only a date's part, or a box that is one choice of a question now, is asked inside another one (asked_in; row_of for a Repeater or Table row). "
                        "A payment left for later takes no question off the form but the card's own: \"payment: later\" in the spec, payment {\"required\": false, \"later\": true} in the plan")
    if cards and not payment_stands_in(plan):
        problems.append(f"dropped {', '.join(repr(f.get('label')) for f in cards)} for the payment step, and the plan has no payment step: "
                        "add it (\"payment: always\", \"payment: when <question> = <value>\", or \"payment: later\" when the person leaves it for later), said on "
                        "the notes board and on no page")
    return problems


def age_rule_problems(plan: dict) -> list[str]:
    """An age rule is the calculated age against a number, with a Not Blank beside it (an empty number compares as 0)."""
    problems = []
    for where, rule in conditions.iter_rules(plan):
        held = rule.get("conditions") or []
        for c in held:
            name = str(c.get("field") or "")
            if BIRTHDATE.search(name) and c.get("operator") in ("<", ">", "<=", ">=", "=="):
                problems.append(f"{where}: {name} {c['operator']} {c.get('value')} compares a birthdate with a fixed date. An age rule is the "
                                "package's calculated age: FlowToolKit__Contact1_Age_Calculated__c (Contact2 for the second person) "
                                "NOTBLANK and < 18")
            if AGE.search(name) and c.get("operator") in ("<", "<=") and not any(
                    str(o.get("field") or "") == name and o.get("operator") == "NOTBLANK" for o in held):
                problems.append(f"{where}: {name} {c['operator']} {c.get('value')} also holds before the birthdate is answered (an empty number "
                                f"compares as 0): add {name} NOTBLANK, joined by AND")
            elif AGE.search(name) and c.get("operator") in ("<", "<=") and rule.get("type") == "OR":
                problems.append(f"{where}: {name} {c['operator']} {c.get('value')} and its NOTBLANK are joined by OR, so either one shows it: "
                                "join them by AND (with other conditions, CUSTOM logic such as OR(AND(1,2),3))")
    return problems


def propose(plan: dict, ir: dict | None) -> list[str]:
    """What an application lacks (form-migrate's suggestion findings: signature, certify, county) goes into the plan's
    `suggestions` as proposed, in place, never into the form. Returns one line per suggestion written."""
    held = {s.get("kind") for s in plan.get("suggestions") or [] if isinstance(s, dict)}
    new = [k for k in dict.fromkeys(f.get("kind") for f in (ir or {}).get("findings") or [] if f.get("source") == "suggestion")
           if k and k not in held]
    if new:
        plan["suggestions"] = list(plan.get("suggestions") or []) + [{"kind": k, "status": "proposed"} for k in new]
    return [f"suggestions: + {k} (proposed)" for k in new]


def suggestion_warnings(plan: dict, ir: dict | None) -> list[str]:
    """A suggestion nobody answered never stops the draft: it is shown as proposed. The build leaves it out, and its question names it."""
    status = {(f"section {s.get('title')}" if s.get("kind") == "section" else s.get("kind")): s.get("status")  # issue 542: one each
              for s in plan.get("suggestions") or [] if isinstance(s, dict)}
    kinds = [*status, *(f.get("kind") for f in (ir or {}).get("findings") or [] if f.get("source") == "suggestion")]
    how = ("It is not drawn on any page, in either look: the For you to decide board and the run's closing lines ask it once, in "
           "plain words, and it goes in only on a yes (Q59, issue 487)")
    return [f"suggestions: {k} is proposed and nobody has answered it. {how}; build-template leaves it out until it is approved"
            for k in dict.fromkeys(kinds) if k and status.get(k) not in ("approved", "declined")]


def source_header_problems(plan: dict) -> list[str]:
    """With a source form that has its own heading (source.header: organization, tagline, label, logo) and the original look,
    the banner carries it: the organization's name and tagline in the title or subtitle, and its logo as an image asset
    (images.logo or assets.logo, cut from the source when the brand kit has none). Warnings: the build still runs."""
    head = (plan.get("source") or {}).get("header") or {}
    if not head or not has_source_form(plan) or fidelity(plan) != "original":
        return []
    banner = (plan.get("template") or {}).get("banner") or {}
    shown = " ".join(str(banner.get(k) or "") for k in ("title", "subtitle", "tags")).lower()
    out = []
    for key in ("organization", "tagline", "label"):
        if head.get(key) and str(head[key]).lower().rstrip(".") not in shown:
            out.append(f"source.header.{key} {head[key]!r} is not in the banner: the form should look like the original, so put it "
                       "in template.banner (title, subtitle or tags)")
    if head.get("logo") and not ((plan.get("images") or {}).get("logo") or (plan.get("assets") or {}).get("logo")):
        out.append("the source shows a logo but the plan has none: cut it from the source into images.logo (brand-kit uploads it as "
                   "an Asset File, and build-template sets the template's Logo Override)")
    return out


PAPER = ("photo", "image", "pdf", "paper", "docx", "word")


def source_pages(ir: dict | None, platform: str = "") -> int:
    """How many pages the source has: its page entries in ir.json's structure; a paper source (a photo, scan, PDF or
    document) that names none is one page. 0 when unknown (a web form whose reader did not record pages)."""
    if not ir:
        return 0
    n = sum(1 for part in ir.get("structure") or [] if part.get("tag") == "page")
    return n or (1 if platform.lower() in PAPER else 0)


def page_structure_problems(plan: dict, ir: dict | None) -> list[str]:
    """With the original look (source_fidelity original) the plan keeps the source's page count: a one-page paper form is
    one page. More pages than the source is a Flow Tool Kit design change, so it needs optimised (or the partner's own
    request, recorded as plan["keep_pages"] with the reason). Optimised forms follow the house structure and are not checked."""
    if not has_source_form(plan) or fidelity(plan) != "original" or plan.get("keep_pages"):
        return []
    n_source, n_plan = source_pages(ir, (plan.get("source") or {}).get("platform") or ""), len(pages(plan))
    if n_source and n_plan > n_source:
        return [f"{n_plan} pages, but the source has {n_source} and the partner wants the form to look like the original: keep "
                f"{n_source} page{'s' if n_source > 1 else ''} (its blocks as sections), or ask; with their answer, set keep_pages "
                "to the reason, or record source_fidelity optimised"]
    return []


# ---------------------------------------------------------------- the original look, checked (a paper form's review)
REPEATING = ("Repeater", "Table")
OTHER_VALUES = ("other", "other (please specify)", "other (specify)")


def large(field: dict):
    """The field's large width: a column count, or "shrink" (content width; the next field follows on the same row)."""
    return (field.get("widths") or [12])[0]


def _sections(plan: dict):
    for p, page in enumerate(pages(plan)):
        for s, section in enumerate(page.get("sections") or []):
            yield p, s, page, section, f"pages[{p}].sections[{s}] ({section.get('Header_Title__c') or section.get('Title__c') or 'untitled'})"


def _norm(text) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(text or ""))).split()).rstrip(":").strip().casefold()


def row_problems(plan: dict, ir: dict | None = None) -> tuple[list[str], list[str]]:
    """With the original look, the fields the source prints on one line stay on one grid row (field `source_row`, the
    line's number on the page). A row whose large widths pass 12 splits the source's line; a row short of 12 lets the next
    line's first field climb onto it. Known-length answers (a date, a phone, a ZIP) stay narrow so free text gets the room.
    Not for a section that reuses a component: its widths are the component's, not the plan's to change (issue 816)."""
    errors, warnings = [], []
    if not is_original(plan):
        return errors, warnings
    recorded = False
    reused = {c.get("key") for c in plan.get("components") or [] if c.get("decision") == "reuse"}
    for _, _, _, section, where in _sections(plan):
        runs: list[tuple] = []
        for field in section.get("fields") or []:
            if is_address_part(field):
                continue
            row = field.get("source_row")
            recorded = recorded or row is not None
            if runs and row is not None and runs[-1][0] == row:
                runs[-1][1].append(field)
            else:
                runs.append((row, [field]))
        for i, (row, run) in enumerate(runs if section.get("component") not in reused else []):
            if row is None or any(not isinstance(large(f), int) for f in run):
                continue  # no source line recorded, or a shrink width: content decides the row
            total = sum(large(f) for f in run)
            labels = ", ".join(repr(f.get("label")) for f in run)
            if total > 12:
                errors.append(f"{where}: the source prints {labels} on one line (source_row {row}), but their large widths add up to {total} "
                              "of 12, so the line splits; narrow the known-length answers (date, phone, ZIP) and let the free text take the rest")
            nxt = runs[i + 1][0] if i + 1 < len(runs) else None
            if total < 12 and nxt is not None and nxt != row:
                errors.append(f"{where}: the source line {row} ({labels}) fills {total} of 12 columns, so the first field of line {nxt} "
                              "joins it; widen the line's free-text field until it fills the row")
    if not recorded and any(section.get("fields") for _, _, _, section, _ in _sections(plan)):
        read = [f for f in (ir or {}).get("fields") or [] if f.get("source_row", f.get("row")) not in (None, "")]
        if ir is not None and not read:
            # The read holds no line for any question (a web form's read has none). Nothing here asks for another look
            # at the source: a second read of a form link after the canvas is up costs the person a minute (#419)
            warnings.append("the source's read records no line for any question, so the questions keep the house widths. Never open or read "
                            "the source again for its rows: if the person says two questions sit side by side, give both that source_row")
        else:
            warnings.append("no field records its source_row: with the original look, copy each question's source_row from the read "
                            "(ir.json), so the drawing keeps the source's rows (fields side by side stay side by side). Never open or read "
                            "the source again for them")
    return errors, warnings


# ---------------------------------------------------------------- what an organization reads, changes and opens
ORDINAL = re.compile(r"(?:#\s*)?\b(?:\d{1,2}|first|second|third|fourth|fifth)\b", re.I)
PERSON_BLOCKS = re.compile(r"Contact[12]_|Electronic_Signature|Guardian_")  # people the package holds on fields of their own
DOCUMENT = re.compile(r"\b(agreement|waiver|polic(?:y|ies)|terms(?: and conditions| of (?:use|service))?|code of conduct|handbook|guidelines)\b", re.I)
LINK = re.compile(r"href=|https?://|\bwww\.|\b[\w-]+\.(?:org|com|net|gov|edu)/", re.I)
ASSENT = re.compile(r"\b(?:read|agree|accept|acknowledge|review|understand|abide|follow)", re.I)
TEXT_WORDS = 80  # a section text this long holds the document it names itself
INTRO_WORDS = 60  # an intro page's description: what it is, who it is for, what to expect, what to have ready


def _uncounted(text) -> str:
    return " ".join(ORDINAL.sub(" ", _norm(text)).split())


def _copies(labels: list) -> dict:
    """Labels that differ only by a number or an ordinal ("Reference 1 name", "Second reference name"), by what is left."""
    found: dict = {}
    for label in labels:
        marks = ORDINAL.findall(str(label or ""))
        if marks:
            found.setdefault(_uncounted(label), set()).add(marks[0].casefold().lstrip("# "))
    return {key: marks for key, marks in found.items() if len(marks) > 1}


def fixed_copy_warnings(plan: dict) -> list[str]:
    """A list an organization may want longer or shorter (references, household members, past jobs) drawn as fixed copies
    of the same questions: two sections that differ only by a number, or one section asking two or more questions per
    numbered copy. One Repeater holds it, with its minimum and maximum (standards/repeating-rows.md). With the original
    look the source's blocks stay as printed; people the package keeps on fields of their own (Contact 1 and 2) are not a list."""
    if is_original(plan):
        return []
    out = []
    named = lambda s: s.get("Header_Title__c") or s.get("Title__c") or ""
    people = lambda fields: any(PERSON_BLOCKS.search(str(f.get("field") or "")) for f in fields)
    for p, page in enumerate(pages(plan)):
        sections = [s for s in page.get("sections") or [] if s.get("component_type") not in REPEATING]
        for key in _copies([named(s) for s in sections]):
            group = [s for s in sections if ORDINAL.search(named(s)) and _uncounted(named(s)) == key]
            asked = {tuple(sorted(_uncounted(f.get("label")) for f in s.get("fields") or [])) for s in group}
            if len(asked) == 1 and next(iter(asked)) and not people([f for s in group for f in s.get("fields") or []]):
                out.append(f"page {p + 1}: {', '.join(repr(named(s)) for s in group)} ask the same questions as fixed copies: make them one Repeater "
                           "section with its minimum and maximum (build-repeater's section command), so the organization sets how many")
        for s in sections:
            copies = _copies([f.get("label") for f in s.get("fields") or []])
            if len(copies) > 1 and not people(s.get("fields") or []):
                out.append(f"page {p + 1} ({named(s) or 'untitled'}): {', '.join(sorted(copies))} are asked as numbered copies: make one copy a "
                           "Repeater section with its minimum and maximum (build-repeater's section command), so the organization sets how many")
    return out


def bare_reference_warnings(plan: dict) -> list[str]:
    """Agreement to an agreement, waiver, policy or terms the page neither links to nor holds: link it, or put its text in a
    section's rich_text with rich_text_collapsed (a closed accordion), whichever the source gives; with neither, ask."""
    out = []
    for p, page in enumerate(pages(plan)):
        sections = page.get("sections") or []
        texts = [str(t) for s in sections for t in [s.get("rich_text")] + [f.get(k) for f in s.get("fields") or []
                                                                                  for k in ("attestation_text", "help", "label")] if t]
        body = str(page.get("Details__c") or "")  # the page's body text, shown above its sections
        # Held: a link (an <a href> or an address), or the text itself: in the page body, closed under its title, long, or under a title naming it
        held = any(LINK.search(t) for t in texts + [body]) or len(_norm(body).split()) >= TEXT_WORDS or any(
            s.get("rich_text_collapsed") or len(_norm(s.get("rich_text")).split()) >= TEXT_WORDS
            or (s.get("rich_text") and DOCUMENT.search(str(s.get("Header_Title__c") or s.get("Title__c") or ""))) for s in sections)
        named = sorted({m.group(1).casefold() for t in texts if ASSENT.search(t) for m in DOCUMENT.finditer(t)})
        if named and not held:
            out.append(f"page {p + 1} ({page.get('Page_Label__c') or 'no label'}): it asks for agreement to the {' and the '.join(named)}, and the page "
                       "neither links to it nor holds its text: link it (an <a href> in the section text) or put its text in a section's rich_text with "
                       "rich_text_collapsed, whichever the source gives; with neither, ask for it in questions")
    return out


def intro_problems(plan: dict) -> list[str]:
    """A page with no questions is an intro or about page, and it is never empty: its detailed description, written from the
    website, the source or the documents given, is in a section's rich_text or the page's body text (Details__c, which the
    form shows above the sections: formTemplatePage). Both are drawn and built. With the original look only the source's
    words, so it needs some, not a length."""
    out = []
    for p, page in enumerate(pages(plan)):
        sections = page.get("sections") or []
        if any(s.get("fields") or s.get("component_type") or s.get("Component_Type__c") for s in sections):
            continue
        words = sum(len(_norm(s.get("rich_text")).split()) for s in sections) + len(_norm(page.get("Details__c")).split())
        # The source decides content: a page whose words are carried from the source as they are (rich_text_source, written
        # by the starter's info_pages) needs only some words, in either look; text the chat writes itself keeps the minimum
        carried = any(_norm(s.get("rich_text")) and _norm(s.get("rich_text")) == _norm(s.get("rich_text_source")) for s in sections)
        if words < (1 if is_original(plan) or carried else INTRO_WORDS):
            out.append(f"page {p + 1} ({page.get('Page_Label__c') or 'no label'}) asks no questions, so it is an intro page, and its text has {words} "
                       f"words: write its detailed description ({INTRO_WORDS} words or more: what it is, who it is for, what to expect, what to have "
                       "ready) from the website, the source or the documents given, in a section's rich_text or the page's Details__c")
    return out


def address_problems(plan: dict) -> list[str]:
    """Every address is Flow Tool Kit's Address component (its address section, with search), the one standing exception to
    the original look: Street, City, ZIP typed as plain questions are stopped unless the partner asked for a custom
    address (keep custom_address, with the reason in decisions)."""
    if kept(plan, "custom_address"):
        return []
    problems = []
    for _, _, _, section, where in _sections(plan):
        loose = [(f, addressparts.loose_part(f)) for f in section.get("fields") or []]
        loose = [(f, part) for f, part in loose if part]
        if loose:
            named = ", ".join(f"{f.get('label')!r} ({part})" for f, part in loose)
            problems.append(f"{where}: {named} are address parts built as plain questions. Every address is the Address component (a row "
                            "and its five parts in an address section), the original look included: it is the one exception to following the "
                            "source. An apartment goes on the Street line; a part the component lacks, such as County, stays its own field "
                            "beside it. Only a partner's request for a custom address keeps them apart: keep custom_address, with the reason")
    return problems


def name_problems(plan: dict) -> list[str]:
    """A person's whole name asked as one question on Contact's or Lead's Name. Salesforce builds that Name from First Name
    and Last Name and a form cannot save it, so a build has to ask two questions instead: drawn that way on the canvas
    before the yes, never split after it."""
    problems = []
    for _, _, _, section, where in _sections(plan):
        for f in section.get("fields") or []:
            obj = str(f.get("object") or section.get("object") or "").removeprefix("FlowToolKit__")
            if obj in ("Contact", "Lead") and _bare(f.get("field")) == "Name":
                problems.append(f"{where}: {f.get('label')!r} is {obj}'s Name, which a form cannot save (Salesforce builds it from First Name and "
                                "Last Name). Ask First name and Last name as two questions (FirstName, LastName) so the canvas shows the form "
                                "that is built; with the original look they share the source's line, and the split is a changes_from_source entry")
    return problems


def address_section_problems(plan: dict) -> list[str]:
    """An address and other questions in one section. The package draws an address only in its own address section (the
    build splits it out), and County is never one of its parts, so a question beside the address is its own section,
    as the form shows it. An error with the original look, a warning otherwise. Either way it is changed in the design
    and drawn before the yes: a build that moves it after the yes builds a form nobody approved (issue 313)."""
    if is_original(plan):
        return []  # the original look keeps an address inside the source's own section, drawn there and built as its inner address section
    problems = []
    for _, _, _, section, where in _sections(plan):
        fields = section.get("fields") or []
        others = [f for f in fields if not addressparts.plan_variant(f)]
        if others and any(addressparts.plan_variant(f) == "Address" for f in fields):
            problems.append(f"{where}: {', '.join(repr(f.get('label')) for f in others)} sit in the address's section. An address section holds "
                            "only its address (County is never one of its parts): put the other questions in their own section beside it, "
                            "in the design and drawn before the yes, never at the build")
    return problems


# ---------------------------------------------------------------- paid placement: a record's answers on its own object
# The packaged Form Submission field each answer stands for, and the field it is on the record's own object (the map target
# and the field the section is built on). Demographics, long answers and the form's own fields are not here: they stay on
# Form Submission by the mapping preference, and the object has no field of its own for most of them.
# The targets are the catalog's own, on each part of a common section (patterns.targets), never listed here. The
# Account's Website is left out here, as before: a website asked on Form Submission stays there.
OWN_FIELDS = {"Contact": {k: v for k, v in patterns.targets("Contact").items() if not k.startswith("Contact2_")},
              "Account": {k: v for k, v in patterns.targets("Account").items() if k != "Website__c"}}
# Read by the packaged field, never by the label: on 86 stored plans every "Phone" or "Email" asked on a generic slot or a
# field of its own was another person's (an emergency contact, a reference), never the respondent's.
# Words that name a person other than the respondent. "Parent" and "guardian" are not here: on a youth form the parent who
# fills it in is the form's Contact 1 (the child is Contact 2); a parent block after the respondent's own is caught as a
# Contact 1 block placed twice.
OTHER_PERSON = re.compile(r"\b(?:emergency|references?|referee|second|alternate|co-?applicant|spouse|other parent|contact ?2|"
                          r"additional contact)\b", re.I)


def other_person(section: dict, hits: list, others: dict) -> bool:
    """Whether these questions, on the applicant's own fields, ask about somebody else: the section's title or their own
    labels say so, or the questions beside them do (`others`, otherparty.of_plan). Another person's question elsewhere in
    the section says nothing about them: a "Reference Phone" at the end of About You stopped the draw on First Name (issue 666).
    `common contact` is who fills in the form, whatever the section is called (issue 828)."""
    if patterns.named_as(section)[:1] == ["contact"]:
        return any(id(f) in others for f in hits)
    words = [str(section.get("Header_Title__c") or section.get("Title__c") or "")] + [str(f.get("label") or "") for f in hits]
    return bool(OTHER_PERSON.search(" ".join(words))) or any(id(f) in others for f in hits)


def eligible_objects(plan: dict) -> list[str]:
    """The records whose own questions belong on them (intake.objects): what the check asks and what a placement may move, one answer
    for both. A household's Account is not the organization, so an employer's name never becomes its name."""
    intake = plan.get("intake") or {}
    known = {str(o).removeprefix("FlowToolKit__") for o in intake.get("objects") or []}
    household = intake.get("household") or (plan.get("template") or {}).get("Account_Record_Type__c") in ("HH_Account", "Household")
    return [o for o in OWN_FIELDS if o in known and not (o == "Account" and household)]


def record_questions(plan: dict) -> tuple[list, list, list]:
    """Each section that asks a record's own questions on Form Submission, as (where, section, object, [question]): the respondent's,
    another person's on the first Contact, and another organization's on the applicant's own."""
    components = {c.get("key"): c for c in plan.get("components") or []}
    # The Contact block fields already placed: on Form Submission, or as map targets of a form on Contact
    placed = {str(t).removeprefix("FlowToolKit__") for c in components.values() if c.get("object") == "Contact"
              for t in ((c.get("form_template_mapping") or {}).get("fields") or {}).values()}
    found, others, elsewhere, others_asked = [], [], [], otherparty.of_plan(plan)
    for _, _, _, section, where in _sections(plan):
        if section.get("Component_Type__c") in REPEATING or section.get("component_type") in REPEATING:
            continue  # each row is a record of its own (household members convert as Contact 2), not the respondent
        for obj in eligible_objects(plan):
            # A packaged block field is a Form Submission field whatever object the row names: Contact has no
            # Contact1_Email__c, so a row "object Contact, field Contact1_Email__c" still asks it on Form Submission
            asked = [f for f in section.get("fields") or [] if str(f.get("field") or "").removeprefix("FlowToolKit__") in OWN_FIELDS[obj]]
            held = [f for f in asked if str(f.get("source_id") or f.get("field") or f.get("label")) in (section.get("held_together") or [])]  # placing.together
            if obj == "Contact":
                placed |= {str(f["field"]).removeprefix("FlowToolKit__") for f in held}
            asked = [f for f in asked if not any(f is h for h in held)]
            names = {str(f["field"]).removeprefix("FlowToolKit__") for f in asked}
            if not asked:
                continue
            if obj == "Contact" and (other_person(section, asked, others_asked) or placed & names):
                others.append((where, section, obj, asked))
            elif obj == "Account" and other_person(section, asked, others_asked):
                elsewhere.append((where, section, obj, asked))
            else:
                found.append((where, section, obj, asked))
            if obj == "Contact":
                placed |= names
    return found, others, elsewhere


def placement_problems(plan: dict) -> tuple[list[str], list[str]]:
    """The mapping preference, both editions: a question about a record of a known object (intake.objects) is asked on a
    form built on that object, with Form Template Mapping to the packaged Form Submission field it stands for, so the
    packaged conversion fills it and no conversion rule changes. A section that asks the respondent's name, email, phone,
    birthdate or address (Contact) or an organization's name (Account) on Form Submission fields stops, naming each
    question. Contact and Account are allowed on the free edition, and so is Form Submission, so the map works there as on
    paid; an object the free edition does not allow (Opportunity, your own) is not read here and keeps Form Submission and
    the Transform. A person's recorded choice (keep submission_placement, the reason in decisions) passes with one warning.
    A second person (an emergency contact, a reference, or a Contact 1 block placed twice) is never told to go on the form's
    Contact: the words point to the Contact 2 block or a second Contact form with its own lookup. A plan that was built
    (build.template_id) is warned, never stopped: its conversion flow already reads the Form Submission fields."""
    said = lambda rows: [(where, obj, [f"{f.get('label')!r} ({(name := str(f['field']).removeprefix('FlowToolKit__'))}, {obj}.{OWN_FIELDS[obj][name]})"  # noqa: E731
                                       for f in asked]) for where, _, obj, asked in rows]
    found, others, elsewhere = map(said, record_questions(plan))
    if not found and not others and not elsewhere:
        return [], []
    errors, warnings = [], []
    template_id = (plan.get("build") or {}).get("template_id")
    for where, _, hits in others:  # a second person written into the form's own Contact
        (warnings if template_id else errors).append(
            f"{where}: {', '.join(hits)} ask about another person on the Contact 1 fields, which are the form's own Contact: the "
            "conversion would write this person over that Contact. Put them on the Contact 2 block (the Contact2_ fields), or on a "
            "second form on Contact whose Form Template Mapping applies to its own Form Submission lookup; never on the first Contact")
    for where, _, hits in elsewhere:  # another organization written over the applicant's own
        (warnings if template_id else errors).append(
            f"{where}: {', '.join(hits)} ask about another organization on the applicant's own Company fields: the conversion would "
            "save it as their Account. Use the org's field for that organization, or a new one named for it")
    if found and template_id:
        asked = sum(len(h) for _, _, h in found)
        warnings.append(f"This form is built (build.template_id {template_id}): {asked} question(s) about "
                        f"{' and '.join(sorted({o for _, o, _ in found}))} keep their Form Submission fields ("
                        f"{'; '.join(w for w, _, _ in found)}), because its conversion flow already reads them. To move them to a "
                        "mapped form when the person wants to: build those sections on that object with their Form Template Mapping, "
                        "each field mapped to the packaged field named here, and rebuild; its answers then reach the same records")
        return errors, warnings
    if found and kept(plan, "submission_placement"):
        # Only a decision about this placement counts: an unrelated reason (the original look, a page count) is no choice
        about = [d for d in plan.get("decisions") or [] if isinstance(d, dict) and str(d.get("why") or "").strip()
                 and re.search(r"form submission|contact ?1|placement|form template mapping|conversion",
                               f"{d.get('what')} {d.get('why')}", re.I)]
        if about:
            asked = sum(len(h) for _, _, h in found)
            return errors, [f"{asked} question(s) about {' and '.join(sorted({o for _, o, _ in found}))} stay on Form Submission "
                            f"by a decision in the plan (keep submission_placement): {str(about[-1]['why']).strip()}"]
    for where, obj, hits in found:
        errors.append(f"{where}: {', '.join(hits)} {'is' if len(hits) == 1 else 'are'} about the {obj} but sit on Form Submission. "
                      f"Build this section on {obj} (a form on the {obj} object) with its Form Template Mapping: each {obj} field "
                      "mapped to the packaged Form Submission field it stands for (the field named here), so the packaged conversion fills "
                      f"the {obj} and no conversion rule changes, on the free edition as on paid. The original look decides how the "
                      "form looks, never where its answers go. Long answers, demographics, survey responses and questions that drive the "
                      "form stay on Form Submission. keep submission_placement only when the person asked for Form Submission in their own "
                      "words, with those words in decisions; never to get past this check")
    return errors, warnings


def other_objects(plan: dict) -> list:
    """Each section with questions that save to another object than its own: (where, section, component, its object, [question],
    whether every question of it saves to that one other object)."""
    components, out = {c.get("key"): c for c in plan.get("components") or []}, []
    for _, _, _, section, where in _sections(plan):
        comp = components.get(section.get("component")) or {}
        if comp.get("decision") in ("reuse", "update", "flow-section", "custom-lwc"):
            continue
        asked = [f for f in section.get("fields") or [] if f.get("object") and f.get("field") and not addressparts.plan_variant(f)]
        own = str(comp.get("object") or section.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__")
        other = [f for f in asked if str(f["object"]).removeprefix("FlowToolKit__") != own]
        if other:
            out.append((where, section, comp, own, other, len(other) == len(section.get("fields") or []) and len({f["object"] for f in other}) == 1))
    return out


def mixed_object_problems(plan: dict) -> tuple[list[str], list[str]]:
    """One section saves to one object: a question whose own object is not its section's cannot be built there (the build
    looks its field up on the section's object and does not find it). Said before the canvas, so the drawing the person
    approves is the one that is built (issue 652). spec_plan.py splits such a section itself; a show rule that ties the two
    parts together, or a plan written by hand, reaches this."""
    built = (plan.get("build") or {}).get("template_id")
    errors, warnings = [], []
    for where, _, _, own, other, whole in other_objects(plan):
        if whole:
            (warnings if built else errors).append(
                f"{where}: every question saves to {str(other[0]['object']).removeprefix('FlowToolKit__')}, and this section saves to {own}: "
                "write the questions' object as the section's component's own `object`. Do it before the canvas is drawn")
        else:
            (warnings if built else errors).append(
                f"{where}: {', '.join(repr(f.get('label') or f['field']) for f in other)} {'save' if len(other) > 1 else 'saves'} to "
                f"{' and '.join(sorted({str(f['object']).removeprefix('FlowToolKit__') for f in other}))}, and this section saves to {own}. One "
                "section saves to one object: put them in a section of their own right under it, on their own object, and give a "
                "question shown by an answer in the other section its rule on that new section. Do it before the canvas is drawn, "
                "and name it in changes_from_source")
    return errors, warnings


# ---------------------------------------------------------------- a framed section's questions stay in its frame
PAGE_NAME = re.compile(r"^page \d+$", re.I)
SHARED = ("reuse", "update", "extend", "shared-new")


def source_places(ir: dict | None, unplaced: bool = False) -> dict:
    """Per source id, the section the source puts the question in, where the read knows it: a fillable PDF's read knows
    only the page its box is on, which says nothing about a frame. `unplaced` (the original look): where the read knows
    sections, a question it found outside every one of them is placed too, at "" (the source prints it outside the
    frames, so it stands outside them on the form)."""
    places = {str(f.get("id")): f["section_path"] for f in (ir or {}).get("fields") or []
              if f.get("id") and f.get("section_path") and not PAGE_NAME.match(str(f["section_path"]).strip())}
    if unplaced and places:
        places.update({str(f["id"]): "" for f in (ir or {}).get("fields") or [] if f.get("id") and not f.get("section_path")})
    return places


def same_section(section: dict, frame: dict, places: dict) -> bool | None:
    """Whether the source puts these questions in the frame's own section: True, False (another section), or None when
    its read does not say, or only says they share an outer section ("Driving > License" beside "Driving > Vehicles")."""
    def found(fields):
        ids = [str(f.get("source_id") or "") for f in fields or []]
        return {places[i] if i in places else next((path for key, path in places.items() if i.startswith(key + "_")), None) for i in ids if i}
    theirs, its = found(section.get("fields")), found(frame.get("fields"))
    if not theirs or not its or None in theirs | its:
        return None
    if theirs & its:
        return True
    outer = {path.split(" > ")[0] for path in theirs} & {path.split(" > ")[0] for path in its}
    return None if outer else False


def reads(rule: dict | None, fields: list) -> bool:
    """Whether a rule reads one of these questions."""
    return controller.reads(rule, fields)


def same_rule(a: dict | None, b: dict | None) -> bool:
    shape = lambda r: [r.get("type"), r.get("mode") or "showWhen", rulelogic.tidy(r.get("custom")),  # noqa: E731
                       [(c.get("field"), c.get("operator"), str(c.get("value"))) for c in r.get("conditions") or []]]
    return shape(rulelogic.asked(a or {})) == shape(rulelogic.asked(b or {}))


def own_place(section: dict) -> bool:
    """A section that stands on its own by design: a title, a Flow, a component, a repeating section, a divider, a survey
    card, an address (the package draws each in its own section), or no questions at all."""
    return bool(section.get("Header_Title__c") or section.get("Component_Type__c") or section.get("component_type")
                or section.get("divider_above") or section.get("Field_Set_Show_Divider__c") or section.get("Survey_Section__c")
                or section.get("Section_Frame__c") not in (None, "clean") or not section.get("fields")
                or any(addressparts.plan_variant(f) for f in section["fields"]))


def is_frame(section: dict) -> bool:
    return bool(section.get("Header_Title__c") and section.get("Section_Frame__c") in ("box", "shadow") and section.get("fields")
                and not any(addressparts.plan_variant(f) for f in section["fields"]))


def outside_frame(section: dict, above: dict, places: dict | None = None, between: list | None = None) -> bool:
    """Questions in a headerless, unframed section under a framed, titled one, cut off from its frame: plain ones, and a
    follow-up whose rule reads a question of the frame (or of a block under it that is cut off too, `between`) or repeats
    the frame's own rule. Where the source's read knows its sections (`places`), they decide instead.
    Not a question or note with its own text and no rule, a follow-up on a question somewhere else, or a section that
    stands on its own by design (own_place)."""
    if own_place(section) or not is_frame(above):
        return False
    rule = section.get("condition")
    if section.get("rich_text") and not rule:
        return False
    known = same_section(section, above, places or {})
    if known is not None:
        return known
    if rule:
        asked = list(above["fields"]) + [f for s in between or [] for f in s.get("fields") or []]
        return reads(rule, asked) or bool(above.get("condition")) and same_rule(rule, above["condition"])
    return not above.get("condition")


def frame_can_hold(section: dict, frame: dict, plan: dict) -> bool:
    """Whether the frame's section can take these questions as its own fields: one object, no matrix or rows that repeat
    (those hold only their own), and a component other forms do not share (its follow-up goes right after it)."""
    by_key = {c.get("key"): c for c in plan.get("components") or []}
    comp = by_key.get(frame.get("component")) or {}

    def objects(s):
        own = (by_key.get(s.get("component")) or {}).get("object") or s.get("object")
        return {str(f.get("object") or own or "Form_Submission__c").removeprefix("FlowToolKit__") for f in s.get("fields") or []}
    own_rows = any(part.get("inner_type") or part.get("component_type") in REPEATING for part in (section, frame))
    return objects(section) == objects(frame) and not own_rows and comp.get("decision") not in SHARED


def asks_consent(section: dict) -> bool:
    """A consent, whose text is its own section's by the form-type rules (one consent, one section)."""
    return any(f.get("control") in ("Checkbox", "SignaturePad") for f in section.get("fields") or [])


def second_person(section: dict) -> bool:
    """A parent, guardian or co-signer's own questions, each on a Contact 2 or guardian field: the form-type rules give
    that person a section of their own, shown by its rule."""
    names = [_bare(f.get("field")) for f in section.get("fields") or [] if f.get("field")]
    return bool(names) and all(name.startswith(("Contact2_", "Guardian_")) for name in names)


def frame_problems(plan: dict, ir: dict | None = None) -> tuple[list[str], list[str]]:
    """Every block of questions that falls outside the frame it belongs to, named. A block under a frame is measured
    against that frame through the follow-ups in between, so a follow-up never hides the question after it. A block the
    source itself prints outside the frame says so in `outside_frame`, and is named in a warning."""
    errors, warnings = [], []
    original = is_original(plan)
    places = source_places(ir, unplaced=original)
    for p, page in enumerate(pages(plan)):
        frame, between = {}, []
        for s, section in enumerate(page.get("sections") or []):
            out = outside_frame(section, frame, places, between)
            where = (f"page {p + 1} ({page.get('Page_Label__c') or 'no label'}), section {s + 1} "
                     f"({section.get('Header_Title__c') or section.get('Title__c') or 'untitled'})")
            reason, title = str(section.get("outside_frame") or "").strip(), frame.get("Header_Title__c")
            if out and reason:
                warnings.append(f"{where}: its questions stand outside the frame of {title!r} above on purpose: {reason}")
                frame, between = {}, []
            elif out:
                rule, note = section.get("condition"), section.get("rich_text")
                hides = frame.get("condition")
                how = "Put them in that section's fields"
                if rule and not (hides and same_rule(rule, hides)):
                    how += ", in the source's order, each with this section's rule as its own condition"
                elif hides and not rule:
                    how += (". They are always asked, so that section's rule moves to its other questions first, or it would hide these too")
                if note:
                    how += "; this section's text becomes the first one's help"
                # A frame that hides cannot take a block shown by a rule of another kind: every question would have a rule, and
                # the package draws a section's frame whatever its questions do, so the box could stand empty
                empty = hides and rule and not same_rule(rule, hides) and not reads(rule, frame["fields"])
                holds = frame_can_hold(section, frame, plan) and not empty
                if second_person(section):
                    if original:
                        warnings.append(f"{where}: the second person's questions stand under the frame of {title!r}, in the section of their own the rules "
                                        f"give them, which is right. Only to keep them in that box as the source has them: {how[0].lower()}{how[1:]}")
                else:
                    stop = original and (holds or not (rule or between))
                    (errors if stop else warnings).append(
                        f"{where}: its questions fall outside the frame of {title!r} above, on the canvas and on the built form. {how}, or give this "
                        "section its own title and frame. When the source prints them outside that frame, or the person says it is meant, say so in "
                        "outside_frame")
                between.append(section)
            elif (original and not own_place(section) and section.get("rich_text") and not section.get("condition") and not asks_consent(section)
                    and is_frame(frame) and same_section(section, frame, places)):
                warnings.append(f"{where}: the source puts its questions in {title!r}, and they stand outside that frame. Put them in that section's "
                                "fields, with this section's text as their label or help")
                frame, between = {}, []
            elif is_frame(section):
                frame, between = section, []
            elif own_place(section) or section.get("rich_text") and not section.get("condition"):
                frame, between = {}, []
            elif frame and same_section(section, frame, places) is False:
                frame, between = {}, []  # the source's own next section, drawn with no title or frame
    return errors, warnings


def title_problems(plan: dict) -> tuple[list[str], list[str]]:
    """A section's number written twice: a badge the source prints beside the words, copied into the title that already
    says it ("1 Section 1: Driving"). What a script cannot tell ("1 Section 1 Review") is asked, never changed. A title
    that really repeats its number says why in title_number. With no source form nothing prints a badge: warnings. What an
    image does not show is an unknown listed with the draft, so there it is a warning too."""
    problems, unknown = [], []
    image = str((plan.get("source") or {}).get("platform") or "").lower() in sectiontitles.IMAGES
    for p, page in enumerate(pages(plan)):
        seen = set()
        named = [(f"pages[{p}]", page, "Page_Label__c"), (f"pages[{p}].header", page.get("header") or {}, "title")]
        for s, section in enumerate(page.get("sections") or []):
            named += [(f"pages[{p}].sections[{s}]", section, key) for key in ("Header_Title__c", "Title__c", "inner_title", "Divider_Title__c")]
        for where, part, key in named:
            sure = sectiontitles.once(part.get(key))
            title = sure or sectiontitles.perhaps(part.get(key))
            if not title or (where, title) in seen or str(part.get(sectiontitles.KEY) or "").strip():
                continue
            seen.add((where, title))
            words = f"{where}: {key} {sectiontitles.plain(part[key])!r}"
            if sure:
                problems.append(f"{words} has its number twice. A number printed as a badge beside words that already say it is not written again: "
                                f"the title is {title!r}. When the person says the number is meant, say so in {sectiontitles.KEY}")
            elif image:
                unknown.append(f"{words} may have its number twice. Look at the image: a badge is left out (then the title is {title!r}), and a number "
                               f"that is part of the title is said in {sectiontitles.KEY}. When it does not show, keep it as read and list it as an unknown "
                               "with the draft")
            else:
                problems.append(f"{words} may have its number twice. Look at the source, and ask the person when it does not settle it: is the first "
                                f"number a badge (then the title is {title!r}), or part of the title (then say so in {sectiontitles.KEY})?")
    return (problems, unknown) if has_source_form(plan) else ([], problems + unknown)


def approved_additions(plan: dict) -> set:
    return {str(c.get("source_id")) for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("approved") and c.get("source_id")}


def invented_problems(plan: dict, ir: dict | None = None) -> tuple[list[str], list[str]]:
    """With the original look nothing is added that the source does not show: no question (a value the system needs, such as
    a household's name, is derived in the conversion instead), no section subtitle (the run's line of context is for the
    optimised look and a brief only: Q58, issue 486), and no page description or help text of our own. A question the partner agreed to add is listed in changes_from_source with its source_id and approved true;
    a subtitle, description or help text the source does print is copied into subtitle_source, description_source or
    help_source."""
    errors, warnings = [], []
    if not is_original(plan):
        return errors, warnings
    approved = approved_additions(plan)
    source_ids = {str(f.get("id")) for f in (ir or {}).get("fields") or [] if f.get("id")} if ir else None
    for p, _, page, section, where in _sections(plan):
        if section.get("Header_Subtitle__c") and _norm(section.get("subtitle_source")) != _norm(section["Header_Subtitle__c"]):
            errors.append(f"{where}: subtitle {section['Header_Subtitle__c']!r} is not on the source. With the original look a heading carries "
                          "only the source's words: remove Header_Subtitle__c, or copy the source's own line into subtitle_source")
        for field in section.get("fields") or []:
            sid = str(field.get("source_id") or "")
            unknown = source_ids is not None and sid and not any(sid == x or sid.startswith(x + "_") for x in source_ids)
            if (field.get("added") or unknown) and sid not in approved:
                errors.append(f"{where}: {field.get('label')!r} is not on the source. With the original look nothing is added: derive the value "
                              "(the conversion can name a household from Contact 1's last name) or ask the partner; once they agree, list it in "
                              "changes_from_source with its source_id and approved true")
            if field.get("help") and field.get("variant") != "attestation" and _norm(field.get("help_source")) != _norm(field["help"]):
                warnings.append(f"{where}: help text {field['help']!r} on {field.get('label')!r} is not on the source; with the original look "
                                "remove it, or copy the source's own words into help_source")
    for p, page in enumerate(pages(plan)):
        if page.get("Description__c") and _norm(page.get("description_source")) != _norm(page["Description__c"]) and len(pages(plan)) > 1:
            warnings.append(f"pages[{p}]: the description is not on the source; with the original look a page header shows only the source's "
                            "words (description_source)")
    return errors, warnings


def label_problems(plan: dict, ir: dict | None = None) -> list[str]:
    """With the original look a question keeps the label the source prints, "(optional)" and all (only a closing colon goes).
    The source's words come from form-migrate (ir.json `label_as_printed`) or the plan's own `source_label`; a label the
    partner changed records why in label_change."""
    if not is_original(plan):
        return []
    printed = {str(f.get("id")): f.get("label_as_printed") for f in (ir or {}).get("fields") or [] if f.get("label_as_printed")}
    problems = []
    for _, _, _, section, where in _sections(plan):
        for field in section.get("fields") or []:
            source = field.get("source_label") or printed.get(str(field.get("source_id") or ""))
            if source and _norm(source) != _norm(field.get("label")) and not field.get("label_change"):
                problems.append(f"{where}: label {field.get('label')!r}, but the source prints {str(source).rstrip(':')!r}. With the original look "
                                "keep the source's words, '(optional)' included; a change the partner asked for records why in label_change")
    return problems


def repeat_columns(section: dict) -> list:
    return checked.row_questions(section)


# A source's own id where the respondent reads words: a FormAssembly tfa_ id anywhere in it, or a whole Salesforce record Id
SOURCE_ID = re.compile(r"\btfa_\d+|^(?=[a-zA-Z0-9]*\d)[a-zA-Z0-9]{15}(?:[a-zA-Z0-9]{3})?$")


def looks_like_id(text) -> bool:
    """True when a title is a source's id rather than words: "tfa_193", "1 tfa_193", "tfa_193 and tfa_1009-D", an Id."""
    return bool(SOURCE_ID.search(str(text or "").strip()))


# A question that asks one part of a date: "Month", "Birth Day", "Year:" (form-migrate's dateparts reads the same trio)
DATE_PART = re.compile(r"^(?:[\w ]*\s)?(month|day|year)\W*$", re.I)


def date_trios(section: dict) -> list[list[dict]]:
    """Each Month, Day and Year asked as three questions next to each other in a section, in any order."""
    fields, found = [f for f in section.get("fields") or [] if f.get("control") != "DateInput"], []
    for i in range(len(fields) - 2):
        run = fields[i:i + 3]
        parts = [DATE_PART.match(str(f.get("label") or "").strip()) for f in run]
        if all(parts) and {m.group(1).lower() for m in parts} == {"month", "day", "year"}:
            found.append(run)
    return found


def wiring_problems(plan: dict) -> list[str]:
    """What a canvas must never show, the first draw included: one field written by two questions (the
    second answer replaces the first; each Repeater or Table section's rows are records of their own), a question other than
    the Address row on Id, a page or section titled with an id, and a date asked as Month, Day and Year."""
    problems, asked = [], {}
    for p, s, page, section, where in _sections(plan):
        for trio in date_trios(section):
            problems.append(f"{where}: {', '.join(repr(f.get('label')) for f in trio)} ask one date as three questions: write one date "
                            "question (control DateInput) on one date field, the other two parts in dropped (form-migrate's DATES line)")
        if s == 0 and looks_like_id(page.get("Page_Label__c")):
            problems.append(f"pages[{p}]: the page name {page.get('Page_Label__c')!r} looks like an id: use the source's own page name, else "
                            "name it from its sections")
        if looks_like_id(section.get("Header_Title__c")):
            problems.append(f"{where}: the title looks like an id: use the source's own heading (its legend), else name it from its questions")
        rows = section.get("component_type") in REPEATING or section.get("Component_Type__c") in REPEATING
        for field in section.get("fields") or []:
            name = _bare(str(field.get("field") or "").replace("*__", "FlowToolKit__"))
            if name == "Id":
                if (field.get("control"), field.get("variant") or "Address") != ("Address", "Address"):
                    problems.append(f"{where}: {field.get('label')!r} is on Id, which only the Address row may use (an address kept in "
                                    "separate fields): give the question its own field")
                continue
            obj = str(field.get("object") or section.get("object") or "Form_Submission__c").removeprefix("FlowToolKit__")
            if name and name not in ONE_SIGNER:
                asked.setdefault((id(section) if rows else None, obj, name), []).append(f"{where} {field.get('label')!r}")
    from . import peoplerows  # noqa: E402  the Contact 1 fields are the main person's, never a row's (issue 799)
    problems += peoplerows.problems(plan) if not is_built(plan) else []
    for (_, _, name), places in asked.items():
        if len(places) > 1:
            problems.append(f"{name} is written by {len(places)} questions ({'; '.join(places)}): the last answer replaces the others. Give "
                            "each question its own field; a second address takes the other packaged address fields")
    return problems


def table_problems(plan: dict) -> list[str]:
    """A Repeater or Table section draws only with its row's questions. With the original look, a block the source prints
    as a table (source_table: a header row over blank rows) is a Table section, which keeps the column headers; a
    Repeater's cards in its place are a design change."""
    problems = []
    for _, _, _, section, where in _sections(plan):
        kind = section.get("component_type")
        if kind in REPEATING and not repeat_columns(section):
            problems.append(f"{where}: a {kind} section needs its row's questions (fields, or repeater_design.repeater.columns), or nothing draws")
        if section.get("common_section") == "references":
            # The common section's control and rows are final in both looks (Q52; issue 477: a Table drew "0 of 0")
            rows = section.get("common_rows") or {}
            if kind != "Repeater":
                problems.append(f"{where}: References is the common section's Repeater, a row per reference, never a {kind or 'plain section'}: "
                                "set component_type Repeater, or write the spec's section line with no \"| table\"")
            elif int(section.get("Min__c") or 0) < 1 or not repeat_columns(section):
                # Issue 481: no header, so Add sits on the rows (design system Repeater page): at 0 nothing draws and
                # nobody can add a reference, on the canvas or the form
                problems.append(f"{where}: References has {'no row questions' if not repeat_columns(section) else 'Min__c 0'}, so the canvas "
                                "and the form show no row, no fields and no Add a reference (the Repeater has no header, so Add sits on "
                                "its rows): set Min__c to the references asked, 1 or more, with the four reference questions as its row")
            elif rows and any(section.get(k) != v for k, v in rows.items()):
                problems.append(f"{where}: References has the common section's rows, Min__c {rows.get('Min__c')} and Max__c {rows.get('Max__c')}, "
                                f"not {section.get('Min__c')} and {section.get('Max__c')}: set them back (the person's own numbers go in the "
                                "spec's \"| repeater min N max N\")")
            continue
        if section.get("source_table") and is_original(plan) and kind != "Table":
            problems.append(f"{where}: the source prints this block as a table, so with the original look it is a Table section "
                            "(component_type Table: column headers, rows added with the New action); a Repeater's cards are a design change")
        if section.get("source_table") and is_original(plan) and kind in REPEATING:
            ids = [str(f.get("source_id") or "") for f in repeat_columns(section)]
            split = sorted({i for i in ids for j in ids if i and j != i and j.startswith(i + "_")})
            if split:
                problems.append(f"{where}: the source prints {', '.join(split)} as one column, and the plan splits it. With the original look keep one "
                                "column: a name is the record's Name (the table shows the full name, the add and edit window asks first and last "
                                "name)")
    return problems


def band_warnings(plan: dict) -> list[str]:
    """Capitals at the theme's heading size read larger than every other Flow Tool Kit heading (Classic is 1.25rem times
    the Text size, 30px at 150%): say so, so the band's look is a choice and its size the source's."""
    band = (plan.get("style") or {}).get("section_band")
    if not isinstance(band, dict) or fidelity(plan) not in BANDED or not band.get("uppercase") or band.get("font_size"):
        return []
    return ["style.section_band.uppercase: capitals at the theme's heading size read larger than the house headings. Leave uppercase off, "
            "or give the size the source prints its headings at in font_size; the size is the theme's otherwise"]


def other_inline_problems(plan: dict) -> list[str]:
    """An "Other" write-in sits on the same row as its choices: the choices at width shrink, the follow-up beside them with
    its label hidden and a placeholder. Input sections line a row up at the bottom, so it sits level with the choices."""
    warnings = []
    for _, _, _, section, where in _sections(plan):
        fields = section.get("fields") or []
        for prev, field in zip(fields, fields[1:]):
            conds = (field.get("condition") or {}).get("conditions") or []
            if (len(conds) == 1 and str(conds[0].get("value") or "").strip().lower() in OTHER_VALUES
                    and conds[0].get("field") == prev.get("field") and field.get("control") == "TextInput"):
                if not (isinstance(large(prev), str) or large(prev) + (large(field) if isinstance(large(field), int) else 0) <= 12):
                    warnings.append(f"{where}: {field.get('label')!r} is the write-in for {prev.get('label')!r} = Other; put it on the same row: "
                                    "the choices at width shrink, the write-in beside them with label_hidden and a placeholder")
    return warnings
