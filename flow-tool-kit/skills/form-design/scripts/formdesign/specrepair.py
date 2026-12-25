"""What a compact spec leaves out or gets wrong and the source already answers: put right here, and said in one line each (issue 741).

A first draft took three runs of spec_plan.py. Each refusal named the very words the chat then typed back: the signers line was the
source's own, a question on no section belongs where the source asks it. Now a line with one right answer is that answer, and the
run goes on, and its line names every item it changed: a step that changed anything its lines do not name is undone, and the refusal
stands (step). A repair changes only form: a place, a name, a default the source supplies. What the spec says in words of its own (a show
rule, a required mark, a field, a repeat choice, a button, a head line) comes out of every step as it was, or the step is undone. A refusal is kept only for what nothing here can know: the person's own choice (the look, their brand, a payment on a
condition), or words that cannot be read.

    lines = apply(host, spec, ir, asked, dates, look, brief, shell)   # changes the spec in place; host: spec_plan, for its readers

Each line starts with what was done. Nothing a person sees is ever dropped, and nothing the source lacks is added. Python 3
standard library only.
"""
from __future__ import annotations

import copy
import re

from . import checks, grouprules, planrules
import patterns  # noqa: E402  the shared lib, on the path through planrules

SAID = "REPAIRED"
ANSWERED = ("kind", "signers")  # the two head lines with one answer that is not the spec's to choose: a word off the list, and who the source has sign


def _name(field: dict) -> str:
    return f"{str(field.get('label') or '').strip()!r} ({field.get('id')})"


def _label(field: dict) -> str:
    return repr(str(field.get("label") or "").strip())


def _stems(text) -> set:
    """The beginnings of a title's or a question's own words: "Availability" and "Available Monday" are about one thing."""
    return {w[:6] for w in re.findall(r"[a-z]{4,}", str(text or "").replace("_", " ").lower())} - {"about", "your", "please", "other", "inform", "detail", "questi"}


def _joined(names: list) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


class _Repair:
    def __init__(self, host, spec, ir, asked, dates, look, brief, shell):
        self.host, self.spec, self.ir, self.asked, self.dates = host, spec, ir, asked, dates
        self.look, self.brief, self.shell = look, brief, shell
        self.said: list = []
        self.starter = host.starter_plan
        self.nodes = {n.get("id"): n for n in ir.get("structure") or [] if n.get("id") is not None}
        self.home = {f.get("id"): self.starter.place_of(f, self.nodes)[0] for f in asked}  # {question: the source's own section}
        self.order = [f.get("id") for f in asked]
        self.theirs: set = set()  # rules taken off that are the source's own words for what it shows, not the spec's (hidden)
        self.back: set = set()  # questions put back: a rule the source gives only in words cannot be typed for them

    # ---- every step says exactly what it changed
    def state(self) -> dict:
        """{(what, which): (its name, its value)} of the whole spec, as it stands."""
        out = {("head", k): (k, v) for k, v in self.spec.head.items()}
        for ref, reason, line in self.spec.drops:
            out[("drop", line)] = (self.called(ref), reason)
        for page in self.spec.pages:
            out[("page", id(page))] = (page["title"], (page["title"], page["button"], page.get("when")))
            for section in page["sections"]:
                out[("section", id(section))] = (section["title"], (section["title"], tuple(section["opts"])))
                out[("place", id(section))] = (section["title"], id(page))
                for q in section["questions"]:
                    out[("question", id(section), q["ref"])] = (self.called(q["ref"]), tuple(q["opts"]))
        return out

    def words(self, after: bool = False) -> dict:
        """{(whose, which): the settings the spec types itself} on a question, a section, a page or the head. A repair may move the
        item that has them, and never drops or changes one. A question is known by its source id, and by its line until a repair reads one."""
        out: dict = {("head", k): {v} for k, v in self.spec.head.items() if k not in ANSWERED}
        for page in self.spec.pages:
            for key in ("button", "when"):
                if page.get(key):
                    out.setdefault(("pages", key), set()).add(str(page[key]))
            for section in page["sections"]:
                if section["opts"]:
                    out[("section", id(section))] = set(section["opts"])
                for q in section["questions"]:
                    field = self.host.resolve(q["ref"], self.asked, self.dates)[0]
                    for key in ([("question", field.get("id"))] if field else []) + ([("line", id(q))] if after or not field else []):
                        out.setdefault(key, set()).update(q["opts"])
        return out

    def governs(self, section) -> tuple:
        """What a section's own settings, and its page's rule, do to every question in it: its rows, its rule, its component."""
        page = next((p for p in self.spec.pages if any(s is section for s in p["sections"])), {})
        opts = sorted(self.host._plain(o) for o in section["opts"] if o.strip() and o.lower().split()[0] != "common")
        return (tuple(opts), self.repeats(section), page.get("when"))

    def called(self, ref) -> str:
        field = self.host.resolve(ref, self.asked, self.dates)[0]
        return _name(field) if field else repr(ref)

    def step(self, *steps) -> None:
        """Runs one kind of repair. What it changed and did not name, or a setting of the spec's own it lost, is a meaning changed in
        silence: undone, and refused as before."""
        kept = (copy.deepcopy((self.spec.head, self.spec.pages, self.spec.drops, self.spec.open_rules)), len(self.said), set(self.back))
        before, typed = self.state(), self.words()
        self.theirs = set()
        for run in steps:
            run()
        after, said = self.state(), " ".join(self.said[kept[1]:])
        names = {(after.get(k) or before[k])[0] for k in {**before, **after} if before.get(k) != after.get(k)}
        now = self.words(after=True)
        lost = any(v - now.get(k, set()) - self.theirs for k, v in typed.items())
        if lost or any(name and name not in said for name in names):
            self.spec.head, self.spec.pages, self.spec.drops, self.spec.open_rules = kept[0]
            del self.said[kept[1]:]
            self.back = kept[2]

    # ---- readers
    def title(self, key) -> str:
        """The source's own title for a section; "" for a page's (a page is no section)."""
        node = self.nodes.get(key) or {}
        return "" if node.get("tag") == "page" and not self.brief else str(self.starter.title_of(node) or "").strip()

    def page_of(self, field_id) -> str | None:
        """The source page a question is on."""
        key, seen = self.home.get(field_id), set()
        while key in self.nodes and key not in seen:
            seen.add(key)
            if self.nodes[key].get("tag") == "page":
                return key
            key = self.nodes[key].get("parent_id")
        return None

    def of(self, section) -> list:
        """The source questions a spec section lists, in its order."""
        found = [self.host.resolve(q["ref"], self.asked, self.dates)[0] for q in section["questions"]]
        return [f for f in found if f]

    def listed(self) -> dict:
        return {f.get("id"): s for s in self.spec.sections() for f in self.of(s)}

    def repeats(self, section) -> bool:
        """A section whose questions are rows: a Repeater, a Table, or a common section that is one (References)."""
        if any(o.lower().split()[:1] in (["repeater"], ["table"]) for o in section["opts"]):
            return True
        found = patterns.best_section({"Header_Title__c": section["title"], "fields": [{"label": f.get("label")} for f in self.of(section)]})
        return bool((patterns.section(found) or {}).get("repeat")) if found else False

    def titled(self, section) -> str | None:
        """The one source section of this section's title, or None."""
        plain, bare = self.host._plain, self.host._unnumbered
        hits = [k for k in dict.fromkeys(self.home.values()) if section["title"] and plain(bare(self.title(k))) == plain(bare(section["title"]))]
        return hits[0] if len(hits) == 1 else None

    # ---- repairs, in the order the later ones need
    def hidden(self) -> None:
        """A hidden or system value of the source is no question: a line that lists one is left out. The source's own show rule on one,
        written for what the source shows by it, can never hold on the form: what it governs is shown to everyone for now and the reply
        says so (issue 741: it was refused as no question of the source, a round after the run had asked for that very rule). Any other
        rule on one is the person's own, and stays refused."""
        ids = {f.get("id") for f in self.asked} | set(self.dates)
        values = [f for f in self.ir.get("fields") or [] if f.get("id") not in ids]

        def value(ref):
            if self.host.resolve(ref, self.asked, self.dates)[0] is not None:
                return None
            key = str(ref).strip().strip("\"'")
            hits = [f for f in values if key == str(f.get("id"))] or [f for f in values if self.host._plain(f.get("label")) == self.host._plain(key)]
            return hits[0] if len(hits) == 1 else None

        owners = self.starter.option_owners(self.ir)

        def the_sources(when, field, ids) -> bool:
            """Whether the source itself shows every one of these questions by this very rule."""
            on = []
            for c in self.ir.get("conditions") or []:
                tree, equal = c.get("tree") or {}, "="
                if tree.get("op") == "not":
                    tree, equal = tree.get("operand") or {}, "!="
                owner, choice = owners.get(tree.get("ref"), (None, ""))
                if c.get("action") != "require" and owner == field.get("id") and equal == when[1] and self.host._plain(choice) == self.host._plain(when[2]):
                    on.append(c.get("element_id"))
            around = lambda f: {f.get("id"), *self.host.ancestors(f.get("section_id") or f.get("section_path"), self.nodes)}  # noqa: E731
            return bool(ids) and all(around(f) & set(on) for f in self.asked if f.get("id") in ids)

        def under(section) -> list:
            key = self.titled(section)
            return [f.get("id") for f in self.of(section)] or [i for i in self.order if key is not None and self.home[i] == key]

        def opened(what, which, name, when, line, ids) -> bool:
            field = value(when[0]) if isinstance(when, tuple) else None
            if field is None or not the_sources(when, field, ids):
                return False
            rule = f"{str(field.get('label') or field.get('id')).strip()} {'is' if when[1] == '=' else 'is not'} {when[2]}"
            self.spec.open_rules.append((what, which, name, rule))
            self.said.append(f"line {line}: {name!r}{f' ({which})' if what == 'question' else ''} was shown when {_name(field)} {when[1]} {when[2]}: a hidden value nobody answers on the form, so that rule of the source is left out, and the reply says so")
            return True

        for page in self.spec.pages:
            if opened("page", page, page["title"], page.get("when"), page["line"], [i for s in page["sections"] for i in under(s)]):
                self.theirs.add(str(page.pop("when")))
            for section in page["sections"]:
                self.unruled(section, lambda when, s=section: opened("section", s, s["title"], when, s["line"], under(s)))
                for q in list(section["questions"]):
                    field = self.host.resolve(q["ref"], self.asked, self.dates)[0]
                    if field is None:
                        if not q["opts"] and (hid := value(q["ref"])) is not None:
                            section["questions"].remove(q)
                            self.said.append(f"line {q['line']}: {q['ref']!r} is {_name(hid)}, a hidden value nobody answers, so it is not on the form")
                        continue
                    if self.unruled(q, lambda when, f=field, n=q["line"]: opened("question", f.get("id"), str(f.get("label") or "").strip(), when, n, [f.get("id")])):
                        self.back.add(field.get("id"))

    def unruled(self, part: dict, opened) -> bool:
        """Takes the show rules `opened` says cannot hold off a section's or a question's settings."""
        gone = [o for o in part["opts"] if o.lower().startswith("show when") and opened(self.host.parse_when(o, part["line"], []))]
        part["opts"] = [o for o in part["opts"] if o not in gone]
        self.theirs |= set(gone)
        return bool(gone)

    def ambiguous(self) -> None:
        """A label two questions share is the one the section's own source section asks."""
        for section in self.spec.sections():
            keys = {self.home[f.get("id")] for f in self.of(section)} | {self.titled(section)} - {None}
            for q in section["questions"]:
                if self.host.resolve(q["ref"], self.asked, self.dates)[0] is not None:
                    continue
                want = self.host._plain(q["ref"])
                hits = [f for f in self.asked if want and want in (self.host._plain(f.get("label")), self.host._plain(f.get("label_as_printed")))
                        and self.home[f.get("id")] in keys]
                if len(hits) == 1:
                    self.said.append(f"line {q['line']}: {q['ref']!r} is {_name(hits[0])}, the one this section's own part of the source asks")
                    q["ref"] = str(hits[0].get("id"))

    def twice(self) -> None:
        """A question listed twice stays where it is first, with what either line says of it; one both listed and dropped stays listed.
        Two lines that say different things of it, or put it under different rules, are the person's to settle."""
        seen: dict = {}
        by_id = {f.get("id"): f for f in self.asked}
        for section in self.spec.sections():
            for q in list(section["questions"]):
                field = self.host.resolve(q["ref"], self.asked, self.dates)[0]
                ref = str(q["ref"]).strip().strip("\"'")
                if field is None or self.dates.get(ref) and ref != self.dates[ref].anchor:
                    continue
                if field.get("id") not in seen:
                    seen[field.get("id")] = (section, q)
                    continue
                first, kept = seen[field.get("id")]
                both = self.joined(kept, q)
                if both is None or self.governs(first) != self.governs(section):
                    continue  # refused: listed twice, and the two lines do not mean the same
                added = [o for o in both if o not in kept["opts"]]
                kept["opts"] = both
                section["questions"].remove(q)
                self.said.append(f"line {q['line']}: {_name(field)} was listed twice: it stays where it is first" + (f", with {_joined([repr(o) for o in added])}" if added else ""))
        placed = {i: (section, None, None) for i, (section, _) in seen.items()}
        for section in self.spec.sections():
            section["settings"] = self.host.section_opts(section, [])
        titles = self.host.source_sections(self.ir, self.asked) if self.shell else None
        for drop in list(self.spec.drops):
            field = self.host.resolve(drop[0], self.asked, self.dates)[0]
            if field is not None and field.get("id") in seen:
                if drop[1] and (planrules.is_card_detail(field) or self.host.row_held(drop[1], field, self.spec, placed, by_id, titles)):
                    continue  # a drop that could stand: which of the two lines is meant is the spec's to say
                self.spec.drops.remove(drop)
                self.said.append(f"line {drop[2]}: {_name(field)} was both listed and dropped: it stays on the form")
            elif field is None and not any(str(f.get("id")) == drop[0].strip() for f in self.ir.get("fields") or []) and drop[0].strip() not in self.dates:
                self.spec.drops.remove(drop)
                self.said.append(f"line {drop[2]}: {drop[0]!r} is no question of the source, so there was nothing to drop")

    def joined(self, one: dict, other: dict) -> list | None:
        """The settings two lines of one question say together, or None when they differ on one or cannot be read."""
        read: list = []
        said = [self.host.question_opts(q, read) for q in (one, other)]
        if read:
            return None
        # Where its answer is saved is one thing, whichever word says it
        same = [{"save" if k in ("field", "new") else k: (k, v) if k in ("field", "new") else v for k, v in s.items()} for s in said]
        if any(same[0][k] != same[1][k] for k in same[0].keys() & same[1].keys()):
            return None
        new = [o for o in other["opts"] if not self.host.question_opts({**other, "opts": [o]}, []).keys() <= said[0].keys()]
        return [*one["opts"], *new]

    def cards(self) -> None:
        """A card's own questions are the payment step's as soon as the spec has a payment line, left for later included: listed, dropped, both or neither is
        one answer. A live chat was refused for both, took the lines off, and was refused for neither (issue 741)."""
        pays, of_card = self.spec.head.get("payment"), planrules.card_ids(self.ir)
        owned = {f.get("id"): f for f in self.asked if str(f.get("id")) in of_card}
        gone = {f.get("id") for d in self.spec.drops if (f := self.host.resolve(d[0], self.asked, self.dates)[0])}
        moved = [i for i in owned if i not in gone] if pays else []
        for section in self.spec.sections():
            for q in list(section["questions"]):
                field = self.host.resolve(q["ref"], self.asked, self.dates)[0]
                if field and field.get("id") in owned:
                    section["questions"].remove(q)
                    self.theirs.update(q["opts"])
                    moved += [field.get("id")] if field.get("id") not in moved else []
        self.spec.drops += [(str(i), "Taken by the payment step", 0) for i in owned if i in moved and i not in gone]
        if moved:
            later = str(pays or "").strip().lower() == "later"
            self.said.append(f"{_joined([_name(owned[i]) for i in self.order if i in moved])}: a card's own, so the payment step takes {'it' if len(moved) == 1 else 'them'}"
                             f"{', set up later' if later else ''}, wherever the spec had {'it' if len(moved) == 1 else 'them'}")

    def nothing(self) -> None:
        """A section that asks nothing (hidden values only, card details only, a common section the source has no match for) is not on the form."""
        if self.shell:
            return
        bare = [s for s in self.spec.sections() if not s["questions"]]
        if not bare or len(bare) == len(self.spec.sections()):
            return
        for page in self.spec.pages:
            for section in [s for s in page["sections"] if any(s is b for b in bare)]:
                page["sections"] = [s for s in page["sections"] if s is not section]
                self.theirs.update(section["opts"])
                had = f", with its {_joined([repr(o) for o in section['opts']])}" if section["opts"] else ""
                self.said.append(f"line {section['line']}: section {section['title']!r}{had} asks nothing of the source, so it is not on the form")

    def empty(self) -> None:
        """A section that lists nothing takes the questions of the source's section of its title."""
        if self.shell:
            return
        of_card = planrules.card_ids(self.ir) & {str(d[0]) for d in self.spec.drops}  # the payment step's: never asked for here again
        for section in self.spec.sections():
            if section["questions"] or any(o.lower().split()[:1] == ["common"] for o in section["opts"]):
                continue
            key, listed = self.titled(section), self.listed()
            ids = [i for i in self.order if key is not None and self.home[i] == key and i not in listed and str(i) not in of_card]
            if ids:
                section["questions"] = [{"ref": str(i), "opts": [], "line": section["line"]} for i in ids]
                self.said.append(f"line {section['line']}: {section['title']!r} listed no question: it asks the source's {_joined([self.called(i) for i in ids])}")

    def drops(self) -> None:
        """A dropped question the person sees goes back on the form; card details need the payment step they were dropped for."""
        by_id = {f.get("id"): f for f in self.ir.get("fields") or []}
        placed = {}
        for section in self.spec.sections():
            section["settings"] = self.host.section_opts(section, [])
            for f in self.of(section):
                placed.setdefault(f.get("id"), (section, None, None))
        titles = self.host.source_sections(self.ir, self.asked) if self.shell else None
        cards, waits, paying = [], [], self.paying()
        for drop in list(self.spec.drops):
            ref, reason, _ = drop
            group = self.dates.get(ref.strip().strip("\"'"))
            field = self.host.resolve(ref, self.asked, self.dates)[0]
            if field is None or group and ref.strip().strip("\"'") != group.anchor:
                continue
            if reason and self.host.row_held(reason, field, self.spec, placed, by_id, titles):
                continue
            if planrules.is_card_detail(field):
                cards.append(field)
                if not reason:
                    self.spec.drops[self.spec.drops.index(drop)] = (ref, "Taken by the payment step", drop[2])
                    self.said.append(f"line {drop[2]}: {_name(field)} was dropped with no reason: the payment step takes it")
                continue
            if str(field.get("id")) in paying and planrules.PAY.search(reason) and not planrules.surely_ordinary(field):
                waits.append((drop, field))
                continue
            self.spec.drops.remove(drop)
            self.back.add(field.get("id"))
        ruled = {c.get("element_id") for c in self.ir.get("conditions") or []}
        if cards and not self.spec.head.get("payment") and not any(self.ruled(f, ruled) for f in cards):
            self.spec.head["payment"] = "always"
            self.said.append(f"{_joined([_name(f) for f in cards])}: the payment step takes them, so payment: always, as the source asks everyone")
        for drop, field in waits if not self.spec.head.get("payment") else []:  # no payment step takes it, so it is a question like any other
            self.spec.drops.remove(drop)
            self.back.add(field.get("id"))

    def paying(self) -> set:
        """The payment section's questions. One left out for the payment that is not surely ordinary may be a card's own detail in other words: no script puts it on
        the form, and the reply names it for the person to decide (planrules.not_carried, issue 743)."""
        return planrules.in_payment(self.ir)

    def ruled(self, field: dict, ruled: set) -> bool:
        """Whether a rule of the source shows this question, itself or through a group around it."""
        return any(key in ruled for key in [field.get("id"), *self.host.ancestors(field.get("section_id") or field.get("section_path"), self.nodes)])

    def missing(self) -> None:
        """Every question on no section goes where the source asks it: its own source section on the form, after the question before it."""
        if self.shell:
            return
        said: dict = {}
        gone = {self.host.resolve(d[0], self.asked, self.dates)[0].get("id") for d in self.spec.drops if self.host.resolve(d[0], self.asked, self.dates)[0]}
        listed = self.listed()
        if not listed or any(s["title"] and not s["questions"] for s in self.spec.sections()):
            return  # nothing to put them beside, or a section that could not be read: its own line says so first
        paying = self.paying() if self.spec.head.get("payment") else set()
        for at, i in enumerate(self.order):
            if i in listed or i in gone:
                continue
            field = self.asked[at]
            if planrules.is_card_detail(field) and i not in self.back:
                continue  # the payment step's: the person's own choice
            if str(i) in paying and i not in self.back and not planrules.surely_ordinary(field):
                self.spec.drops.append((str(i), "Left with the payment step", 0))
                self.said.append(f"{_name(field)} was on no section: it is in the payment section, so the reply asks whether it goes on the form")
                continue
            before = [j for j in self.order[:at] if j in listed]
            after_it = next((j for j in self.order[at + 1:] if j in listed), None)
            mine = [j for j in self.order if j in listed and self.home[j] == self.home[i]]
            title = self.title(self.home[i])
            joins = lambda j: self.joins(i, j, listed)  # noqa: E731
            near = [j for j in before if self.home[j] == self.home[i] and joins(j)] or [j for j in mine if joins(j)]
            if mine and title and not near:
                continue  # its own section shows by a rule or repeats, and this one may not: the spec's to say
            if self.home[i] is None or not title and before and after_it:
                # The source names no section here: beside the question before it, or the one after it when that one or its section is more about the same thing
                about = lambda j: self.about(i, j, listed)  # noqa: E731
                rows = lambda j: self.repeats(listed[j]) and not about(j)  # noqa: E731  a question put among its rows was read as one of them, and lost
                if before and after_it and listed[before[-1]] is not listed[after_it] and (rows(before[-1]) and not rows(after_it) or about(after_it) > about(before[-1])):
                    near = [after_it]
                elif before and not rows(before[-1]):
                    near = before[-1:]
                if not all(joins(j) for j in near[-1:]):
                    if about(near[-1]):
                        continue  # it belongs with those, and their section's settings may not be for it: the spec's to say
                    near = [j for j in [*reversed(before), *(j for j in self.order[at + 1:] if j in listed)] if joins(j)][:1]
            if near:
                section = listed[near[-1] if near[-1] in before else near[0]]
            elif not title and before and joins(before[-1]):  # the source names no section for it: beside the question before it
                section = listed[before[-1]]
            else:
                after = listed[before[-1]] if before else self.spec.sections()[0]
                page = next(p for p in self.spec.pages if any(s is after for s in p["sections"]))
                if page.get("when"):
                    continue  # that page shows by a rule: where this question goes is the spec's to say
                index = next(n for n, s in enumerate(page["sections"]) if s is after)
                section = {"title": title, "line": after["line"], "opts": [], "questions": []}
                page["sections"].insert(index + (1 if before else 0), section)
            refs = [f.get("id") for f in self.of(section)]
            spot = refs.index(near[-1]) + 1 if near and near[-1] in before and near[-1] in refs else 0 if near else len(section["questions"])
            section["questions"].insert(min(spot, len(section["questions"])), {"ref": str(i), "opts": [], "line": section["line"]})
            listed[i] = section
            self.back.add(i)
            where = f", where the source asks {'it' if title else 'it, after ' + _label(self.asked[at - 1])}" if title or at else ""
            said.setdefault((id(section), where), (section, []))[1].append(_name(field))
            # Its group's rule on a value nobody sees goes with it: shown to everyone for now, and the reply says so
            around = set(self.host.ancestors(field.get("section_id") or field.get("section_path"), self.nodes))
            rule = next((c for c in self.ir.get("conditions") or [] if c.get("element_id") in around and c.get("action") != "require"
                         and grouprules.unseen(c, self.ir)), None)
            if rule:
                self.spec.open_rules.append(("question", i, str(field.get("label") or "").strip(), str(rule.get("reads_as") or "its rule held")))
        for (_, where), (section, names) in said.items():
            self.said.append(f"{_joined(names)} {'was' if len(names) == 1 else 'were'} on no section or dropped: a question the person sees stays, "
                             f"so it is asked in {section['title'] or 'the section before it'!r}{where}")

    def about(self, i, j, listed: dict) -> int:
        """How many words a question shares with one on the form and its section."""
        said = lambda x: f"{self.asked[self.order.index(x)].get('label') or ''} {x}"  # noqa: E731
        return len(_stems(f"{listed[j]['title']} {said(j)}") & _stems(said(i)))

    def joins(self, i, j, listed: dict) -> bool:
        """Whether a question put back may sit in the section of `j`. A rule, rows or a component the spec gives a section are for the
        questions it lists: another joins them only when that section is the whole of its own part of the source, and repeats what it does."""
        section = listed[j]
        opts, repeats, when = self.governs(section)
        if not (opts or repeats or when):
            return True
        if repeats and not when and not self.title(self.home[i]) and all(o.split()[0] in ("repeater", "table") for o in opts):
            return bool(self.about(i, j, listed))  # a source with no section names: a question of the same rows says so in its own words
        if self.home[i] != self.home[j] or not self.title(self.home[i]) or any(listed[k] is not section for k in listed if self.home.get(k) == self.home[i]):
            return False
        group = lambda x: next((n for n, ids in self.host.source_repeats(self.asked, self.nodes).items() if x in ids), None)  # noqa: E731
        return not repeats or group(i) == group(j)

    def continued(self, page: dict, section: dict) -> str:
        """The title of a section the spec and the source both leave without one: the section it follows, continued, as the draw calls a box that goes on (placing.py), else its
        page's own (issue 753: a refusal here cost a second whole spec)."""
        titles = [s["title"] for s in page["sections"][:next(i for i, s in enumerate(page["sections"]) if s is section)] if s["title"]]
        if not titles:
            return page["title"] if page["title"] and not re.fullmatch(r"Page \d+", page["title"]) else "Your answers"
        stem, n = re.sub(r", continued(?: \d+)?$", "", titles[-1]), 2
        name, taken = f"{stem}, continued", {s["title"] for s in page["sections"]}
        while name in taken:
            name, n = f"{stem}, continued {n}", n + 1
        return name

    def titles(self) -> None:
        """A page or a section with no title of its own takes the source's, and a section neither names goes on from the one before it."""
        named = self.brief or self.look == "original" or not self.host.source_sections(self.ir, self.asked)
        pages = [n for n in self.ir.get("structure") or [] if n.get("tag") == "page"]
        for n, page in enumerate(self.spec.pages, 1):
            for section in page["sections"]:
                if section["title"] and not planrules.looks_like_id(section["title"]) or not section["title"] and named:
                    continue
                own = [t for t in dict.fromkeys(self.title(self.home[f.get("id")]) for f in self.of(section)) if t]
                if own:
                    self.said.append(f"line {section['line']}: the section's title is the source's, {own[0]!r}")
                    section["title"] = own[0]
                elif section["questions"]:
                    section["title"] = self.continued(page, section)
                    section["goes_on"] = ", continued" in section["title"]  # a name for the admin, no heading (placing.py)
                    self.said.append(f"line {section['line']}: a section the source gives no title, so it is titled {section['title']!r}")
            if not page["title"]:
                mine = [self.page_of(f.get("id")) for s in page["sections"] for f in self.of(s)]
                own = self.starter.title_of(self.nodes.get(next((k for k in mine if k), None)))
                page["title"] = own if own and not self.brief else str(self.spec.head.get("form") or "").strip() if len(self.spec.pages) == 1 else ""
                page["title"] = page["title"] or f"Page {n}"
                self.said.append(f"page {n} had no title: it is {page['title']!r}")
        for page in [p for p in self.spec.pages if not p["sections"] and not p.get("when") and not p["button"]]:
            if len(self.spec.pages) > 1 and not (self.look == "original" and len(pages) == len(self.spec.pages)):
                self.spec.pages.remove(page)
                self.said.append(f"line {page['line']}: page {page['title']!r} had no section, so it is left out")

    def as_printed(self) -> None:
        """The original look keeps the source's pages: each section goes to the page its questions are on."""
        pages = [n for n in self.ir.get("structure") or [] if n.get("tag") == "page"]
        if self.look != "original" or self.brief or self.shell or len(pages) < 2 or len(pages) == len(self.spec.pages):
            return
        where = {}
        for section in self.spec.sections():
            on = {self.page_of(f.get("id")) for f in self.of(section)}
            if len(on) != 1 or None in on:
                return  # a section of two pages: where it is cut is the spec's to say
            where[id(section)] = next(iter(on))
        if any(p.get("when") for p in self.spec.pages) or set(where.values()) != {n.get("id") for n in pages}:
            return
        sections, was = self.spec.sections(), f"{len(self.spec.pages)} ({', '.join(repr(p['title']) for p in self.spec.pages)})"
        named = [(where[id(p["sections"][-1])], p["button"]) for p in self.spec.pages if p["sections"] and p["button"]]
        buttons = dict(named)
        if len(buttons) != len(named):
            return  # two pages' buttons on one: which stays is the spec's to say
        self.spec.pages[:] = [{"title": self.starter.title_of(n) or f"Page {i}", "button": buttons.get(n.get("id"), ""), "line": self.spec.pages[0]["line"],
                               "sections": [s for s in sections if where[id(s)] == n.get("id")]} for i, n in enumerate(pages, 1)]
        self.said.append(f"the source has {len(pages)} pages and the spec had {was}: the original look keeps the source's: "
                         + "; ".join(f"{p['title']!r} with {_joined([repr(s['title']) if s['title'] else 'the questions under no title' for s in p['sections']])}" for p in self.spec.pages))

    def head(self) -> None:
        """The head lines the source or the run answers itself."""
        head = self.spec.head
        kind = head.get("kind", "").strip().lower()
        if kind and kind not in self.starter.KINDS:
            head["kind"] = next((k for k in self.starter.KINDS if re.search(rf"\b{k[:6]}", kind)), "other")
            self.said.append(f"kind {kind!r} is not one of the kinds: it is {head['kind']}")
        if not head.get("objects") and not self.shell:
            self.said.append("no objects line: the form saves on the Form Submission, and the reply asks which records it also updates")
        for page in self.spec.pages:
            if page["button"] and page["button"] not in checks.PAGE_BUTTONS:  # the package's restricted list: the org refuses any other word
                near = checks.nearest_button(page["button"])
                self.said.append(f"line {page['line']}: page {page['title']!r}: its button {page['button']!r} is not one the package has for a page, so it reads {near!r}, the nearest: say so with the draft")
                self.theirs.add(page["button"])
                page["button"] = near
        if self.shell and "signers" not in head:
            return
        signs = self.host.source_signers(self.ir, self.asked)
        words = [w.strip().lower() for w in re.split(r"[,;]| and ", head.get("signers", "")) if w.strip() and w.strip().lower() != "none"]
        if {self.host.SIGNERS.get(w) for w in words} != set(signs) or signs and "signers" not in head:
            own = ", ".join(sorted(signs, reverse=True)) or "none"
            why = (f"the source has {_joined([f'the {who}’s signature ({signs[who]})' for who in sorted(signs, reverse=True)])}" if signs
                   else "the source signs nowhere, and a signature it lacks is offered once in the reply, never added")
            self.said.append(f"signers: {own}: {why}")
            head["signers"] = own

    def rows(self) -> None:
        """A section of one block the source repeats is a Repeater, or a Table where the source prints one. A question beside it that is
        no part of the block is asked once, so it goes to its own section of the source, right beside the rows, where that has a name and
        no rule or setting would come apart; otherwise which questions repeat is the person's to say."""
        if self.shell:
            return
        groups = self.host.source_repeats(self.asked, self.nodes)
        for page in self.spec.pages:
            for section in list(page["sections"]):
                if any(o.lower().split()[:1] and o.lower().split()[0] in ("repeater", "table", "once") for o in section["opts"]):
                    continue
                ids = [f.get("id") for f in self.of(section)]
                inside = {node: [i for i in ids if i in members] for node, members in groups.items() if sum(i in members for i in ids) > 1}
                if len(inside) != 1 or len(ids) != len(section["questions"]):
                    continue
                (node_id, rows), = inside.items()
                rest = [i for i in ids if i not in rows]
                name = section["title"]
                if rest and not self.apart(page, section, ids, rows, rest):
                    continue
                control = "table" if self.nodes[node_id].get("source_table") else "repeater"
                section["opts"].append(control)
                self.said.append(f"line {section['line']}: the source repeats {name!r} ({self.nodes[node_id].get('repeat_label') or 'add another'}): it is a {control.capitalize()}")

    def apart(self, page: dict, section: dict, ids: list, rows: list, rest: list) -> bool:
        """Moves the questions that do not repeat to a section of their own, when where they go is certain."""
        homes, sides = {self.home[i] for i in rest}, [i in rows for i in ids]
        title = self.title(next(iter(homes))) if len(homes) == 1 and None not in homes else ""
        plain = lambda text: self.host._plain(self.host._unnumbered(text))  # noqa: E731
        edges = sum(a != b for a, b in zip(sides, sides[1:]))
        ruled = [o for q in section["questions"] for o in q["opts"] if o.lower().startswith("show when")]
        if not title or edges != 1 or section["opts"] or ruled or any(plain(s["title"]) == plain(title) for s in self.spec.sections()) or homes & {self.home[i] for i in rows}:
            return False
        moved = [q for q, i in zip(section["questions"], ids) if i in rest]
        section["questions"] = [q for q in section["questions"] if not any(q is m for m in moved)]
        at = next(n for n, s in enumerate(page["sections"]) if s is section) + (1 if sides[0] else 0)
        page["sections"].insert(at, {"title": title, "line": section["line"], "opts": [], "questions": moved})
        self.said.append(f"line {section['line']}: {_joined([self.called(i) for i in rest])} {'is' if len(rest) == 1 else 'are'} no part of what the source repeats in "
                         f"{section['title']!r}: asked once, in {title!r}, where the source asks {'it' if len(rest) == 1 else 'them'}")
        return True


def apply(host, spec, ir: dict, asked: list, dates: dict, look: str, brief: bool, shell: bool) -> tuple[list, set]:
    """(one line for each repair, the ids of the questions put back)."""
    repair = _Repair(host, spec, ir, asked, dates, look, brief, shell)
    repair.step(repair.head)
    if spec.sections():
        # A dropped question leaves its drop line and comes back on its section: one repair, said once
        for steps in ((repair.cards,), (repair.hidden,), (repair.ambiguous,), (repair.twice,), (repair.empty,), (repair.nothing,), (repair.drops, repair.missing), (repair.titles,), (repair.as_printed,), (repair.rows,)):
            repair.step(*steps)
    return repair.said, repair.back
