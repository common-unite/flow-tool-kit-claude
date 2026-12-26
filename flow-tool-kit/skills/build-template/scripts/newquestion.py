"""The one question a chat asks before it makes a new form, whole and in the order a person reads it (issue 817).

Live on 2.2.114 the printed question asked at its top and at its end, counted records nobody could match with its list, said the same of access once for every question, and left out the emails the
canvas shows and the library that is updated too. The chat put lines of its own around it. Here it is put together from what the dry run found, with nothing left to add:

    what is made (counted, then listed), what this build leaves out, who can use the form, how it looks, who it is made as, and the one ask

Live on 2.2.115 that was a page of text, with API names, color values and how to load a font, so nobody could tell what they said yes to (issue 821). What is shown is `ask`: about ten short
statements that name everything a yes makes. The whole list is `whole`: it is kept in the file beside it, the question's id is made of both, and a later step of the same yes is compared with it
(wholebuild.unnamed). Its names and values are said once, in the reply after the build (`details`). What was only found out about the org is in `learned` too, so it is never asked about again.
A change to a form that is there has its own question (chatbuild.build_ask).

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import dataclasses
import re

import brandlook
import buildlist
import brandstyles
import chatbuild as cb
import conversionwords
import formchange
import fromlibrary
import newfields
import ownheader
import whichorg
import wholebuild

STARTING = "- A set of saved starting answers: Flow Tool Kit adds a Pre-fill Template, one Form Submission record, to every new form by itself"
EMAILS = {"confirmation": "confirmation", "saved": "saved progress", "resume": "resume link"}
NOT_SEEN = "Until you give people access, they"
MOST = 12  # questions named in one line; the reply after the build names every one
OBJECT = re.compile(rf"\b{cb.N}Form_Submission__c\b(?!\.)")
TO_GIVE = "To give it to somebody"
DETAILS = "the names and values of this build"
NAMES = re.compile(r" \((?:\w+\.)?\w+__c(?:, on [^()]*)?\)")  # an API name after the label it belongs to
CONFIRM = re.compile(r" [^.]*: if (?:that is not so|you want the form without it), say no\.")  # a question before the build, and no question after it
PICTURE = re.compile(r"^The [a-z ]+ will not be on this form|^After the build I tell you how to upload")
FONTS = re.compile(r"^The canvas shows the fonts? (.+?), but Flow Tool Kit loads no font files, so (.+?) shows? instead")
CONFIG, LAYOUT = re.compile(r"^No project config for this org .*: built as the (\w+) edition"), re.compile(r"^The (\w+) banner is a component this org does not have, and this build makes none")


def plain(text: str) -> str:
    """The package's own object by the name people see. Every other name is said as it is made."""
    return OBJECT.sub("the Form Submission", text)


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def _listed(names: list) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


@dataclasses.dataclass
class Found:
    """What the dry run found, by what it is about. make: what is made before the form (wholebuild.prepare), None for the form's own step after the yes."""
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
    suggested: list
    made_before: list
    who_can: list
    parts: list
    look: list
    also: list
    warnings: list
    no_picture: list
    styled: bool

    def head(self, make: dict | None) -> str:
        """Each count is one the lines under it can be matched with."""
        made = [f"the form with {_count(len(self.pages), 'page')} and {_count(sum(len(s) for _, s in self.pages), 'section')}", *(["a header"] if self.makes_header else [])]
        if make:
            made += [_count(len(make["creates"]), "new field"), *([] if "id" in make["covers"]["set"] else ["1 permission set"])]
        return f"This is what I will make in {self.org} after your yes: {_listed([*made, '1 set of saved starting answers'])}."

    def listed(self) -> list[str]:
        out = [f"- Form Template: {(self.plan.get('template') or {}).get('Name')}"]
        for n, (page, sections) in enumerate(self.pages, 1):
            titles = ", ".join(str(s.get(cb.N + "Title__c") or s.get(cb.N + "Header_Title__c") or "untitled") for s in sections)
            out.append(f"- {cb.page_name(n, page.get(cb.N + 'Page_Label__c'))}" + (f": {titles}" if sections else ""))
        return out

    def notes(self) -> list[str]:
        """What is so of the form itself."""
        form = (self.plan.get("template") or {}).get("Name")
        return [*([cb.reused_line(self.reused)] if self.reused else []), *([cb.another_form_line(form)] if self.facts["same_name"] else []),
                " ".join([*([cb.ACTIVE] if self.active else []), "Nothing is deleted."])]

    def in_claude(self, make: dict | None) -> list[str]:
        """The library is changed under this yes too, and nothing said so before it."""
        if not self.library:
            return []
        more = "" if not make else ", its new field and the field's permission set" if len(make["creates"]) == 1 else ", its new fields and their permission set"
        title = self.library.index.get("title")
        return [f"Your component library in Claude{f', {title},' if title else ''} is updated too, with this form{more}."]

    def emails(self) -> list[str]:
        """The emails the canvas shows, which are a step of their own."""
        names = [words for key, words in EMAILS.items() if ((self.plan.get("emails") or {}).get(key) or {}).get("name")]
        if not names or not any(row["follow_up"] == "email templates" for row in self.later):
            return []
        it = "It is" if len(names) == 1 else "Each is"
        how = f"{it} a step of its own after this one, with its own yes" if cb.route_on("Email templates") else f"{it} made in Claude Code"
        what = f"the {names[0]} email on the canvas" if len(names) == 1 else f"the {len(names)} emails on the canvas ({_listed(names)})"
        return [f"Not in this build: {what}. {how}, and the form sends no email until you turn that on."]

    def who(self, make: dict | None) -> list[str]:
        """Who can use the form, said once for all of its questions."""
        out = list(self.who_can)
        if make:
            had = newfields.had_before(self.plan, self.facts["check"]["namespace"])
            own, one = "; ".join(f"{label} ({name.split('.', 1)[1]}, on {name.split('.', 1)[0]})" for name, label in sorted(had.items())), len(had) == 1
            out.append(f"Who can use it: only people who have that permission set see {_listed([r['label'] for r in make['rows']])}."
                       + (f" The set does not open {'a field' if one else f'{len(had)} fields'} your org already had: {own}. Whoever fills in the form needs Read and Edit on {'it' if one else 'them'} too, from a "
                          "permission set they have already or in Setup." if had else "") + f" {newfields.for_whom(self.plan)}".rstrip())
        return out + self.signed_out(make)

    def shut(self, make: dict | None) -> collections.Counter:
        """Each question somebody who does not sign in would not see, and how many of its name there are."""
        hidden = (self.facts.get("guest_read") or {}).get("hidden") or []
        new = [r["label"] for r in make["rows"]] if hidden and make and "id" not in make["covers"]["set"] else []
        return collections.Counter([*new, *(h["question"] for h in hidden)])

    def signed_out(self, make: dict | None) -> list[str]:
        """What people who do not sign in would not see, all questions together. The reply after the build says what opens each one (guestread.follow_up)."""
        hidden, times = (self.facts.get("guest_read") or {}).get("hidden") or [], self.shut(make)
        if not hidden:
            return []
        count, first = sum(times.values()), list(times.items())[:MOST]
        shown = [name + (f" ({n} of them)" if n > 1 else "") for name, n in first] + ([f"{left} more"] if (left := count - sum(n for _, n in first)) else [])
        them = "it" if count == 1 else "them"
        return [f"Signed out on {_listed(sorted({name for h in hidden for name in h['sites']}))}, people do not see {_count(count, 'question')}: {_listed(shown)}. Before you share the link, give the site's guest user, in "
                f"Setup, the narrowest permission sets that open {them}: what a set opens, it opens to everybody who is not signed in. After the build I list what opens {'it' if count == 1 else 'each one'}."]

    def looks(self) -> list[str]:
        """How it looks, without a second sentence of where its styles come from when that could not be read, and what else is not as the canvas or the person's edition has it."""
        out = [y for x in self.look if (y := x.removeprefix(brandlook.INHERITS).strip() if brandstyles.UNREAD in self.look else x)]
        out += [f"The canvas's {m[1]} banner is not in your org, so the form takes Flow Tool Kit's own Banner with the same words, picture and colors." for w in self.warnings if (m := LAYOUT.match(w))]
        return out + [f"It is made for the {m[1]} edition of Flow Tool Kit: no saved settings say which one your org has." for w in self.warnings if (m := CONFIG.match(w))]

    def notes_for_the_chat(self) -> list[str]:
        """The warnings without those the question says itself."""
        return [w for w in self.warnings if not LAYOUT.match(w) and not CONFIG.match(w)]

    def learned(self, make: dict | None) -> list[str]:
        return [plain(x) for x in (*self.who(make), *self.parts, *self.looks(), *self.notes()[:-1])]

    def ask(self, make: dict | None) -> str:
        """What is shown: everything a yes makes, by the name people know it by, then what it does not make, what looks different and who does not see a question yet."""
        lines = [f"This is what I will make in {self.org} after your yes:", *self.makes(make), *self.saved(), *self.not_now(), *self.differs(), *self.unseen(make),
                 *([cb.another_form_line(self.name)] if self.facts["same_name"] else []), *([cb.reused_line(self.reused)] if self.reused else []),
                 *([] if self.facts.get("make") or not self.has_new else self.made_before), *self.parts, *self.also]
        return NAMES.sub("", plain("\n".join([*lines, f"Shall I build it in {self.org}?"])))

    @property
    def name(self) -> str:
        return str((self.plan.get("template") or {}).get("Name") or "")

    @property
    def has_new(self) -> bool:
        return bool(newfields.new_fields(self.plan))

    def makes(self, make: dict | None) -> list[str]:
        """Each thing a yes writes."""
        titles = [", ".join(str(s.get(cb.N + "Title__c") or s.get(cb.N + "Header_Title__c") or "untitled") for s in sections) for _, sections in self.pages]
        on = titles if len(self.pages) == 1 else [f"{cb.page_name(n, page.get(cb.N + 'Page_Label__c'))}" + (f" ({t})" if t else "") for n, ((page, _), t) in enumerate(zip(self.pages, titles), 1)]
        taken = buildlist.taken(self.plan)
        out = [f"- The form {self.name}" + (f" (the name {taken} is taken)" if taken else "") + f", with {_count(len(self.pages), 'page')} and {_count(sum(len(s) for _, s in self.pages), 'section')}: "
               + "; ".join(on) + ". Flow Tool Kit adds a set of saved starting answers to it"]
        if make:
            of: dict = {}
            for r in make["rows"]:
                of.setdefault(r["object"], []).append(r["label"].rstrip(" :*"))
            out.append(f"- {_count(len(make['rows']), 'new field')}: " + "; ".join(f"{_listed(labels)}, on {obj}" for obj, labels in of.items()))
            covers, it = make["covers"], "it" if len(make["rows"]) == 1 else "them"
            if "id" in covers["set"]:
                before = "which I made for this form before"  # and whoever has it sees the new questions too
                out += [f"- {'Its' if it == 'it' else 'Their'} access, added to the permission set {covers['set']['label']}, {before}" + next((x.partition(before)[2] for x in make["new_form"] if before in x), "")]
            else:
                said = next((x.partition(" given to ")[2] for x in make["new_form"] if x.startswith("- That permission set given to ")), "")
                out += [f"- A permission set that lets people see {it} and fill {it} in, {covers['set']['label']}, given to {said.partition(', the account your library')[0]}",
                        *(x for x in make["new_form"] if x.startswith(TO_GIVE))]
        elif not self.has_new:
            out[0] += ". It needs no new field"
        if self.makes_header:
            out.append(f"- A header that shows {buildlist.own_title(self.plan) or self.name} in its banner. If your org can't make it, the banner shows {self.name}")
        brand = f', from "{brandlook.kit_title(self.plan)}"' if brandlook.case(self.plan) == "kit" else ""
        return out + ([f"- The look on the canvas{brand}: its colors, fonts and corners"] if self.styled or brand else [])

    def saved(self) -> list[str]:
        library = ", and your component library in Claude is updated with it" if self.library else ""
        return [f"The form is saved active, so that you can open and try it{library}. It goes on no page and in no email, and nothing is deleted." if self.active else
                f"The form is not active yet{library}. Nothing is deleted."]

    def not_now(self) -> list[str]:
        """What the canvas shows and a yes to this does not make."""
        names = [words for key, words in EMAILS.items() if ((self.plan.get("emails") or {}).get(key) or {}).get("name")] if self.emails() else []
        what = [*([f"the {_listed(names)} email{'' if len(names) == 1 else 's'}"] if names else []), *([f"{_listed(conversionwords.targets(self.plan))} records from the answers"] if self.conversion else []),
                *([f"the {' and '.join(self.no_picture)}"] if self.no_picture else [])]
        return [f"Not made now: {_listed(what)}. {'It is a step' if len(what) == 1 and len(names) < 2 and len(self.no_picture) < 2 else 'Each is a step'} for after this build"
                + (", and the form sends no email until you turn that on." if names else ".")] if what else []

    def differs(self) -> list[str]:
        """What is not as the canvas shows it, the banner once."""
        kit_layout = any(LAYOUT.match(w) for w in self.warnings)
        shows = [x for x in (*([f"shows {self.name}" + (f" (if only people who are signed in fill it in, say so, and it shows {buildlist.own_title(self.plan)})" if any(ownheader.UNSAID in x for x in self.header) else "")]
                               if any("the name it is saved under" in x for x in self.header) else []),
                             *(["has Flow Tool Kit's own layout"] if kit_layout else []), *([f"has Flow Tool Kit's own photo"] if "banner picture" in self.no_picture else []))]
        fonts = next((m for x in self.look if (m := FONTS.match(x))), None)
        what = [*([f"the banner {_listed(shows)}"] if shows else []), *([f"{fonts[2]} {'show' if ' and ' in fonts[2] else 'shows'} where your page does not load {fonts[1]}"] if fonts else []),
                *(["colors and text size that follow your org's own Form Style, which I could not read"] if brandstyles.UNREAD in self.look else [])]
        rows = self.look[self.look.index(formchange.NOT_AS_DRAWN):] if formchange.NOT_AS_DRAWN in self.look else []
        return ([f"What can look different from the canvas: {'; '.join(what)}."] if what else []) + [x for n, x in enumerate(rows) if not n or x.startswith("- ")]

    def unseen(self, make: dict | None) -> list[str]:
        """The questions somebody has to be given access to first, in one statement. A field this build makes is known to be hidden; who can see one the org had before is not read (whoopens.first)."""
        namespace, plainly = self.facts["check"]["namespace"], lambda labels: list(dict.fromkeys(x.rstrip(" :*") for x in labels))
        new = plainly(r["label"] for r in make["rows"]) if make else []
        own = [x for x in plainly((newfields.had_before(self.plan, namespace) if make else newfields.asked_fields(self.plan, namespace)).values()) if x not in new]
        hidden = sum(self.shut(make).values()) if "guest" in newfields.who_fills_it_in(self.plan) and newfields.audience_said(self.plan) else 0
        few = lambda labels: _listed([*labels[:MOST], *([f"{len(labels) - MOST} more"] if len(labels) > MOST else [])])
        said = [*([f"they do not see {few(new)}"] if new else []), *([f"{'' if new else 'they '}may not see {few(own)}"] if own else []),
                *([f"people who are not signed in do not see {_count(hidden, 'question')}"] if hidden else [])]
        return ([f"{NOT_SEEN.removesuffix('they')}{_listed(said)}. After the build I say how to open {'it' if len(new + own) == 1 and hidden < 2 else 'them'}."] if new or own else
                [f"People who are not signed in do not see {_count(hidden, 'question')} until you give them access. After the build I say how."] if hidden else [])

    def details(self, make: dict | None) -> dict:
        """What the question left to the reply after the build: API names, values, how to load a font and the edition."""
        new = [plain(x.removeprefix("- ").rstrip(".")) + "." for x in make["new_form"] if x.startswith(("- The new field", "- The permission set", "Your org puts"))] if make else []
        look = [CONFIRM.sub("", x) for x in self.looks() if not PICTURE.match(x) and x != formchange.NOT_AS_DRAWN and not x.startswith("- ")]
        return {"follow_up": DETAILS, "names": [], "skill": "nobody: for whoever looks after your org", "what": "\n".join([*new, *map(plain, look)])}

    def whole(self, make: dict | None) -> str:
        """The list with every name and value: kept beside the question, in its id, and what a later step is compared with."""
        new = make["new_form"] if make else []
        lines = [self.head(make), *self.listed(), STARTING, *[x for x in new if x.startswith("- ")], *[x for x in new if not x.startswith("- ")], *([] if self.facts.get("make") else self.made_before),
                 *self.header, *self.notes(), *self.in_claude(make), *self.emails(), *self.conversion, *self.suggested, *self.parts, *self.who(make), *self.looks(),
                 whichorg.before(fromlibrary.owner(self.library) if self.library else None), *self.also, *([wholebuild.ONE_YES] if make else [])]
        return plain("\n".join([*lines, f"Shall I build it in {self.org}?"]))
