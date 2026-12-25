"""What a form's canvas and reply take from the org's component library, with no read of the org (issue 753; a batch of reads beside the first draw until then, issue 734).

The builder owns what is asked and what it changes: which questions (orgfacts.py), their answers from the library (fromlibrary.py), what they change on the plan and
how it is said (orgdesign.py). Here is only when a draw takes them, and what the reply says of the library itself: how old it is, and that a resync is there for the asking.

    take      the library's answers, put on every plan before the plans are checked and drawn
    lines     what they mean for this form, for the reply
    first     the ask of a form with no library: it is made first, from one read of the org

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import pathlib

from . import closing, conditions, consistency, emptybox, firstdraw, planrules, replycheck
import buildlist  # noqa: E402
import orgrows  # noqa: E402
import savedlibrary  # noqa: E402

WRITES = ("org-facts.json",)  # what `take` leaves beside a plan (orgfacts.STORE)
NOT_WHOLE = "It does not hold all that a build asks yet, so a build starts with that resync."
NONE_YET = ("Your org's component library is not here, so nothing on this form was checked against your org.",
            "Shall I make your org's component library first? That is one read of your org, and nothing in it is changed. Then I check this form against it, show you what that changes, and build it on your yes.",
            "Before a build I make your org's component library, from one read of your org.")


def builder(name: str):
    """One of build-template's modules, or None when that skill is not beside this one."""
    if buildlist.builder(closing.SKILL) is None:
        return None
    return buildlist.builder(closing.SKILL, name)


def asked(plan: dict) -> bool:
    """Whether this plan holds what the org has."""
    return bool((plan.get("intake") or {}).get("org_read"))


def held(plan: dict, path: pathlib.Path):
    """The library this form was matched against, or None."""
    library = builder("fromlibrary")
    return library.held(plan, path) if library and not closing.in_org(plan) else None


def take(plans: list, audiences) -> list[str]:
    """The library's answers on every plan it is for; the lines the run prints."""
    out = []
    for path, plan in plans:
        library = held(plan, path)
        if library is None:
            continue
        facts, design = builder("orgfacts"), builder("orgdesign")
        trial = copy.deepcopy(plan)  # an answer that is not there leaves the design as it was
        # The whole form is asked about as it will be drawn: with the boxes that are off it for now, and each question on the control its answer takes. A count that is a text box here gets
        # its number input further on, and the org's own number field would have been missed (issue 754)
        off = emptybox.restore(trial)
        consistency.typed_controls(trial)
        consistency.numbers(trial, planrules.load_ir(trial, path.parent))
        try:
            if not library.whole and not library.index.get("last_refresh"):
                raise ValueError("it has never been synced with your org")
            missing = builder("fromlibrary").fill([trial], path.parent, library)
            found = facts.load(path.parent)
            read = design.settle(trial, found, audiences(plan), firstdraw.answers_to(firstdraw.org_line(path.parent), found.organization(), found.address()))
        except (ValueError, KeyError, IndexError, facts.cb.BuildError) as why:
            plan.setdefault("intake", {})["org_read"] = {"not_read": True, "synced": library.index.get("last_refresh")}
            out.append(f"{path}: drawn without what the library says of this form ({str(why).removeprefix('A read of the org failed, so nothing is sent: ').removesuffix(' Say which read it was, and stop.')})")
            continue
        if not read.get("other"):
            design.numbered(trial, library, read)
        read.update(synced=library.index.get("last_refresh"), me=builder("fromlibrary").owner(library)["said"],
                    signs_in=builder("whichorg").before(builder("fromlibrary").owner(library)))
        asks = {f.get("source_id"): f for _, _, f in conditions.iter_fields(trial)}
        for m in trial.get("library_matches") or []:  # one the spec run took from the library, before this
            f = asks.get(m.get("source_id")) or {}
            name = str(m.get("field") or "")
            if m.get("kind") == "field" and m.get("auto") and f.get("field") == name and not f.get("new_field") and name.endswith("__c") and not name.startswith("FlowToolKit__") and name not in [r[1] for r in [*read["there"], *read["took"]]]:
                label = str(f.get("label") or name).rstrip(" :*?.")
                if m.get("planned") and f.get("source_id"):  # it was to be a new one, so the reply gives the way back to that
                    read["took"].append([label, name, m["planned"], {"why": "asks the same" + (" and has each of your choices" if f.get("options") else ""), "source_id": f["source_id"],
                                                                    "object": design.guestread.object_of(f.get("object"), None)}])
                else:
                    read["there"].append([label, name])
        if missing or read.get("not_held") or not library.whole:
            read["not_whole"] = True
        if not savedlibrary.of_org(library.index, library.organization()["Id"]):  # what it says is another org's
            read["of_another"] = savedlibrary.of_another(library.index)
        emptybox.apply(trial, off)
        plan.clear()
        plan.update(trial)
    return out


def lines(plan: dict, folder: pathlib.Path) -> list[str]:
    design = builder("orgdesign")
    if not design or not asked(plan) or closing.in_org(plan):
        return []
    read = plan["intake"]["org_read"]
    # Asked on the form's first reply, whatever the library lacks and however many draws came before that reply (issue 770)
    offer = orgrows.RESYNC if replycheck.was_sent(folder) else orgrows.OFFER
    age = [" ".join([orgrows.synced(read.get("synced")), offer, *([f"{read['of_another']}, so what it says of your fields can differ from it: a build starts with that resync."] if read.get("of_another") else [NOT_WHOLE] if read.get("not_whole") else [])])]
    title = str(((plan["intake"].get("library") or {}).get("title")) or "").strip()
    age = [" ".join([f"The library I used is \"{title[:120]}\"{closing.follows(plan)}.", *age])] if title else age  # by name, always: a folder can hold one this request did not name (issue 753)
    return age + ([read["signs_in"]] if read.get("signs_in") and not read.get("other") else []) + design.short(plan, firstdraw.asked_org(firstdraw.org_line(folder))[0])[0]


def listed(plan: dict, folder: pathlib.Path) -> list[tuple[str, list[str]]]:
    """What the notes board lists for the lines above that only count."""
    design = builder("orgdesign")
    return design.short(plan, firstdraw.asked_org(firstdraw.org_line(folder))[0])[1] if design and asked(plan) and not closing.in_org(plan) else []


def first(plan: dict, folder: pathlib.Path) -> tuple | None:
    """The ask of a new form whose org is known and whose library is not here."""
    return NONE_YET if firstdraw.org_line(folder) and not closing.in_org(plan) and not asked(plan) and builder("fromlibrary") else None


def can_build(plans: list, mode: str) -> bool | None:
    """Whether a yes to this reply builds in this chat: a library is there for every form. False when they asked for the design alone (the spec's `build: design only`)."""
    if any((p.get("intake") or {}).get("design_only") for p in plans):
        return False
    return True if mode == "chat" and all(asked(p) for p in plans) else None


def sync(plan: dict, path: pathlib.Path) -> list[str]:
    """What the chat runs on a yes to a resync, or to making the library."""
    library = builder("fromlibrary")
    if library is None or closing.in_org(plan) or not (asked(plan) or first(plan, path.parent)):
        return []
    return ["IF THEY SAY YES TO " + ("A RESYNC" if asked(plan) else "MAKING THE LIBRARY") + ", and only then. It is the one read of the org there is:", *(f"  {x}" for x in library.sync(plan, path))]


def says(plan: dict) -> str | None:
    """The org the build's question names, as the library has it; "" when the form is for another one; None when no library says."""
    read = (plan.get("intake") or {}).get("org_read") or {}
    if not read.get("name"):
        return None
    return "" if read.get("other") else f"{read['name']} ({'a sandbox or scratch org' if read['sandbox'] else 'production'})"
