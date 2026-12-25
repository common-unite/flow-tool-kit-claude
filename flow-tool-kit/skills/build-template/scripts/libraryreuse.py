"""The component library in a build: which of a plan's sections a component of the org's fits, what the build's one question says of each, and what the
yes does with it (issues 545, 668, 674, 693). A strong match is reused on a plain yes, a weaker one only when the yes names it. Used by
buildtemplate.py, for chat and Claude Code alike. Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import checked
import orgdesign
import reusedcomponent
import rowspec
import savedlibrary
from sforg import BuildError


def library_asks(plan: dict) -> list[dict]:
    """The components with a component library match not answered yet (form-design's library_match, issue 545): the canvas
    drew each as a suggestion, and the one build question names each. The strong ones are answered before it (with_defaults); one left here is built new unless the yes names it.
    One a build of this form offered already is not offered with every change after it (issue 740): the person can still name it."""
    before = offered_before(plan)
    return [c for c in unanswered(plan) if not any(c is x for x in before)]


def offered_before(plan: dict) -> list[dict]:
    """The matches the last build of this form offered in these very words, for that section. A form built by an older version kept no list: there a match is taken
    as offered only while its section and its component are as that build left them (as_built has a digest of both, the match in it)."""
    build = plan.get("build") or {}
    if not build.get("template_id"):
        return []
    if isinstance(build.get("offered"), list):
        return [c for c in unanswered(plan) if offer(c) in build["offered"]]
    import asbuilt
    left = {kept[1] for kept in (build.get("as_built") or {}).values()} if isinstance(build.get("as_built"), dict) else set()
    now = asbuilt.says(plan)
    of = {s.get("component"): now[f"page:{n}/section:{m}"] for n, p in enumerate(plan.get("pages") or [], 1) for m, s in enumerate(p.get("sections") or [], 1)}
    return [c for c in unanswered(plan) if of.get(c.get("key")) in left]


def offer(c: dict) -> str:
    """One offer as two are compared: the section's component, and all the match says."""
    import asbuilt
    return asbuilt.digest([c.get("key"), {k: v for k, v in c["library_match"].items() if k not in ("answer", "by_default")}])


def unanswered(plan: dict) -> list[dict]:
    """The components with a component library match nobody has answered."""
    return [c for c in plan.get("components") or [] if (c.get("library_match") or {}).get("name")
            and not c["library_match"].get("answer") and c.get("decision") != "reuse"]


def offered(plan: dict) -> list[str]:
    """What the plan keeps of the offers once this question was answered: each match nobody answered, now or before."""
    return sorted(offer(c) for c in unanswered(plan))


def with_defaults(plan: dict, new: list[str]) -> tuple[dict, list[str]]:
    """(the plan as a plain yes builds it, the names in `new` that are no match): each match strong enough is reused (issue 693),
    except the ones the person said to build new. A copy: the plan's own file takes the answer only with the yes, so a no leaves the design as it
    was. A form that is in the org already keeps its sections: there a match is only named."""
    out = json.loads(json.dumps(plan))
    if (out.get("build") or {}).get("template_id"):
        return out, []
    asks, said = [c for c in library_asks(out) if reusedcomponent.by_default(c["library_match"])], {n.strip().lower() for n in new}
    called = lambda c: {str(c["library_match"].get(k) or "").strip().lower() for k in ("name", "label", "section")} - {""}  # noqa: E731
    earlier = [c for c in out.get("components") or [] if (c.get("library_match") or {}).get("answer") == "new"]
    wrong = [n for n in new if n.strip().lower() != "all" and not any(n.strip().lower() in called(c) for c in asks + earlier)]
    for c in asks:
        c["library_match"]["by_default"] = True
        if said & (called(c) | {"all"}):
            c["library_match"]["answer"] = "new"
        else:
            reuse_it(out, c)
    return out, wrong


def reused_by_default(plan: dict) -> list[dict]:
    """The components a plain yes to this build's question reuses; none of a form that is in the org already."""
    if (plan.get("build") or {}).get("template_id"):
        return []
    return [c for c in plan.get("components") or [] if (c.get("library_match") or {}).get("by_default") and c["library_match"].get("answer") == "reuse"]


SAY_NEW = (". They say to build one of the reused sections new, in place of a yes: that is no yes, so run this command again with --new \"<the section>\" and ask the "
           "question it prints")


def default_lines(plan: dict) -> list[str]:
    """The matches a plain yes reuses, each with its score and all it changes on the form, and how to say otherwise; then the ones they said to
    build new. Nothing of a form that is in the org already."""
    if (plan.get("build") or {}).get("template_id"):
        return []
    matches = [c["library_match"] for c in plan.get("components") or [] if (c.get("library_match") or {}).get("by_default")]
    reused, new = ([m for m in matches if m.get("answer") == answer] for answer in ("reuse", "new"))

    def says(m: dict) -> str:
        asked = str(m.get("question") or "").removeprefix(f"Reuse {reusedcomponent.called(m, asked=True)} for {m.get('section')}?").strip()
        return re.sub(r" \(match \d+%\)", "", asked) or "It asks the same questions, and nothing more."
    where = lambda m: m.get("section") or "its section"  # noqa: E731
    out = []
    if reused:
        out = [f"{'This section fits a component' if len(reused) == 1 else f'These {len(reused)} sections each fit a component'} you have, so I recommend reusing {'it' if len(reused) == 1 else 'them'}, and a yes does:",
               *(f"- {where(m)}: {reusedcomponent.called(m)}, {reusedcomponent.percent(m)}. {says(m)}" for m in reused),
               (f"To build it new instead, say \"build {where(reused[0])} new\" in place of yes." if len(reused) == 1 else
                f"To build one new instead, name it in place of yes: \"build {where(reused[0])} new\"." )]
    return out + [f"{where(m)} is built new; {reusedcomponent.called(m)} fits it, {reusedcomponent.percent(m)}." for m in new]


REUSE_OFFER = ("Before I build, I check your org's own form components, so this form reuses the ones you have. This org has no "
               "component library yet. Want me to generate one from your org, so these forms reuse your existing form components "
               "and fields?\n\nA. Yes, pull them in (recommended: a one-time read, so later forms reuse what you have)\n"
               "B. Not now (every section is built new)")
NOT_CHECKED_LINE = "Not checked against your org's own form components (you said not now): every section is built new."
NOT_CHECKED_SOME = ("Not checked against your org's other form components (you said not now): the sections that reuse none "
                    "are built new.")


def unchecked(plan: dict) -> list[dict]:
    """The components still at the starter's "no catalog", with no reuse and no match: no library or catalog met them."""
    return [c for c in plan.get("components") or [] if c.get("reason") == "no catalog" and c.get("decision") != "reuse"
            and not c.get("catalog_match") and not c.get("library_match")]


def reuse_checked(plan: dict) -> bool:
    """The design met the org's own components: each component carries the reuse decision a library or catalog gave it
    (no "no catalog" left), the form is in the org already (build.template_id: its first build met this), or the person
    said not now. Issue 613: a chat build with a connector built every section with "no catalog" while the org had 21
    components of its own. Issue 620: a catalog file that exists, or a --resume file, is no evidence the design used it."""
    intake = plan.get("intake") or {}
    if intake.get("library_declined") or (plan.get("build") or {}).get("template_id"):
        return True
    return not unchecked(plan)


def newest_library(path: pathlib.Path, plan: dict) -> dict:
    """The plan, matched again in place when the component library saved in the working folder is newer than the one it was matched against
    (issue 668: the library was refreshed after the canvas, the plan kept its old match, and the question said a component did not fit
    that did). Nothing is asked or built on an old match: when it cannot run, the build stops with the one command."""
    saved = savedlibrary.newer(path, plan)
    if saved is None:
        return plan
    done, words = savedlibrary.match_again(pathlib.Path(__file__).resolve().parents[1], path, saved["folder"])
    if not done:
        raise BuildError("Nothing was read or built: your component library was refreshed after this design was matched against it, and matching it "
                         f"again did not work. {words}")
    print(words, file=sys.stderr)
    return json.loads(path.read_text())


def reuse_stop(plan: dict) -> dict:
    """The chat dry run's stop before any read, when nothing checked the design against the org's components."""
    return {"stop": "reuse_not_checked", "nothing_was_written": True, "ask": REUSE_OFFER,
            "next": "First look for the '<Org> component library' in this account's Design System artifacts (ftk-design-system's "
                    "references/org-components.md, 1. The offer). Found: ask nothing, read it into _library/, put it in the spec's "
                    "library: line, run spec_plan.py and draw_plan.py again (a section a component holds is drawn as a suggestion "
                    "and asked by name in the build question), publish the canvas, and run this dry run again. Not found: ask this "
                    "word for word, in its own message, and end the turn. On A: the library pull (the same page, 2. The pull), then "
                    "the same steps. On B: run this dry run again with --no-library"}


NEAR = 0.5  # a component that shares less than half of a section is no near miss, and saying so would only be noise


def near_misses(plan: dict) -> list[str]:
    """A component that holds much of a section and is not offered for it, by name with the reason, so the person can still ask for it
    (issue 674: one was left out and only the plan said so)."""
    out = []
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            c = next((c for c in plan.get("components") or [] if c.get("key") == section.get("component")), {})
            near = c.get("library_closest") or {}
            if c.get("decision") == "form-only" and not c.get("library_match") and near.get("why_not") and float(near.get("score") or 0) >= NEAR:
                title = section.get("Header_Title__c") or section.get("Title__c") or "a section with no title"
                out.append(f"For {title}, {reusedcomponent.called(near)} is close, and is not offered: {str(near['why_not']).removesuffix('.')}. The section is built new.")
    return out


def library_lines(plan: dict) -> list[str]:
    """Each match, by name, in the build's own question: the person answers them in the same yes, naming the ones to reuse. A
    library saved before field labels (form-design's intake.library_stale, issue 635) is said too, so a section the old library
    missed is never built new without the person knowing why."""
    asks = library_asks(plan)
    if (plan.get("build") or {}).get("template_id"):  # its sections are there already: only an offer is said, never what was not offered (issue 713)
        return offer_lines(asks)
    stale = (plan.get("intake") or {}).get("library_stale") or {}
    old = ([f"Your component library was saved before it kept each component's own question labels, so {len(stale['components'])} of its "
            "components were matched on field names only and a section may have missed one. Refreshing the library checks every "
            "section again before anything is built."] if stale.get("components") else [])
    old = near_misses(plan) + old
    defaults = default_lines(plan)
    if not asks and defaults:
        return defaults + old
    if not asks:
        if not (plan.get("intake") or {}).get("library_declined"):
            return old
        reused = any(c.get("decision") == "reuse" for c in plan.get("components") or [])
        return [NOT_CHECKED_SOME if reused else NOT_CHECKED_LINE]
    return [*defaults, *offer_lines(asks, bool(defaults)), *old]


def offer_lines(asks: list, also: bool = False) -> list[str]:
    """The matches a yes has to name to take."""
    head = "this section" if len(asks) == 1 else f"{len(asks)} sections"
    return [f"Your component library {'also ' if also else ''}fits {head}. A yes builds {'it' if len(asks) == 1 else 'each'} new. To use one, name it in place of yes:",
            *(f"- {c['library_match'].get('question') or 'Reuse ' + reusedcomponent.called(c['library_match'], asked=True) + '?'}" for c in asks)] if asks else []


def reuse_words(matches: list[dict]) -> dict[str, set[int]]:
    """{what --reuse may say, lower case: the matches it names}, the one reading of it (issue 699): a component's name is every section it is offered
    for, "<name> for <section>" one, and its label does the same while no other component has it as a label or a name (issue 689)."""
    def low(text) -> str:
        return str(text or "").strip().lower()
    out: dict[str, set[int]] = {}
    for n, match in enumerate(matches):
        label = low(match.get("label"))
        unsure = any(low(m["name"]) != low(match["name"]) and label in (low(m["name"]), low(m.get("label"))) for m in matches)
        for key in (match["name"], None if unsure else match.get("label")):
            if key:
                out.setdefault(low(key), set()).add(n)
                out.setdefault(low(f"{key} for {match.get('section')}"), set()).add(n)
    return out


def take_library_answers(plan: dict, names: list[str]) -> list[str]:
    """The answers given with the yes (--reuse): a named match becomes a reuse of that component, recorded as a catalog match
    answered reuse; every other match is built new, and says so. Returns the names that are no match, so nothing is guessed."""
    asks = unanswered(plan)
    # One answered reuse already (a chat dry run run again after its reads) is the same answer
    offered = asks + [c for c in plan.get("components") or [] if (c.get("library_match") or {}).get("answer") == "reuse"]
    by_name = reuse_words([c["library_match"] for c in offered])
    wrong = [n for n in names if n.strip().lower() not in by_name]
    if wrong:
        return wrong
    chosen = {id(offered[i]) for n in names for i in by_name[n.strip().lower()]}
    for c in asks:
        match = c["library_match"]
        if id(c) not in chosen:
            match["answer"] = "new"
            continue
        reuse_it(plan, c)
    return []


def reuse_it(plan: dict, c: dict) -> None:
    """The component's library match answered reuse, in place. Repeating rows whose check held are checked again with the component's questions in them: the record is of the
    rows as they were, so the build stopped on every reuse in a Repeater (issue 753)."""
    match, key = c["library_match"], c["key"]
    match["answer"] = "reuse"
    c.clear()
    sections = [s for p in plan.get("pages") or [] for s in p.get("sections") or [] if s.get("component") == key]
    held = [s for s in sections if s.get("checked") and checked.problem(s, s["checked"].get("by"), rowspec.basis(plan, s)) is None]
    for section in sections:
        reusedcomponent.take(plan, c, section, match.get("holds") or {})  # the plan says what the form will show (issue 674)
    if held:
        orgdesign.design("rowcheck").apply(plan, held)
    c.update(key=key, decision="reuse", name=match["name"], object=match.get("object") or "Form_Submission__c",
             shape=match.get("shape") or "record", reason="Library match: " + str(match.get("why") or ""),
             catalog_match={"name": match["name"], "why": match.get("why"), "auto": True, "mapped": bool(match.get("mapped")),
                            **{k: match[k] for k in ("label", "packaged", "submission_map", "lookup_field", "overlap") if k in match}},
             asked={"question": match.get("question"), "recommended": "reuse", "answer": "reuse"}, library_match=match)
