"""Whose look a form has: one copy for the drawing and the build.

Issue 540 changed what the build saves: only the styles someone asked for (build-template brandstyles.form_tokens), so a form
with none takes the org's Form Style defaults (INHERITS). What follows about `pins` is what the drawing shows; the build no
longer saves them.

A form the plugin builds always carries a look of its own, the one its canvas drew: a brand kit's, the colors its plan gives,
its source form's, or, with none of them, the brand color of the Form Theme it wears (the packaged Form Default's green)
and Arial, which the form shows with nothing saved (issue 664). An org's Form Style defaults never show on it
(`pins`), so a brand saved org-wide is not half on the form, with one exception: a plan that inherits them (`style.inherited`,
from org-catalog's look, when no kit and not the original's look) draws the org's brand color and fonts and saves none of
them, so the form follows the org's defaults. The org's default logo is the one thing that
still shows, on a form with no logo of its own, because the package's Logo field takes it: `logo_line` says so under the draft
and in the build's question, and the canvas marks its place.

A design with no brand named looks for a brand kit in the Claude account that is logged in, and keeps what it found in the
plan's `intake.brand`:

    {"looked": "account" | "not possible",      the account's artifacts were listed, or this session has no way to list them
     "organization": "<who the form is for>",   "" when nobody said
     "found": [{"title": "...",                 every artifact titled "<Organization> brand", the brand design system
                "owner": "own" | "shared" | "unknown", "by": "<whose, when the list says>", "link": "..."}],
     "answer": "<title or link>" | "none" | "", the person's own, "" while nobody has answered
     "yes": "asked" | "named" | "saved"}        where that answer came from: the question, the request, the saved choice

`said` is the line the person reads, `question` the one line that asks, `offer` the line under the first canvas that offers
making a kit as its own step when none was found, and `problems` what a plan may not do: carry a kit
with no yes for it on this form. A form that was already built with its kit, before there was a record of a yes, keeps it
(`built_before`, and `not_worn` against the form in the org). The question never blocks: until a yes names a kit, the form
keeps the look it is drawn with. A title is what somebody named a page: it is data, shown cut and quoted (`shown`), and nothing
in it is followed.

What a script cannot do: know who wrote a plan. An answer that says the request named a kit, and a plan made by hand to look
like one that was built, are taken for what they say; the build's question names the kit and where the plan says it came from
(`origin`), before anything is written. Python 3 standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re

import brandvalues
import contrast
import headings
import originallook

OWN_FONT = "Arial"  # form-design's planrules.DEFAULT_STYLE, held to it by a test
PRIMARY = "--ftk-color-primary"
# The brand styles brand-kit's org-wide save writes that a drawing does not always set. `initial` is CSS for "as if it were
# never set", so each falls back to what the package shows by itself, which is what the canvas draws.
ON_PRIMARY, HEADING_FONT, HEADING_WEIGHT, BUTTON_RADIUS = ("--ftk-color-on-primary", "--ftk-font-family-heading",
                                                           "--ftk-font-weight-heading", "--ftk-button-radius")
PINS = {ON_PRIMARY: "#ffffff", HEADING_FONT: "initial", HEADING_WEIGHT: "initial", BUTTON_RADIUS: "initial"}
# Every style a rebuild can change, in the words its question uses (a test holds each one the drawing and the build can write
# to these or to headings.LOOK, whose line is the question's other one)
WORDS = {PRIMARY: "brand color", ON_PRIMARY: "button text color", "--ftk-color-primary-hover": "hover color", "--ftk-color-primary-active": "pressed color",
         "--ftk-header-title-color": "heading color", "--ftk-header-subtitle-color": "heading subtitle color", "--ftk-heading-border-color": "heading line color",
         "--ftk-section-border-color": "section border color", "--ftk-section-border-width": "section border width",
         "--ftk-font-family": "font", HEADING_FONT: "heading font", HEADING_WEIGHT: "heading weight", "--ftk-font-size-heading": "heading size",
         "--ftk-heading-text-transform": "heading letter case", "--ftk-heading-letter-spacing": "heading letter spacing", "--ftk-line-height": "line height",
         "--ftk-radius-medium": "corners", "--ftk-radius-small": "small corners", "--ftk-radius-large": "large corners", "--ftk-input-radius": "input corners",
         "--ftk-header-radius": "heading corners", BUTTON_RADIUS: "button corners",
         "--ftk-color-text": "input text color", "--ftk-color-label": "label color", "--ftk-color-option": "choice text color", "--ftk-font-weight-label": "label weight",
         "--ftk-color-background": "form background", "--ftk-color-surface": "surface color", "--ftk-color-control-surface": "input background",
         "--ftk-color-border": "border color", "--ftk-border-scale": "border thickness", "--ftk-control-scale": "input size", "--ftk-font-scale": "text size",
         "--ftk-spacing-scale": "field spacing"}
LOOKED, OWNERS, YES = ("account", "not possible", "before"), ("own", "shared", "unknown"), ("asked", "named", "saved")
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "inherit", "initial", "unset", "revert"}  # words of CSS, not the name of a font
CARD = headings.CARD  # every form drawn since 2.2.4 saves it, and none did before
# Issue 540: a form saves only the styles someone asked for; the rest is the org's Form Style defaults (Global Styles tab)
INHERITS = "This form saves no style of its own, so it takes your org's Form Style defaults (Global Styles tab), like your org's other forms."
REST = "everything else follows your org's Form Style defaults (Global Styles tab)."
RECORD_ID = re.compile(r"[a-zA-Z0-9]{15}(?:[a-zA-Z0-9]{3})?")
SUFFIX = " brand"  # the brand kit is the "<Organization> brand" design system
OLDER = " brand kit"  # an older kit page: never found again, but a plan or a saved yes that named one before 2.2.24 keeps it


# ---------------------------------------------------------------- what the form saves
def pins() -> dict:
    """The brand styles a form saves as its own when its design leaves them out, so no org default shows there. Under the form's
    own values."""
    return dict(PINS)


def pinned(token: str, value) -> bool:
    """Whether a saved value is only a pin: not a brand's, so it never goes into an org's defaults."""
    return PINS.get(token) == value


# ---------------------------------------------------------------- whose look it is
def record(plan: dict) -> dict:
    brand = (plan.get("intake") or {}).get("brand")
    return brand if isinstance(brand, dict) else {}


def is_kit(title, suffix: str = SUFFIX) -> bool:
    """Whether a title is exactly "<Organization> brand", the one form a kit (its design system) is published with."""
    return isinstance(title, str) and title.endswith(suffix) and bool(title[:-len(suffix)].strip())


def was_kit(title) -> bool:
    """An older kit page's title, "<Organization> brand kit": a kit only where a plan or a saved yes already named it."""
    return is_kit(title, OLDER)


def titled_for(title, organization: str) -> bool:
    """Whether a kit's title is the organization's own: "<Organization> brand", or its older page's."""
    return bool(organization) and title in (organization + SUFFIX, organization + OLDER)


def found(plan: dict) -> list[dict]:
    """The kits the list showed. An entry that is not titled as a kit is none; an older kit page only when the answer names it."""
    kits, said = record(plan).get("found"), answer(plan)
    return [k for k in kits if isinstance(k, dict) and (is_kit(k.get("title")) or was_kit(k.get("title")) and said in (k.get("title"), k.get("link") or None))
            ] if isinstance(kits, list) else []


def answer(plan: dict) -> str:
    return str(record(plan).get("answer") or "").strip()


def refused(plan: dict) -> bool:
    return answer(plan).lower() == "none"


def yes(plan: dict) -> str:
    """The kit the person said yes to, as it was written: a title or a link. "" for none."""
    return "" if refused(plan) else answer(plan)


def chosen(plan: dict) -> dict | None:
    """The one kit of the list the yes names; None when it names none of them, or more than one."""
    named = [k for k in found(plan) if yes(plan) in (k.get("title"), k.get("link") or None)]
    return named[0] if len(named) == 1 else None


def kit_title(plan: dict) -> str:
    """The title of the kit the plan carries: the one the person said yes to, else its board's name, else its slug."""
    entry = chosen(plan)
    if entry or is_kit(yes(plan)) or was_kit(yes(plan)):
        return entry["title"] if entry else yes(plan)
    return _board(plan) or str(plan["style"]["brand_kit"]).replace("-", " ").title() + SUFFIX


def _board(plan: dict) -> str:
    """The title of the kit whose values the plan has, by the kit's own name on its board; "" with no board."""
    name = str((plan.get("brand_board") or {}).get("headline") or "").strip()
    return name + SUFFIX if name else ""


def whose(plan: dict) -> str:
    return str(record(plan).get("organization") or "").strip()


SOURCE_LOOK = ("brand", "heading_color", "accent", "background", "font", "font_css", "heading_font", "heading_font_css", "Corner radius",
               "button_radius", "heading_weight")


def left_out(plan: dict) -> dict:
    """The look a plan took from a source form the form does not have to look like, while nobody asked for it: neither drawn nor
    saved (issue 664). Asked for, by the request or on seeing the canvas, is intake.brand's yes "named"."""
    style = plan.get("style") or {}
    if not originallook.has_source_form(plan) or originallook.is_original(plan) or style.get("brand_kit") or record(plan).get("yes") == "named":
        return {}
    found = {k: style[k] for k in SOURCE_LOOK if style.get(k)}
    editor = (style.get("form_style") or {}).get("Brand")
    return {**({"brand": editor} if editor else {}), **found}


def given(plan: dict) -> dict:
    """The plan's style without what is left out of it: what the drawing and the build both take a look from."""
    style, out = plan.get("style") or {}, left_out(plan)
    if not out:
        return style
    kept = {k: v for k, v in style.items() if k not in out}
    if "form_style" in kept:
        kept["form_style"] = {k: v for k, v in (kept["form_style"] or {}).items() if k != "Brand"}
    return kept


def left_out_line(plan: dict) -> str:
    """What the person reads of a source's look that is not on the form; "" when nothing they could name is left out."""
    out = left_out(plan)
    parts = [(word, list(dict.fromkeys(_line(out[k]) for k in keys if _line(out.get(k))))) for word, keys in (
        ("color", ("brand", "heading_color")), ("font", ("font", "heading_font")))]
    parts = [f"{word}{'s' if len(values) > 1 else ''} ({', '.join(values)})" for word, values in parts if values]
    return (f" The source form's own {_listed(parts)} {'is' if len(parts) == 1 and 's (' not in parts[0] else 'are'} left out, because nobody asked for that look: "
            "ask for it and it is drawn here and saved on the form.") if parts else ""


def color(plan: dict) -> str:
    """The brand color the plan itself gives: in its style, the Style Editor's Brand, or an override. "" for none, and for one
    only read off a source form (`left_out`)."""
    style = given(plan)
    own = (plan.get("template") or {}).get("Style_Overrides__c") or {}
    if isinstance(own, str):
        try:
            own = json.loads(own)
        except ValueError:
            own = {}
    advanced = {"--ftk-" + str(k).removeprefix("--ftk-").lstrip("-"): v for k, v in (style.get("advanced") or {}).items()}
    values = [(own if isinstance(own, dict) else {}).get(PRIMARY), advanced.get(PRIMARY), (style.get("form_style") or {}).get("Brand"), style.get("brand")]
    return next((_line(v) for v in values if _line(v)), "")


def worn_brand(plan: dict) -> str:
    """The brand color a form shows with none of its own and none in the org's Form Style defaults: its Form Theme's, which for
    a new form is the packaged Form Default's (formTemplate.js templateThemeStyle)."""
    return headings.divider_brand(headings.theme(plan), {})


def faint(plan: dict) -> str:
    """What to say of a theme's brand color white text is hard to read on: it is drawn as the form shows it, never changed."""
    worn = worn_brand(plan)
    measured = contrast.ratio("#ffffff", worn) if contrast.is_color(worn) else contrast.BODY_TEXT
    return "" if measured >= contrast.BODY_TEXT else (
        f" White text on that color, as on its buttons, is hard to read ({measured:.1f}:1; the guideline is {contrast.BODY_TEXT}:1), and a brand color of your own changes it.")


def hard_to_read(plan: dict) -> str | None:
    """The same in a reply's few words, for a form that wears that color."""
    return "White words on this form's color, as on its buttons, are hard to read: a darker brand color fixes it." if faint(plan) and faint(plan) in look(plan) else None


def case(plan: dict) -> str:
    """kit: the plan carries one. original: the person said it looks like its source form. colors: the plan gives its own.
    own: none of them, so the look of the Form Theme it wears (`worn_brand`)."""
    if (plan.get("style") or {}).get("brand_kit"):
        return "kit"
    if originallook.is_original(plan):
        return "original"
    return "colors" if color(plan) else "own"


def asks(plan: dict) -> bool:
    """Whether a kit that was found is asked about: no brand is named, or the form does not have to look like its source
    (optimised for Flow Tool Kit), or it does and the request named the organization whose kit this is (`over_original`)."""
    return case(plan) == "original" and bool(record(plan).get("over_original")) or case(plan) == "own" or case(plan) == "colors" and originallook.has_source_form(plan)


def inherits(plan: dict) -> dict:
    """The org's Form Style defaults an own-look plan draws and does not save (style.inherited: brand, font, heading_font)."""
    given = (plan.get("style") or {}).get("inherited")
    if case(plan) != "own" or not isinstance(given, dict):
        return {}
    return {k: v for k, v in given.items() if k in ("brand", "font", "heading_font") and _line(v)}


def short(plan: dict) -> str:
    """Whose look it is in three or four words, for a reply's first line."""
    which = case(plan)
    if which == "kit":
        return f"in the look of {shown(kit_title(plan))}"
    return {"original": "in the look of your original", "colors": "in colors of its own"}.get(which) or ("in your org's own look" if inherits(plan) else "in Flow Tool Kit's standard look")


def look(plan: dict) -> str:
    """Whose look the form has, in one sentence: the same on the draft and in the question before the build."""
    which = case(plan)
    if which == "kit":
        other = f", with the values of {shown(_board(plan))}" if _board(plan) not in ("", kit_title(plan)) else ""
        return f"This form has the look of {shown(kit_title(plan))}{other}."
    if which == "original":
        # Never "your original has no color or logo": a reader that takes none from a PDF said so of one with both (issue 461)
        return "This form looks like your original." if color(plan) else (
            f"This form looks like your original, from which no color was taken, so its brand color is its Form Theme's ({worn_brand(plan)})." + faint(plan))
    if which == "colors":
        return f"This form has colors of its own ({color(plan)})."
    font = _line(given(plan).get("font")) or OWN_FONT
    inherited = inherits(plan)
    if inherited:
        parts = [f"brand {_line(inherited['brand'])}" if inherited.get("brand") else "", _line(inherited.get("font"))]
        return (f"This form has your org's own look ({' and '.join(p for p in parts if p)}, from its Form Style defaults); it follows "
                "them and saves no brand color or font of its own." + left_out_line(plan))
    return f"This form has Flow Tool Kit's default look (its Form Theme's brand color {worn_brand(plan)}, and {font})." + faint(plan) + left_out_line(plan)


def origin(plan: dict) -> str:
    """Where the plan says its kit came from, for the person to confirm: a plan cannot prove it."""
    if record(plan).get("by_name") and yes(plan):  # issue 717: the request named the organization, and the kit is its own
        return f" Your request named {shown(whose(plan), '')}, and this is its brand kit: if you want the form without it, say no."
    if yes(plan) and record(plan).get("yes") == "asked":
        return ""  # they chose it, and know that they did (issue 821)
    said_by = {"named": " The plan says your request named it",
               "saved": " The plan says it is your saved choice for this org"}.get(record(plan).get("yes") if yes(plan) else None, " This form was built with it before")
    return said_by + ": if that is not so, say no."


def said(plan: dict) -> str:
    """The line for the draft's assumptions: whose look it is, what was looked at with no brand named, and the org's logo. It
    never says an account was looked at when it was not."""
    named = " It is on from the first draw because you named the organization it belongs to. Say the word and it comes off." if (
        case(plan) == "kit" and record(plan).get("by_name")) else (
        " It is the one brand kit saved in this Claude account." if case(plan) == "kit" and record(plan).get("yes") == "named" and len(found(plan)) == 1 and not record(plan).get("asked_for") else "")
    return look(plan) + named + (_looked(plan) if asks(plan) else "") + logo_line(plan)


def _looked(plan: dict) -> str:
    kits, given = found(plan), record(plan)
    if refused(plan) and given.get("yes") == "named":
        return ""  # the request named another brand
    if given.get("looked") == "not possible":
        return " This session cannot list the artifacts of this Claude account, so no brand kit was looked for."
    if given.get("looked") != "account":
        return " No brand kit was looked for."
    if not kits:
        return " I found no brand kit in this Claude account; one made in another Claude organization is not seen from here."
    if refused(plan):
        return f" {_named(kits)}, found in this Claude account, {'is' if len(kits) == 1 else 'are'} not on it."
    if answer(plan):
        return f" You chose {shown(answer(plan))}, and it is not on the form."
    return (" A brand kit was found in this Claude account, and it is on the form only if you say so." if len(kits) == 1 else
            " Brand kits were found in this Claude account, and none is on the form unless you say so.")


def mine(plan: dict) -> dict | None:
    """The kit of the form's own organization: the person's own artifact, titled exactly so."""
    same = [k for k in found(plan) if whose(plan) and k["title"] == whose(plan) + SUFFIX]
    return same[0] if len(same) == 1 and same[0].get("owner") == "own" else None


def question(plan: dict) -> str:
    """The one question a design with no brand named asks, "" when there is none to ask: nothing found, or answered. Only the
    person's own kit of the form's own organization is ever recommended, and with no organization known nothing is."""
    kits = found(plan)
    if not asks(plan) or not kits or answer(plan) or record(plan).get("looked") != "account":
        return ""
    keep, own, other = "keep the look as drawn", mine(plan), bool(whose(plan)) and not any(k["title"] == whose(plan) + SUFFIX for k in kits)
    if len(kits) == 1:
        ask = f"I found {_named(kits)} in this Claude account"
        if other:  # another organization's kit is never the recommendation
            return f"{ask}, and this form is for {shown(whose(plan), '')}. Use that kit for it?\n   A. No, {keep} (recommended)\n   B. Yes, use it"
        if own:  # the next form for an organization that has its kit: as is, or a custom design (brand-kit makes it from the kit)
            return f"{ask}. {next_form(whose(plan))}\n   A. The brand kit as is (recommended)\n   B. A custom design for this form, made from the kit\n   C. No kit, {keep}"
        return f"{ask}. Use it for this form?\n   A. Yes, use it\n   B. No, {keep}"
    ask = f"I found {len(kits)} brand kits in this Claude account: {_named(kits)}. Use one of them for this form?\n"
    if own:
        ask += f"   A. Yes, {shown(own['title'])} (recommended)\n   B. Yes, another one: say which\n   C. No, {keep}"
    else:
        ask += f"   A. No, {keep}{' (recommended)' if other else ''}\n   B. Yes: say which"
    return ask + "\n   Other: ...\n   Additional information (optional): ..."


def offer(plan: dict) -> str:
    """With no kit on the form, none found and nobody's answer yet: the one line under the first canvas that offers making the
    brand kit as its own step, after the canvas, never inside the drawing. "" when the form has a kit, a kit was found (the
    question asks about it), the person answered, or nobody looked (a kit may exist: the drawing warns instead)."""
    if case(plan) == "kit" or found(plan) or answer(plan) or record(plan).get("looked") not in ("account", "not possible"):
        return ""
    name = f"your {shown(whose(plan), '')} brand kit" if whose(plan) else "your brand kit"
    # One question mark: "Want this ... in your brand?" and "Make it next?" were two closing asks in one reply (issue 488)
    return (f"Want this form, and your next forms and sites, in your own brand? I make {name} once, from your website. "
            "A. Yes (recommended): tell me your website's address B. Not now: keep this look")


def next_form(organization: str) -> str:
    """The question a new form for an organization with its own kit asks, as it is written everywhere: never a default taken."""
    return f"Use your {shown(organization, '')} brand kit as is, or a custom design for this form?"


def stop(plan: dict) -> str:
    """The words to say for a kit that is on a plan with no yes for it."""
    title, name = kit_title(plan), whose(plan)
    other = bool(name) and not titled_for(title, name)
    ask = f"Use {shown(title)} for this form" + (f", which is for {shown(name, '')}?" if name else "?")
    return "\n".join([ask, *(["   A. No, keep the form's own look (recommended)", "   B. Yes, use it"] if other else ["   A. Yes, use it", "   B. No, keep the form's own look"])])


# ---------------------------------------------------------------- a form an earlier version built with a kit
def mark(slug, template_id) -> str:
    return hashlib.sha256(f"built before with the kit {slug} as {template_id}".encode()).hexdigest()[:12]


def _built(plan: dict) -> str:
    """The Id of the form this plan built, with what a build leaves beside it; "" for a plan that built none."""
    build = plan.get("build") if isinstance(plan.get("build"), dict) else {}
    template_id = str(build.get("template_id") or "")
    return template_id if RECORD_ID.fullmatch(template_id) and build.get("key") and build.get("prefix") else ""


def built_before(plan: dict) -> bool:
    """Whether a version before 2.2.4 built this plan's form with the kit it carries: there is a form, the styles it was drawn
    with have this kit's brand color, and they are of a version that did not save the card's color. The card's color missing
    is never enough by itself, and the form in the org is looked at before anything is written (`not_worn`)."""
    style, drawn = plan.get("style") or {}, plan.get("styleTokens") or {}
    return bool(style.get("brand_kit") and _built(plan) and CARD not in drawn and _same_color(drawn.get(PRIMARY), color(plan)))


def keep_before(plan: dict) -> list[str]:
    """Write in the plan that its form was built with this kit, before the drawing writes the styles that show it."""
    if not built_before(plan) or (plan.get("intake") or {}).get("brand") is not None:
        return []
    slug = plan["style"]["brand_kit"]
    plan["intake"] = {**(plan.get("intake") or {}), "brand": {"looked": "before", "kit": slug, "mark": mark(slug, _built(plan))}}
    return ["intake.brand: this form was built with its kit by an earlier version, so it keeps it"]


def kept(plan: dict) -> bool:
    """Whether the kit on the plan is the one its form was built with, as far as the plan shows."""
    given, slug = record(plan), (plan.get("style") or {}).get("brand_kit")
    if (plan.get("intake") or {}).get("brand") is None:
        return built_before(plan)
    return given.get("looked") == "before" and given.get("kit") == slug and bool(_built(plan)) and given.get("mark") == mark(slug, _built(plan))


def not_worn(plan: dict, stored: dict | None) -> str:
    """The stop for a kit that is on the plan only because its form was built with it, when the form in the org does not wear it:
    stored is the form's Style Overrides, None when there is no such form or they could not be read. "" when it does, or when
    the plan holds a yes."""
    if not kept(plan) or (stored and _same_color(stored.get(PRIMARY), color(plan))):
        return ""
    return _ask(plan, "its form in the org does not have this kit's color, so the form is no yes for it")


def saved_kit(config, plan: dict) -> dict:
    """The project config's brand_kit for this plan's org; {} when the config, the org or the kit is not there. One org's answer
    is never another's."""
    orgs = config.get("orgs") if isinstance(config, dict) else None
    orgs = orgs if isinstance(orgs, dict) and not (plan.get("intake") or {}).get("org_unresolved") else {}
    org_id = str((plan.get("intake") or {}).get("org_id") or "")
    entries = [v for k, v in orgs.items() if not org_id or str(k)[:15] == org_id[:15]]
    kit = entries[0].get("brand_kit") if len(entries) == 1 and isinstance(entries[0], dict) else None
    return kit if isinstance(kit, dict) else {}


def _wrong_shape(raw) -> bool:
    if not isinstance(raw, dict) or raw.get("looked") not in LOOKED or not isinstance(raw.get("found") or [], list):
        return True
    words = [raw.get("organization"), raw.get("answer")]
    for kit in raw.get("found") or []:
        if not isinstance(kit, dict) or kit.get("owner") not in OWNERS or not isinstance(kit.get("title"), str):
            return True
        words += [kit.get("by"), kit.get("link")]
    return any(w is not None and not isinstance(w, str) for w in words) or raw.get("yes") not in (None, "", *YES)


def problems(plan: dict, saved: dict | None = None) -> tuple[list[str], list[str]]:
    """(errors, warnings). A kit is on a form only with a yes for it there. saved is the project config's brand_kit for this org,
    (`saved_kit`): with none, there is no saved yes. Everything else is said and blocks nothing."""
    raw = (plan.get("intake") or {}).get("brand")
    errors, warnings = [], []
    given, kits = record(plan), found(plan)
    if raw is not None and _wrong_shape(raw):
        return ['intake.brand is {"looked": "account" or "not possible", "organization": "...", "found": [{"title": "...", "owner": "own", "shared" or "unknown", '
                '"by": "...", "link": "..."}], "answer": "<title or link>", "none" or "", "yes": "asked", "named" or "saved"}'], warnings
    if kits and given.get("looked") != "account":
        errors.append('intake.brand.found lists a kit and looked is not "account": write what was really looked at')
    titles = [k["title"] for k in kits]
    if any(titles.count(k["title"]) > 1 and not k.get("link") for k in kits):
        errors.append("intake.brand.found holds two kits with one title: give each its link, and the link as the answer")
    odd = len(given.get("found") or []) - len(kits)
    if odd:
        warnings.append(f'{odd} of intake.brand.found {"is" if odd == 1 else "are"} not titled exactly "<Organization> brand", so not a kit, and left out')
    if case(plan) == "kit":
        if not kept(plan):
            errors += _no_yes(plan, saved)
        if _board(plan) != kit_title(plan) and _board(plan) in titles:
            errors.append(f"the plan carries the values of {shown(_board(plan))} and the person chose {shown(kit_title(plan))}")
    elif asks(plan):
        if raw is None:
            warnings.append('no brand is named and intake.brand is missing: list this Claude account\'s artifacts for titles that are exactly "<Organization> brand" '
                            "and write what was found, or that this session cannot list them (before-drawing.md, step 6). Leave it out only when the "
                            "person said before that forms here use no kit")
        elif yes(plan):
            warnings.append(f"the person chose {shown(yes(plan))} and the plan does not carry it: read it and put its keys in the plan (before-drawing.md, step 6)")
    return errors, warnings


def _no_yes(plan: dict, saved: dict | None) -> list[str]:
    """Why the yes for the kit on this plan is not there, with the words that ask for it; [] when it is."""
    given, title = record(plan), kit_title(plan)
    how, why, saved = given.get("yes"), None, saved if isinstance(saved, dict) else {}
    if not yes(plan):
        why = "nobody's yes for it is in intake.brand"
    elif how not in YES:
        why = 'intake.brand.yes does not say where the answer came from ("asked", "named" or "saved")'
    elif how == "asked" and (given.get("looked") != "account" or chosen(plan) is None):
        why = "the answer names no one kit that was found"
    elif how == "saved" and not whose(plan):
        why = "nobody said who this form is for, so a saved yes may be for another organization's forms"
    elif how == "saved" and not titled_for(title, whose(plan)):
        why = f"the saved yes is for another organization's forms, and this one is for {shown(whose(plan), '')}"
    elif how == "saved" and (saved.get("choice") != "use" or yes(plan) not in (saved.get("title"), saved.get("artifact") or None)):
        why = "the project config holds no saved yes for it (brand_kit.choice use, with this title or link, for this org)"
    elif how == "saved" and _board(plan) not in ("", title, title.removesuffix(OLDER) + SUFFIX):
        why = f"it has the values of {shown(_board(plan))}, and the saved yes is for another kit"
    return [_ask(plan, why)] if why else []


def _ask(plan: dict, why: str) -> str:
    return (f"the plan carries {shown(kit_title(plan))} and {why}. Ask this, as it is. On a yes, write in intake.brand who the form is for, the kit's title or link as "
            "answer, and yes: asked when it is one of the kits that were found, else named. On a no, take the kit's keys out of style, assets, images "
            f"and brand_board, and draw the form with its own look:\n{stop(plan)}")


# ---------------------------------------------------------------- the org's default logo
def org_logo(plan: dict) -> bool:
    """Whether the org's default logo shows on the form: it has no logo of its own (assets.logo, the template's Logo Override,
    or a header component of the plan's own that sets one)."""
    template = plan.get("template") or {}
    banner = {**(template.get("banner") or {}), **(plan.get("banner") or {})}
    own_header = plan.get("header") == "metadata" or template.get("FormQualifiedApiName_Header__c")
    return not ((plan.get("assets") or {}).get("logo") or template.get("Logo_Override__c") or template.get("FlowToolKit__Logo_Override__c")
                or own_header and (banner.get("logo") or banner.get("logoAsset")))


def _has_logo(plan: dict) -> bool:
    """The design has a logo of its own: a file, or its brand kit's, copied from the kit (issue 754: "No logo is loaded" stood beside one)."""
    return any((plan.get(key) or {}).get("logo") for key in ("images", "images_from_kit"))


def logo_line(plan: dict) -> str:
    """The org's logo, as the draft and the build's question say it; "" on a form with its own."""
    if not org_logo(plan):
        return ""
    if _has_logo(plan):
        return " Until its logo is loaded into your org, your org's default logo shows in its banner when your org has one."
    return " No logo is loaded for it, so your org's default logo shows in its banner when your org has one."


def logo_place(plan: dict, where: str) -> str:
    """The line for the builder about the logo in the banner."""
    if _has_logo(plan):  # the banner above is drawn with this form's own (issue 754)
        return f"The built form shows your org's default logo {where} of its banner, when your org has one, until this form's logo is loaded into your org"
    return f"Your org's default logo shows {where} of the banner, when your org has one"


# ---------------------------------------------------------------- the question before a build
def new_lines(plan: dict, org_wide: bool = False, saved: dict | None = None) -> list[str]:
    """A new form's lines: whose look it has, where a kit came from, and what it saves of its own (issue 540: `saved`, only the
    styles asked for, build-template's brandstyles.form_tokens). With none, the form takes the org's Form Style defaults."""
    if not saved:
        return [INHERITS + logo_line(plan)]
    line = look(plan) + (origin(plan) if case(plan) == "kit" else "")
    if not org_wide:
        line += " Saved on the form, as asked: " + _listed([f"{word_for(t)} {_shown(_line(v))}" for t, v in saved.items()]) + "; " + REST
    return [line + logo_line(plan)]


def fonts_line(saved: dict, before: dict | None = None) -> list[str]:
    """What the question says of the fonts this build saves on the form that a computer does not have by itself (issue 816): the form names them and nothing in the package loads a
    font file (its Style Editor says "a brand font the page already loads"), so the next font of the stack shows. The canvas loads them. before: what the form saves
    now; a font it has already was said when it came."""
    fonts = {}
    for token in ("--ftk-font-family", HEADING_FONT):
        stack = [part.strip(" '\"") for part in str(saved.get(token) or "").split(",")]
        if saved.get(token) == (before or {}).get(token) or not brandvalues.FAMILY.fullmatch(stack[0]) or stack[0].lower() in {*brandvalues.SYSTEM_FONTS, *GENERIC}:
            continue
        fonts[stack[0]] = next((x for x in stack[1:] if x.lower() in brandvalues.SYSTEM_FONTS), "a standard font")
    if not fonts:
        return []
    others = list(dict.fromkeys(fonts.values()))
    one = len(fonts) == 1
    them, whose = ("it", "font's") if one else ("them", "fonts'")
    return [f"The canvas shows the font{'' if one else 's'} {_listed(list(fonts))}, but Flow Tool Kit loads no font files, so {_listed(others)} show{'s' if len(others) == 1 else ''} instead wherever the page "
            f"does not load {them}, Preview Form included: to load {them} on a site, add the {whose} web link in Experience Builder (Settings, Advanced, Edit Head Markup), "
            f"publish, and check that the page shows {them}."]


def rebuild_lines(plan: dict, stored: dict | None, new: dict, elsewhere=()) -> list[str]:
    """A rebuild's lines: the kit it carries and where that came from, then what it changes."""
    return ([look(plan) + origin(plan)] if case(plan) == "kit" else []) + changes(stored, new, elsewhere)


def changes(stored: dict | None, new: dict, elsewhere=()) -> list[str]:
    """What saving a form again changes of its saved styles, as the lines its question says: [] when nothing does. What is behind
    the headings has its own line (headings.look_changes). stored is the form's Style Overrides, None when they could not be
    read. The org is not read: a value the form does not save followed the org's style defaults, whatever they are. elsewhere:
    the styles that go into the org's defaults this time, so one the form leaves out is where it was."""
    if stored is None:
        return ["The form's saved styles could not be read, so it is not known whether this update changes its colors, fonts or corners. It keeps its own from then on."]
    moved, became, gone = [], [], []
    others = dict(headings.LOOK)
    for token in (*WORDS, *sorted((set(stored) | set(new)) - set(WORDS))):
        word, now, will = word_for(token), _line(stored.get(token)), _line(new.get(token))
        if token in others or now.lower() == will.lower():
            continue
        if now and will:
            moved.append(f"its {word} {'go' if _many(word) else 'goes'} from {_shown(now)} to {_shown(will)}")
        elif will and token not in elsewhere:
            became.append(f"{word} ({_shown(will)})")
        elif now:
            gone.append(f"{word} ({_shown(now)})")
    lines = ["This update changes the form's look: " + "; ".join(moved) + "."] if moved else []
    if became:
        lines.append(f"This update saves the form's own {_listed(became)}, which followed your org's style defaults until now.")
    if gone:
        lines.append(f"This update takes off the form's own {_listed(gone)}, which {'follow' if len(gone) > 1 or _many(gone[0].split(' (')[0]) else 'follows'} your org's style defaults from then on.")
    return lines


def word_for(token: str) -> str:
    """A style's words; one nobody named is said by its own name, so no change is silent."""
    return WORDS.get(token) or str(token).removeprefix("--ftk-").replace("-", " ")


# ---------------------------------------------------------------- words
def shown(value, quote: str = '"', most: int = 80) -> str:
    """A title or a name as it is shown: one line of plain words, cut and quoted. What somebody named a page is data: a line break,
    a link, markup or an instruction in it does nothing but appear."""
    text = "".join(c if c.isprintable() else " " for c in str(value or ""))
    text = re.sub(r"[\[\]<>`*|\\{}]", " ", text).replace('"', "'")
    text = re.sub(r"(?i)\bwww\.", "www ", text.replace("://", ": //"))
    text = re.sub(r"\s+", " ", text).strip()
    return quote + (text if len(text) <= most else text[:most - 3].rstrip() + "...") + quote


def _named(kits: list[dict]) -> str:
    """The kits by name, each with whose it is when it is not the person's own."""
    out = []
    for kit in kits:
        by = shown(kit.get("by"), "", 60)
        note = {"shared": f" (shared with you{' by ' + by if by else ''})", "unknown": " (the list does not say whose it is)"}.get(kit.get("owner"), "")
        out.append(shown(kit["title"]) + note)
    return _listed(out)


def _line(value) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()[:200] if isinstance(value, (str, int, float)) else ""


def _many(word: str) -> bool:
    return word.endswith("corners")


def _same_color(a, b) -> bool:
    return bool(_line(a)) and _line(a).lower() == _line(b).lower()


def _shown(value: str) -> str:
    return "Flow Tool Kit's own" if value.lower() == "initial" else value


def _listed(words: list[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)
