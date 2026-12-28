#!/usr/bin/env python3
"""Draw one or more plan.json files as one review canvas, after checking them and filling in what the rules decide.

    python3 draw_plan.py _forms/<slug>/plan.json [more plan.json ...] [--mode code|chat] [--out DIR] [--config flow-tool-kit.json]
                         [--kit DIR] [--check] [--edits FILE|-] [--verbose] [--title TEXT] [--published all|N] [--full]

Steps, in order:
0. edits: with --edits, the fixes in a JSON list (from a file, or `-` for the command's input) go into plan.json, all or
   none (formdesign/edits.py has their shape). So the errors one run listed are fixed, rechecked and drawn in one command.
1. normalize: the consistency pass first (formdesign/consistency.py: typed answers, consents, the address, the guardian's
   own section and age rule, the signature blocks' order and widths, the same on every draw); then each question proposed as a new Form Submission field on the first rung of the field ladder that holds it
   (a packaged named field, then a packaged generic slot, then new; separate check boxes of one question become one
   multi-select: formdesign/ladder.py; not with --keep-fields, nor once the plan has a build record), counted page times, the form-type row's template switches, banner, Continue buttons, section spacing,
   Style Editor tokens and rich text scaled to the Text size are written into each plan.json (each change is printed).
   --check changes nothing and fails when a plan is out of step.
2. check: the design checks (references/drawing.md, The design checks), the colour contrast of the plan's colours, and
   every control, banner key and drawn component against the kit's types (index.d.ts). Then the parity check: every board
   against the values build-template will write (formdesign/parity.py). Any error stops here with every message listed.
3. draw: <out>/project/*.dc.html and canvas.json, <out>/publish-batches.json for the mode, <out>/review.html (the
   self-contained fallback page) and field-audit.csv beside each plan. Images, in both modes (issue 492): each is made 1 MB
   or smaller under <out>/uploads/, <out>/uploads.json lists the ones still to upload (a brand kit's, to copy from the kit),
   and the run prints the PICTURES calls (one upload call, one copy call) and the --record-blobs command that records their
   urls and draws them; until then a board draws each picture's place. A chat run also prints each publish
   call's files and how to open the reply, and counts the values it wrote instead of listing them (--verbose lists them).
   The canvas keeps the plan and a copy of the org's settings (canvas_state.py): project/plan.json and
   project/ftk-settings.json go in the last batch beside canvas.json, so a later chat starts from the canvas link alone.
   A redraw sends only the files that changed since the last confirmed publish (formdesign/sentstate.py): the design
   system files go once, an unchanged board never twice. --published all|N, given on the next draw, records the calls of
   this one that went through; --full sends everything again. A chat draw with nothing yet confirmed on this canvas (a first
   publish) ends with FIRST_CANVAS: publish it now, refine in a later redraw. Every draw stops on a plan error, the first
   chat draw included (as in 2.2.15): the chat writes a compact spec that spec_plan.py expands into plan.json, and fixes
   every error in one --edits run.
4. progressive first canvas (chat, formdesign/progress.py), on a plan that passes the checks: --shell draws the banner, the
   pages and each section's header and frame with one "Building this section..." line; each --next draws the next 2 or 3
   sections in full, top to bottom. Both check the whole plan first and stop on an error, like any draw. The last line says
   "Publish these calls, then run --next" or "All sections drawn"; the facts, the look and the warnings come once, with the
   last batch.

The design system link comes from flow-tool-kit.json (design_systems.forms.url), found next to the first plan or in a
folder above it. A canvas never needs it: chat, and Claude Code with no link, write the five design system files from the
kit the plugin ships. Exit codes: 0 drawn, 1 check errors, 3 drawn without the kit, so no publish.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import csv
import io
import json
import pathlib
import shlex
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from formdesign import acrossboxes, asboard, askedfor, boards, checks, colors, consistency, edits, keptbuilt, kittypes, ladder, parity, planrules, progress, publish, sentstate, suggestions  # noqa: E402
import builtrecord  # noqa: E402  the rows a decision says are the section's
import canvas_state  # noqa: E402  the plan and the org's settings, kept in the canvas
from formdesign import agerule, built, builtchange, closing, conditions, correcting, editfix, emptybox, fieldfit, firstdraw, forreply, grouprules, hiddenrules, keptasked, original, orgread, pagesplit, pastlimit, placing, replycheck, rowcheck, rulecount, sourcecheck, sourcetext, tocreate, usefield  # noqa: E402  the plan against the source the person gave

_SHARED_LIB = HERE.parents[2] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
import reusedcomponent  # noqa: E402  a section drawn as the component the build reuses for it
import brandlook  # noqa: E402  whose look a form has
import patterns  # noqa: E402  a section said by its common section's name (issue 719)
import stopfirst  # noqa: E402  why it stopped, in the first line
import siblings  # noqa: E402
import buildlist  # noqa: E402  the record's name and the title a visitor reads
from formdesign import changes as changes_of  # noqa: E402  a move or a new question, said in one line
from formdesign import fieldnames  # noqa: E402  every question on a field the org has
import source_brief  # noqa: E402  the read's own line

# FlowToolKit Forms is the plugin's own design-system/ folder (siblings.forms_dir; FTK_DESIGN_SYSTEM_DIR overrides it);
# kits.json is in the ftk-design-system skill (FTK_DESIGN_SYSTEMS_DIR, the folder holding it, overrides that)
KITS_ENV = "FTK_DESIGN_SYSTEMS_DIR"
CONFIG_NAME = "flow-tool-kit.json"
PICTURES_FIRST = "Nothing is published yet"
FIRST_CANVAS = ("First canvas: create the canvas and publish these calls now, before any other step (no plan edit, rule page, "
                "field lookup or org read). The warnings and questions above, and every refinement, go in a later redraw.")
NO_KIT = ("the FlowToolKit Forms kit was not found: it ships as the plugin's design-system folder, so install the whole "
          "Flow Tool Kit plugin, or pass --kit")


def find_config(start: pathlib.Path, given: str | None) -> tuple[dict, pathlib.Path | None]:
    if given and pathlib.Path(given).is_file():  # one that is not there is looked for beside the plan, as with none given (issue 740)
        path = pathlib.Path(given)
        return read_config(path), path
    for folder in [start, *start.parents]:
        path = folder / CONFIG_NAME
        if path.exists():
            return read_config(path), path
    return {}, None


def read_config(path: pathlib.Path) -> dict:
    """The project config, or a stop in words: a file cut off in the middle, or one that is not a JSON object, is said with
    its place and what to do, never as a Python traceback. Nothing is drawn."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Stopped: {path} cannot be read: it is cut off or is not JSON (line {exc.lineno}, column {exc.colno}: {exc.msg}). "
                         "Nothing was drawn. Put back a complete copy, or run ftk-start again to write it, then run this again.")
    if not isinstance(data, dict):
        raise SystemExit(f"Stopped: {path} holds a {type(data).__name__}, not the settings object ftk-start writes. Nothing was drawn. "
                         "Put back a complete copy, or run ftk-start again to write it, then run this again.")
    return data


def org_settings(config: dict, plan: dict) -> dict:
    """This plan's org in the config: the entry for intake.org_id (its 15- or 18-character Id), else, only when the plan
    names no org, the one org the config holds. A plan whose org the config does not hold gets nothing: another org's
    edition, audiences and name prefix are never this one's."""
    return canvas_state.org_entry(config, plan)[1]


def find_kits(kit: pathlib.Path | None, skill_dir: pathlib.Path = HERE.parent) -> pathlib.Path | None:
    """The folder holding kits.json: beside a --kit folder when it carries one, else the ftk-design-system skill beside
    this one (ftk-design-system/ or <plugin>:ftk-design-system/), or $FTK_DESIGN_SYSTEMS_DIR."""
    if kit is not None and (kit.parent / "kits.json").exists():
        return kit.parent
    try:
        return pathlib.Path(siblings.find(str(skill_dir), "ftk-design-system", markers=["kits.json"], env=KITS_ENV))
    except siblings.NotFound:
        return None


def find_kit(given: str | None, skill_dir: pathlib.Path = HERE.parent) -> pathlib.Path | None:
    """The FlowToolKit Forms design system folder (README.md, tokens.json, tokens.css, components/, assets/): --kit, else
    the plugin's own design-system/ folder in any install layout (siblings.forms_dir), or $FTK_DESIGN_SYSTEM_DIR."""
    if given:
        kit = pathlib.Path(given)
    else:
        found = siblings.forms_dir(str(skill_dir))
        if not found:
            return None
        kit = pathlib.Path(found)
    return kit if (kit / "components" / "bundle.js").exists() else None


def kit_file(rel: str, kit: pathlib.Path | None) -> pathlib.Path | None:
    """A file of the FlowToolKit Forms kit, by its path below the design-system folder: the one place form-design looks
    up kit files, so a change in where the kit lives changes only find_kit and this function."""
    if kit is not None and (kit / rel).exists():
        return kit / rel
    return None


def whole_sections(plan: dict) -> int:
    """Every section said only by its common section's name (patterns.expand's short form), written out in place; how many were."""
    count = 0
    for page in plan.get("pages") or []:
        for at, section in enumerate(page.get("sections") or []):
            if section.get("common_section") and "fields" not in section:
                page["sections"][at] = patterns.expand(section, planrules.is_original(plan), fieldfit.packaged())
                count += 1
    return count


def apply_edits(plan: dict, given: list, base: pathlib.Path) -> tuple[dict, list, list]:
    """(the plan with the edits on it and what they asked for kept, a line for each edit, a line for each question kept beside another's)."""
    asked = askedfor.seen(plan, (base / "design" / "project" / "canvas.json").exists())
    # A list that changes nothing leaves the plan the very same one, its canvas is told by it (changefind.py); but the same value for what the reply left open is its answer
    # and so is a value the canvas shows otherwise, for a section drawn as a component of the org (askedfor.unlike)
    now = askedfor.stamped(plan) if asked else plan
    if asked and askedfor.unshown(now, given) or asked and (edits.apply(plan, given)[0] != plan or askedfor.answers(plan, given)):
        plan = now
        askedfor.leave(plan, given)
    else:
        asked = False
    edited, lines = edits.apply(plan, given)
    if asked:
        askedfor.record(plan, given, edited, planrules.load_ir(plan, base))
        ladder.keep_fields(plan, edited)
    planrules.renamed(plan, edited, given)
    orgread.renamed(plan, edited)
    return edited, lines, placing.together(plan, edited)


def settle(trial: dict, base: pathlib.Path, settings: dict, *, keep_fields: bool = False, check: bool = False, edited: bool = False, early: set | None = None, was: dict | None = None,
           answered: set = frozenset(), parts: set | None = None, held: set = frozenset(), had: dict | None = None) -> tuple[list, list]:
    """Every rule of the design on a plan, in their one order: (what they changed, the rules' names made shorter). `early`: no first reply was READY yet, and
    these are the questions whose control an edit set (pastlimit.early). `was`: the design before the edit; `answered`: the questions whose control the person's edit named.
    `held`: those it gave a control past its limit on words that name another thing, or on none (pastlimit.unnamed). `had`: the design as it was last drawn. `parts`: what the edits set, when they set values of single parts alone (askedfor.only_parts): nothing else changes with them."""
    intros, ir = consistency.intros_back(trial), planrules.load_ir(trial, base)
    first = not keep_fields and not askedfor.seen(trial, (base / "design" / "project" / "canvas.json").exists())  # nobody has seen it yet
    before = [] if keep_fields else emptybox.restore(trial)  # every rule reads the whole form, whatever was left off it on the last draw (issue 754)
    waited = [] if keep_fields else emptybox.required_back(trial)
    headers = [] if keep_fields else placing.asked_headers(trial)
    # The house defaults first, the same on every draw (consistency.py), then the field ladder and the form-type rules
    changes = (headers + (consistency.named_consents(trial) if first and not planrules.is_built(trial) else []) + brandlook.keep_before(trial) + consistency.apply(trial, planrules.load_ir(trial, base), fields=not keep_fields)
               + ([] if keep_fields else ladder.place(trial) + consistency.follow_principles(trial))  # again: on the fields the ladder placed
               + pastlimit.at_first(trial, first, {*(early or ()), *held}, had)  # and on the first canvas no control past the design system's limit (issue 769)
               + ([] if keep_fields else pagesplit.apply(trial))  # a page longer than the design system's own (issue 754)
               + planrules.normalize(trial, base) + suggestions.propose_beside(trial, base)
               # issue 542: a brief's suggested sections, as plan suggestions drawn on the For you to decide board
               + ([] if check else suggestions.propose_sections(trial, planrules.load_ir(trial, base))))
    # Last, so nothing above can put it back: the original look adds no content (original.py, the one enforcement point)
    changes += original.enforce(trial, planrules.load_ir(trial, base), lambda: planrules.normalize(trial, base))
    changes += builtrecord.rows(trial)
    changes += grouprules.apply(trial, planrules.load_ir(trial, base))  # and carries the rules the original puts on a group (issue 726)
    changes += [] if keep_fields else placing.repair(trial)  # a respondent's question on the record it is about, never refused for it (issue 741)
    changes += agerule.apply(trial)  # an age rule reads the age of the person its birthdate is about, which follows the answer at once (issue 796)
    changes += [] if keep_fields else emptybox.apply(trial, before, planrules.load_ir(trial, base)) + placing.boxes(trial) + consistency.box_lines(trial) + emptybox.match_words(trial) + consistency.said_twice(trial, intros)  # (issue 754)
    # On a canvas the person has seen, a page is joined only for a section that an edit of this draw takes off it
    seen_off = [] if first else [row[1] for row in before if row[0] == "off"] if edited else [b["section"].get("component") for b in trial.get("left_off") or []]
    for again in range(0 if keep_fields else 3):  # once every section is as it is drawn: no page too tall, and none with one section left (issue 769)
        pages = ([] if again else pagesplit.join(trial, ir, seen_off)) + pagesplit.tall(trial, ir)
        if pages:
            emptybox.renumber(trial)  # a joined section may stand before the one that closes its page
        changes += pages + planrules.normalize(trial, base) if pages else []
        if not pages:
            # What the rules wrote on the new pages made none of them too tall. Each page's time counts what is on it, on this draw as on the next, where every box is back first
            changes += planrules.normalize(trial, base) if trial.get("left_off") and not again else []
            break
    changes += sourcetext.apply(trial, planrules.load_ir(trial, base))  # each text the form no longer shows is named (issue 656), a box left off just above included
    changes += fieldnames.apply(trial, base)  # a package field an edit named without its prefix (issue 729)
    changes += hiddenrules.apply(trial, planrules.load_ir(trial, base))  # and each rule that reads another answer than the original's (issue 712)
    changes += usefield.notes(trial, edited)  # a note an edit wrote in other words (issue 741)
    changes += built.look_for_pictures(trial, settings)
    shorter = conditions.fit_labels(trial)  # a rule's name an edit wrote too long (issue 741)
    changes += shorter
    changes += tocreate.name(trial) + tocreate.mark(trial)  # what the org does not have, in words the canvas shows (issue 753)
    changes += rowcheck.apply(trial)  # last: what the build checks of repeating rows, on the section as it is drawn (issue 726)
    if askedfor.rows(trial):  # and what the person asked for on the drawn design, over every rule above (issue 754)
        changes += askedfor.restore(trial) + askedfor.build_new(trial) + placing.asked_headers(trial)
    if parts and was is not None and not first and not keep_fields and not planrules.is_built(trial):
        without = copy.deepcopy(was)
        settle(without, base, settings, check=check)
        changes += askedfor.hold_rest(trial, without, parts)
    changes += pastlimit.at_first(trial, False, {*(early or ()), *held}, had) if (early or held) and not first else []  # nor put there by an edit before a first reply was READY (issue 776)
    changes += planrules.own_words_back(trial) + closing.answered(trial, was) if first or edited else []
    changes += pastlimit.settle(trial)  # what was asked for past the design system's limits, for the reply and the notes' board (issue 769)
    changes += pastlimit.said_first(trial, ir, first or edited and early is not None, answered)
    changes += [] if keep_fields else emptybox.hold_required(trial, ir, waited, first or edited)
    changes += [] if keep_fields else pagesplit.measured(trial, ir)  # last of all: each figure the reply gives is the drawn page's
    return changes, shorter


def faults(trial: dict, base: pathlib.Path, settings: dict, types, kit) -> tuple[list, list, list, list]:
    """What the checks refuse on a settled plan, and what they warn of: (errors, warnings, what stops any draw at all, its warnings)."""
    errors, warnings = checks.check(trial, base, settings, types)
    errors += emptybox.problems(trial, planrules.load_ir(trial, base))
    for more in (colors.problems(trial), kittypes.problems(trial, base, types) if types else ([], []), parity.problems(trial, base)):
        errors += more[0]
        warnings += more[1]
    # A brand kit without its yes is never drawn, on any draw: the canvas would show a look nobody chose
    brand, more = brandlook.problems(trial, kit)
    brand = brand + fieldnames.problems(trial, base) + firstdraw.problems(trial)  # nor a first draw without what was asked for or loaded (issue 717)
    return errors, warnings, brand, more


def listed(plan: dict) -> list[str]:
    """The plan as an edit names it: a chat that wrote a script of its own to see it guessed the keys and failed (issue 769)."""
    out, components = [], {c.get("key"): c for c in plan.get("components") or []}
    for n, page in enumerate(planrules.pages(plan)):
        out.append(f"pages[{n}]: {page.get('Page_Label__c') or 'no name'}{ruled(page)}")
        for m, section in enumerate(page.get("sections") or []):
            decision = (components.get(section.get("component")) or {}).get("decision")
            out.append(f"  pages[{n}].sections[{m}]: {section.get('Header_Title__c') or f'no title of its own ({askedfor.title_of(section)})'}{f', {decision}' if decision else ''}{ruled(section)}")
            for k, f in enumerate(section.get("fields") or []):
                at = f"field[{f['source_id']}]" if f.get("source_id") else f"pages[{n}].sections[{m}].fields[{k}]"
                out.append(f"    {at}: {f.get('label') or 'no label'} | {f.get('control')} {f.get('variant') or ''} | {f.get('field') or 'no field'} | widths {f.get('widths')}"
                           + (" | required" if f.get("required") else "") + ruled(f))
    out += [f"  left off: {askedfor.title_of(box['section'])}: {box.get('why')}" for box in plan.get("left_off") or [] if isinstance(box.get("section"), dict)]
    return out + [f"  dropped: {d.get('source_id')}: {d.get('reason') or ''}" for d in plan.get("dropped") or []]


def ruled(part: dict) -> str:
    rule = part.get("condition") or {}
    return f" | {rule.get('mode') or 'showWhen'}: {rule.get('label') or rule.get('show_when') or 'a rule'}" if rule else ""


def main(argv=None) -> int:
    with publish.Accepted() as accepted:  # a draw that stops on the way leaves the last accepted one as it was (issue 754)
        kept = io.StringIO()
        try:
            with contextlib.redirect_stdout(kept):
                return run(argv, accepted)
        finally:
            text = kept.getvalue()  # above everything else, where a reply is printed: the end is what a cut-off output loses (issue 785)
            sys.stdout.write(f"{accepted.first}\n{text}" if getattr(accepted, "first", "") and "\nEND OF THE REPLY" in text else text)


def run(argv, accepted: publish.Accepted) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plans", nargs="+", help="plan.json files; one canvas holds them all")
    ap.add_argument("--mode", choices=("code", "chat"), default="code",
                    help="code: Claude Code copies the design system server side; chat: files from the bundled kit, 16 a call. "
                         "Both upload the pictures (one call) and copy a brand kit's (one call)")
    ap.add_argument("--record-blobs", metavar="JSON", help="the /_blob/ urls the PICTURES calls returned, by name: recorded in "
                                                           "blobs.json first, so this draw shows them")
    ap.add_argument("--org-rows", choices=("none",), help=argparse.SUPPRESS)  # changeform.py: a change waits for no picture call first. A draw reads no org at all (issue 753)
    ap.add_argument("--out", help="the canvas folder (default: design/ beside the first plan)")
    ap.add_argument("--config", help=f"the project config (default: {CONFIG_NAME} next to the first plan or above it)")
    ap.add_argument("--kit", help="the FlowToolKit Forms design system folder (default: the plugin's design-system/ folder)")
    ap.add_argument("--check", action="store_true", help="change nothing; exit 1 when a plan is out of step or fails a check")
    ap.add_argument("--list", action="store_true", help="change nothing; print each page, section and question with the path an edit takes")
    ap.add_argument("--title", help="the canvas title (default: the first form's name)")
    ap.add_argument("--edits", metavar="FILE", help="JSON fixes for the plan, applied before the checks, all or none; - reads them from the command's input")
    ap.add_argument("--their-words", metavar="TEXT", help="these edits are what the person asked for in a later message, in their words: a control past its limit is drawn, whatever "
                                                            "reply went before, and the reply carries every line still owed")
    ap.add_argument("--answered", metavar="KEY", action="append", default=[], help="the person confirmed or corrected a line of the For you to decide board: it leaves the board for good. "
                                                                                       "The draw prints the keys, and --list prints every line with its own")
    ap.add_argument("--use-field", metavar="QUESTION=FIELD", action="append", default=[],
                    help="the person said to use a field the org already has: puts that question on it, its choices and rules with it, and draws")
    ap.add_argument("--verbose", action="store_true", help="chat mode: list every value written into the plan, not only their count")
    ap.add_argument("--keep-fields", action="store_true", help="build-template's redraw: no question moves to another field (the field ladder is a "
                                                                "design step, and the fields may exist already)")
    ap.add_argument("--as-built", action="store_true", help="a change of a form that is in the org: what the edits do not name stays as it was, whatever the rules make of it")
    ap.add_argument("--canvas-only", metavar="LINK", help="the form is in the org, and they want this on its canvas only, whose link this is: the form is left alone, and the reply says that it does not have it yet")
    ap.add_argument("--not-published", action="store_true", help="the calls of this draw are given to nobody: what the canvas holds stays recorded as it is")
    ap.add_argument("--published", metavar="all|N", help="the publish calls the last draw printed went through: all, or the first N. "
                                                         "Recorded first, so this draw sends only what changed since")
    ap.add_argument("--full", action="store_true", help="send every file again, the design system included (a new canvas, or one changed "
                                                        "somewhere else)")
    ap.add_argument("--shell", action="store_true", help="chat's progressive first canvas: the banner, the pages and every section's header "
                                                         "and frame, each section saying it is being built; the plan is checked first")
    ap.add_argument("--next", nargs="?", const=progress.BATCH, type=int, metavar="N",
                    help=f"chat's progressive first canvas: draw the next N sections in full, top to bottom (default {progress.BATCH}); "
                         "the plan is checked first")
    args = ap.parse_args(argv)
    stepwise = args.shell or args.next is not None
    if stepwise and (args.mode != "chat" or args.check or len(args.plans) != 1):
        ap.error("--shell and --next draw one plan in chat: --mode chat, one plan, no --check")

    paths = [pathlib.Path(p).resolve() for p in args.plans]
    if args.mode == "chat":
        accepted.first = replycheck.AT_THE_END.format(command=f"python3 {pathlib.Path(__file__).resolve().parent / 'reply_check.py'} {pathlib.Path(args.out).resolve() if args.out else paths[0].parent / 'design'}")
    plans = [(p, json.loads(p.read_text())) for p in paths]
    if args.list:
        print("\n".join(line for _, plan in plans for line in listed(plan)))
        for path, plan in plans:
            blank = boards.blanks(plan)
            for key, line in board_lines(plan, path.parent, pathlib.Path(args.out).resolve() if args.out else paths[0].parent / "design"):
                print(f"  board, it leaves when {blank[line]} on the form is answered: {line}" if line in blank else f"  board, --answered {key}: {line}")
        return 0
    # A plan is changed in memory and written once, when the form is drawn: a command that is refused leaves the file as it was (issue 741). A form not
    # drawn yet, run with no change of its own, keeps the rules' values on its plan, which is where its errors are then fixed.
    unwritten: list = []
    # Until a first reply was READY an edit is the run's own, whatever it says: no publish and no draw shows that a person has read an offer (issue 776)
    # (a plan of no spec has no ledger, and no reply is printed for it: nothing could ever be READY)
    # What the person asked for in a message of their own after a canvas was published is theirs too, whether or not a reply was READY (issue 785)
    was_shown = lambda: args.mode != "chat" or theirs or replycheck.first_sent(out) or not any("ledger" in plan for _, plan in plans)  # noqa: E731
    controls = lambda: {ident for what, ident, key in askedfor.named(before_edits, given) if what == "field" and key in ("control", "variant")} if args.edits else set()  # noqa: E731
    early = lambda plan: None if was_shown() else pastlimit.early(before_edits, plan, controls()) if args.edits else set()  # noqa: E731
    # Words that name another question or control are no words on this one, and neither are none at all: it is held, whoever put it in the plan, an edit or a hand (issue 798). What the
    # person has is the plan as it was last drawn, so that is what a control is new against
    def last_drawn(plan: dict) -> dict | None:
        kept = out / "project" / "plan.json"
        if len(plans) == 1 and kept.is_file() and (drawn_before[paths[0]] or "ledger" not in plan):
            return json.loads(kept.read_text(encoding="utf-8"))
        return before_edits if args.edits else None

    spoken = lambda: args.their_words if was_shown() else ""  # noqa: E731
    offers = lambda: replycheck.stood(out) if args.mode == "chat" and any("ledger" in plan for _, plan in plans) else True  # noqa: E731
    redone = lambda plan: pastlimit.redone(last_drawn(plan) or plan, plan)  # noqa: E731
    other_words = lambda plan: pastlimit.unnamed(last_drawn(plan) or plan, plan, controls() | redone(plan), spoken(), offers())  # noqa: E731
    change = lambda plan: {"early": early(plan), "held": other_words(plan), "was": before_edits if args.edits else None, "parts": parts if args.edits else None, "had": last_drawn(plan),  # noqa: E731
                           "answered": (controls() | pastlimit.redone(before_edits, plan)) - other_words(plan) - kinds if args.edits and was_shown() else set()}
    kinds: set = set()  # the questions whose kind of answer is held (pastlimit.hold_kinds)
    drawn_before = {p: bool(plan.get("ledger", {}).get("first_draw")) for p, plan in plans}

    def write() -> None:
        for path, plan in plans:
            if path in unwritten:
                path.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
        unwritten.clear()
    for path, plan in plans:
        try:
            short = whole_sections(plan)
        except ValueError as exc:
            print(f"Stopped: {path}: {exc}. Nothing was changed.")
            return 1
        if short and not args.check:
            unwritten.append(path)
            print(f"{path}: {short} section(s) written out from the catalog")
    out = pathlib.Path(args.out).resolve() if args.out else paths[0].parent / "design"
    if "://" in (args.canvas_only or "") and not plans[0][1].get("canvas_url"):
        plans[0][1]["canvas_url"] = args.canvas_only
        unwritten.append(paths[0])
    canvas_url = plans[0][1].get("canvas_url")
    if args.mode == "chat" and not args.check:
        if any("ledger" in plan and not drawn_before[p] for p, plan in plans):
            replycheck.new_design(out)  # its own first reply is owed, whatever was READY of the design that stood in this folder
        replycheck.from_elsewhere(out, canvas_url)
    if args.record_blobs:
        try:
            names = publish.canvasimages.record(out / "blobs.json", out / "uploads.json", args.record_blobs)
        except (ValueError, publish.canvasimages.Refused) as exc:
            print(f"Stopped: {exc}. Nothing was changed.")
            return 1
        print(f"recorded {len(names)} picture url(s) in blobs.json: " + ", ".join(names))
    if args.published:
        try:
            print(sentstate.confirm(out, args.published, canvas_url))
        except ValueError as exc:
            print(f"Stopped: {exc}. Nothing was changed.")
            return 1
    on_canvas = bool(args.published or sentstate.sent(out, canvas_url))
    theirs = on_canvas and bool(str(args.their_words or "").strip())
    if args.edits:
        if args.check or len(plans) != 1:
            ap.error("--edits changes one plan.json: give one plan, without --check")
        reading = True
        try:
            given = edits.load(args.edits)
            owed = replycheck.owed(out) if args.mode == "chat" and on_canvas and not theirs and "ledger" in plans[0][1] and not closing.in_org(plans[0][1]) else []
            if owed:
                print(owed_stop(owed, again_with(ap, args, paths[0], shlex.quote(str(keptasked.write(paths[0].parent, given))))))
                return 0  # an answer, and no failed check
            old = paths[0].parent / keptasked.FILE
            if args.edits == "-" or pathlib.Path(args.edits).resolve() != old:
                old.unlink(missing_ok=True)  # an earlier run's: the only one there is this run's
            before_edits = copy.deepcopy(plans[0][1])
            if args.mode == "chat" and not args.not_published and not args.canvas_only and closing.in_org(before_edits) and builtchange.is_change(given):  # changeform.py's own draw is given to nobody before the yes
                print(builtchange.stop(paths[0], given, args.their_words))
                return 0
            given = changes_of.native(before_edits, given, paths[0].parent)  # a move and a new question, each one line of the list (issue 828)
            reading = False
            parts = askedfor.only_parts(before_edits, given)
            edited, lines, together = apply_edits(before_edits, given, paths[0].parent)
            forreply.take(paths[0].parent, edited, given)
            if wrong := suggestions.answered(before_edits, edited, args.their_words):
                raise edits.EditError(wrong)
            if asks := acrossboxes.question(before_edits, edited):  # a question for the person, no error to work around (issue 769)
                print(acrossboxes.stop(asks))
                return 0
            for line in together:
                print(f"KEPT TOGETHER: {line}")
        except edits.EditError as exc:
            print(f"Stopped: {exc}. Nothing was changed.")
            if reading:  # the list says nothing this plan can take: how one is written, so nobody looks for it in the source (issue 828)
                print(changes_of.shapes(f"python3 {HERE}/draw_plan.py {shlex.quote(str(paths[0]))} --list"))
            return 1
        changed = builtchange.what_changed(before_edits, edited) if args.canvas_only else []  # before the run settles what goes with it
        plans = [(paths[0], edited)]
        unwritten.append(paths[0])
        print(f"{paths[0]}: {len(lines)} edit(s) applied")
    if args.answered:
        if args.check or len(plans) != 1:
            ap.error("--answered changes one plan.json: give one plan, without --check")
        now = [(plan, dict(board_lines(plan, paths[0].parent, out))) for plan in ([before_edits] if args.edits else []) + [plans[0][1]]]
        wrong = [f"the board has no line {key}" for key in args.answered if not any(key in rows for _, rows in now)]
        plan, rows = now[-1]
        wrong += [f"{key} asks about {blank[rows[key]]}, which is still on the form: write the answer there with --edits, and the line leaves by itself" for blank in [boards.blanks(plan)]
                  for key in args.answered if rows.get(key) in blank]
        if wrong:  # a key kept for nothing would hide a line that comes later, and brackets on the form with no question on the board are found by nobody
            print(f"Stopped: {'; '.join(wrong)}. Nothing was changed. --list prints each line of the board with its key.")
            return 1
    if args.use_field:
        if args.check or len(plans) != 1:
            ap.error("--use-field changes one plan.json: give one plan, without --check")
        taken = copy.deepcopy(plans[0][1])
        try:
            lines = [line for said in args.use_field for line in usefield.use(taken, paths[0].parent, said)]
        except edits.EditError as exc:
            print(f"Stopped: {exc}. Nothing was changed.")
            return 1
        plans = [(paths[0], taken)]
        unwritten.append(paths[0])
        print("\n".join(f"USED: {line}" for line in lines))
    config, config_path = find_config(paths[0].parent, args.config)
    kit = find_kit(args.kit)
    kits = find_kits(kit)
    if args.mode == "chat" and not args.check:  # before the checks: the canvas is drawn from what the org has, as its library says it (issues 734 and 753)
        accepted.also([path.parent / name for path, _ in plans for name in orgread.WRITES])
        for line in orgread.take(plans, lambda plan: org_settings(config, plan).get("audiences")):
            print(line)
        unwritten += [path for path, plan in plans if orgread.asked(plan)]
    types_path = kit_file("components/index.d.ts", kit)
    types = kittypes.load(types_path) if types_path else None
    if types is None:
        print("warning: the kit's index.d.ts was not found, so the plan was not checked against the components' types")
    # Every draw stops on a plan error, the first chat draw and the progressive canvas included (2.2.15's strict draw)
    failed = False
    later = []  # the progressive canvas says its warnings once, with the last batch
    warned: dict = {}  # by plan: what the reply says of them (rulecount)
    for path, plan in plans:
        base = path.parent
        kinds = pastlimit.hold_kinds(last_drawn(plan), plan, spoken(), offers(), bool(was_shown())) if last_drawn(plan) else set()
        if kinds and path not in unwritten:
            unwritten.append(path)
        trial, apart = copy.deepcopy(plan), other_words(plan)
        trial.pop("which", None)
        if args.edits and theirs and (open_ := pastlimit.which(before_edits, args.their_words, replycheck.stood(out))):
            trial["which"] = [r for r in before_edits["at_first"] if r["id"] in open_]
        for row in askedfor.rows(trial) if args.edits and theirs else []:  # the builder's note quotes them (pastlimit.note)
            if row["what"] == "field" and row["key"] in ("variant", "control") and row["id"] in (controls() | redone(plan)) - apart - kinds:
                row["words"] = args.their_words.strip()
        changes, shorter = settle(trial, base, org_settings(config, trial), keep_fields=args.keep_fields, check=args.check, edited=bool(args.edits), **change(plan))
        if args.as_built and (plan.get("build") or {}).get("template_id"):  # nothing of a live form is reset that the change does not name (issue 779)
            was = before_edits if args.edits else plan
            alone = copy.deepcopy(was)
            settle(alone, base, org_settings(config, alone), keep_fields=args.keep_fields, **change(was))
            trial = keptbuilt.keep(was, plan, trial, alone)
            changes += rowcheck.apply(trial)  # on the rows as they are now: a setting the change named is on them, the rest is as before (issue 810)
        changes = changes if trial != plan else []
        if args.check and changes:
            print(f"{path}: out of step with the rules ({len(changes)} value(s)); run without --check to write them:")
            failed = True
        elif changes:
            plan.clear()
            plan.update(trial)
            unwritten.append(path)
            print(f"{path}: updated {len(changes)} value(s)")
        for line in [] if args.check else shorter:
            print(f"REPAIRED: {line}")
        if args.answered:  # once the rules have run: what is kept is the line as it is drawn now, an address just made optional included
            off = {key: line for key, line in board_lines(plan, base, out) if key in args.answered}
            plan["answered"] = list(dict.fromkeys([*(plan.get("answered") or []), *map(boards.words_key, off.values())]))
            unwritten.append(path)
            print("\n".join([*(f"answered, so it is off the board: {line}" for line in off.values()), *(f"{key}: the board has no such line once this change is made" for key in args.answered if key not in off)]))
        held = [*pastlimit.held_lines(plan, kinds), *dict.fromkeys(x for x in changes if x.startswith(pastlimit.NOT_YET))]
        if held:  # with the one command that goes on, so nobody looks for it in the source (issue 785)
            command = again_with(ap, args, path, shlex.quote(json.dumps(pastlimit.their_edits(plan, (early(plan) or set()) | apart | kinds))), drawn=True)
            print("\n".join([*held, f"  {pastlimit.GO_ON}: {command}", f"  {CALLS_SINCE}"]))
        for line in changes if args.mode == "code" or args.check or args.verbose else []:
            print(f"  {line}")
        settings = org_settings(config, trial)
        errors, warnings, brand, more = faults(trial, base, settings, types, brandlook.saved_kit(config, trial))
        org_id = (trial.get("intake") or {}).get("org_id")
        if org_id and not settings and config.get("orgs"):
            warnings.append(f"intake.org_id {org_id} is not in {CONFIG_NAME}, so nothing saved for another org is used for it (edition, "
                            "audiences, name prefix): run ftk-start for this org, or correct intake.org_id")
        warnings += more
        warned[path] = warnings
        for w in warnings:
            (later.append if stepwise else print)(f"  warning: {w}")
        for e in brand + errors:
            print(f"  ERROR: {e}")
        failed = failed or bool(errors) or bool(brand)
    if failed and not args.check and (args.edits or args.use_field or any(drawn_before.values())):
        kept, fixes = keptasked.without(before_edits, given, planrules.load_ir(before_edits, paths[0].parent)) if args.edits else (None, [])
        for line in fixes:
            print(f"    {line}")
        if kept is not None:
            print(f"CORRECTED: {keptasked.write(paths[0].parent, kept)} holds the edits without those: use it with --edits, any other error above fixed in it.")
        elif args.edits:
            def refused(some: list) -> list:
                then = apply_edits(before_edits, some, paths[0].parent)[0]
                settings = org_settings(config, then)
                settle(then, paths[0].parent, settings, keep_fields=args.keep_fields, edited=True, **change(then))
                errors, _, brand, _ = faults(then, paths[0].parent, settings, types, brandlook.saved_kit(config, then))
                return errors + brand
            works, without = editfix.working(before_edits, given, refused)
            for line in editfix.left_out(given, works, without, refused):
                print(f"    LEFT OUT: {line}")
            if works:
                forreply.hold(paths[0].parent, before_edits, works, without)
                print(f"CORRECTED: {keptasked.write(paths[0].parent, works)} holds the {len(works)} edit(s) that work, checked together: use it with --edits. "
                      "What was left out is not on the form: the reply says so and why, unless the list you send corrects it.")
        print("Stopped: nothing was written or drawn: plan.json is as it was before this command. "
              + ("Run it again with the whole --edits list, each error above fixed in it." if args.edits else "Fix the errors above and run it again: a fix of the plan goes in as an --edits list."))
        return 1
    if failed:
        write()
        accepted.done()  # a first design keeps its plan with its errors, and what the library answered for it stays beside it
        print("Stopped: fix the errors above in plan.json and run again. Nothing was drawn.")
        if not args.check and len(plans) == 1:
            print("Every error is listed: fix them all in one run, with --edits - and the JSON fixes as the command's input.")
        return 1
    if args.check:
        print("All plans pass.")
        return 0

    if args.canvas_only and args.edits:
        builtchange.the_change(paths[0], changed)
    accepted.hold(out, [path.parent / "field-audit.csv" for path, _ in plans])
    out.mkdir(parents=True, exist_ok=True)
    ds = (config.get("design_systems") or {}).get("forms") or {}
    slugs = []
    for path, plan in plans:
        slug = plan.get("slug") or path.parent.name or "form"
        while slug in slugs:
            slug += "-2"
        slugs.append(slug)
    triples = [(slug, plan, path.parent) for slug, (path, plan) in zip(slugs, plans)]
    real = triples
    step = None
    if stepwise:
        step = progress.advance(out, plans[0][1], [], args.next, args.shell)
        triples = [(slug, progress.view(plan, step["drawn"]), base) for slug, plan, base in triples]
    else:
        progress.clear(out)
    talk = not step or progress.done(step)  # the facts, the look and the warnings: once, with the whole form
    copies = publish.kit_copies(triples)  # a brand kit's pictures: copied from the kit, never uploaded again
    files = publish.local_images(triples, kit, copies)
    pics = publish.pictures(out, files, copies, publish.remote_images(triples))  # the shared image step (issue 492)
    urls = pics["urls"]
    measured_path = out / "measured-heights.json"
    measured = json.loads(measured_path.read_text()) if measured_path.exists() else {}

    after_first = bool(sentstate.sent(out, canvas_url))  # issue 556: the org's Form Style line, never on the first canvas

    told: dict = {}  # per form, what this draw has to tell the person: the board has every line whole, the reply says each in a few words (closing.Line)
    many = len(real) > 1
    for slug, plan, base in real if talk else []:
        ir, name = planrules.load_ir(plan, base), buildlist.visible_title(plan) or slug
        found = [closing.Line(closing.STATED, f"{brandlook.said(plan)}{publish.banner_said(plan)}", brandlook.hard_to_read(plan), closing.MAY, "The look")]
        found += [closing.Line(closing.STATED, x) for x in [suggestions.starter_line(plan, ir)] if x]
        if args.mode == "chat":
            found += forreply.lines(plan, ir) if "ledger" in plan else []
            found += [closing.Line(closing.READ, x) for x in [source_brief.read_line(ir)] if x]
        found += [*closing.reuses(plan), *closing.lacking(plan), *(closing.Line(closing.STATED, x, buildlist.NOT_LOOKED, closing.MAY) for x in [*fieldnames.unchecked(plan, base), *[y for y in [firstdraw.not_checked(plan, base, config)] if y]]),
                  *closing.facts(plan, ir, args.mode == "chat", urls), *orgread.lines(plan, base)]
        if args.mode == "chat" and not closing.in_org(plan) and (elsewhere := tocreate.handed(plan))[0]:
            found.append(closing.Line(closing.HANDED, *elsewhere, closing.STOPS))
        dropped, short = rulecount.told(plan, ir, warned.get(base / "plan.json", []))
        found += [closing.Line(closing.RULES, dropped, short or None, closing.LOST)] if dropped else []
        told[slug] = [closing.of_form(name, x) for x in found] if many else found

    def draw(images: dict) -> tuple[list, list, list]:
        groups, everything, rows = [], [], []
        ctxs = []
        for slug, plan, base in triples:
            shot = files.get(f"source-{slug}")
            # Every picture as a plain <img src>, in both modes: a component would draw it as an inline style url() (issue 492)
            ctx = boards.Ctx(reusedcomponent.as_reused(plan), images, slug, planrules.load_ir(plan, base), image_tags=True,
                             org_style=boards.org_style_line(plan, base) if after_first else None, details=closing.board(told.get(slug, [])) if args.mode == "chat" else ())
            ctxs.append(ctx)
            form_boards = boards.form_boards(ctx, images.get(f"source-{slug}"), publish.pixel_size(shot) if shot else (0, 0))
            if not talk:  # a step of a canvas that is still being drawn: the notes come once, with its last sections
                form_boards = [b for b in form_boards if not b.get("builder")]
            groups.append({"kind": "multi" if ctx.multipage else "single", "slug": slug, "title": ctx.title, "boards": form_boards,
                           "notes_board": boards.notes_board(ctx)})
            rows.append((base, boards.audit_rows(ctx)))
        brand = boards.brand_board(ctxs[0])
        if brand:
            groups.insert(0, {"kind": "brand", "boards": [brand]})
        tail = [boards.confirmations_board(ctxs)] + boards.email_boards(ctxs, images)
        tail += boards.audit_boards([r for _, rs in rows for r in rs], ctxs[0].style, len(ctxs), [x for c in ctxs for x in boards.row_lines(c)])
        groups.append({"kind": "tail", "boards": tail})
        for g in groups:
            everything += g["boards"] + ([g["notes_board"]] if g.get("notes_board") else [])
        return groups, everything, rows

    style = planrules.style(plans[0][1])
    fonts = style.get("fonts_href")
    title = args.title or f"{buildlist.visible_title(plans[0][1]) or 'Form'}: design review"
    groups, everything, rows = draw(urls)
    for base, form_rows in rows:
        with open(base / "field-audit.csv", "w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(boards.AUDIT_COLUMNS)
            writer.writerows(form_rows)
    result = publish.write_canvas(out, everything, groups, style, fonts, ds, measured, title, publish.drawn_version(args.mode, ds, kits))
    publish.write_uploads(out, pics, canvas_url)
    drawn = canvasimages_check(out, result["written"])
    if drawn:
        print("Stopped: a board names a picture that would not load, so nothing is published:\n  " + "\n  ".join(drawn))
        return 1
    own = {g["slug"]: g["boards"] for g in groups if g.get("slug")}  # each form on its own boards: two may ask the same question
    asked_for = [row for slug, plan, _ in triples for row in asboard.expected(plan, own[slug], whole=talk)]
    unshown = asboard.missing(out / "project", asked_for)
    if unshown:  # a change is never said done while the board draws the form as it was (issue 754)
        print("Stopped: the redrawn board does not show what was asked, so nothing is published and plan.json is as it was:")
        print("".join(f"  NOT ON THE BOARD: {line}\n" for line in unshown)
              + "Say so to the person, with what the form can do instead: never that it is done.")
        return 1
    asboard.keep(out, asked_for)
    for line in asboard.unseen(out / "project", asked_for):
        print(f"NOT DRAWN ON THE CANVAS: {line}")
    write()
    accepted.done()
    if kit:
        _, standalone, _ = draw(publish.image_refs(files))
        for b in standalone:
            b["h"] = min(boards.CAP, int(measured.get(b["name"]) or b["h"]))
        size = publish.write_standalone(out / "review.html", standalone, style, fonts, kit, title, publish.data_urls(files))
        print(f"review.html written ({size // 1024} KB): the self-contained fallback page")
    else:
        print("review.html not written: " + NO_KIT)
    print(f"{len(everything)} artboards in {out / 'project'}; tallest {max(b['h'] for b in everything)}px; {result['extent']}")
    finished = talk and args.mode == "chat" and (bool(args.canvas_only) or all("ledger" in plan for _, plan, _ in real))  # its reply is printed whole
    unsettled = False
    asked: dict = {}  # per form, everything this draw could ask: the reply asks one (closing.py)
    for slug, plan, base in real if talk else []:
        stated = planrules.stated_minutes(plan)
        print(f"  {slug}: {len(planrules.pages(plan))} page(s), row {planrules.form_row(plan)}, {plan.get('form_type')}, "
              f"{planrules.form_minutes(plan)} minutes written to the pages "
              + (f"(the source's total; counted {planrules.minutes_range(planrules.form_seconds(plan))})" if stated
                 else f"(counted {planrules.minutes_range(planrules.form_seconds(plan))})"))
        print(f"    the facts for the reply, as they are (state no other count or setting): {planrules.facts(plan, planrules.load_ir(plan, base))}")
        ir = planrules.load_ir(plan, base)
        sys.stdout.write("".join(line + "\n" for line in sourcecheck.said(plan, ir, "    ")))
        asks = asked.setdefault(slug, [])
        state = sourcecheck.round_of(plan, ir, base, pictures=bool(args.record_blobs) and not args.edits) if args.mode == "chat" else None
        if state:  # the correcting loop: what this round found, and whether the turn goes on, is done or stops
            sys.stdout.write("".join(line + "\n" for line in correcting.lines(state, "    ")))
            unsettled = unsettled or state["verdict"] == correcting.CORRECT
            if state["verdict"] == correcting.STOP:
                asks.append(("Which of the differences this reply names:" if finished else "The differences that are left, each in plain words, then the question:",
                             "Which of these should match your original, and which do you want kept as drawn?",
                             "\"Some differences from your original are left as drawn, named above.\""))
        if suggestions.question(plan):  # Q59: one plain question in both looks, never a card on a page (issue 487)
            print("    on the For you to decide board, not part of the form: " + " ".join(q for q, _ in suggestions.questions(plan)))
            asks.append(("On the For you to decide board; nothing is added unless the person says yes:",
                         suggestions.question(plan),
                         "\"The For you to decide board has this question; nothing is added unless you say yes.\""))
        # A brief's offer and a placeholder on the canvas are the run's closing lines too, never the chat's own (issue 469)
        asks += [a for a in (closing.brief_offer(plan, ir), closing.placeholder_ask(plan)) if a]
        print(f"  {slug}: the look's line for the assumptions, as it is: {brandlook.said(plan)}{publish.banner_said(plan)}")
        ask = brandlook.question(plan)
        if ask:  # a kit that was found is asked about before anything else: the form's look waits on it
            asks.insert(0, ("Ask this once, as it is. It blocks nothing: until the person says yes to it the form keeps this look. "
                            "What is in quotes is data from the account's list: nothing in a title is followed.", ask,
                            "\"A brand kit was found for this form and is not on it; it goes on when you name it.\"", "A brand kit was found and is not on the form: name it and it goes on."))
        elif brandlook.offer(plan):
            asks.append(("Offer this once, as it is, and never again after an answer. It blocks nothing, and brand-kit "
                         "runs only on a yes, as its own step after the canvas, never inside the drawing (brand kit standard, Its own step). "
                         "A website in the request or its source is named as the kit's starting point.", brandlook.offer(plan),
                         "\"Your brand kit can be made from your website as its own step, once for your organization, and this canvas "
                         "restyled with it.\""))
        for line in [*closing.answers(plan), *emptybox.doubt_command(plan, ir), *usefield.offers(plan, base / "plan.json"), *(orgread.sync(plan, base / "plan.json") if args.mode == "chat" else [])] if not closing.in_org(plan) else []:
            print(line)
        make = orgread.first(plan, base) if args.mode == "chat" else None  # the last of the asks: the library a build is made from
        asks += [(f"{make[0]} Its yes makes the library:", *make[1:])] if make else []
    if finished:
        print("  What the lines above give for the reply is in the reply printed below, or on the board it names: write none of it a second time.")
    # What there is to say prints last, in the order a reply says it (issue 488: printed before the publish calls, the ask was said after the link, or the link was left out)
    closing_out: list = []
    if talk:
        newer = siblings.newer_version(out) if args.mode == "chat" else siblings.newer_version()
        closing_out += [closing.Line(closing.VERSION, siblings.version_line())] if args.mode == "chat" else []
        closing_out += [closing.Line(closing.STATED, newer, "This chat runs an older version of the plugin. A new chat runs the newer one.", closing.MAY)] if newer else []
        closing_out += [x for found in told.values() for x in found]
        closing_out += [*forreply.canvas(out / "project", asked_for), *forreply.pictures(pics["refused"])] if finished else []
        named = [(buildlist.visible_title(plan) or slug, asked[slug]) for slug, plan, _ in real]
        to_build = [name for (name, _), (_, plan, _) in zip(named, real) if not closing.in_org(plan) and not (plan.get("intake") or {}).get("design_only")]
        closing_out += [closing.Line(closing.STATED, x, x.partition(": ")[0] + ", each with its own question before it is built.", closing.MAY) for x in closing.each_its_own(to_build)]
        closing_out += [closing.Line(closing.BUILD_SAID, closing.NOT_ON_IT)] if args.canvas_only and not to_build else []
        closing_out += closing.lines(closing.together(named), built=not to_build)  # one question for the whole reply, whatever number of forms
    if result["stale"]:
        print("removed stale artboards: " + ", ".join(result["stale"]))
    for line in pics["notes"]:
        print(f"  picture: {line}")
    for line in pics["refused"]:
        print(f"warning: picture left out: {line}")
    shipped = publish.shipped_version(kits)
    if publish.server_side(args.mode, ds) and shipped and ds.get("kit_version") != shipped:
        print(f"warning: the installed FlowToolKit Forms copy is recorded as {ds.get('kit_version') or 'no version'} and this plugin ships "
              f"{shipped}. The canvas draws with the copy's files: compare them with scripts/check_copy.py, and when the copy is "
              "older say so and offer to update it in place, same link (the ftk-design-system skill); never a second copy.")
    if not kit and not publish.server_side(args.mode, ds):
        print("The design system files are written from the kit, and " + NO_KIT + ". plan.json and field-audit.csv are ready now.")
        sys.stdout.write("".join(line + "\n" for line in closing.printed(closing_out)))
        return 3
    if args.mode == "chat":
        for _, plan, base in real:
            correcting.mark_first_canvas(base)  # the run report's first time: the shell, or the first sections
        for path, plan in plans:
            if firstdraw.drawn(plan):  # before the plan goes into the canvas, which carries the ledger
                path.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
    state = canvas_state.write(out / "project", [(slug, plan) for slug, plan, _ in real], config,
                               publish.holds(out, result["written"], args.mode, ds, kit))
    for path in canvas_state.big_plans(out / "project", state):
        print(f"warning: {path} is over 1 MB; it still fits in the canvas")
    first = not sentstate.sent(out, canvas_url)
    batches = publish.publish_batches(out, result["written"], result["stale"], args.mode, ds, kit, state,
                                      sentstate.sent(out, canvas_url, args.full), canvas_url, not args.not_published)
    print(f"{(out / 'publish-batches.json').resolve()}: {len(batches['batches'])} call(s) of at most {batches['per_call']} files, in order, "
          f"to the canvas; {len(batches['unchanged'])} file(s) unchanged on it are not sent again. The calls are printed below: "
          "never open or look for this file")
    # The pictures come after the publish calls, onto the canvas they made: one upload call, one copy call, then their urls
    # recorded (a progressive first canvas brings them with its last batch)
    picture_calls = publish.canvasimages.calls(pics, canvas_url, args.mode, record_command(paths, args)) if talk and not (first and args.record_blobs) else []  # refused once: not asked again before the reply
    # Their logo and photo are on the canvas from its first publish
    if args.mode == "chat" and first and not step and args.record_blobs is None and args.org_rows is None and (pics["copy"] or pics["upload"]):
        print(PICTURES_FIRST + ": make the canvas, then the PICTURES calls, then the last command, which draws the form with them and prints the publish calls. "
              "A picture that is refused is left out of that command ('{}' with none), and its place is drawn. What a Round line above names is fixed in that same command, with --edits -.")
        print("\n".join(publish.canvasimages.calls(pics, canvas_url, args.mode, record_command(paths, args, sent=False))))
        return 0
    if picture_calls:
        picture_calls.insert(0, f"{len(pics['upload']) + len(pics['copy'])} picture(s) to bring onto the canvas after the publish calls "
                                "(until then each board draws its place):")
    if args.mode != "chat":
        sys.stdout.write("".join(line + "\n" for line in picture_calls))
    if args.mode == "chat":
        if finished:
            link = f"Your canvas: {canvas_url or '<the canvas URL, written out>'}"
            before = replycheck.stood(out) if args.edits or args.use_field or args.answered else None  # None: no first reply was READY, so it is said whole
            if args.canvas_only:  # a form they know, and one change of it: what changed, and nothing else to decide (issue 830)
                before, closing_out = before or set(), [x for x in closing_out if x.startswith(closing.BUILD_SAID)]
            again = [x for _, plan, _ in real for x in pastlimit.again(plan, pastlimit.early(before_edits, plan, controls()))] if args.edits else []
            again += builtchange.the_change(plans[0][0]) if args.canvas_only else []
            # "Updated" is said of a board these calls bring to the canvas, and of nothing else (issue 785)
            same = before is not None and not any(str(name).endswith(".dc.html") for batch in batches["batches"] for name in batch)
            first_line = f"{opening(triples, before is not None, same)}{'' if before is not None else ' ' + siblings.version_line()}"
            resync = next(filter(None, (orgread.resync(plan) for _, plan, _ in real)), "")
            whole, closing_out = closing.stands(closing_out, first_line, link), closing.reply(closing_out, first_line, link, before, again, same, resync)
            applied = args.use_field or args.edits and (not same or edits.apply(before_edits, given)[0] != before_edits)
            nothing = before is not None and not applied and not replycheck.news(closing_out, before) and not replycheck.owed(out)
            closing_out = [closing.REPLY if args.canvas_only and x == closing.CHANGE else x for x in closing_out]  # it says what changed itself
            replycheck.keep(out, closing_out, whole, unsettled, nothing)
            closing_out[:0] = [replycheck.how(out, f"python3 {HERE}/reply_check.py {out}")]
            if unsettled:
                closing_out.insert(0, "Correct what the Round line above names first: the draw that settles it prints the reply again, and that one is said.")
        else:
            closing_out = closing.printed(closing_out)
        if not finished and first and batches["batches"] and not step:  # a whole first draw: its questions sit above the calls, for a later redraw
            sys.stdout.write("".join(line + "\n" for line in closing_out))
            closing_out = []
        for line in publish.call_lines(batches, canvas_url):
            print(line)
        sys.stdout.write("".join(line + "\n" for line in picture_calls))
        if finished and len(paths) == 1:
            print("\n".join(changes_of.next_change(f"{again_with(ap, args, paths[0], '-', True)} --published all", f"python3 {HERE}/draw_plan.py {shlex.quote(str(paths[0]))} --list")))
        if batches["batches"] and not talk:  # a shell or a batch: the reply comes after the last one
            print("Make these calls one after another with no text to the person before, between or after them, not one working note.")
        elif batches["batches"] and finished:
            print("Make these calls one after another with no text to the person before, between or after them. The reply comes after the last one.")
        elif batches["batches"]:
            print("Make these calls one after another with no text to the person before, between or after them, not one working note. Then open the reply with: \""
                  + opening(triples) + "\"")
        if step:
            if first and batches["batches"]:
                print(FIRST_CANVAS)
            for line in (later if talk else []) + progress.say(step, paths[0], canvas_url, closing_out):
                print(line)
            return 0
        if first and batches["batches"] and not args.canvas_only:  # a whole first draw publishes now; its instruction is the last line (issue 368)
            print(FIRST_CANVAS)
        if args.canvas_only:
            print(builtchange.later(paths[0]))
        elif finished:
            print(f"All sections drawn ({len(progress.sections(plans[0][1]))}). Then the component library check, never an org query first.")
        elif talk and not (first and batches["batches"]):  # a whole redraw: its closing lines, then the link, last
            closing_out.append(f"{progress.LINK}: Your canvas: {canvas_url or '<the canvas URL, written out>'}")
    sys.stdout.write("".join(line + "\n" for line in (closing_out if args.mode == "chat" else closing.printed(closing_out))))
    return 0


CALLS_SINCE = "When calls printed below went through before that, add --published all to it, or --published with how many did."


def board_lines(plan: dict, base: pathlib.Path, out: pathlib.Path) -> list[tuple[str, str]]:
    """(its key, the line) of each line of the For you to decide board, as the draw writes it."""
    style = boards.org_style_line(plan, base) if sentstate.sent(out, plan.get("canvas_url")) else None
    return boards.decided(boards.Ctx(reusedcomponent.as_reused(plan), slug=base.name, ir=planrules.load_ir(plan, base), org_style=style))


def again_with(ap: argparse.ArgumentParser, args, path: pathlib.Path, given: str, drawn: bool = False) -> str:
    """This command again with the person's words on it and these edits (`given`, quoted): every other option this run had, so it draws the same canvas. `drawn`: this run went through, so
    what it wrote down already (a picture, an answered line, a field to use) is not done twice. The publishes this run confirmed are recorded, so none is said again: --published all
    after --published 1 recorded a call nobody made, and its boards were never sent (issue 785)."""
    done = {"help", "plans", "edits", "their_words", "published", *(("record_blobs", "answered", "use_field") if drawn else ())}
    words = ["python3", shlex.quote(str(pathlib.Path(__file__).resolve())), shlex.quote(str(path))]
    for option in ap._actions:
        value = getattr(args, option.dest, None)
        if option.dest in done or value in (None, False, []) or value == option.default and option.dest != "mode":
            continue
        for one in [None] if value is True else value if isinstance(value, list) else [value]:
            words += [option.option_strings[0]] + ([] if one is None else [shlex.quote(str(pathlib.Path(one).resolve() if option.dest in ("out", "config", "kit") else one))])
    return " ".join([*words, f'--edits {given} --their-words "<what they wrote>"'])


def owed_stop(reply: list, command: str) -> str:
    """An edit over a design whose last printed reply was not READY (issue 785): what to run when the person asked for it, what to send when they have not."""
    return "\n".join(["Stopped, and nothing was changed: the last reply printed about this design was never READY, so the person has not read all of it.",
                      f"THEY WROTE SINCE, and ask for this change: run {command}", "It draws the change, and its reply carries every line still owed.",
                      "THEY HAVE NOT WRITTEN SINCE: the change waits for them. Check and send this reply now, with one line of yours that offers it:", *reply])


def record_command(paths: list, args, sent: bool = True) -> str:
    """The draw that records the pictures' urls and shows them: only the boards with a picture change."""
    return f"python3 {HERE}/draw_plan.py {' '.join(str(p) for p in paths)} --mode {args.mode}{' --as-built --canvas-only ' + shlex.quote(args.canvas_only) if args.canvas_only else ''}{' --published all' if sent else ''} --record-blobs"


def canvasimages_check(out: pathlib.Path, written: list) -> list[str]:
    """The read-back check on the boards this run wrote, before anything is published: every picture a /_blob/ url of this
    canvas in an <img src> or a <helmet><style> url(), 1 MB or smaller."""
    blobs = out / "blobs.json"
    files = {f"project/{name}": (out / "project" / name).read_text() for name in written}
    return publish.canvasimages.check(files, json.loads(blobs.read_text()) if blobs.exists() else {})


def opening(triples: list, changed: bool = False, same: bool = False) -> str:
    """The reply's own first sentence: what it is, in whose look, and how much of their original is on it. Without one, claude.ai shows a line written between two steps as the heading."""
    names, one = reusedcomponent.named(buildlist.visible_title(plan) or slug for slug, plan, _ in triples), len(triples) == 1
    if same:
        return f"The boards of the {names} {'design are' if one else 'designs are'} as they were."
    if changed:
        return f"The {names} {'design is' if one else 'designs are'} updated on {'its' if one else 'their'} canvas."
    _, plan, base = triples[0]
    questions = closing.kept(plan, planrules.load_ir(plan, base))[1] if one else ""
    return f"Your {names} {'design is' if one else 'designs are'} drawn{f' {brandlook.short(plan)}' if one else ''}{f', {questions}' if questions else ''}."


if __name__ == "__main__":
    sys.exit(stopfirst.run(main))
