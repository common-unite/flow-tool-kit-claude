"""A control past what the design system recommends for its number of choices (issue 769).

Three rules, and no judgment of a script's on what the person meant:

1. **The first draw** draws the design system's own control (`at_first`). A control past it that a spec line gives a question, an edit sets, or an edit takes past its limit with more
   choices, before a first reply was called READY (replycheck.first_sent), is held back and offered in one line of the reply: nothing has to be marked and no spec sent again. It is
   drawn at once only when the sentence of the saved request that its spec line quotes names that control and that question, no other of either, and turns nothing down (`in_request`, issue 785). That test decides
   between drawing and offering and nothing else. **Nothing this module writes says who wanted a control**: the reply says what is drawn, what it costs and how it is switched, and
   the builder's note quotes the words the chat gave. Both are true whatever was meant. Where the source's own radio buttons became a dropdown, the reply says which.
2. **The person's yes, or any later ask, is an edit** (`--their-words` name the question and its control, or are a plain yes to the one offer that stands: `unnamed`): it is drawn, recorded (askedfor.py) and said, with its way
   back (`settle`, ``plan["past_limit"]``). **No words are words that name nothing** (issue 798: two offers were held on "yes", and the same edits without the words drew both): whatever put a control past its
   limit in the plan, one the last drawn canvas does not have is held. A question of one answer made one of several, or the other way, is held the same way and whole, its field with it (`hold_kinds`).
3. **A redraw changes no control**: a canvas that holds twelve radio buttons, from before these rules or since, keeps them until an edit names that question. `mark` leaves `asked_now` for the one
   draw after a spec, and nothing older than that is read as a spec's.

Each offer and swap stays in ``plan["at_first"]`` until the person answers that one: an edit that names the question's control, after the first reply was READY. No publish, no
redraw and no other edit takes it away. The plan's question holds the control that is drawn, and the build writes that one; these rows are read by the reply and by the notes'
board only.

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import re

from . import askedfor, dslimits, ladder, planrules  # the shared lib is on the path through them
import buildlist  # noqa: E402  who the plan says fills the form in
import plainyes  # noqa: E402  one rule for a yes
import reusedcomponent  # noqa: E402  names in one phrase

STAFF_ONLY = "the two-list picker"
OFFERED = {"do": "change"}  # what an offer asks: another control for one question (plainyes)


def _longer(plan: dict, page: dict, field: dict, one: str, other: str) -> int:
    """How much longer the page is with one treatment of a question than with another, on the boards as they are drawn (pagesplit._measure)."""
    from . import pagesplit  # here: it reads the plan's neighbours
    height = pagesplit._measure(plan)
    of = lambda variant: height(page, [{**s, "fields": [{**f, "variant": variant} if f is field else f for f in s["fields"]]}  # noqa: E731
                                       if any(f is field for f in s.get("fields") or []) else s for s in page.get("sections") or []])
    return of(one) - of(other)


def _past(plan: dict, f: dict) -> bool:
    return f.get("control") in ("Picklist", "MultiPicklist") and not dslimits.fits(f["control"], f.get("variant") or "standard", len(ladder.options(f)), buildlist.guests_may(plan))


def _asked(plan: dict, f: dict) -> bool:
    return any(askedfor.holds(plan, "field", askedfor.field_id(f), k) for k in ("variant", "control"))


# What each control past a limit is called, whole: a word of one ("radio", "button", "list") also stands in an announcement on the radio and a big Send button. By control and variant,
# for the two-list picker is `standard`, the name a dropdown has too
NAMES = {("Picklist", "radio"): ("radio button", "radio buttons", "radio option", "radio options", "radio choices", "radios", "radio list", "radio picklist"),
         ("Picklist", "radiobuttons"): ("button group", "button groups", "group of buttons", "grouped buttons", "buttons in a row", "row of buttons", "radio button group"),
         ("Picklist", "iconbuttons"): ("icon button", "icon buttons"),
         ("Picklist", "surveybuttons"): ("survey button", "survey buttons"),
         ("Picklist", "visualpicker"): ("visual picker", "visual pickers"),
         ("MultiPicklist", "standard"): ("two list picker", "two list pickers", "dual list", "dual list picker", "dual listbox", "dual list box", "two list box")}
# The controls a list has inside the limits: words that name one of these beside the other leave it open which question has which
WITHIN = ("dropdown", "dropdowns", "drop down", "drop downs", "drop down list", "check box", "check boxes", "checkbox", "checkboxes", "pick list", "picklist", "select list", "text box", "text field")
# A word that can turn the control down, wherever it stands
TURNED_DOWN = re.compile(r"\b(?:not|no|nor|never|neither|without|cannot|(?:do|does|did|is|are|was|ca|wo|should|would)nt|instead|rather than|avoid\w*|stop\w*|replac\w*|remov\w*|drop(?:s|ped|ping)?"
                         r"|(?:chang|switch)\w*\b.*\bfrom)\b|n't\b")
YES = {"yes", "yep", "yeah", "ok", "okay", "sure", "please", "go"}


def _fold(words) -> str:
    """The words and numbers alone, as they are compared: capitals, hyphens, marks, the shape of a quote and the space between are no difference."""
    return " ".join(re.findall(r"[^\W_]+(?:'[^\W_]+)*", re.sub("[\u2018\u2019\u02bc`]", "'", str(words or "")).casefold()))


def _in(words: str, text: str) -> bool:
    """Whole words, in their order; no words are in no text."""
    return bool(words) and f" {words} " in f" {text} "


def _without(text: str, words: str) -> str:
    return f" {text} ".replace(f" {words} ", " | ").strip() if words else text


def _named(text: str) -> set:
    """Every control these folded words name, as (control, variant), longest name first: a radio button group is no radio button. One inside the limits is None."""
    every, found = [(n, of) for of, some in NAMES.items() for n in some] + [(n, None) for n in WITHIN], set()
    for name, of in sorted(every, key=lambda x: -len(x[0])):
        if _in(name, text):
            found.add(of)
            text = _without(text, name)
    return found


def _is(f: dict) -> tuple[str, str]:
    return str(f.get("control")), f.get("variant") or "standard"


def _sentences(text) -> list[tuple[str, str]]:
    """(the sentence, the mark that ends it). A stop after a short word or before a small letter may be an abbreviation's and ends none: a longer sentence can only hold more back."""
    out, at = [], 0
    for m in re.finditer(r"[.!?]+(?=\s|$)|\n\s*\n", text):
        if m[0].startswith(".") and (re.match(r"\s+[^\W\d_A-Z]", text[m.end():]) or re.search(r"(?:^|[\s(])[\w.]{1,3}$", text[at:m.start()])) and text[m.end():].strip():
            continue
        out.append((text[at:m.start()], m[0].strip()))
        at = m.end()
    return [*out, (text[at:], "")]


def in_request(ir: dict | None, words, field: dict, others: list = ()) -> bool:
    """Whether a control past its limit is drawn on the first draw, on the words its spec line quotes. All of this holds, or it is held and offered, which costs one yes (issue 785):
    the words stand in the saved request (capture.json's "description", or `first_pass.py --request`), inside one sentence; and that sentence, whole, names this control and no other,
    holds this question's whole label and the whole label of no other question of the form (`others`: with "Grade" and "Grade level" both there, "grade level" holds both back), asks
    nothing, and has no word that can turn it down, before or after."""
    source, own, quote = (ir or {}).get("source") or {}, _fold(field.get("label")), words.strip(" \t\r\n.,!?;:") if isinstance(words, str) else ""
    if not _fold(quote) or not own or re.search(r"[.!?]\s|\n", quote):
        return False
    found = [(line, whole, end) for text in (source.get("description"), source.get("request")) for whole, end in _sentences(str(text or "")) for line in map(_fold, whole.splitlines()) if _in(_fold(quote), line)]
    return bool(found) and all(_in(own, line) and not any(_in(_fold(x), line) for x in others) and _named(_without(line, own)) == {_is(field)} and "?" not in end
                               and not TURNED_DOWN.search(_fold(whole)) for line, whole, end in found)


def standing(before: dict, stood: set | None) -> dict:
    """{a question: the control offered on it} of each offer in a reply that was READY: one whose reply was not has been read by nobody. `stood` True: no reply of this design is checked, so each offer counts."""
    rows = [r for r in before.get("at_first") or [] if r.get("asked") and stood and (stood is True or set(lines({"at_first": [r]})) & stood)]
    return {r["id"]: (r.get("kind") or r["control"], r["asked"]) for r in rows}


def _given(words, f: dict, labels: list, offered: bool) -> bool:
    """Whether the words given with an edit are words on this very question: its whole label (not as a part of another question's longer one), its control and no other, and none that can turn
    it down. Where that control was `offered` in a reply they had, a yes with the label is enough."""
    text, own = _fold(words), _fold(f.get("label"))
    if TURNED_DOWN.search(text):
        return False
    for longer in sorted({x for x in map(_fold, labels) if x != own and _in(own, x)}, key=len, reverse=True):
        text = _without(text, longer)
    named = _named(_without(text, own))
    return _in(own, text) and (named == {_is(f)} or offered and not named and bool(set(text.split()) & YES))


OFF = r"(?:not|no|no longer|never|without|instead of|rather than|replac\w*|remov\w*|drop(?:ping)?|(?:do|does|did)(?:n't| not) (?:want|like|need|use)|from)"
SMALL = r"(?: (?:a|an|the|this|that|its|as|in|with|just|only))*"


def _yes_to_one(words, f: dict, labels: list, drawn: dict | None) -> bool:
    """A reply to the one offer that stands: it starts with a yes, names the control that was offered, or nothing but this question, and no other question. "Not a dropdown" beside it turns down
    what is drawn now, which is what the yes says too (issue 798: "Yes, radio buttons instead of the dropdown for Grade" was held back a second time). Any other word that turns something down
    counts as it always does."""
    text, own = _fold(words), _fold(f.get("label"))
    if text.split(" ")[0] not in YES - {"please", "go"} or "?" in str(words):
        return False
    others = {x for x in map(_fold, labels) if x and x != own}
    rest = _without(text, own)
    if any(_in(x, text if _in(own, x) else rest) for x in others):
        return False
    kind = bool(drawn) and drawn.get("control") != f.get("control")
    names = NAMES.get(_is(drawn), ()) if drawn else ()
    if drawn and _is(drawn) in (("Picklist", "standard"), ("MultiPicklist", "multiselectcheckbox")):
        names = [n for n in WITHIN if ("check" in n) == (drawn["control"] == "MultiPicklist") and "text" not in n]
    for name in sorted(names, key=len, reverse=True):
        rest = " ".join(re.sub(rf"(?<!\S){OFF}{SMALL} {re.escape(name)}(?!\S)", " | ", rest).split())
    if TURNED_DOWN.search(rest):
        return False
    said = _named(rest)
    if kind and (SEVERAL if f.get("control") == "MultiPicklist" else ONE).search(rest):
        return said <= {None, _is(f)}
    return said == {_is(f)} or _in(own, text) and not said


def _said_yes(offers: dict, ident: str, words, f: dict, labels: list, drawn: dict | None) -> bool:
    """The one offer that stands is this question's, and the words are a yes to it."""
    return len(offers) == 1 and offers.get(ident) == _is(f) and (plainyes.is_plain(words, OFFERED) or _yes_to_one(words, f, labels, drawn))


def names_control(words, f: dict, labels: list) -> bool:
    """Whether these words name this very question and a control beside it, whichever that is."""
    text, own = _fold(words), _fold(f.get("label"))
    for longer in sorted({x for x in map(_fold, labels) if x != own and _in(own, x)}, key=len, reverse=True):
        text = _without(text, longer)
    return _in(own, text) and bool(_named(_without(text, own)))


def carry(before: dict, plan: dict, words) -> list[str]:
    """A spec written again over a drawn form (issue 798: it took an approved control away and offered it once more): each control an edit gave a question of `before` is on the new plan too, a line
    each. Where the words given with the new spec name another control for that question, or turn this one down, it is as the new spec has it."""
    from . import controller

    out, labels = [], [f.get("label") for _, f in askedfor._questions(plan)]
    for _, f in askedfor._questions(plan):
        ident = askedfor.field_id(f)
        old, rows = askedfor.find(before, "field", ident), [r for r in askedfor.rows(before) if r["what"] == "field" and r["id"] == ident and r["key"] in ("control", "variant")]
        if not old or not rows or names_control(words, f, labels) and not _given(words, old, labels, False):
            continue
        for key in ("asked_control", "asked_said", "asked_change", "asked_now"):
            f.pop(key, None)
        plan["asked"] = [*(r for r in plan.get("asked") or [] if not (r.get("what") == "field" and r.get("id") == ident and r.get("key") in ("control", "variant"))), *copy.deepcopy(rows)]
        if _is(old) == _is(f):
            continue
        name = f.get("field")
        for key in ("control", "variant") if old.get("control") == f.get("control") else ("control", "variant", "widths", "options", "field", "new_field", "placement", "status"):
            if key in old:
                f[key] = copy.deepcopy(old[key])
            else:
                f.pop(key, None)
        if name and f.get("field") and name != f["field"]:
            controller.follow(plan, f, name)
        out.append(f"{_label(f)} keeps {_drawn(*_is(f))}, as it was asked for on the canvas")
    return out


def mark(plan: dict, f: dict, asked, ir: dict | None = None) -> str | None:
    """A control a spec line gives a question. Past its limit it is drawn on the first canvas only when the words the line quotes (`asked "..."`) pass `in_request`. In no other
    case: it is kept on the question for the reply to offer, on a line of its own where the spec marks it `asked`, though the source has the same control."""
    f.pop("asked_control", None), f.pop("asked_said", None), f.pop("asked_now", None)
    if not _past(plan, f):
        return None
    if in_request(ir, asked, f, [g.get("label") for _, g in askedfor._questions(plan) if g is not f]):
        plan["asked"] = [*(plan.get("asked") or []), {"what": "field", "id": askedfor.field_id(f), "key": "variant", "value": f.get("variant"), "name": str(f.get("label") or ""), "first": True, "words": asked}]
        return (f"{_label(f)} as {_drawn(f['control'], f.get('variant') or 'standard')} is past what the design system recommends for {len(ladder.options(f))} choices. "
                f"It is drawn on the words this line quotes, and the reply says what it costs and how it is switched back")
    f.update(asked_control=f.get("variant") or "standard", asked_now=True)
    if asked:
        f["asked_said"] = True
    drawn = _drawn(f["control"], f.get("variant") or "standard")
    return (f"{_label(f)} as {drawn} is past what the design system recommends for {len(ladder.options(f))} choices, so the first canvas has {BACK[f['control']]} "
            "and the reply offers the other: nothing to do")


BACK = {"Picklist": "a dropdown", "MultiPicklist": "check boxes"}


def _label(f: dict) -> str:
    return str(f.get("label") or f.get("field") or "a question").strip(" :*")


def _drawn(control: str, variant: str) -> str:
    return dslimits.words(control, variant)


def _them(drawn: str) -> str:
    return "them" if re.search(r"(?:buttons|boxes)\b", drawn) else "it"


def _questions(plan: dict):
    """(page, question) of each question whose control is this design's to choose: none of a matrix, a flow, a component or a section the org's own component draws."""
    reused = {c.get("key") for c in plan.get("components") or [] if c.get("decision") in ("reuse", "update")}
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            if not section.get("inner_type") and section.get("Component_Type__c") not in ("Flow", "Lightning Web Component") and section.get("component") not in reused:
                yield from ((page, f) for f in section.get("fields") or [])


NOT_YET = "OFFERED, NOT DRAWN: "
GO_ON = "Once the canvas is published and they write that they want it, whatever reply went before"


def their_edits(plan: dict, idents: set) -> list[dict]:
    """The edits that draw what these questions were held back from, each by the path an edit takes."""
    out = []
    for n, page in enumerate(planrules.pages(plan)):
        for m, section in enumerate(page.get("sections") or []):
            for k, f in enumerate(section.get("fields") or []):
                if askedfor.field_id(f) in idents and f.get("asked_control"):
                    at = f"field[{f['source_id']}]" if f.get("source_id") else f"pages[{n}].sections[{m}].fields[{k}]"
                    out += [{"at": f"{at}.{key}", "set": value} for key, value in (f.get("asked_change") or {"variant": f["asked_control"]}).items()]
    return out


def early(before: dict, plan: dict, named: set = frozenset()) -> set[str]:
    """The questions whose control or choices these edits set, by their id: what they changed, and what they named though it was so already."""
    of = lambda f: (f.get("control"), f.get("variant"), ladder.options(f))  # noqa: E731
    was = {askedfor.field_id(f): of(f) for _, f in _questions(before)}
    return {i for _, f in _questions(plan) if (i := askedfor.field_id(f)) in named or was.get(i) != of(f)}


def unnamed(before: dict, plan: dict, named: set, words, stood: set | None) -> set[str]:
    """The questions these edits give a control past its limit on words that are no words on it (issue 785: "call the phone question Mobile" beside radio buttons on a grade drew them): held
    and offered, each by itself, while the others are drawn. A plain yes is an answer to the one offer that stands (`standing`), and to none where two do: the reply then asks which."""
    if planrules.is_built(plan):
        return set()
    offers, labels = standing(before, stood), [f.get("label") for _, f in askedfor._questions(plan)]
    had = {askedfor.field_id(f): f for _, f in _questions(before)}
    return {i for _, f in _questions(plan) if (i := askedfor.field_id(f)) in named and (i not in had or _is(had[i]) != _is(f)) and _past(plan, f)
            and not _said_yes(offers, i, words, f, labels, had.get(i)) and not _given(words, f, labels, offers.get(i) == _is(f))}


SEVERAL = re.compile(r"\b(?:more than one|several|multiple|many|any number|all that apply|as many|check ?box(?:es)?|multi ?(?:select|picklist)?)\b")
ONE = re.compile(r"\b(?:only one|just one|one|single|radios?|drop ?downs?)\b")
THEIRS = ("label", "required", "required_when", "condition", "options", "source_id", "source_row", "waits_required", "asked_control", "asked_said", "asked_change", "asked_now", "asked_id")  # what stays of an edit whose kind is held


def _kind_given(words, f: dict, labels: list, offered: bool) -> bool:
    """`_given` for a question made one of several answers, or of one: its whole label and the words that say so, side by side, so what is said of the question beside it is not said of this one."""
    own = _fold(f.get("label"))
    if TURNED_DOWN.search(_fold(words)):
        return False
    for text in map(_fold, re.split(r"[,;.!?\n]|\band\b", str(words or ""))):
        for longer in sorted({x for x in map(_fold, labels) if x != own and _in(own, x)}, key=len, reverse=True):
            text = _without(text, longer)
        rest = _without(text, own)
        said = (SEVERAL if f.get("control") == "MultiPicklist" else ONE).search(rest)
        if _in(own, text) and _named(rest) <= {None, _is(f)} and (said or offered and set(text.split()) & YES):
            return True
    return False


def hold_kinds(before: dict, plan: dict, words, stood, shown: bool) -> set[str]:
    """Each question an edit made one of several answers, or of one, or gave a control past its limit with another kind of answer, on words that do not say so: it is back as the canvas has it, its field, its help text and
    all, and the change is offered (issue 798: a size question was moved to a new field with room for several answers, and nobody had asked). Their ids. Before a first reply was READY (`shown` False) an edit is the
    run's own work on the design, so only one with a control past its limit is held."""
    from . import controller
    if planrules.is_built(plan):
        return set()
    offers, labels = standing(before, stood), [f.get("label") for _, f in askedfor._questions(plan)]
    had, out = {askedfor.field_id(f): f for _, f in _questions(before)}, set()
    for _, f in _questions(plan):
        ident = askedfor.field_id(f)
        was = had.get(ident)
        if was is None or was.get("control") == f.get("control") or not (_past(plan, f) or shown and {was.get("control"), f.get("control")} == {"Picklist", "MultiPicklist"}):
            continue
        offered = offers.get(ident) == _is(f)
        if shown and (_said_yes(offers, ident, words, f, labels, was) or (_given if _past(plan, f) else _kind_given)(words, f, labels, offered)):
            continue
        change = {k: f.get(k) for k in [*f, *was] if k not in THEIRS and f.get(k) != was.get(k) and not (k == "help" and _in(_fold(f.get(k)), _fold(words)))}  # a help text the words hold is theirs
        name = f.get("field")
        for key in change:
            if key in was:
                f[key] = was[key]
            else:
                f.pop(key, None)
        f.update(asked_control=change.get("variant") or f.get("variant") or "standard", asked_change=change, asked_said=True)
        plan["asked"] = [r for r in plan.get("asked") or [] if not (r.get("what") == "field" and r.get("id") == ident and r.get("key") in change)]
        if name and f.get("field") and name != f["field"]:
            controller.follow(plan, f, name)
        out.add(ident)
    return out


def held_lines(plan: dict, idents: set) -> list[str]:
    return [f"{NOT_YET}{_label(f)} keeps {_drawn(f['control'], f.get('variant') or 'standard')}, and the reply below offers {_kind(f['asked_change'].get('control'))}"
            for _, f in _questions(plan) if askedfor.field_id(f) in idents and f.get("asked_change")]


def _kind(control: str) -> str:
    return {"MultiPicklist": "room for several answers", "Picklist": "one answer from a list"}.get(control, "the other kind of answer")


def which(before: dict, words, stood: set | None) -> list[str]:
    """The questions a plain yes left open between them."""
    offers = standing(before, stood)
    return list(offers) if plainyes.is_plain(words, OFFERED) and len(offers) > 1 else []


def redone(before: dict, plan: dict) -> set[str]:
    """The questions these edits gave another control, whatever they wrote to do it: the value itself, the whole question, or the section it is in."""
    was = {askedfor.field_id(f): _is(f) for _, f in _questions(before)}
    return {i for _, f in _questions(plan) if was.get(i := askedfor.field_id(f)) != _is(f)}  # a question that was not there is one of them


def at_first(plan: dict, first: bool, early: set | None = None, had: dict | None = None) -> list[str]:
    """The first canvas's own rule: every control past its limit is the design system's, whoever set it. It holds until a first reply was READY: what an edit
    before then set (`early`), or took past its limit with more choices, is offered and not drawn (issue 776). A redraw changes no control, and a held one leaves the control the canvas `had`."""
    lines, was = [], {askedfor.field_id(f): f for _, f in _questions(had)} if had else {}
    marked = {id(f) for _, f in askedfor._questions(plan) if f.pop("asked_now", None)}  # what this run's own spec wrote, once: a canvas can hold `asked_control` beside the very control it draws
    for _, f in _questions(plan) if not planrules.is_built(plan) else []:
        set_, row = askedfor.field_id(f) in (early or ()), askedfor.row(plan, "field", askedfor.field_id(f), "variant") or {}
        if row.get("first") and row["value"] == f.get("variant"):  # drawn on the words its spec line quotes (`mark`)
            continue
        spec = id(f) in marked and f.get("asked_control") == (f.get("variant") or "standard") and not _asked(plan, f)  # a changed spec over a form that is drawn: held and offered too (issue 785)
        if not first and not set_ and not spec:
            continue
        if _past(plan, f) and set_:
            f.update(asked_control=f.get("variant") or "standard", asked_said=True)
            plan["asked"] = [r for r in plan.get("asked") or [] if not (r.get("what") == "field" and r.get("id") == askedfor.field_id(f) and r.get("key") in ("variant", "control"))]
            drawn = was.get(askedfor.field_id(f)) or {}
            kept = drawn.get("variant") or "standard" if drawn.get("control") == f["control"] else None
            f["variant"] = kept if kept and kept != f["asked_control"] and not _past(plan, {**f, "variant": kept}) else dslimits.instead(f["control"])
            lines.append(f"{NOT_YET}{_label(f)} {'keeps' if drawn else 'has'} {_drawn(f['control'], f['variant'])}, and the reply below offers {_drawn(f['control'], f['asked_control'])}")
        elif _past(plan, f):
            lines.append(f"{_label(f)}: {f.get('variant') or 'standard'} is past the design system's limit, so the first canvas has {BACK[f['control']]}")
            f["variant"] = dslimits.instead(f["control"])
    return lines or (["what the spec line of a control asks was read"] if marked else [])


def said_first(plan: dict, ir: dict | None, first: bool, answered: set = frozenset()) -> list[str]:
    """Writes ``plan["at_first"]``: each control past its limit that the canvas does not have, and the source's own radio buttons it draws as a dropdown. `first`: no first
    reply was READY yet, so every one is found; later only those already offered stay. `answered`: the questions whose control the person's own edit named, the one thing
    that takes an offer away. A line when it changed."""
    was, source, rows = plan.get("at_first"), {str(f.get("id")): f for f in (ir or {}).get("fields") or []} if planrules.has_source_form(plan) else {}, []
    offered = {r.get("id") for r in was or []}
    for page, f in _questions(plan):
        ident = askedfor.field_id(f)
        if ident in answered:
            f.pop("asked_control", None), f.pop("asked_said", None), f.pop("asked_change", None)
            continue
        control, variant, wanted = f.get("control"), f.get("variant") or "standard", f.get("asked_control")
        if not first and ident not in offered and not wanted:  # a changed spec's own control over a drawn form is offered as the first one's was
            continue
        row = {"id": ident, "label": _label(f), "control": control, "choices": len(ladder.options(f))}
        radios = control == "Picklist" and variant == dslimits.LONG_LIST and _radios(source.get(str(f.get("source_id"))))  # the source's own circles: `swaps` says so
        if change := f.get("asked_change"):
            rows.append({**row, "asked": wanted, "kind": change.get("control") or control, "has": variant})
        elif wanted and control in BACK and variant != wanted and not _past(plan, f) and (f.get("asked_said") or not radios or wanted != "radio"):
            fits = dslimits.fits(control, wanted, row["choices"], buildlist.guests_may(plan))
            rows.append({**row, "asked": wanted, "has": variant, **({"fits": True} if fits else {}), "longer": _longer(plan, page, f, wanted, variant)})
        elif radios and row["choices"] > dslimits.HOUSE_RADIO:
            rows.append({**row, "source": "radio"})
    plan.pop("at_first", None)
    if rows and not planrules.is_built(plan):
        plan["at_first"] = rows
    return ["what the reply to the first canvas offers is written down"] if plan.get("at_first") != was else []


def _radios(asked: dict | None) -> bool:
    """The source shows every choice of this question at once, one of them picked."""
    return bool(asked) and str(asked.get("input_type") or asked.get("tag") or "").lower() in RADIOS and planrules.seen_in_source(asked)


RADIOS = ("radio", "choice-group", "scale", "linear_scale", "rating")


ASKED, GREW = "an edit set it", "an edit gave it more choices"


def _words(plan: dict, ident: str) -> str:
    """The words the chat gave for this question's control, as its spec line or `--their-words` had them."""
    return next((str(r["words"]) for k in ("variant", "control") if (r := askedfor.row(plan, "field", ident, k) or {}).get("words") and isinstance(r["words"], str)), "")


def settle(plan: dict) -> list[str]:
    """Write the rows as the plan is now; one line when they changed, so the plan that is drawn and kept has them."""
    before = plan.get("past_limit")
    out = []
    for page in planrules.pages(plan):
        for section in page.get("sections") or []:
            for f in section.get("fields") or []:
                control, variant, ident = f.get("control"), f.get("variant") or "standard", askedfor.field_id(f)
                count = len(ladder.options(f))
                if not _past(plan, f) or not (_asked(plan, f) or askedfor.holds(plan, "field", ident, "options")):
                    continue
                back = dslimits.instead(control)
                out.append({"id": ident, "label": str(f.get("label") or "").strip(" :*"), "control": control, "variant": variant, "choices": count,
                            **({"most": dslimits.PICKLIST_MOST[variant]} if control == "Picklist" else {}), "recommended": back, "longer": _longer(plan, page, f, variant, back),
                            "why": ASKED if _asked(plan, f) else GREW, **({"words": said} if (said := _words(plan, ident)) and _asked(plan, f) else {})})
    if out:
        plan["past_limit"] = out
    else:
        plan.pop("past_limit", None)
    return ["each control past the design system's limits is written down"] if plan.get("past_limit") != before else []


def _said(row: dict) -> tuple[str, str]:
    """(how it is drawn and what the design system would do, why)."""
    if row["control"] != "Picklist":
        return STAFF_ONLY, "The design system uses check boxes unless only staff fill the form in, because the two-list picker is made for staff"
    drawn = _drawn(row["control"], row["variant"])
    why = f"{row['choices']} choices make the page {row['longer']} px longer" if row["longer"] > 0 else f"{row['choices']} choices are too many to take in at once"
    return drawn, f"The design system uses a dropdown above {row['most']} choices, because {why}"


def again(plan: dict, named: set) -> list[str]:
    """The lines of the questions whose control or choices this edit set past the limit, drawn or held back: said with that edit, however often they were said before."""
    if plan.get("which"):  # it names each of them
        return lines({"which": plan["which"]})
    return lines({**{k: [r for r in plan.get(k) or [] if r["id"] in named] for k in ("past_limit", "at_first")}})


def lines(plan: dict) -> list[str]:
    """For the reply: one line for each, with its way back; and each one it was given and does not draw yet. A question in both has one line, so "say the word" means one thing (issue 802)."""
    out, held = [], {r["id"] for r in plan.get("at_first") or [] if r.get("asked") and r.get("kind")}
    grew = {r["id"]: r["choices"] for r in plan.get("past_limit") or [] if r["id"] in held}
    for row in plan.get("past_limit") or []:
        if row["id"] in grew:
            continue
        drawn, why = _said(row)
        out.append(f"“{row['label']}” is drawn as {drawn}. {why}. Say the word and I will switch it back." if row["why"] != GREW else
                   f"“{row['label']}” is still drawn as {drawn}, now with {row['choices']} choices. {why}. Say the word and I will switch it.")
    for row in plan.get("at_first") or []:
        if row.get("asked"):
            drawn, has = _drawn(row.get("kind") or row["control"], row["asked"]), _drawn(row["control"], row.get("has") or dslimits.instead(row["control"]))
            if row.get("kind"):
                now = f"is still drawn as {has}, now with {grew[row['id']]} choices" if row["id"] in grew else f"is as it was, with {has}"
                out.append(f"“{row['label']}” {now}: {_kind(row['kind'])}, as {drawn}, is not drawn. Say the word and I will change it.")
                continue
            longer = f" ({drawn} would make the page {row['longer']:,} px longer)" if row["longer"] > 0 else ""
            if row.get("fits"):
                out.append(f"“{row['label']}” has {has} now, and could have {drawn}: with {row['choices']} choices the design system takes {_them(drawn)} there. "
                           f"Say the word and I will change it.")
                continue
            uses = f"With {row['choices']} choices the design system uses {BACK[row['control']]}" if row["control"] == "Picklist" else f"Unless only staff fill it in, the design system uses {BACK[row['control']]}"
            out.append(f"“{row['label']}” is drawn as {has}, not as {drawn}. {uses}{longer}. Say the word and I will make {'them' if drawn.endswith('buttons') else 'it'} {drawn}.")
    if plan.get("which"):
        some = [f"“{r['label']}” as {_drawn(r.get('kind') or r['control'], r['asked'])}" for r in plan["which"]]
        out.append(f"{len(some)} changes are offered and none of them is made: {', '.join(some[:-1])} and {some[-1]}. Name each one you want.")
    return out


def swaps(plan: dict) -> tuple[str, str]:
    """(the source's own radio buttons that are a dropdown here, in either look, the same in the reply's few words)."""
    names = [f"“{row['label']}”" for row in plan.get("at_first") or [] if row.get("source")]
    rows = [f"{row['label']} ({row['choices']} choices)" for row in plan.get("at_first") or [] if row.get("source")]
    named = f"{', '.join(rows[:-1])} and {rows[-1]}" if len(rows) > 1 else "".join(rows)
    return (f"Your original shows every choice at once on {named}. This form has a dropdown there, which is what the design system uses for a longer list. "
            f"Say which you want as radio buttons and I will change {'it' if len(rows) == 1 else 'them'}.",
            f"{reusedcomponent.some(names)} {'is a dropdown' if len(names) == 1 else 'are dropdowns'} here, where your original shows every choice at once.") if rows else ("", "")


def note(plan: dict, field: dict) -> str | None:
    """The same for whoever builds it, None for a question inside the limits."""
    row = next((r for r in plan.get("past_limit") or [] if r["id"] == askedfor.field_id(field)), None)
    if row is None:
        return None
    drawn, why = _said(row)
    how = f"{GREW}: keep it" if row["why"] == GREW else f"drawn past the limit on these words given by the chat: \"{row['words']}\". Keep it" if row.get("words") else f"{ASKED}: keep it"
    return f"Drawn as {drawn}, {how}. {why}"
