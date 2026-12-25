"""An edit that puts two sections' questions in one box, when that takes apart a section the org's component holds (issue 769).

A chat was asked for two people's phones on one row. A row cannot cross two boxes, so it put the applicant and the emergency contact in one, and the
org's Emergency Contact component could not be used any more. Nobody had asked for either. Now the draw changes nothing and prints one question.
The answer that wants it anyway goes in `keep` as "one_box", with the edits.
"""
from __future__ import annotations

import re

from . import askedfor, planrules
import patterns  # noqa: E402  the shared lib, on the path through planrules

KEEP = "one_box"
REUSED = ("reuse", "update", "extend", "shared-new")


def _plain(title) -> str:
    return re.sub(r"^\W*\d+\W+|, continued.*$", "", str(title or "")).strip(" :*").lower()


def _homes(plan: dict) -> dict:
    """{question id: (its section, that section's id)}, a box that goes on with a section counted as that section."""
    out = {}
    for page in planrules.pages(plan):
        by_component = {s.get("component"): s for s in page.get("sections") or []}
        for section in page.get("sections") or []:
            home, seen = section, set()
            while home.get("continues") and home["continues"] in by_component and home["continues"] not in seen:
                seen.add(home["continues"])
                home = by_component[home["continues"]]
            for f in section.get("fields") or []:
                out[askedfor.field_id(f)] = (home, askedfor.section_id(home), f)
    return out


def _held(plan: dict, section: dict) -> bool:
    """The org has a component for this section: used already, or offered for it."""
    decisions = {c.get("key"): c.get("decision") for c in plan.get("components") or []}
    offered = {_plain(m.get("section")) for m in plan.get("library_matches") or [] if m.get("kind") == "section" and m.get("component")}
    return decisions.get(section.get("component")) in REUSED or _plain(askedfor.title_of(section)) in offered


def question(before: dict, after: dict) -> str | None:
    """The one question to ask instead of this edit, or None when it breaks nothing or the person answered it."""
    if planrules.is_built(before) or planrules.kept(after, KEEP):
        return None
    was = _homes(before)
    for page in planrules.pages(after):
        for section in page.get("sections") or []:
            groups: dict = {}
            for f in section.get("fields") or []:
                if (home := was.get(askedfor.field_id(f))):
                    groups.setdefault(home[1], (home[0], []))[1].append(home[2])
            if len(groups) < 2:
                continue
            stays = groups.get(askedfor.section_id(section)) or max(groups.values(), key=lambda g: len(g[1]))
            for home, asked in groups.values():
                if home is stays[0]:
                    continue
                people = {home.get("common_section"), stays[0].get("common_section")} <= set(patterns.PEOPLE) and home.get("common_section") != stays[0].get("common_section")
                if people or _held(before, home):
                    return _ask(before, home, asked, stays[0])
    return None


def _ask(plan: dict, home: dict, asked: list, stays: dict) -> str:
    whose, other = (re.sub(r"^\d+\W+", "", askedfor.title_of(s)).strip(" :*") for s in (home, stays))
    names = [str(f.get("label") or "a question").strip(" :*") for f in asked]
    all_of_it = len(asked) >= len(home.get("fields") or [])
    what = f"“{names[0]}”" if len(names) == 1 else f"the questions of “{whose}”" if all_of_it else f"{len(names)} questions of “{whose}”"
    ours = _held(plan, home)
    return (f"“{whose}” and “{other}” are two boxes, and a row cannot cross two boxes. Which do you want? "
            f"A. Each stays in its own box, beside that person's other answers{f', and “{whose}” can still use the component your org has for it' if ours else ''} (what I suggest). "
            f"B. {what[:1].upper() + what[1:]} {'moves' if len(names) == 1 else 'move'} into “{other}”, with labels that say whose they are"
            f"{f'; “{whose}” is then built new, without your org’s component' if ours else ''}.")


def stop(asks: str) -> str:
    return (f"ASK THE PERSON, one plain question, and wait: {asks}\nNothing was changed or drawn: these edits put two sections in one box, which nobody asked for in those words. "
            f"On A there is nothing to do. On B send only the question they mean, never the whole section, with {{\"at\": \"keep\", \"append\": \"{KEEP}\"}} in the same --edits list.")
