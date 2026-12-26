"""The one question a chat asks before it makes a new form, whole and in the order a person reads it (issue 817).

Live on 2.2.114 the printed question asked at its top and at its end, counted records nobody could match with its list, said the same of access once for every question, and left out the emails the
canvas shows and the library that is updated too. The chat put lines of its own around it. Here it is put together from what the dry run found, with nothing left to add:

    what is made (counted, then listed), what this build leaves out, who can use the form, how it looks, who it is made as, and the one ask

Each thing a yes writes is a line of its own. What was only found out about the org is in `learned` too, so a later step of the same yes never asks about it again (wholebuild.unnamed).
A change to a form that is there has its own question (chatbuild.build_ask).

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import dataclasses
import re

import brandlook
import brandstyles
import chatbuild as cb
import fromlibrary
import newfields
import whichorg
import wholebuild

STARTING = "- A set of saved starting answers: Flow Tool Kit adds a Pre-fill Template, one Form Submission record, to every new form by itself"
EMAILS = {"confirmation": "confirmation", "saved": "saved progress", "resume": "resume link"}
MOST = 12  # questions named in one line; the reply after the build names every one
OBJECT = re.compile(rf"\b{cb.N}Form_Submission__c\b(?!\.)")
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

    def signed_out(self, make: dict | None) -> list[str]:
        """What people who do not sign in would not see, all questions together. The reply after the build says what opens each one (guestread.follow_up)."""
        hidden = (self.facts.get("guest_read") or {}).get("hidden") or []
        if not hidden:
            return []
        new = [r["label"] for r in make["rows"]] if make and "id" not in make["covers"]["set"] else []
        times = collections.Counter([*new, *(h["question"] for h in hidden)])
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
        new = make["new_form"] if make else []
        lines = [self.head(make), *self.listed(), STARTING, *[x for x in new if x.startswith("- ")], *[x for x in new if not x.startswith("- ")], *([] if self.facts.get("make") else self.made_before),
                 *self.header, *self.notes(), *self.in_claude(make), *self.emails(), *self.conversion, *self.suggested, *self.parts, *self.who(make), *self.looks(),
                 whichorg.before(fromlibrary.owner(self.library) if self.library else None), *self.also, *([wholebuild.ONE_YES] if make else [])]
        return plain("\n".join([*lines, f"Shall I build it in {self.org}?"]))
