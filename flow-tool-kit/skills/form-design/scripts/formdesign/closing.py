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
import onequestion  # noqa: E402  names as people see them
import placeholders as held  # noqa: E402  the words still in brackets
import reusedcomponent  # noqa: E402  a component as the person knows it, and how well it matches

ONE = "The reply's one ask, as it is, the last thing the reply says (ask nothing else in this reply; the next step is a statement, never a second question)"
STATED = "Not asked in this reply, which has its one ask: say it as one statement, as it is"
# Issue 528: the build step was the chat's own line, and every 2.2.53 brief reply worded it as a second ask ("Tell me which
# org it goes in"). The draw prints it, said as printed; which org is asked only when the build starts (asking.md)
BUILD = "Nothing is in Salesforce yet. When it looks right, say build it."  # the ask for a build, whose own question is the one a yes writes on (issue 827)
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
ORG_READ = "Once your org's component library is made, a field there with these exact choices is used if there is one."
PAST = ("What this design has, or could have, past what the design system recommends, said in this reply as printed, a statement. It is this question's alone: never offer another "
        "question the same, whatever is left as it was")
FOR_REPLY = "What this run found that the person should know, said in this reply as printed, a statement"
HANDED = "What Claude Code makes from this canvas, said in this reply as printed, a statement: a chat cannot put it in the org"
NOT_DONE, LOST, STOPS, ACCESS, ASSUMED, MAY = range(6)  # how soon the reply says a thing: what was lost of theirs before what was assumed
ABOUT = "What this design does, and why"


class Line(str):
    """One thing a run has to tell the person. As a string it is what a chat that writes its own reply is given (how it is said, then the line); `text` is the line whole, for the For you to decide board;
    `short` the same in the few plain words of the printed reply, None for what nobody decides anything by, so the board alone has it. Lines of one `short` are one point of the reply. `rank`: which
    is said first. `board`: the heading it stands under there, None when that board says it in a line of its own (boards._decide)."""

    def __new__(cls, label: str, text: str, short: str | None = None, rank: int = MAY, board: str | None = ABOUT):
        self = super().__new__(cls, f'{label}: "{text}"')
        self.label, self.text, self.short, self.rank, self.board = label, onequestion.named(text), short and onequestion.named(short), rank, board  # an org's own names are for the build's reply
        return self


FOR_THEM = re.compile(r"\b(?:say|ask|tell)(?: so| it| them)? (?:with the draft|once)\b", re.I)  # a script's mark on a line for the person
SKILL = pathlib.Path(__file__).resolve().parents[2]
ON_THE_BOARD = {held.WHERE[k] for k in ("Confirmation_Page_Message__c", "Offline_Message__c")}  # the template's words the Confirmation board draws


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


def each_its_own(forms: list) -> list[str]:
    """What one yes covers when a design has several forms (issue 826): a build is of one form, so each has its own question. `forms`: the names of those in no org yet."""
    return [f"This design has {len(forms)} forms to build: {reusedcomponent.named(forms)}. Each has its own question before it is built, so a yes to one is not a yes to another."] if len(forms) > 1 else []


def lines(asks: list, built: bool = False) -> list[Line]:
    """`asks`: (how the ask is introduced, the ask's own words, the same thing as a statement, and that in the reply's few words), most pressing first.
    The first is asked; the rest are stated. In the order a reply says them: the statements, then the build
    line while the form is in no org yet (`built` false), then the one ask (issue 528). It never asks to build (issue 827)."""
    kept = [a for a in asks if a and a[1]]
    out = [Line(STATED, a[2].strip('"'), a[3] if len(a) > 3 else None, LOST) for a in kept[1:] if a[2]]
    out += [] if built else [Line(BUILD_SAID, BUILD)]
    return out + [Line(f"{ONE}. {kept[0][0]}", kept[0][1])] if kept else out


def of_form(name: str, x: Line) -> Line:
    """The same line where a canvas has several forms: it says whose it is."""
    return Line(x.label, f"{name}: {x.text}", x.short and f"{name}: {x.short}", x.rank, x.board)


def printed(told: list) -> list[str]:
    """The lines as a chat that writes its own reply reads them (Claude Code, and a plan no first command wrote)."""
    said = [f"    {str(x)}" if not x.startswith(ONE) else "    " + f"{x.label}\n{x.text}".replace("\n", "\n    ") for x in told]
    return said if any(x.startswith(ONE) for x in told) else [*said, "    This reply asks nothing: it ends on the next step, as one statement."]


def board(told: list) -> list[tuple[str, list[str]]]:
    """[(a heading, its lines)] for the For you to decide board: every line whole, whatever the reply had room for, but those that board has already."""
    out: dict = {}
    for x in told:
        if x.board is not None:
            out.setdefault(x.board, []).append(x.text)
    return [(heading, list(dict.fromkeys(found))) for heading, found in sorted(out.items(), key=lambda row: row[0] == ABOUT)]


REPLY = "THE REPLY, said as printed:"
CHANGE = "THE REPLY TO THIS CHANGE, said as printed. Say what you changed in one short sentence of yours at the end of its first line:"
SAME = "THE REPLY TO THIS CHANGE, said as printed. Nothing that is drawn changed, so say of no change that it is on the canvas:"
DECIDE = "on the \u201cFor you to decide\u201d board"
HOW_TO_CHANGE = "To change something, say it here, or pin comments and say \u201capply my comments\u201d."
# Read on a phone by somebody who runs a camp: more than this went unread, and what was lost of their form went with it (issue 828)
MOST_LINES, MOST_WORDS, MOST_POINTS = 10, 180, 5
CHANGE_LINES, CHANGE_POINTS = 5, 2


def _ask(told: list) -> list[str]:
    """The one ask on one line: its question and its answers. Any other answer needs no line of its own."""
    text = next((x.text for x in told if x.startswith(ONE)), "").replace(" in this Claude account", "")
    return [" ".join(x.strip() for x in text.splitlines() if x.strip() and not x.strip().startswith(("Other:", "Additional information")))] if text else []


def _points(told: list) -> list[str]:
    """What the reply can say, each once, the first to say first."""
    return list(dict.fromkeys(x.short for x in sorted(told, key=lambda x: x.rank) if x.short))


def _same_point(text: str) -> str:
    """A point without its names and how many: a question that got another label, or one fewer of them, is no news of what was said."""
    return re.sub(r"\u201c[^\u201d]*\u201d|\b(?:\d+|questions?|it|them)\b", "", text)


def _words(rows: list) -> int:
    return len(" ".join(rows).split())


def _rest(n: int, listed: bool) -> str:
    """What is on the board: how many things this reply does not say, or that it has each whole."""
    return f"{n} more thing{'' if n == 1 else 's'} to know {'is' if n == 1 else 'are'} {DECIDE}. " if n else f"The details are {DECIDE}. " if listed else ""


def stands(told: list, opening: str, link: str) -> list[str]:
    """Every line that is true of the design now, in its few words and whole, for `replycheck.keep`: what a later change need not say again, and what a plain yes can answer (pastlimit.standing)."""
    return [REPLY, opening, link, *_points(told), *dict.fromkeys(x.text for x in told if not x.startswith(ONE)), *_ask(told), "END OF THE REPLY"]


def reply(told: list, opening: str, link: str, before: set | None = None, again: list = (), same: bool = False, resync: str = "") -> list[str]:
    """The finished reply, from what a draw has to tell (issue 828). A first one: what it is, the link, the points a person decides by, how many more the board has, how to go on, and the one ask last.
    `before`: for a change, every line that stood when a reply was last READY, so only what is not among them is said, and what was asked for past the design system's limits (`again`) before all else
    (issue 776). `same`: no board changed. `resync`: the age of their library and its offer. The board has every line whole."""
    build, ask = [x.text for x in told if x.startswith(BUILD_SAID)], _ask(told)
    if before is None:
        points, most, link = _points(told), MOST_POINTS, [link]
        end = lambda n: [_rest(n, bool(board(told))) + HOW_TO_CHANGE, *[x for x in [" ".join([*[resync] * bool(resync), *build])] if x], *ask]  # noqa: E731
        lines_, words = MOST_LINES, MOST_WORDS
    else:
        had = set(map(_same_point, before))
        points = list(dict.fromkeys([*again, *(x for x in _points([x for x in told if x.text not in again]) if _same_point(x) not in had)]))
        ask = [x for x in ask if x not in before]
        end = lambda n: [*[x for x in [_rest(n, False) + " ".join(build)] if x.strip()], *ask]  # noqa: E731
        most, link, lines_, words = CHANGE_POINTS, [link], CHANGE_LINES, MOST_WORDS
    said: list = []
    for short in points:
        rows = [opening, *link, *said, f"- {short}", *end(len(points))]
        if len(said) < most and len(rows) <= lines_ and _words(rows) <= words:
            said.append(f"- {short}")
    head = REPLY if before is None else SAME if same else CHANGE
    return [head, opening, *link, *said, *end(len(points) - len(said)), "END OF THE REPLY"]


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
    for (how, words, statement, *more), names in forms.items():
        whose = f"{' and '.join(dict.fromkeys(names))}: "
        bare = statement[1:-1] if statement[:1] == '"' and statement[-1:] == '"' else statement
        out.append((how, whose + words, f'"{whose}{bare}"' if bare else "", *(whose + x for x in more)))
    return out


def kept(plan: dict, ir: dict | None) -> tuple[str, str, str]:
    """(how the original's questions add up on this form, with each one that is not on it by name; the same for the reply's first line; what became of the others in its few words): said before the
    yes, never found out after it (issue 743: 48 of 59 were built, and the reply said only that the payment page was off). "" when there is no source form."""
    from . import planrules  # here: planrules reads this module's neighbours
    asked = planrules.source_questions(ir)
    if not asked or not planrules.has_source_form(plan):
        return "", "", ""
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
    all_here = f"with {'the one question' if len(asked) == 1 else f'all {len(asked)} questions'} of your original"
    if not any(names.values()):  # said too: the count is what shows that nothing was dropped (issue 748)
        return f"Your original asks {count(len(asked), 'question')}, and {'it is' if len(asked) == 1 else 'every one is'} on this form." + unseen, all_here, ""
    said = {"card": lambda n: f"{count(n, 'card question')} ({{}}) {'is' if n == 1 else 'are'} replaced by the payment step",
            "later": lambda n: f"{n} {'waits' if n == 1 else 'wait'} with the payment ({{}})",
            "ask": lambda n: f"{n} of the payment section {'was' if n == 1 else 'were'} not carried ({{}})",
            "row": lambda n: f"{n} {'is' if n == 1 else 'are'} asked as another row of the same questions ({{}})",
            "inside": lambda n: f"{n} {'is' if n == 1 else 'are'} asked inside another question ({{}})",
            "out": lambda n: f"{n} {'is' if n == 1 else 'are'} left out ({{}})"}
    left = [say(len(names[kind])).format(reusedcomponent.named(names[kind]) if kind in ("card", "later", "ask", "out") else _some(names[kind])) for kind, say in said.items() if names[kind]]
    whole = len(asked) - sum(map(len, names.values()))
    theirs = {re.sub(r"[\s:*]+$", "", str(d.get("label"))) for d in held.values() if d.get("theirs")}
    gone, cards, waits = [x for x in names["out"] if x not in theirs], len(names["card"]), len(names["later"])
    short = " ".join([*([f"{count(len(gone), 'question')} of your original {'is' if len(gone) == 1 else 'are'} left out: {reusedcomponent.some(gone)}."] if gone else []),
                      *([f"The payment step asks {'the card question' if cards == 1 else f'the {cards} card questions'} itself."] if cards and not paymentstep.waits_for(plan) else []),
                      *([f"{count(waits, 'question')} {'waits' if waits == 1 else 'wait'} with the payment."] if waits else [])])
    elsewhere = whole + len(names["row"]) + len(names["inside"])  # asked, as another row or inside another question
    return f"Your original asks {count(len(asked), 'question')}: {whole} {'is' if whole == 1 else 'are'} on this form, and {reusedcomponent.named(left)}." + unseen, all_here if elsewhere == len(asked) else f"with {elsewhere} of the {len(asked)} questions of your original", short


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
                if reusedcomponent.by_default(match) else NOT_YET)
        drawn = c.get("decision") == "reuse" or reusedcomponent.by_default(match)
        section = sections.get(c.get("key")) or {}
        offered.append((match.get("section") or "A section", f"{reusedcomponent.called(match)}{close}", then, reusedcomponent.changes(section, match) if drawn else ""))
        if drawn and (own := reusedcomponent.worded(section, match)):
            words.append((match.get("section") or "This section", reusedcomponent.called(match, asked=True), own))
    return offered, near_by, words


def reuses(plan: dict) -> list[Line]:
    """Each component of the org or the package a section reuses, or will, with how well it matches: said in the first reply about the
    design, never kept for the build question (issue 705), and each label it words its own way (issue 785)."""
    offered, near_by, words = _reused(plan)
    drawn = [(section, changed) for section, _, then, changed in offered if then != NOT_YET]
    names, other = [f"\u201c{x}\u201d" for x, _ in drawn], bool(words or any(x for _, x in drawn))
    short = f"{reusedcomponent.some(names)} {'uses a ready-made part' if len(names) == 1 else 'use ready-made parts'}" + (
        f", so some labels or required answers differ from {'your original' if plan_has_source(plan) else 'your words'}." if other else " your org already has or Flow Tool Kit brings.")
    keeps = "your original\u2019s" if plan_has_source(plan) else "your"
    return [*(Line(REUSED, f"{section}: {component}, {then}.{changed and ' ' + changed}", None if then == NOT_YET else short, LOST if other else MAY, "Parts that are reused") for section, component, then, changed in offered),
            *(Line(REUSED, x, None, MAY, "Components that are close and not offered") for x in near_by),
            *(Line(REUSED, f"{section}, as {component} has it: {reusedcomponent.named(own)}. Say to build {section if section != 'This section' else 'this section'} new and the form keeps {keeps} words.", short, LOST,
                   "Labels as the reused component words them") for section, component, own in words)]


NOT_YET = "built new unless you name the component"


def _always(plan: dict) -> list[dict]:
    return [c for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("always_shown") and c.get("rule_read")]


def choices(plan: dict) -> list[str]:
    """Each question whose field lacks some of its choices, and what a chat can do about it, true for that field (issue 705)."""
    first = "" if in_org(plan) or ((plan.get("intake") or {}).get("org_read") or {}).get("name") else f" {ORG_READ}"
    return [chatcreates.choice_ways(str(f.get("label") or f["field"]), str(f["field"]), f["add_values"], obj=s.get("object")) + "." + first
            for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if chatcreates.lacking(f)]


def lacking(plan: dict) -> list[Line]:
    """The same as lines of the reply: the choices nobody can pick yet."""
    names = [f"\u201c{str(f.get('label') or f['field']).strip(' :*')}\u201d" for p in plan.get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if chatcreates.lacking(f)]
    return [Line(CHOICES, line, f"{reusedcomponent.some(names)} cannot offer every choice yet, because of what your org keeps now.", LOST, None) for line in choices(plan)]


def told(plan: dict) -> list[str]:
    """Each line of the run that a script marks for the person ("say so with the draft", "say so once", "ask with the draft"), as the reply says it: the mark puts it
    in the numbered list, so no list of them is kept by hand (issue 748: an org field that could not hold an answer was printed for the chat, and never said)."""
    out, known = [], " ".join(x.text for x in reuses(plan))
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
        out.append(f"{says}." + (f" Say so, and I {offer[1]}." if offer else ""))
    return out


def _payment_short(waits: dict) -> str:
    if waits["kind"] == "later":
        return "The payment is off until you turn it on. People can send the form without paying, so do not share it yet."
    what = f"\u201c{waits['title']}\u201d is made, which works out the amount" if waits.get("title") and waits["kind"] != "nothing" else "something works out the amount"
    return f"The payment stays off until {what}. Do not share the form before that."


def said_first(plan: dict) -> list[Line]:
    """What was theirs and is gone: an address's lists of hundreds of choices, their own words on a button. Only the board had it (the walk of issue 826)."""
    return [Line(STATED, f"{c['change']}.", f"{str(c['change']).replace('are gone: ', 'are gone, so anything can be entered: ')}.", LOST - .5, None) for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("said_first")]


def signs_always(plan: dict) -> list[Line]:
    """A guardian's signature that nobody gave a rule, on a form with no original: everybody is asked to sign it, and nothing said so (the walk of issue 826)."""
    from . import planrules  # here: it reads this module
    names = [str(s.get("Header_Title__c") or s.get("Title__c") or "The guardian's signature").strip() for p in plan.get("pages") or [] if not p.get("condition") for s in p.get("sections") or []
             if s.get("common_section") == "signature" and s.get("common_variant") == "guardian" and not s.get("condition")]
    if not names or planrules.has_source_form(plan):
        return []
    line = f"\u201c{names[0]}\u201d shows to everyone. If only people under 18 need it, tell me."
    return [Line(STATED, line, line, ASSUMED)]


def programs(plan: dict, ir: dict | None) -> list[Line]:
    """What the source's page did by a script of its own: the design cannot be held against it, so the person is asked to look, once."""
    import starter_plan  # here: it puts form-migrate's scripts on the path
    scripts = (ir or {}).get("custom_scripts")
    if not scripts or ((ir or {}).get("source") or {}).get("platform") != "formassembly" or starter_plan.dateparts() is None:
        return []
    from formmigrate import ladder
    n = ladder.own_scripts(scripts)
    its, did = (("a small program", "it") if n == 1 else (f"{n} small programs", "they"))
    return [Line(STATED, f"Your original's page runs {its} of its own beside its questions, and I cannot hold this design against {'it' if n == 1 else 'them'}: check that the form still does what {did} did, and say what is missing.",
                 f"Your original's page runs {its} of its own: check that the form still does what {did} did.", LOST)] if n else []


def facts(plan: dict, ir: dict | None, chat: bool = True, images: dict | None = None) -> list[Line]:
    """What this form has to tell a person (issue 712): the payment that waits for a flow, a picture nobody
    found in the org, a limit in the source's own table that goes the wrong way."""
    from . import askedfor, boards, consistency, emptybox, pagesplit, pastlimit  # here: planrules reads this module's neighbours
    out: list = []
    if not in_org(plan):
        whole, _, short = kept(plan, ir)
        out += [Line(KEPT, whole, short or None, LOST)] if whole else []
        waits = paymentstep.waits_for(plan)
        out += [Line(PAYMENT, f"{paymentstep.waiting(waits)}.", _payment_short(waits), NOT_DONE, None)] if waits else []
        out += said_first(plan) + programs(plan, ir)
        asks = not_carried(plan, ir)
        out += [Line(PAYMENT, f"{asks}.", asks.partition(". ")[0].replace("in the payment section", "beside the payment") + ".", LOST)] if asks else []
        doubt = emptybox.doubt(plan, ir)
        out += [Line(PAYMENT, f"{doubt}.", doubt.partition(". ")[0] + ". Say \u201cleave it out\u201d if it should go.", STOPS)] if doubt else []
        out += [Line(FLOWS, f"{line.rstrip('.')}.", board=None) for line in partwords.design(plan)]
    notes = [] if built.missing() else built.picture_notes(plan, images)
    out += [Line(PICTURES, " ".join(notes), built.pictures_short(plan, notes), ASSUMED, None)] if notes else []  # one line, whichever of the two are not there
    shown = open_rules(plan)
    out += [Line(OPEN_RULE, line, f"{reusedcomponent.some(names)} {'shows' if len(names) == 1 else 'show'} to everyone for now, because I could not write {'its' if len(names) == 1 else 'their'} rule.", LOST) for line, names in shown]
    if not in_org(plan):
        out += [Line(STATED, line) for line in repeats(plan)] + [Line(SECOND, line) for line in second_contact(plan)]
        out += [Line(STATED, *pastlimit.swaps(plan), ASSUMED)] + [Line(STATED, line, short, LOST) for line, short in emptybox.said(plan)] + [Line(STATED, *pagesplit.line(plan), ASSUMED)]
        out += [Line(STATED, line, board="Where Flow Tool Kit's design goes its own way") for line in consistency.outside_lines(plan)]
        out += [Line(STATED, line, line.partition(". ")[0].rstrip(".") + ".", ASSUMED) for line in askedfor.new_lines(plan)]
        out += [Line(STATED, line) for line in matched(plan)] + [Line(STATED, line, board="What a field stores in other words") for line in stored(plan)]
        out += [Line(STATED, line, line.partition(". That form")[0] + ", which has to be made first.", STOPS) for line in tables(plan)]
        out += [Line(STATED, line, "Your org has parts close to some of these questions, and they are not used.", MAY, "Library matches") for line in told(plan)]
        out += [Line(STATED, line, short, ASSUMED) for line, short in added(plan, ir)] + signs_always(plan)
    ends = lambda x: x if x.count(". ") < 2 else f"{x.partition('. ')[0]}. {x.rpartition('. ')[2]}"  # noqa: E731  what it is, and the way back: the board has why
    out += [Line(PAST, line, ends(line), NOT_DONE if re.search(r"\bnot as\b|is not drawn|none of them is made", line) else ASSUMED) for line in pastlimit.lines(plan)]  # what they asked for and did not get comes first
    always = [c for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("always_shown")]
    out += [Line(STATED, f"{c['change']}.", f"{len(always)} part{' of your original that it' if len(always) == 1 else 's of your original that it'} shows by a rule {'is' if len(always) == 1 else 'are'} always shown here.", LOST,
                 "Rules that read a value people never see" if c.get("rule_read") else None) for c in always]
    made = [str(c["change"]) for c in plan.get("changes_from_source") or [] if isinstance(c, dict) and c.get("change") and not c.get("always_shown") and not c.get("said_first") and not c.get("approved") and not str(c["change"]).startswith("The office-use box")]
    gone, other = [x for x in made if x.endswith(boards.LEFT_OUT)], [x for x in made if not x.endswith(boards.LEFT_OUT)]
    out += [Line(STATED, f"{x}.", f"{len(gone)} heading{'' if len(gone) == 1 else 's'} or text{'' if len(gone) == 1 else 's'} of your original {'is' if len(gone) == 1 else 'are'} left out.", LOST, None) for x in gone]
    other_way = f"{len(other)} part{'' if len(other) == 1 else 's'} of your original {'is' if len(other) == 1 else 'are'} asked another way here." if plan_has_source(plan) else ""
    out += [Line(STATED, f"{x}.", other_way or f"{x}.", MAY, None) for x in other]
    out += [Line(TABLE, line, short, STOPS) for line, short in steptables.lines(ir)]
    return [x for x in out if x.text]


def added(plan: dict, ir: dict | None) -> list[tuple[str, str]]:
    """Each list of choices, and each Country, that the design wrote and nobody gave (issue 828: eleven relationships were on a household form, and no reply said who chose them)."""
    from . import planrules
    theirs = {str(f.get("id")): f for f in (ir or {}).get("fields") or []}
    words = _shown(f"{((ir or {}).get('source') or {}).get('description') or ''} {((ir or {}).get('source') or {}).get('request') or ''}")
    brief, lists, country = not planrules.has_source_form(plan), [], []
    for p in plan.get("pages") or []:
        for s in p.get("sections") or []:
            for q in s.get("fields") or []:
                for f in [q, *((q.get("repeater") or {}).get("columns") or [])]:
                    options = [str(o["label"]) for o in conditions.options_of(f)]
                    gave = [str(o.get("label") if isinstance(o, dict) else o) for o in (theirs.get(str(f.get("source_id"))) or {}).get("options") or []]
                    given = [x for x in options if (_shown(x) in words if brief else _shown(x) in {_shown(g) for g in gave})]
                    label = str(f.get("label") or "").strip(" :*")
                    if f.get("control") == "Address" and f.get("variant") == "Country" and brief and "countr" not in words:
                        country.append(label or "Country")
                    elif f.get("control") in ("Picklist", "MultiPicklist") and options and not given and {_shown(x) for x in options} != {"yes", "no"}:
                        lists.append((label, options))
    if not lists and not country:
        return []
    names = [f"\u201c{label}\u201d" for label, _ in lists]
    short = (f"You did not list the choices of {names[0]}, so I used {reusedcomponent.some(lists[0][1])}." if len(lists) == 1 else f"You did not list the choices of {reusedcomponent.some(names)}, so I wrote them." if lists else "")
    out = [(f"You did not list the choices of \u201c{label}\u201d, so I used {reusedcomponent.named(options)}.", short) for label, options in lists]
    return out + [("You did not ask for the country, and the address has it.", "You did not ask for the country, and the address has it.")] * bool(country)


def open_rules(plan: dict) -> list[tuple[str, list]]:
    """(the line, the names in it): each question the run put back whose rule the source gives only in words (issue 741): shown to everyone for now, which nobody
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
    return [(f"{', '.join(names[:-1])}{' and ' if len(names) > 1 else ''}{names[-1]} {'is' if len(names) == 1 else 'are'} shown to everyone for now. "
            f"{'Your original shows' if planrules.has_source_form(plan) else 'What you described shows'} {'it' if len(names) == 1 else 'them'} only when {words}, and I could not write that as a rule.", [f"\u201c{x}\u201d" for x in names]) for words, names in rules.items()]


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
                f"The form leaves a blank for now: {named}.", f"The form does not say {' or '.join(f'the {blank(p)}' for p in found[:2])} yet: give it and I write it in.")
    return (f"The Confirmation board has a blank for the {names}, which the source did not fill:",
            asked if asked and not PLACEHOLDER.search(asked) else f"What should the confirmation give for the {names}?",
            f"The confirmation leaves the {names} blank for now.", f"The thank-you message leaves the {names} blank: give it and I write it in.")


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
    offered += [f"{part} (in {a.get('title')})" for a in start.get("asked") or [] for part in a.get("more_parts") or []]
    if not offered:
        return None
    names, few = ", ".join(offered), reusedcomponent.some(offered)
    return ("What forms like this often also have, from the description's nearest common form; each is added only on a yes:",
            f"Forms like this often also have {few}. Want any of them?",
            f"Forms like this often also have {names}; none is on the form unless you add it.")
