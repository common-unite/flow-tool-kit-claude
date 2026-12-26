"""The reply's one closing ask (issue 452). A first canvas used to end on two: the brand kit's offer and the
build step, or a fillable PDF's "is that right?" beside the look question. A draw gathers everything it could ask, in
order of what the person must decide first, and prints one as the reply's ask; each of the others is one statement the
person can take up, never a second question.

Every ask a reply makes is one this module prints (issue 469: a brief's "Tell me which of those to add" and the brand
kit's question closed one reply, and a "[program contact]" on the Confirmation board was never asked). A statement asks
nothing: no question mark and no "tell me" or "say so" (pinned by tests/skills/form-design/test_retest_469.py). The
build line (BUILD) is one of the draw's statements too, printed until the form is in an org, so the chat never words
the build step itself (issue 528).

Python 3 standard library only.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import shlex

from . import built, conditions, steptables  # the shared lib is on the path through built
import buildlist  # noqa: E402  what the build creates, the builder's own list
import chatcreates  # noqa: E402  what a chat can add to a list
import partwords  # noqa: E402  a flow is a file somebody deploys, and what the form does without it
import paymentstep  # noqa: E402  a payment that waits for the flow with its amount
import plainyes  # noqa: E402  the one word that writes, said with the question
import whatiswritten  # noqa: E402  the id of the question that is asked
import placeholders as held  # noqa: E402  the words still in brackets
import reusedcomponent  # noqa: E402  a component as the person knows it, and how well it matches

LISTED = buildlist.LISTED

# Issue 472: this line said "at its end" while the draw's last line says the reply ends with the canvas link, and a brief's
# reply (the most closing lines) ended on the ask with no link: the ask is the last thing before the link, never after it
ONE = "The reply's one ask, as it is, last before the canvas link that ends the reply (ask nothing else in this reply; the next step is a statement, never a second question)"
STATED = "Not asked in this reply, which has its one ask: say it as one statement, as it is"
# Issue 528: the build step was the chat's own line, and every 2.2.53 brief reply worded it as a second ask ("Tell me which
# org it goes in"). The draw prints it, said as printed; which org is asked only when the build starts (asking.md)
BUILD = "Nothing is in Salesforce yet; the build starts only after your yes."  # which org is in the list, never asked of them again (issue 734)
BUILD_SAID = "The build line, said once as printed, a statement before the one ask, never a question about the org"
# A placeholder the starter writes into the form's own words ("[program contact]", "[two business days]")
PLACEHOLDER = held.PLACEHOLDER  # one rule with the build, whose question names each one left (issue 740)
REUSED = "Each reuse and how well it matches, said in this reply as printed, a statement"
CHOICES = "Choices a field does not have, said in this reply as printed, a statement. Never another choice in its place: that changes what an answer means"
KEPT = "How the original's questions add up, said in this reply as printed, a statement: the only count of them to say"
PAYMENT = "The payment that waits for its amount, said in this reply as printed, a statement"
FLOWS = ("Each flow this design needs, said in this reply as printed, a statement: the way without a flow first. Never offer to save a flow in the org or ask a yes for it")
PICTURES = "Each picture that is not on the form yet, said in this reply as printed, a statement"
ORG = "What the org has, by its component library, and what it means for this form, said in this reply as printed, a statement"
RULES = "The rules the original has and this design does not, said in this reply as printed, a statement"
OPEN_RULE = "A question the original shows on a rule nobody could write yet, said in this reply as printed, a statement"
SECOND = "Whose answers the form's one second Contact holds, said in this reply as printed, a statement"
TABLE = "A limit in the original's own table to check, said in this reply as printed and never worked out again, a statement"
# Words before a clickable question card fold away with the steps, so a reply that ended in one showed nobody its version (issue 712)
IN_VIEW = "unless an earlier reply said it and asked its question in plain text: words before a question card fold away, so after a card it is said here"
VERSION = f"The reply's second line, right under the opening, {IN_VIEW}"
READ = f"Then the read's own line, {IN_VIEW}"
CREATES = "What the build creates, said in this reply as printed, a statement. The build compares its own list with this one, and asks again only for what is not here"
ORG_READ = "Once your org's component library is made, a field there with these exact choices is used if there is one."
PAST = ("What this design has, or could have, past what the design system recommends, said in this reply as printed, a statement. It is this question's alone: never offer another "
        "question the same, whatever is left as it was")
FOR_REPLY = "What this run found that the person should know, said in this reply as printed, a statement"
HANDED = "What Claude Code makes from this canvas, said in this reply as printed, a statement: a chat cannot put it in the org"
FOR_THEM = re.compile(r"\b(?:say|ask|tell)(?: so| it| them)? (?:with the draft|once)\b", re.I)  # a script's mark on a line for the person
SKILL = pathlib.Path(__file__).resolve().parents[2]
ON_THE_BOARD = {held.WHERE[k] for k in ("Confirmation_Page_Message__c", "Offline_Message__c")}  # the template's words the Confirmation board draws


def org_name(plan: dict) -> str:
    """The org a yes would build in, as Salesforce names it, "" when it is not known; firstdraw.target says
    which of its environments, for the reply alone."""
    return str(((plan.get("intake") or {}).get("build_in") or {}).get("name") or "")


def creates(plan: dict, chat: bool = True) -> str:
    """Everything the build puts in the org, from the builder's own list (shared/lib/buildlist.py): a permission set was first named
    after the yes, so a second yes was asked (issue 717)."""
    pages = plan.get("pages") or []
    sections = sum(len(p.get("sections") or []) for p in pages)
    count = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    form = str((plan.get("template") or {}).get("Name") or "").strip()
    made = f"The build creates the form template{' ' + form if form else ''} with its {count(len(pages), 'page')} and {count(sections, 'section')}"
    made += f", and a header that shows {title}" if (title := buildlist.own_header(plan)) else ""
    more = buildlist.creates(plan, SKILL, chat)
    active = "" if (plan.get("template") or {}).get("IsActive__c") is False else " The form is saved active, so that you can open and try it, and it goes on no page and in no email."
    return (made + (buildlist.said(more) + buildlist.access(more) if more else ". The build lists the new fields it needs before it asks.") + buildlist.where(plan)
            + f" Flow Tool Kit adds a Pre-fill Template for it by itself, one Form Submission record.{active}")


def follows(plan: dict) -> str:
    """That the layout follows the org's own design principles, for the line that names its library: a run printed it for the chat, and no reply said it (issue 753)."""
    clear = len((plan.get("principles") or {}).get("clear") or {})
    return f", and this form's layout follows the {f'{clear} design principles that are' if clear > 1 else 'one design principle that is'} clear there" if clear else ""


def matched(plan: dict) -> list[str]:
    """The same as a line of its own, while the org's lines, which name the library first, have nothing to say of this form."""
    intake = plan.get("intake") or {}
    title = str((intake.get("library") or {}).get("title") or "").strip()
    return [f"I matched this form against your org's component library, {title}{follows(plan)}."] if title and not intake.get("org_read") else []


def stored(plan: dict) -> list[str]:
    """Each question whose field keeps its choices in other words than the form shows: reports and rules read what is stored (issue 753)."""
    out = []
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for f in section.get("fields") or []:
                name = str(f.get("field") or "").replace("*__", "FlowToolKit__")
                other = [(str(o["label"]), str(o["value"])) for o in conditions.options_of(f) if str(o["label"]) != str(o["value"])]
                if other and name and not f.get("new_field") and f.get("control") in ("Picklist", "MultiPicklist"):
                    whose = "Flow Tool Kit's own" if name.startswith("FlowToolKit__") else "your org's"
                    spoken = re.sub(r"__c$", "", name.removeprefix("FlowToolKit__")).replace("_", " ")
                    out.append(f"\u201c{str(f.get('label') or spoken).strip()}\u201d saves in {whose} {spoken} field, which stores \u201c{other[0][1]}\u201d where the form shows \u201c{other[0][0]}\u201d"
                               + (f", and {len(other) - 1} more choice{'' if len(other) == 2 else 's'} the same way" if len(other) > 1 else "") + ".")
    return out


def _shown(text) -> str:
    """Words as a reader sees them: no markup, no escapes, one space, capitals no difference."""
    return " ".join(html.unescape(re.sub(r"<[^<>]*>", "", str(text))).casefold().split())


def placed(plan: dict, words: str) -> bool:
    """Whether these words stand in any text of the form."""
    def texts(node):
        if isinstance(node, (dict, list)):
            for one in node.values() if isinstance(node, dict) else node:
                yield from texts(one)
        elif isinstance(node, str):
            yield node
    return any(_shown(words) in _shown(t) for k in ("template", "pages", "emails", "components", "payment") for t in texts(plan.get(k)))


def answered(plan: dict, was: dict | None) -> list[str]:
    """A question about words in brackets leaves the board with the edit that takes those words off the form: it was answered (issue 776: the board went on asking for a
    contact the person had given and every text already named). `was`: the design before this edit. Words that were never on it answer nothing, so their question stays."""
    gone = [q for q in plan.get("questions") or [] if was and isinstance(q, dict) and q.get("placeholder") and placed(was, q["placeholder"]) and not placed(plan, q["placeholder"])]
    if gone:
        plan["questions"] = [q for q in plan["questions"] if not any(q is g for g in gone)]
    return [f"answered, so it is off the board: {q.get('ask')}" for q in gone]


THEIRS = '--their-words "<what they wrote>"'


def answers(plan: dict) -> list[str]:
    """How a question that is still on the board is taken off it once the person has answered, by its own words: a place in the list is another question's after the first
    one leaves. One that stands for words on the form leaves by itself when those are written (`answered`), so nothing is said of it."""
    from . import boards  # here: it reads this module
    path = lambda q: f"questions[ask={json.dumps(str(q['ask']), ensure_ascii=False)}]"  # noqa: E731
    lines = [(key, line) for key, line in boards.decided(boards.Ctx(reusedcomponent.as_reused(plan))) if key in ("signature", "address")]
    assumed = [f"ONCE THEY CONFIRM OR CORRECT \"{line[:80].rstrip()}{'...' if len(line) > 80 else ''}\": --answered {key}, alone or beside --edits. It leaves the board for good" for key, line in lines]
    assumed += ["Any other line of that board they have settled: --list prints each with its key, and --answered takes it off"] if assumed else []
    return assumed + [f"ONCE THEY ANSWER \"{str(q['ask']).split('?')[0]}?\": --edits {shlex.quote(json.dumps([{'at': path(q), 'remove': True}]))} with the change that makes, and {THEIRS}"
            for q in plan.get("questions") or [] if isinstance(q, dict) and q.get("ask") and not (q.get("placeholder") and placed(plan, q["placeholder"]))
            and boards.words_key(boards.plain_note(f"Question: {q['ask']}") or "") not in (plan.get("answered") or [])]


def lines(asks: list, indent: str = "    ", built: bool = False, org: str = "", forms: int = 1, build: bool | None = None) -> list[str]:
    """`asks`: (how the ask is introduced, the ask's own words, the same thing as a statement), most pressing first.
    The first is asked; the rest are stated. Printed in the order the reply says them: the statements, then the build
    line while the form is in no org yet (`built` false), then the one ask, last before the canvas link (issue 528)."""
    # build: True when this chat can build it on a yes, so the build question is the ask and every other one is stated (issue 770); False when they want the design alone.
    kept, ends = [a for a in asks if a and a[1]], bool(build and org and not built)
    out = [f"{indent}{STATED}: {statement}" for _, _, statement in kept[not ends:] if statement]
    if not built:
        out.append(f'{indent}{BUILD_SAID}: "{BUILD}"')
    if kept and not ends:
        how, ask, _ = kept[0]
        out.append(f"{indent}{ONE}. {how}\n{indent}" + ask.replace("\n", "\n" + indent))
    elif org and not built and build is not False:  # nothing else to decide and the org is known: its yes is the build's (issue 717)
        left = "The differences that are left, each in plain words, first. " if any(how.startswith("The differences that are left") for how, *_ in kept) else ""
        out.append(f"{indent}{ONE}. {left}{BUILDS}:\n{indent}Shall I build {'it' if forms == 1 else 'them'} in {org}? {plainyes.REPLY}")
    else:
        out.append(f"{indent}This reply asks nothing: it ends on the canvas link and the next step as one statement.")
    return out


BUILDS = "Its yes is the build's"
LABELS = (STATED, BUILD_SAID, REUSED, CHOICES, KEPT, PAYMENT, FLOWS, PICTURES, TABLE, PAST, CREATES, VERSION, READ, ORG, HANDED, RULES, OPEN_RULE, SECOND, FOR_REPLY)
REPLY = "THE REPLY, said as printed. Your assumptions and any difference left go after its look line, one short line each:"
SAID = "What to know before you answer ({n}):"
CHANGE = "THE REPLY TO THIS CHANGE, said as printed, with one line of yours after its opening on what you changed:"
SAME = "THE REPLY TO THIS CHANGE, said as printed. Nothing that is drawn changed, so say of no change that it is on the canvas:"
CHANGED = "New with this change ({n}):"
AGE = ("The library I used is", "Your org's library")  # how the line on the component library starts (orgread.lines)


def reply(lines_out: list, opening: str, look: str, link: str, before: set | None = None, again: list = (), same: bool = False) -> list[str]:
    """The finished reply, from the closing lines a draw gathered (issue 717): what each line says, without the words that tell
    the chat how to say it. The version and the read's line come right under the opening, then the look and the component library with its age and its resync,
    the one ask last before the link. `before`: for a change, every line that stood when a reply was last READY, so what is not among them is all that is said, what was asked
    for past the design system's limits before all else (issue 776: 36 lines came again after a change, and the chat wrote a short reply of its own without the one line that
    mattered). None until a first reply was READY: the whole of it. `again`: the lines of a limit this very edit passed, said and said first either way. `same`: no board changed."""
    head, middle, ask, past = [], [], [], []
    for entry in lines_out:
        text = str(entry).strip()
        if text.startswith(ONE):
            how, _, words = text.partition("\n")
            ask = (["(the differences that are left, each in plain words)"] if "The differences that are left" in how else []) + [
                x.removeprefix("    ") for x in words.splitlines()]
        elif text.startswith("This reply asks nothing"):
            continue
        else:
            label = next((x for x in LABELS if text.startswith(x + ": ")), text.split(": ")[0])  # a label may hold a colon itself
            said = text[len(label) + 2:].strip()
            said = said[1:-1] if said[:1] == '"' and said[-1:] == '"' else said
            (head if label in (VERSION, READ) else middle).append(said)
            past += [said] if label == PAST else []
    middle = list(dict.fromkeys(middle))
    library = [x for x in middle if x.startswith(AGE)]
    middle = [x for x in middle if x not in library]
    if before is not None:
        new = [x for x in dict.fromkeys([*again, *past, *middle]) if (x not in before or x in again) and x != BUILD]
        head = [x for x in head if x.startswith("Flow Tool Kit")] or head[:1]
        library, look = [x for x in library if not any(b.startswith(AGE) for b in before)], "" if look in before else look
        listed = [CHANGED.format(n=len(new)), *(f"{n}. {x}" for n, x in enumerate(new, 1))] if len(new) > 1 else new
        return [SAME if same else CHANGE, opening, *head, *[x for x in [look] if x], *library, *listed, *ask, link, "END OF THE REPLY"]
    middle = [*again, *(x for x in middle if x not in again)]
    last = [x for x in middle if x == BUILD]
    middle = [x for x in middle if x != BUILD]
    listed = ([SAID.format(n=len(middle)), *(f"{n}. {x}" for n, x in enumerate(middle, 1))] if len(middle) > 1 else middle) + last  # counted, so one left out shows (issue 734)
    return [REPLY, opening, *head, look, *library, *listed, *ask, link, "END OF THE REPLY"]


def of_the_yes(lines_out: list, plans: list) -> list[str]:
    """For the chat, never for the reply: which question a yes to "Shall I build it?" answers, by its id, which is made of the design as it was drawn. The build takes no yes to the canvas without it (issue 784).
    plans: [(a form's folder, its plan)]. None where the reply does not ask that."""
    if not any(ONE in str(x) and BUILDS in str(x) for x in lines_out):
        return []
    return [f"For the build after their yes to this reply, never said: --approved \"<their whole message>\" --question {whatiswritten.of_canvas(plan)}" + (f" ({slug})" if len(plans) > 1 else "") for slug, plan in plans]


def together(asked: list) -> list:
    """Every form's asks as one list, most pressing first (issue 717: a canvas of two forms kept only the last one's question).
    asked: [(form name, its asks in order)]. The forms take turns by rank, so each one's most pressing decision comes before any
    other's second; the same words for two forms are asked once, and with more than one form each says which it is."""
    rows = [(rank, n, name, ask) for n, (name, asks) in enumerate(asked) for rank, ask in enumerate(a for a in asks if a and a[1])]
    if len(asked) < 2:
        return [ask for *_, ask in rows]
    forms: dict = {}
    for _, _, name, ask in sorted(rows, key=lambda r: r[:2]):
        forms.setdefault(ask, []).append(name)
    out = []
    for (how, words, statement), names in forms.items():
        whose = f"{' and '.join(dict.fromkeys(names))}: "
        bare = statement[1:-1] if statement[:1] == '"' and statement[-1:] == '"' else statement
        out.append((how, whose + words, f'"{whose}{bare}"' if bare else ""))
    return out


def kept(plan: dict, ir: dict | None) -> str:
    """How the original's questions add up on this form, with each one that is not on it by name: said before the yes, never found out after it
    (issue 743: 48 of 59 were built, and the reply said only that the payment page was off). "" when there is no source form."""
    from . import planrules  # here: planrules reads this module's neighbours
    asked = planrules.source_questions(ir)
    if not asked or not planrules.has_source_form(plan):
        return ""
    here, held = planrules.on_form(plan), {str(d.get("source_id")): d for d in plan.get("dropped") or [] if isinstance(d, dict)}
    of_card, inside = planrules.card_ids(ir), planrules.asked_inside(plan, ir)
    asks = {str(f.get("id")) for f in planrules.not_carried(plan, ir)}
    later = {str(f.get("source_id")) for box in plan.get("left_off") or [] if box.get("why") == "billing" for f in box["section"].get("fields") or []}
    names = {"card": [], "later": [], "ask": [], "row": [], "inside": [], "out": []}
    for f in (f for f in asked if f.get("id") not in here):
        drop = held.get(str(f.get("id"))) or {}
        kind = ("later" if str(f.get("id")) in later else "ask" if str(f.get("id")) in asks else "card" if str(f.get("id")) in of_card and not drop.get("row_of") else "row" if drop.get("row_of")
                else "inside" if planrules.held_by(plan, drop, inside) else "out")
        names[kind].append(re.sub(r"[\s:*]+$", "", str(f["label"])))
    count = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"  # noqa: E731
    hidden = len((ir or {}).get("fields") or []) - len(asked)
    unseen = f" {hidden} more that I read {'is a value' if hidden == 1 else 'are values'} people never see." if hidden else ""
    if not any(names.values()):  # said too: the count is what shows that nothing was dropped (issue 748)
        return f"Your original asks {count(len(asked), 'question')}, and {'it is' if len(asked) == 1 else 'every one is'} on this form." + unseen
    said = {"card": lambda n: f"{count(n, 'card question')} ({{}}) {'is' if n == 1 else 'are'} replaced by the payment step",
            "later": lambda n: f"{n} {'waits' if n == 1 else 'wait'} with the payment ({{}})",
            "ask": lambda n: f"{n} of the payment section {'was' if n == 1 else 'were'} not carried ({{}})",
            "row": lambda n: f"{n} {'is' if n == 1 else 'are'} asked as another row of the same questions ({{}})",
            "inside": lambda n: f"{n} {'is' if n == 1 else 'are'} asked inside another question ({{}})",
            "out": lambda n: f"{n} {'is' if n == 1 else 'are'} left out ({{}})"}
    left = [say(len(names[kind])).format(reusedcomponent.named(names[kind]) if kind in ("card", "later", "ask", "out") else _some(names[kind])) for kind, say in said.items() if names[kind]]
    whole = len(asked) - sum(map(len, names.values()))
    return f"Your original asks {count(len(asked), 'question')}: {whole} {'is' if whole == 1 else 'are'} on this form, and {reusedcomponent.named(left)}." + unseen


def not_carried(plan: dict, ir: dict | None) -> str:
    """The payment part's questions no script may put on the form, for the person to decide (issue 743)."""
    from . import planrules
    names = [re.sub(r"[\s:*]+$", "", str(f["label"])) for f in planrules.not_carried(plan, ir)]
    one = len(names) == 1
    return (f"{len(names)} question{'' if one else 's'} in the payment section {'was' if one else 'were'} not carried: {reusedcomponent.named(names)}. I cannot tell whether "
            f"{'it is' if one else 'they are'} part of the payment. Say which you want on the form and I add {'it' if one else 'them'}; a card's or a bank account's details never go on it") if names else ""


def _some(names: list, most: int = 5) -> str:
    return ", ".join(names[:most]) + f" and {len(names) - most} more" if len(names) > most else reusedcomponent.named(names)


def plan_has_source(plan: dict) -> bool:
    from . import planrules
    return planrules.has_source_form(plan)


def _reused(plan: dict) -> tuple[list, list, list]:
    """What each section makes of its match in the component library: (reused or offered: (section, component, what is done, what it changes), a close one that is not offered,
    the component's own words: (section, component, each question it words otherwise))."""
    offered, near_by, words = [], [], []
    sections = {s.get("component"): s for p in plan.get("pages") or [] for s in p.get("sections") or []}
    for c in plan.get("components") or []:
        match = c.get("library_match") or {}
        if not match.get("name") or match.get("answer") == "new" or c.get("decision") != "reuse" and not reusedcomponent.worth(match):
            near = c.get("library_closest") or {}
            if not match.get("name") and c.get("decision") not in ("reuse", "update") and near.get("why_not") and float(near.get("score") or 0) >= reusedcomponent.STRONG and c.get("key") in sections:
                title = sections[c["key"]].get("Header_Title__c") or sections[c["key"]].get("Title__c") or "one section"
                near_by.append(f"For {title}, {reusedcomponent.called(near)} is close, and is not offered: {str(near['why_not']).removesuffix('.')}. The section is built new.")
            continue
        close = f" ({reusedcomponent.percent(match)})" if match.get("score") else ""
        then = ("which it reuses" if c.get("decision") == "reuse" else "which the build reuses unless you say to build it new"
                if reusedcomponent.by_default(match) else "built new unless you name the component in your yes")
        drawn = c.get("decision") == "reuse" or reusedcomponent.by_default(match)
        section = sections.get(c.get("key")) or {}
        offered.append((match.get("section") or "A section", f"{reusedcomponent.called(match)}{close}", then, reusedcomponent.changes(section, match) if drawn else ""))
        if drawn and (own := reusedcomponent.worded(section, match)):
            words.append((match.get("section") or "This section", reusedcomponent.called(match, asked=True), own))
    return offered, near_by, words


FEW = 3  # sections said one by one in the reply; above this it names them and the board says what each changes


def reuses(plan: dict) -> list[str]:
    """Each component of the org or the package a section reuses, or will, with how well it matches: said in the first reply about the
    design, never kept for the build question (issue 705). The labels it words its own way are one line, and the board has each (issue 785)."""
    offered, near_by, words = _reused(plan)
    if len(offered) > FEW:
        by_then: dict = {}
        for section, component, then, _ in offered:
            by_then.setdefault(then, []).append(f"{section}: {component}")
        out = [f"{'; '.join(those)}, {then if len(those) == 1 else MANY_THEN[then]}." for then, those in by_then.items()]
        out += [f"What reusing one changes is with it: {LISTED} each."] if any(x[3] for x in offered) else []
    else:
        out = [f"{section}: {component}, {then}.{changed and ' ' + changed}" for section, component, then, changed in offered]
    out += near_by if len(near_by) < 2 else [f"{len(near_by)} sections are built new though a component is close to each: {LISTED} them, with why it is not offered."]
    if words:
        keeps = "your original’s" if plan_has_source(plan) else "your"
        labels = lambda n: f"{n} label{'' if n == 1 else 's'}"  # noqa: E731
        if len(words) == 1:
            section, component, own = words[0]
            named = section if section != "This section" else "this section"
            out.append(f"{section} shows {labels(len(own))} in the words of {component}: {LISTED} {'it' if len(own) == 1 else 'them'}. Say to build {named} new and the form keeps {keeps} words.")
        else:
            out.append(f"{len(words)} sections show labels in the words of the component they reuse, {reusedcomponent.named(f'{s} ({len(own)})' for s, _, own in words)}: {LISTED} them. "
                       f"Say to build one of them new and it keeps {keeps} words.")
    return out


MANY_THEN = {"which it reuses": "which it reuses", "built new unless you name the component in your yes": "each built new unless you name its component in your yes",
             "which the build reuses unless you say to build it new": "which the build reuses unless you say to build one of them new"}


def details(plan: dict) -> list[tuple[str, list[str]]]:
    """What the notes board lists for the lines of the reply that only count: (the heading, its lines). The two are made from the same things here, so a line never sends anybody to
    a list that is not there (issue 785)."""
    from . import boards, consistency, emptybox  # here: planrules reads this module's neighbours
    if in_org(plan):
        return []
    offered, near_by, words = _reused(plan)
    many = lambda lines, most=1: lines if len(lines) > most else []  # noqa: E731
    out = [("Labels as the reused component words them", [f"{section}, as {component} has it: {reusedcomponent.named(own)}." for section, component, own in words]),
           ("What reusing a component changes", [f"{section}: {changed}" for section, _, _, changed in offered if changed] if len(offered) > FEW else []),
           ("Components that are close and not offered", many(near_by)),
           ("Library matches", many(told(plan), FEW)),
           ("Parts that are left out or wait", many(emptybox.said(plan), FEW)),
           ("Rules nobody could write yet", many(open_rules(plan), FEW)),
           ("Choices a field does not have", many(choices(plan))),
           ("Rules that read a value people never see", [f"{c['change']}." for c in many(_always(plan)) if not (boards.change_line(c) or "...").endswith(c["change"][-20:])]),
           ("What a field stores in other words", many(stored(plan))),
           ("Where Flow Tool Kit's design goes its own way", many(consistency.outside_lines(plan)))]
    return [(heading, lines) for heading, lines in out if lines]


def _always(plan: dict) -> list[dict]:
    return [c for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("always_shown") and c.get("rule_read")]


def _few(lines: list, short: str, most: int = 1) -> list[str]:
    """The lines as they are, or the one that says how many and where they are listed."""
    return lines if len(lines) <= most else [f"{len(lines)} {short}"]


def choices(plan: dict) -> list[str]:
    """Each question whose field lacks some of its choices, and what a chat can do about it, true for that field (issue 705)."""
    first = "" if in_org(plan) or ((plan.get("intake") or {}).get("org_read") or {}).get("name") else f" {ORG_READ}"
    return [chatcreates.choice_ways(str(f.get("label") or f["field"]), str(f["field"]), f["add_values"], obj=s.get("object")) + "." + first
            for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if chatcreates.lacking(f)]


def some_choices(plan: dict) -> list[str]:
    return _few(choices(plan), f"questions save in fields that do not have all of their choices: {LISTED} each, with what can be done.")


def told(plan: dict) -> list[str]:
    """Each line of the run that a script marks for the person ("say so with the draft", "say so once", "ask with the draft"), as the reply says it: the mark puts it
    in the numbered list, so no list of them is kept by hand (issue 748: an org field that could not hold an answer was printed for the chat, and never said)."""
    out, known = [], " ".join(reuses(plan))
    new = {f.get("source_id"): bool(f.get("new_field")) for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or []}
    for match in plan.get("library_matches") or []:
        line = str(match.get("line") or "") if isinstance(match, dict) else ""
        mark = FOR_THEM.search(line)
        if not mark or match.get("kind") == "near" and not new.get(match.get("source_id")):  # the org's own answer settled that question's field since
            continue
        says, offer = line[:mark.start()].removeprefix("LIBRARY: ").strip(), re.match(r":\s*(.+?)\?", line[mark.end():])
        says = says.removeprefix(f"{match.get('source_id')} ").rstrip(" ,;:.")
        if match.get("kind") == "reused" and all(x.rstrip(".") in known for x in re.split(r"(?<=\.) ", says)[1:]):
            continue
        out.append(f"{says}." + (f" Say so with your yes, and I {offer[1]}." if offer else ""))
    return out


def facts(plan: dict, ir: dict | None, chat: bool = True, images: dict | None = None) -> list[str]:
    """The statements about this form a person acts on, each with how it is said (issue 712): the payment that waits for a flow, a picture nobody
    found in the org, a limit in the source's own table that goes the wrong way."""
    from . import askedfor, consistency, emptybox, pagesplit, pastlimit  # here: planrules reads this module's neighbours
    waits = paymentstep.waits_for(plan)
    out = [f'{KEPT}: "{line}"' for line in [kept(plan, ir)] if line and not in_org(plan)]
    out += [f'{PAYMENT}: "{paymentstep.waiting(waits)}."'] if waits and not in_org(plan) else []
    out += [f'{PAYMENT}: "{line}."' for line in [not_carried(plan, ir), emptybox.doubt(plan, ir)] if line and not in_org(plan)]
    out += [f'{FLOWS}: "{line}."'.replace('.."', '."') for line in partwords.design(plan)] if not in_org(plan) else []
    out += [f'{CREATES}: "{creates(plan, chat)}"'] if not in_org(plan) else []
    notes = [] if built.missing() else built.picture_notes(plan, images)
    out += [f'{PICTURES}: "{" ".join(notes)}"'] if notes else []  # one line, whichever of the two are not there
    out += [f'{OPEN_RULE}: "{line}"' for line in _few(open_rules(plan), f"rules of your original could not be written yet, so what they show is shown to everyone for now: {LISTED} each.", FEW)]
    out += [f'{STATED}: "{line}"' for line in repeats(plan) if not in_org(plan)] + [f'{SECOND}: "{line}"' for line in second_contact(plan) if not in_org(plan)]
    drawn = [pastlimit.swaps(plan), *_few(emptybox.said(plan), f"parts of your original are left out or wait for a value nobody types: {LISTED} each, with what brings it back.", FEW), pagesplit.line(plan),
             *_few(consistency.outside_lines(plan), f"of your forms' own ways are not followed here, because Flow Tool Kit's design draws them another way: {LISTED} each."), *askedfor.new_lines(plan)]
    kept_in = _few(stored(plan), f"questions store some choices in other words than the form shows, which reports and rules read: {LISTED} them.")
    near = _few(told(plan), f"matches in your org's library were not taken: {LISTED} each, with what to say to take it.", FEW)
    out += [f'{STATED}: "{line}"' for line in [*drawn, *matched(plan), *kept_in, *tables(plan), *near] if line and not in_org(plan)]
    out += [f'{PAST}: "{line}"' for line in pastlimit.lines(plan)]
    hidden = _few([f"{c['change']}." for c in _always(plan)], f"rules of your original read a value people never see, so what they decide always shows: {LISTED} each.")
    out += [f'{STATED}: "{line}"' for line in [*hidden, *(f"{c['change']}." for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("always_shown") and not c.get("rule_read"))]]
    return out + [f'{TABLE}: "{line}"' for line in steptables.lines(ir)]


def open_rules(plan: dict) -> list[str]:
    """Each question the run put back whose rule the source gives only in words (issue 741): shown to everyone for now, which nobody
    chose, until it has a rule of its own."""
    from . import planrules  # here: it reads this module
    pages = plan.get("pages") or []
    now = {("page", n): p for n, p in enumerate(pages)} | {("section", s.get("component")): s for p in pages for s in p.get("sections") or []} | {
        ("question", f.get("source_id")): f for p in pages for s in p.get("sections") or [] for f in s.get("fields") or []}
    rules: dict = {}
    for r in plan.get("unsettled_rules") or []:
        part = now.get((r["what"], r["which"]))
        if part is not None and not part.get("condition"):
            rules.setdefault(r["source_rule"].rstrip("."), []).append(r["label"].rstrip(" :*"))
    return [f"{', '.join(names[:-1])}{' and ' if len(names) > 1 else ''}{names[-1]} {'is' if len(names) == 1 else 'are'} shown to everyone for now. "
            f"{'Your original shows' if planrules.has_source_form(plan) else 'What you described shows'} {'it' if len(names) == 1 else 'them'} only when {words}, and I could not write that as a rule." for words, names in rules.items()]


def second_contact(plan: dict) -> list[str]:
    """A form has one second Contact: when that is who takes part, the emergency contact's answers stay on the submission (issue 741)."""
    sections = [s for p in plan.get("pages") or [] for s in p.get("sections") or []]
    name = lambda s: str(s.get("Header_Title__c") or s.get("Title__c") or "").strip()  # noqa: E731
    takes = next((name(s) for s in sections if s.get("common_variant") == "participant"), None)
    other = next((s for s in sections if s.get("common_section") == "emergency_contact" and not any(
        "Contact2_" in str(f.get("field") or "") for f in s.get("fields") or [])), None)
    if takes is None or other is None or (plan.get("contact_records") or {}).get("choice") == "contacts":
        return []
    return [f"The form's one second Contact is the person in {takes or 'the participant section'}, so what people write in {name(other) or 'Emergency contact'} stays as answers on the "
            "submission. It can become a Contact record too, when you ask for that before the build."]


def repeats(plan: dict) -> list[str]:
    """Where a repeating part's answers save: said beside "the answers save on the Form Submission", which is the main one alone (issue 785)."""
    from . import boards  # here: it reads this module
    names = reusedcomponent.named(f"“{name}”" for name in dict.fromkeys(name for name, _ in boards.repeat_blocks(plan)))
    return [f"Each row people add in {names} saves as its own submission under the main one."] if names else []


def tables(plan: dict) -> list[str]:
    """What a Table waits for, said before the yes (issue 726). Its window loads a second form by name, which holds every question of a row.
    The draw cannot check that form, so it records no check of the Table: the build does, and refuses it without one."""
    waits = [str(s.get("Header_Title__c") or s.get("Title__c") or "One section") for p in plan.get("pages") or [] for s in p.get("sections") or []
             if (s.get("Component_Type__c") or s.get("component_type")) == "Table" and (s.get("checked") or {}).get("by") != "table.py"]
    return [f"{title} is a table, and its rows open in a window with a form of their own. That form has to be in your org before I can build this one. "
            "Shown as repeating questions on the page instead, it needs nothing first." for title in waits]


def in_org(plan: dict) -> bool:
    """The form is in an org: build-template wrote the template's id into the plan (plan-keys.md, build.template_id)."""
    build = plan.get("build")
    return isinstance(build, dict) and bool(build.get("template_id"))


def blanks(plan: dict) -> dict:
    """{a placeholder: where it shows}: the build's own scan (issue 740), on the plan as a plain yes builds it, a close match reused (libraryreuse.with_defaults)."""
    if in_org(plan):
        return held.on_form(plan)
    reused = lambda c: reusedcomponent.by_default(c.get("library_match")) and not c["library_match"].get("answer")  # noqa: E731
    return held.on_form({**plan, "components": [{**c, "decision": "reuse"} if reused(c) else c for c in plan.get("components") or [] if isinstance(c, dict)]})


def placeholders(plan: dict) -> list[str]:
    """Each placeholder on the form, in order, once."""
    return list(blanks(plan))


def plain(placeholder: str) -> str:
    """A placeholder as the person reads it: its words, never the brackets ("[program contact]" is "program contact")."""
    return placeholder.strip("[] ")


def placeholder_ask(plan: dict) -> tuple | None:
    """A placeholder on the canvas is named in the closing lines: asked when it is the reply's one ask, else stated. The
    words the person reads never carry the bracketed placeholder itself (issue 488 item 4)."""
    shown = blanks(plan)
    found = list(shown)
    if not found or in_org(plan):  # a form that is built: the build's question and its reply say it, and nothing asks about it again (issue 740)
        return None
    blank = lambda p: re.sub(r"^the\s+", "", plain(p), flags=re.I)  # noqa: E731  each is said after "the"
    names = reusedcomponent.named(blank(p) for p in found)
    asked = next((str(q.get("ask")) for q in plan.get("questions") or []
                  if q.get("placeholder") in found or any(p in str(q.get("ask") or "") for p in found)), None)
    if not all(set(places) & ON_THE_BOARD for places in shown.values()):
        named = "; ".join(f"the {blank(p)}, in {' and in '.join(places[:3])}" for p, places in shown.items())
        return (f"The design still has a blank the source did not fill: {named}.",
                asked if asked and len(found) == 1 and not PLACEHOLDER.search(asked) else f"What should the form say for the {names}?",
                f"The form leaves a blank for now: {named}.")
    return (f"The Confirmation board has a blank for the {names}, which the source did not fill:",
            asked if asked and not PLACEHOLDER.search(asked) else f"What should the confirmation give for the {names}?",
            f"The confirmation leaves the {names} blank for now, and the For you to decide board names it.")


def brief_offer(plan: dict, ir: dict | None) -> tuple | None:
    """A form from a description: the nearest common form's other sections and the parts the description left out, offered
    in the closing lines, never in a reply of their own (ftk-start brief-mode.md, step 2). From the description kept in the
    read (capture.json's "description"), so the offer is the run's, never the chat's."""
    words = str(((ir or {}).get("source") or {}).get("description") or "").strip()
    if not words:
        return None
    try:
        import patterns  # the shared library beside draw_plan.py (../../shared/lib)
        start = patterns.brief_start(words)
    except Exception:  # the design system's patterns folder is not here: nothing to offer
        return None
    drawn = {str(s.get("Header_Title__c") or s.get("Title__c") or "").strip().lower()
             for page in plan.get("pages") or [] for s in page.get("sections") or []}
    from . import suggestions  # Q59: the one plain question covers the signature, so it is not offered twice
    if suggestions.question(plan):
        drawn |= {"signature", "certify", "certification"}
    # Issue 542: a suggested section already answered is not offered again; one still proposed is a card on the board
    answered = {str(s.get("title") or "").strip().lower() for s in suggestions.sections(plan, None) if s["status"] != "proposed"}
    offered = [str(s.get("title")) for s in start.get("suggested") or []
               if s.get("title") and str(s["title"]).strip().lower() not in drawn | answered]
    carded = bool(suggestions.sections(plan))
    offered += [f"{part} (in {a.get('title')})" for a in start.get("asked") or [] for part in a.get("more_parts") or []]
    if not offered:
        return None
    names = ", ".join(offered)
    board = " The suggested sections are cards on the For you to decide board." if carded else ""
    return ("What forms like this often also have, from the description's nearest common form; each is added only on a yes:",
            f"Forms like this often also have: {names}.{board} "
            + ("Add any of the suggested sections on the board?" if carded else "Want any of them?") + " Each is added only if you say yes.",
            f"Forms like this often also have {names}; none is on the form unless you add it.")
