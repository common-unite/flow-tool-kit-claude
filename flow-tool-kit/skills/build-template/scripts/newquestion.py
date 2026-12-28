"""The one question a chat asks before it makes a form or changes one (issues 817, 821, 826 and 827), and Claude Code's, from the same words.

It is read by somebody who runs a camp or a garden: at most eight short lines, 150 words (onequestion.fit), each one naming what the yes writes or changing what the person decides. Everything a yes writes
is named or counted. API names, values, how to do something and the longer reasons go to the full list (`details`), which the reply after the build offers. What was only found out about the org is in
`learned` too, so a later step of the same yes says it and never asks about it again (wholebuild.carried).

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import dataclasses
import re

import addressparts
import brandlook
import buildlist
import brandstyles
import chatbuild as cb
import conversionwords
import formchange
import fromlibrary
import newfields
import onequestion
import ownheader
import placeholders
import reusedcomponent
import suggestionsleft
import whichorg

EMAILS = {"confirmation": "confirmation", "saved": "saved progress", "resume": "resume link"}
DETAILS = "the names and values of this build"
CONFIRM = re.compile(r" [^.]*: if (?:that is not so|you want the form without it), say no\.")  # a question before the build, and no question after it
PICTURE = re.compile(r"^The [a-z ]+ will not be on this form|^After the build I tell you how to upload")
IMAGE = re.compile(r'(\bimage) from "[^"]*" to "[^"]*"')
STYLES = re.compile(r"(its colors and styles changed) \((?:[^()]|\([^()]*\))*\)")  # which, and to what, is said by the look lines and after the build
LOOKS_NOW = re.compile(r"^This form has the look of |^This update |it is not known whether this update changes ")
FONTS = re.compile(r"^The canvas shows the fonts? (.+?), but Flow Tool Kit loads no font files, so (.+?) shows? instead")
CONFIG, LAYOUT = re.compile(r"^No project config for this org .*: built as the (\w+) edition"), re.compile(r"^The (\w+) banner is a component this org does not have, and this build makes none")
TAKES = re.compile(r"no longer (?!has these, and they stay)|\bemptie[sd]\b|takes? out|takes? off|taken off|\bis deleted\b|now saves to", re.I)  # a change that takes something away is shown before one that does not
NAMED = re.compile(TAKES.pattern + r"|\btwice\b|\bthey stay on the form\b", re.I)  # and what is asked twice, or asked for and not done, is never one of "N more changes" (issue 830)
QUOTE = re.compile(r'"([^"]*)"')
SAID_SHORT = ((re.compile(r"\b(Page \d+) of \d+,"), r"\1,"), (re.compile(r", as the design no longer has (?:it|them):"), ":"), (re.compile(r" \(section \d+ of \d+\)"), ""), (re.compile(r'the question "([^"?]*)\??": its words from ("[^"]*") to ("\1\??")'), r"the question \2 is now \3"),
              (re.compile(r"the settings of its form \([^()]*\)"), "some of its settings"), (re.compile(re.escape(formchange.SAVES) + r" (\S+), in place of (\S+?)(?=[;.]?(?:\s|$))"), r"it now saves to \1, not \2"))
SEVERAL = re.compile(r'asking the question "[^"]*"(?:; the question "[^"]*")+')
DOWN = re.compile(r" The pages? after it moves? one down\.$")
NO_UNDO = "No undo: the way back is an earlier version of the canvas."
CHANGES = "What changes on the form:"
REWRITES = "Every section is written again, and a page no longer on the canvas is deleted. No undo: the way back is an earlier version of the canvas."
ORG_WIDE = "Your org's own form style takes this look where it has none, so other forms that follow it change too."
HIDDEN = "{} hidden until you give people access. I name them after the build."
SHORT = {formchange.SAVED_BEFORE.removeprefix("- "): "Answers people already gave stay where they were saved. This change does not move them."}

_listed, _brief = onequestion.listed, onequestion.brief


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def asked(labels) -> str:
    """What a new page or section asks, by the words it has on the form: as many as a line has room for, and the others counted."""
    labels = [_brief(x) for x in labels]
    return next((x for n in (6, 5, 4, 3) if onequestion.count(x := _listed(labels, n)) <= 13), _count(len(labels), "question"))


def _named(labels, n: int) -> str:
    return _listed([_brief(x) for x in dict.fromkeys(labels)], n)


# ---------------------------------------------------------------- pages and sections that come, go and move (issue 830)
def the_pages(pages: list) -> list[str]:
    """What becomes of the form's pages, never by a list of numbers. pages: (its name, its number now or None, its number after it, the sections of a new one, its questions), in their new order."""
    name = lambda x: _brief(x[0]) or f"the page that was number {x[1]}"  # noqa: E731
    out = [f"{cb.page_name(x[2], _brief(x[0]))}, is new{f', with {_listed(map(_brief, its), 3)}' if (its := [s for s in x[3] if s != x[0]]) else ''}{(',' if its else '') + f' and asks {asked(x[4])}' if x[4] else ''}." for x in pages if x[1] is None]
    stay = [x for x in pages if x[1] is not None]
    was, order = [x[1] for x in stay], sorted(x[1] for x in stay)
    off = [n for n, x in enumerate(was) if x != order[n]]
    alone = next((n for n in off if (rest := was[:n] + was[n + 1:]) == sorted(rest)), None)
    if len(off) == 2:
        a, b = (stay[n] for n in off)
        return [*out, f"{_cap(name(a))} and {name(b)} change places: {name(a)} is now page {a[2]}, and {name(b)} page {b[2]}."]
    if alone is not None:
        x = stay[alone]
        return [*out, f"{_cap(name(x))} moves from page {x[1]} to page {x[2]}. The other pages keep their order."]
    if off:
        return [*out, f"The pages are now in this order: {'; '.join(name(x) for x in pages)}."]
    first = min((x[2] for x in pages if x[1] is None), default=len(pages))
    after = [x for x in stay if x[2] > first]
    if len(out) == 1 and after and all(x[2] == x[1] + 1 for x in after):
        return [f"{out[0]} The page{'s after it move' if len(after) > 1 else ' after it moves'} one down."]
    return [*out, *(["The other pages keep their order."] if out and after else [])]


def on_two_pages(titles: list, stays: str, goes: str, comes: bool, some=()) -> str:
    """Sections the form would then have twice, as nothing moves one to another page. stays, goes: each page, by its number and name. comes: this change puts them there. some: the questions of it, when
    not every one of them is asked on the other page."""
    one, its = len(titles) == 1, _listed(map(_brief, titles), 5)
    if some:
        return f"{its} stays on {stays}, and {_named(some, 3)} {'is' if len(some) == 1 else 'are'} then asked twice. Take that section out in Form Builder."
    if comes:
        return f"{its} go{'es' if one else ''} on {goes}. The old one{'' if one else 's'} stay{'s' if one else ''} on {stays}, so {'its' if one else 'their'} questions are asked twice until you delete {'it' if one else 'them'} in Form Builder."
    return f"{its} {'is' if one else 'are'} on the form twice: on {stays} too, left from an earlier change. Delete {'that one' if one else 'those'} in Form Builder, so nobody is asked twice."


STAYS = "The design no longer has these"


def they_stay(left: list) -> str:
    """What the design no longer has. Nothing of it is deleted."""
    pages = [f"the page {x.get('title') or 'untitled'}" for x in left if x["what"] == "page"]
    said = [*pages, *(f"the section {x.get('title') or 'untitled'}" for x in left if x["what"] == "section" and not x.get("with_its_page") and not x.get("twice"))]
    last = f", as the last page{'' if len(pages) == 1 else 's'}" if pages else ""
    said[len(pages) - 1:len(pages)] = [f"{said[len(pages) - 1]}{last}"] if pages else []
    return f"{STAYS}, and they stay on the form: {', '.join(said)}. To take {'it' if len(said) == 1 else 'one'} off, delete it in Form Builder." if said else ""


# ---------------------------------------------------------------- the lines, each from what the plan and the org say
def the_form(plan: dict, pages: int, sections: int, header: bool, twin: bool) -> str:
    name, taken = str((plan.get("template") or {}).get("Name") or ""), buildlist.taken(plan)
    return (f"The form {name}, as on the canvas: {_count(pages, 'page')}, {_count(sections, 'section')}" + (" and a header that shows its title" if header else "") + "."
            + (f" The name {taken} was taken." if taken else " Your org has another form with this name, and that one stays." if twin else ""))


def the_fields(make: dict | None, library):
    """The new fields, and who they are opened for. Whoever is connected is the person who asks."""
    if not make or not make.get("rows"):
        return ""
    labels, held, people = [r["label"] for r in make["rows"]], make["covers"]["set"].get("id"), make["covers"].get("people")
    it, who = "it" if len(labels) == 1 else "them", str(make.get("who") or "")
    mine = isinstance(people, str) or bool(library) and who == fromlibrary.owner(library)["said"].partition(", the account")[0]  # a word and no list: whoever the connector is
    has = "" if library else newfields.said_held(make["covers"]["set"].get("held") or [])
    opens = (f". The access I made for this form before opens {it} too" + (f", for {has}" if has else "") if held else f", and the access that opens {it} for you" if people and mine else
             f", and the access that opens {it}, given to nobody yet" if not people else f", and the access that opens {it} for {who}")

    def say(n):
        more = " (all on the canvas's Field audit)" if len(labels) > n + 1 else ""
        return f"{_count(len(labels), 'new field')}, {_named(labels, n)}{more}{opens}."
    return say


def the_reuse(plan: dict):
    """The components of the org's own that it uses, and what that changes on the form."""
    parts = {c.get("key"): c for c in plan.get("components") or [] if c.get("decision") in ("reuse", "update") and c.get("name")}
    found = [(parts[s.get("component")], s) for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") in parts]
    if not found:
        return ""
    title = lambda s: str(s.get("Title__c") or s.get("Header_Title__c") or "").strip()  # noqa: E731
    match = lambda c: c.get("library_match") if (c.get("library_match") or {}).get("name") == c["name"] else c.get("catalog_match") or {}  # noqa: E731
    adds, softer, harder = [], [], []
    for c, s in found:
        adds += [a.get("label") or reusedcomponent.bare(a.get("field")).removesuffix("__c").replace("_", " ") for a in (match(c).get("holds") or {}).get("adds") or c.get("adds") or []]
        for to, out in ((False, softer), (True, harder)):
            turned = [x for x in reusedcomponent.flags(s, match(c)) if x["required"] == to != x["before"]]
            address = {reusedcomponent.bare(f.get("field")) for kind, run in addressparts.groups(s.get("fields") or []) if kind == "address" for f in run}
            parts_of = [x for x in turned if x["field"] in address]
            out += (["the address"] if len(parts_of) > 1 else [x["label"] for x in parts_of]) + [x["label"] for x in turned if x not in parts_of]
    name = lambda c: re.sub(r"\s*\bcomponent$", "", reusedcomponent.label({"label": match(c).get("label"), "name": c["name"]}), flags=re.I) or "form"  # noqa: E731

    def say(n):
        it = "It" if len(found) == 1 else "They"
        also = [*([f"also ask{'s' if it == 'It' else ''} {_named(adds, n)}"] if adds else []), *(f"make{'s' if it == 'It' else ''} {_named(x, n)} {to}" for x, to in ((softer, "optional"), (harder, "required")) if x)]
        c, s = found[0]
        first = (f"{'Flow Tool Kit' + chr(39) + 's' if match(c).get('packaged') else 'Your'} {_brief(name(c))} component for {_brief(title(s) or 'its section')}, as it is." if len(found) == 1 else
                 f"Your org's own components for {len(found)} sections, as they are: {_named([title(s) or name(c) for c, s in found], n)}.")
        return first + (f" {it} {' and '.join(also)}." if also else "")
    return say


def the_components(plan: dict, made: list, header: bool):
    """The form components a build by Claude Code writes in the org for this form. made: those of the plan it makes."""
    keys = {c.get("key") for c in made}
    titles = [str(s.get("Title__c") or s.get("Header_Title__c") or "a section") for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") in keys]
    copies = sum(c.get("decision") == "extend" for c in made)
    if not titles and not header:
        return ""
    return lambda n: ("Made with it in your org: " + " and ".join([*([f"{_count(len(titles), 'form component')}, for {_named(titles, n)}"] if titles else []), *(["a header for its banner"] if header else [])]) + "."
                      + (" One is a copy of a component of yours, changed for this form. Yours stays as it is." if copies == 1 else f" {copies} are copies of components of yours, changed for this form. Yours stay as they are." if copies else ""))


def the_rest(active: bool, library: bool) -> str:
    return (("You can open and try it. It is" if active else "It is not switched on yet, and it is") + f" on no page, sends no email, and nothing is deleted.{' Your library in Claude is updated too.' if library else ''}")


def not_yet(items: list):
    """What the canvas shows and this yes does not make, the one that matters most first."""
    items = list(dict.fromkeys(x for x in items if x))
    return (lambda n: f"Not included yet: {_listed(items, n)}.") if items else ""


def left_items(plan: dict, waits, parts, gaps, pictures, emails, converts, new: bool = True) -> list[str]:
    """waits: a payment that cannot be asked yet. parts: the sections whose flow or component the org does not have. gaps: the choices its lists do not have."""
    return [*(["online payment (people could send it without paying)"] if waits else []), *(f"the part {_brief(x)} needs (your org does not have it)" for x in parts),
            *(f"{'the choice ' + _brief(g['missing'][0]) if len(g['missing']) == 1 else str(len(g['missing'])) + ' choices'} of {_brief(g['label'])} (your org's list does not have {'it' if len(g['missing']) == 1 else 'them'})" for g in gaps),
            *(f"the {x}" for x in pictures), *([f"the {_listed(emails)} email{'' if len(emails) == 1 else 's'}"] if emails else []),
            *([f"{_listed(conversionwords.targets(plan))} records from the answers"] if converts else []), *(f"{_brief(x)} (only suggested)" for x in (suggestionsleft.not_built(plan) if new else []))]


def the_placeholders(plan: dict):
    shown = [f"{words} in {places[0]}" for words, places in placeholders.on_form(plan).items()]
    return (lambda n: f"Still {'a placeholder' if len(shown) == 1 else 'placeholders'}: {_listed(shown, n)}.") if shown else ""


def the_look(colors: bool, fonts: list, banner: bool, reused: bool, shows: str = "") -> list[tuple]:
    what = [*(["colors", "text size"] if colors else []), *(["the font"] if fonts else []), *(["the banner"] if banner else []), *(["the parts you reuse"] if reused else [])]
    return [*([(0, shows)] if shows else []), *([(4, f"{_cap(_listed(what))} can differ a little from the canvas.")] if what else [])]


def in_short(change: str) -> str:
    """A change in fewer words: which page, what a question asks now, and the first words of a long text."""
    change = QUOTE.sub(lambda m: f'"{_brief(m[1], 8)}"' if len(m[1].split()) > 8 else m[0], change)
    for find, say in SAID_SHORT:
        change = find.sub(say, change)
    return SEVERAL.sub(lambda m: f"asking {asked(QUOTE.findall(m[0]))}", change)


def the_changes(lines: list):
    """What an update changes, each a line of its own. What takes something away comes first where not all of them fit, and the others are counted."""
    lines = [SHORT.get(y.rstrip("."), onequestion.plainly(in_short(y))) for x in lines if (y := x.removeprefix("- "))]
    first, whole = sorted(lines, key=lambda x: (not NAMED.search(x), not TAKES.search(x))), [y for x in lines for y in onequestion.spread(x)]
    must = sum(bool(NAMED.search(x)) for x in lines)

    def say(n):
        n = max(n, must)
        if len(lines) <= n:
            return whole if len(whole) <= n else lines
        return [*first[:n], f"And {_count(len(lines) - n, 'more change')}{', none of which takes anything away' if not TAKES.search(first[n]) else ''}: ask, and I list every one."]
    return say


def elsewhere(apart: list) -> str:
    n = sum(x.startswith("- ") for x in apart)
    return f"{n} other thing{' is' if n == 1 else 's are'} not the same on your live form and on its canvas. I leave {'it' if n == 1 else 'them'} alone." if n else ""


def near(plan: dict):
    """A near fit is built new. Said where there is room: it is an offer, and nothing the yes writes."""
    import libraryreuse
    asks = [c["library_match"] for c in libraryreuse.library_asks(plan)]
    return (lambda n: f"Your library has a near fit for {_named([m.get('section') or 'a section' for m in asks], n)} ({_named([reusedcomponent.label(m) for m in asks], n)}). I build {'it' if len(asks) == 1 else 'them'} new unless you say so.") if asks else ""


def put(says: list, verb: str, form: str, org: str) -> dict:
    """The question. verb: build, finish or update."""
    place = org.split(", through ")[0].split(" (")[0]
    make, finish, change = onequestion.LEAD
    lead = f"{change}{form} in {place}:" if verb == "update" else f"{finish if verb == 'finish' else make}{place}:"
    return onequestion.put([(rank, x) for rank, x in says if x], verb, "it", org, of=("form", "changes") if verb == "update" else ("form", "fields"), names=[form], lead=lead)


def unsaid(says: list, text: str) -> list[str]:
    """Each statement the question had no room for, or said with fewer names: the full list has it whole, as the question says that it can be asked for."""
    given = [x(99) if callable(x) else x for _, x in says]
    return [y for x in given for line in ([x] if isinstance(x, str) else x or []) if (y := onequestion.plainly(line)) and y not in text]


def look_changes(look: list) -> list[str]:
    """What an update does to the look, by what it is; each value is in the reply after it (Found.details)."""
    plain = lambda x: re.sub(r" \([^()]*\)", "", re.sub(r"\bgo(es)? from .+? to [^;]*?(?=;|\.$)", lambda m: "changes" if m[1] else "change", CONFIRM.sub("", x)))  # noqa: E731
    return [plain(x) for x in look if LOOKS_NOW.search(x)]


def changed(lines: list) -> list[str]:
    """formchange's list without what the question says itself: its heading, that the rest stays, and the way back. When the texts it empties are all that changes, each is a line of that list already."""
    listed = any(x.startswith("- ") and x.endswith(" is emptied.") for x in lines)
    takes, stays = (any(x.startswith(those) for x in lines) for those in (("It takes off ", "It empties "), STAYS))
    return [IMAGE.sub(r"\1 changes", STYLES.sub(r"\1", x)) for x in lines if x not in (formchange.HEAD, formchange.REST) and formchange.WAY_BACK not in x
            and not (listed and x.startswith(cb.EMPTIED)) and not ((takes or stays) and x == formchange.NOTHING) and not (stays and x.endswith("numbered again, in the same order."))]


def every_change(changes: list, look: list, header=()) -> list[str]:
    """What an update changes: the question's list, and the full one."""
    return [*changed(changes), *look_changes(look), *header]


def page_list(pages: list) -> list[str]:
    """pages: (its label, the titles of its sections) each."""
    return [f"{cb.page_name(n, label)}: {', '.join(str(x or 'untitled') for x in titles)}." for n, (label, titles) in enumerate(pages, 1)]


def whole_list(changes: list) -> list[str]:
    """Every change, in its full words, under one heading."""
    lines = [x.removeprefix("- ") for x in changes]
    return [CHANGES, *(f"- {x}" for x in lines)] if lines else []


def look_from(plan: dict, styled: bool) -> str:
    """Whose look a new form wears."""
    kit = f', from "{brandlook.kit_title(plan)}"' if brandlook.case(plan) == "kit" else ""
    return f"It wears the look on the canvas{kit}: its colors, fonts and corners." if styled or kit else "Its colors and fonts follow your org's own Form Style."


def values(look: list) -> list[str]:
    """What the question left out of the look, for the reply after the build: its values, and how to load a font."""
    return [CONFIRM.sub("", x) for x in look if not PICTURE.match(x) and x != formchange.NOT_AS_DRAWN and not x.startswith("- ")]


def pictures_missing(look: list) -> list[str]:
    return [CONFIRM.sub("", x) for x in look if PICTURE.match(x) and not x.startswith("After")]


@dataclasses.dataclass
class Found:
    """What the dry run found, by what it is about. make: what is made before the form (wholebuild.prepare), None for the form's own step after the yes. changes: of a form that is there, each thing
    that changes on it (formchange.told), None for a new one."""
    org: str
    plan: dict
    pages: list
    facts: dict
    library: object
    header: list
    makes_header: bool
    reused: list
    later: list
    active: bool
    conversion: list
    made_before: list
    parts: list
    left: dict
    look: list
    also: list
    known: list
    warnings: list
    no_picture: list
    styled: bool
    changes: list | None = None
    apart: list = dataclasses.field(default_factory=list)  # of a change: what the live form has otherwise than its design, which nobody asked about and nothing changes (onlyasked)
    finishes: bool = False
    offers: list = dataclasses.field(default_factory=list)
    asks_new: dict | None = None  # of a change: the plan with only the questions it asks for the first time
    syncs: bool = False  # of a change: the component library in Claude gets it too

    def shut(self) -> collections.Counter:
        """Each question somebody who does not sign in would not see, and how many of its name there are."""
        return collections.Counter(h["question"] for h in (self.facts.get("guest_read") or {}).get("hidden") or [])

    def looks(self) -> list[str]:
        """How it looks, without a second sentence of where its styles come from when that could not be read, and what else is not as the canvas or the person's edition has it."""
        out = [y for x in self.look if (y := x.removeprefix(brandlook.INHERITS).strip() if brandstyles.UNREAD in self.look else x)]
        out += [f"The canvas's {m[1]} banner is not in your org, so the form takes Flow Tool Kit's own Banner with the same words, picture and colors." for w in self.warnings if (m := LAYOUT.match(w))]
        return out + [f"It is made for the {m[1]} edition of Flow Tool Kit: no saved settings say which one your org has." for w in self.warnings if (m := CONFIG.match(w))]

    def notes_for_the_chat(self) -> list[str]:
        """The warnings without those the question and the reply say themselves."""
        return [w for w in self.warnings if not LAYOUT.match(w) and not CONFIG.match(w)]

    def learned(self) -> list[str]:
        return [*self.parts, *self.twin(), *([cb.reused_line(self.reused)] if self.reused else [])]

    def twin(self) -> list[str]:
        return [cb.another_form_line(self.name)] if self.facts["same_name"] else []

    @property
    def name(self) -> str:
        return str((self.plan.get("template") or {}).get("Name") or "")

    def says(self, make: dict | None) -> list[tuple]:
        """(rank, statement) each. Whoever it is made as is in the reply after it; in production it is said before."""
        me = [(0, whichorg.before(fromlibrary.owner(self.library) if self.library else None).replace(whichorg.UNSURE, "."))] if "(production)" in self.org else []
        fields, holders, look = (0, the_fields(make, self.library)), (0, the_placeholders(self.plan)), self.differs()
        left = (0, not_yet(left_items(self.plan, self.left.get("waits"), self.left.get("parts") or [], self.left.get("gaps") or [], self.no_picture, self.emails(), bool(self.conversion) and self.changes is None, self.changes is None)))
        hidden = (0, HIDDEN.format("Some questions stay" if self.changes is None else "New questions stay") if self.hides(make) else "")
        offer, drift = (5, near(self.plan)), [(0, x) for x in self.also]
        if self.changes is None:
            return [(0, the_form(self.plan, len(self.pages), sum(len(s) for _, s in self.pages), self.makes_header, bool(self.facts["same_name"]))), fields, (0, the_reuse(self.plan)), (0, the_rest(self.active, bool(self.library))),
                    *me, *drift, left, holders, hidden, *look, offer]
        stays = "Everything else stays as it is." + (" Your library in Claude is updated." if self.syncs else "")
        return [(0, the_changes(every_change(self.changes, self.look, self.header))), fields, *drift, left, holders, (0, f"{stays} Nothing is deleted. {NO_UNDO}"), *me, hidden, (4, elsewhere(self.apart)), *look, offer]

    def question(self, make: dict | None) -> dict:
        """What is shown."""
        out = put(self.says(make), "finish" if self.finishes else "build" if self.changes is None else "update", self.name, self.org)
        return {**out, "offers": [*self.offers, *(["person", *(["nobody"] if make["covers"]["people"] else [])] if make and "id" not in make["covers"]["set"] else [])]}

    def emails(self) -> list[str]:
        """The emails the canvas shows, which are a step of their own."""
        names = [words for key, words in EMAILS.items() if ((self.plan.get("emails") or {}).get(key) or {}).get("name")]
        return names if any(row["follow_up"] == "email templates" for row in self.later) else []

    def differs(self) -> list[tuple]:
        """What is not as the canvas shows it. The words in the banner are the one thing said exactly: visitors read them first."""
        new = self.changes is None
        named = new and any("the name it is saved under" in x for x in self.header)
        shows = (f"The banner shows {self.name}{', unless only people who sign in fill it in. Then say so' if any(ownheader.UNSAID in x for x in self.header) else ''}.") if named else ""
        return the_look(new and not self.styled or brandstyles.UNREAD in self.look, [x for x in self.look if FONTS.match(x)], new and (any(LAYOUT.match(w) for w in self.warnings) or "banner picture" in self.no_picture),
                        formchange.NOT_AS_DRAWN in self.look, shows)

    def hides(self, make: dict | None) -> bool:
        """Whether somebody has to be given access before a question of it shows. A field this build makes is known to be hidden; who can see one the org had before is not read (whoopens.first)."""
        plan, namespace = self.plan if self.asks_new is None else self.asks_new, self.facts["check"]["namespace"]
        asked = bool(make and make["rows"]) or bool(newfields.had_before(plan, namespace) if make else newfields.asked_fields(plan, namespace))
        return asked or self.changes is None and bool(self.shut())  # what somebody not signed in reads was read for this form: a public one too whose plan names no guest (issue 823)

    def details(self, make: dict | None) -> dict:
        """The full list, for whoever asks: API names, values, how to load a font, the edition, and each longer reason the question gave in a few words."""
        new = [x.removeprefix("- ").rstrip(".") + "." for x in make["new_form"] if x.startswith(("- The new field", "- The permission set", "Your org puts"))] if make else []
        first = whole_list(every_change(self.changes, self.look, self.header)) if self.changes is not None else []
        kept = [*page_list([(page.get(cb.N + "Page_Label__c"), [s.get(cb.N + "Title__c") or s.get(cb.N + "Header_Title__c") for s in sections]) for page, sections in self.pages]),
                f"Flow Tool Kit adds one record of saved starting answers to {self.name}."] if self.changes is None and not self.finishes else []
        kept += [look_from(self.plan, self.styled)] if self.changes is None else []
        plan = self.plan if self.asks_new is None else self.asks_new
        fresh, shut = [r["label"].rstrip(" :*?") for r in make["rows"]] if make else [], self.shut()
        own = [x for y in (newfields.had_before(plan, self.facts["check"]["namespace"]) if make else newfields.asked_fields(plan, self.facts["check"]["namespace"])).values() if (x := y.rstrip(" :*?")) not in fresh]
        sees = [*([f"Nobody sees {_listed(dict.fromkeys(fresh))} until they are given access."] if fresh else []), *([f"Only people whose permission sets open them see {_listed(dict.fromkeys(own))}."] if own else []),
                *([f"People who are not signed in do not see {_listed(shut)} until you give them access."] if shut and (self.changes is None or fresh or own) else [])]
        rows = [x.removeprefix("- ") for x in self.look[self.look.index(formchange.NOT_AS_DRAWN) + 1:] if x.startswith("- ")] if formchange.NOT_AS_DRAWN in self.look else []
        kept += [whichorg.before(fromlibrary.owner(self.library) if self.library else None)]
        kept += unsaid(self.says(make)[self.changes is not None:], self.question(make)["text"])
        every = [*first, *self.apart, *kept, *new, *([] if make else self.made_before), *self.also, *self.twin(), *values(self.looks()), *rows, *pictures_missing(self.look), *([cb.reused_line(self.reused)] if self.reused else []), *sees, *self.parts, *self.known, *self.header]
        return {"follow_up": DETAILS, "names": [], "skill": "nobody: for whoever looks after your org", "what": "\n".join(dict.fromkeys(every))}
