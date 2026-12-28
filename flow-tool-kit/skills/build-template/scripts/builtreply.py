"""The reply after a build or a change, for a person who runs a camp or a garden: at most ten lines and 180 words, five lines after a change, printed whole and sent whole (the walk of issue 826).

chatbuild.closing keeps every fact there is, each in its full words. It was handed to a chat as loose parts with field names, scripts and thousands of characters, and each chat made its own reply of them.
Here the reply is made once: first what the person who built it may not see and the one way to open it, then what was made and how to open it, then what to do before it is shared, the most important
first. The full words go to a file beside the build's, and one command prints them when they are asked for.

    lines(state, words)      the reply
    details(state, words)    the full list
    end(state, words, file)  what the chat still does, and the reply after it
    show(folder, parts)      a reply printed between its marks, each line kept for form-design's reply_check.py

Python 3 standard library only.
"""
from __future__ import annotations

import json
import pathlib
import re
import shlex

import chatbuild
import newquestion
import onequestion
import ownheader
import plainyes
import rulelogic
import siblings
import whichorg
import whoopens

LINES, WORDS, STEPS = 10, 180, 5
AFTER_A_CHANGE = 5  # lines
END = "END OF THE REPLY"
ASK_FOR_ALL = "Say \"details\" for field names, values and settings."
HEAD = "Before you share it:"
TRY_IT = "Fill it in once yourself, on a phone too: nothing here has checked how it draws."
EMAILS_ON = "turning the form's emails on"
DETAILS = "-details.txt"  # beside the build's own file


def _some(names, n: int = 2) -> str:
    return onequestion.listed([onequestion.brief(x) for x in dict.fromkeys(map(str, names))], n)


def _parts(row: dict) -> str:
    return f"{_some(row.get('not_there') or row['names'])} {'is' if len(row.get('not_there') or row['names']) == 1 else 'are'} not made yet, so its part of the form does not work as drawn."


def _choices(row: dict) -> str:
    said = [x.partition(" (")[0].rstrip(" :*?") for x in row["names"]]
    return f"Some choices do not show yet, because your org's list does not have them: {_some(said)}."


NOT_READ = "I could not check what people who are not signed in see. If it is a public form, open it signed out first."
SIGNED_OUT = "People who are not signed in"
UNTIL, ATTACHED = "until you give them access.", "I attach the files"
THEIRS = "Its banner is one your org had already by this title: look at it in Preview Form, as I did not read what it shows."  # a chat had to say it itself (issue 826)
GUESTS = "questions a site's guest user cannot read"


def _hidden(names: list, who: str = "People", n: int = 6, signed_in: bool = False) -> str:
    """The questions somebody has to be given access to, by their labels: as many as one line has room for, and the others counted."""
    names, it = list(dict.fromkeys(map(onequestion.named, names))), "it" if len(set(names)) == 1 else "them"
    say = lambda k: f"{who} do not see {_some(names, k)} {UNTIL} {'Ask me to open' if signed_in else 'Ask me how to open'} {it}."  # noqa: E731  a chat cannot open anything for a site's guest user, and nobody may have said who fills it in
    while n > 2 and onequestion.count(say(n)) >= onequestion.LINE:
        n -= 1
    return say(n)


def access(rows: list) -> list[dict]:
    """The follow-ups with who does not see which question said once: what this org's own fields need for everybody, and beside it only what more those who are not signed in do not see."""
    own = next((r for r in rows if r.get("follow_up") == whoopens.ACCESS), None)
    bare = lambda x: str(x).rstrip(" :*?")  # noqa: E731
    known = {bare(x) for x in (own or {}).get("names") or []}
    return [{**r, "names": [x for x in r["names"] if bare(x) not in known], "covered": bool(known)} if r.get("follow_up") == GUESTS and r.get("names") else r for r in rows]


def _guests(row: dict) -> str | None:
    names = row.get("names") or []
    return _hidden(names, SIGNED_OUT) if names else None if row.get("covered") else NOT_READ


# What each follow-up is in one line, the most important first. None: it is no step before sharing, and the full list has it
STEPS_OF = (
    ("new fields", lambda r: f"Some questions are left out until their fields are made: {_some(x.rpartition('.')[2].removesuffix('__c').replace('_', ' ') for x in r['names'])}."),
    ("payment", lambda r: "Online payment is not on yet: people can send the form without paying."),
    ("placeholders", lambda r: f"Tell me what to say in place of {r['words']}."),
    ("rules waiting for new fields", lambda r: "Some questions show to everybody until the missing fields are made."),
    ("Flow Sections", _parts), ("custom LWCs", _parts), ("prefill flow", lambda r: "The flow that fills in its first answers is not on yet."),
    ("update a shared metadata component", lambda r: "A component of yours is not changed yet, so its section shows as it was."),
    (whoopens.ACCESS, lambda r: _hidden(r["names"], signed_in=r.get("signed_in") is True)),
    (GUESTS, _guests),
    ("picklist values", _choices),
    ("pictures to upload and assign", lambda r: f"The {' and the '.join(r.get('not_set') or ['picture'])} {'is' if len(r.get('not_set') or [1]) == 1 else 'are'} not on it. {ATTACHED}, and \"details\" says where they go." if r.get("attach") else
     f"The {' and the '.join(r.get('not_set') or ['picture'])} {'is' if len(r.get('not_set') or [1]) == 1 else 'are'} not on it yet. Say \"details\" for where they go."),
    ("email templates", lambda r: "It sends no email yet. Say \"set up the emails\" and I make them."),
    (EMAILS_ON, lambda r: "Its emails stay off until you turn them on."),
    ("Form Labels", lambda r: "Some words show nothing until their labels are made."),
    ("a header that shows", lambda r: f"Its banner does not show the title {onequestion.brief(r['names'][0])}. Say \"details\" for how to change that."),
    ("what the reused components ask", lambda r: f"{onequestion.brief(r['not_as_designed'][0].partition(':')[0])} differs a little from the canvas, because your own component asks its own questions." if r.get("not_as_designed") else None),
    ("Section Tags", None), ("answers PDF running user", None), ("picklist values by record type", None), ("reusable components", None), ("Flow Tool Kit's default component", None),
    ("the names and values of this build", None),
)


def steps(state: dict, words: dict) -> list[str]:
    """What to do before it is shared, each once. One of a kind nobody wrote a line for is counted, never lost."""
    rows = access(words.get("follow_ups") or [])
    if state.get("placeholders"):
        rows.append({"follow_up": "placeholders", "words": state["placeholders"].partition("your words go: ")[2].partition(". Tell me")[0] or "each placeholder"})
    if any(row.get("follow_up") == "email templates" for row in rows):  # there is nothing to turn on before they are made
        rows = [row for row in rows if row.get("follow_up") != EMAILS_ON]
    out, known = [], {k for k, _ in STEPS_OF}
    of = lambda row: next((k for k in known if str(row.get("follow_up")) == k or k == "a header that shows" and str(row.get("follow_up")).startswith(k)), None)  # noqa: E731
    for kind, say in STEPS_OF:
        out += [x for row in rows if say and of(row) == kind and (x := say(row))]
    other = sum(of(row) is None for row in rows)
    return [*dict.fromkeys(out), *([f"{onequestion.listed([f'{other} more'])} to look at: say \"details\"."] if other else []), *([TRY_IT] if words.get("say_last") else [])]


def made(state: dict, shown: int = 1) -> list[str]:
    """What is in the org now, and as whom it was made. Of a change, `shown` of what it changed, and how many more there are; with none shown, one stands in the first line."""
    org, writes = str(state.get("org") or "your org").split(", through ")[0], [r for r in state["requests"] if r["kind"] != "read" and not r.get("fix")]
    count = lambda kind, word: f"{n} {word}{'' if n == 1 else 's'}" if (n := sum(r.get("object") == kind for r in writes)) else ""  # noqa: E731
    name = state.get("form") or next((r["body"].get("Name") for r in writes if r.get("object") == chatbuild.TEMPLATE), None) or "the form"
    if state.get("updated"):
        if state["updated"] == [ownheader.NOTHING]:
            return [f"Looked at {name} in {org}{whichorg.after(state)}: nothing had to change."]
        said = sorted(state["updated"], key=lambda x: not newquestion.NAMED.search(x))  # what is asked twice now, or stays for them to take off, comes before anything about looks and is never counted (issue 830)
        must = [bool(newquestion.NAMED.search(x)) for x in said]
        shown = max(shown, sum(must)) if shown else 0
        changes = [y if always else onequestion.shorter(newquestion.DOWN.sub("", y), 25) for x, always in zip(said, must) for y in [onequestion.plainly(newquestion.in_short(rulelogic.is_right(x).removeprefix("- ")))]]
        changes = [y if y[-1] in ".!?" else y + "." for y in changes]
        first, rest = changes[:max(shown, 1)], said[max(shown, 1):]
        right = [x for x in rest if rulelogic.only_mended(x)]
        first[-1] += "".join(f" And {onequestion.plainly(x)}." for x in put_right(right))
        left = len(rest) - len(right)
        first[-1] += f" And {left} more change{'' if left == 1 else 's'}." if left > 0 else ""
        start = f"Done, in {org}{whichorg.after(state)}. This changed on {name}:"
        return [start, *(f"- {x}" for x in first)] if shown else [f"{start} {first[0]}"]
    of = onequestion.listed([x for x in (count(chatbuild.PAGE, "page"), count(chatbuild.SECTION, "section")) if x])
    return [f"Built in {org}{whichorg.after(state)}: {name}{f', {of}' if of else ''}. To see it, open the Form Templates tab, then {name}, then Preview Form."]


def put_right(lines: list) -> list[str]:
    """What the plugin put right beside what was asked, by name: a count says nothing of a rule they said yes to."""
    pay = [x for x in lines if rulelogic.WRONG["Payment_Conditions__c"] in x]
    names = [(re.findall(r'"([^"]+)"', x) or [x.split(": ")[0].rsplit(", ", 1)[-1]])[-1] for x in lines if x not in pay]
    return [*([f"{onequestion.listed(names)} show{'s' if len(names) == 1 else ''} to the right people now"] if names else []), *(["the payment is asked of the right people now"] if pay else [])]


def lines(state: dict, words: dict, more=(), ask: str | None = None) -> list[str]:
    """more: what the caller has to say of its own (the library that does not have it yet, the canvas). ask: the one question it has, last."""
    hidden, todo = whoopens.short(state), steps(state, words)
    banner = state.get(ownheader.KEY) or {}
    told = [x for x in (f"Its banner shows {banner['name']}, not {banner['title']}." if banner.get("why") and not banner.get("quiet") and not banner.get("guests") else THEIRS if banner.get("found") and not banner.get("mine") and not banner.get("why") else None,
                       plainyes.not_acted_on(state.get("beside")), *more) if x]
    end = [x for x in (ask,) if x]
    if state.get("updated"):
        return after_a_change(state, hidden, told, todo)
    for n in range(min(STEPS, len(todo)), -1, -1):
        said = [*([hidden] if hidden else []), *made(state), *told, *([HEAD, *(f"- {x}" for x in todo[:n])] if n else []), _details(len(todo) - n), *end]
        if len(said) <= LINES and sum(map(onequestion.count, said)) <= WORDS:
            break
    return said


def _details(left: int) -> str:
    return f"Say \"details\" for {left} more to do, and field names, values and settings." if left else ASK_FOR_ALL


def after_a_change(state: dict, hidden: str | None, told: list, todo: list) -> list[str]:
    """What changed, what could not be done, the canvas, and one line of what to do next: five lines. Who does not see a new question, and what an attached file is for, are always said: the question
    promised the one, and a file with no word beside it says nothing. Any other step gives way first, and is counted; then the change has no line of its own."""
    canvas, notes = [x for x in told if x.startswith("Your canvas: ")], " ".join(x for x in told if not x.startswith("Your canvas: "))
    must = [x for x in todo if UNTIL in x or ATTACHED in x]
    for shown, step, apart in ((1, must or todo[:1], True), (1, must or todo[:1], False), (1, must, True), (0, must, True), (0, must, False)):
        does = f"{HEAD} {' '.join(step)}" if step else ""
        rest = [x for x in ([notes, does] if apart else [f"{notes} {does}".strip()]) if x]
        say = lambda k: [*([hidden] if hidden else []), *made(state, k), *canvas, *rest, _details(len(todo) - len(step))]  # noqa: B023, E731
        if len(say(shown)) <= AFTER_A_CHANGE:
            break
    while shown and shown < len(state["updated"]) and len(say(shown + 1)) <= AFTER_A_CHANGE:
        shown += 1
    return say(shown)


def told(row: dict) -> str:
    """A follow-up in its full words, and the names it is about where the words do not say them."""
    what = row.get("what") or ""
    left = [str(n) for n in row.get("names") or [] if str(n) not in what]
    return f"{what} It is about: {', '.join(left)}.".strip() if left else what


def details(words: dict) -> str:
    return "\n\n".join(str(x) for x in (words.get("say_first"), words.get("open_it"), words.get("reused"), *map(told, words.get("follow_ups") or []), words.get("say_last")) if x) + "\n"


def file_of(file) -> pathlib.Path:
    path = pathlib.Path(file)
    return path.with_name(path.stem + DETAILS)


def keep(words: dict, file) -> str:
    """The full list, written; and the line for the chat that says how it is shown."""
    file_of(file).write_text(details(words), encoding="utf-8")
    return f"When they ask for the details: python3 {shlex.join([str(pathlib.Path(chatbuild.__file__).resolve()), 'details', str(file)])} prints them. Tell them what they ask about, in their words."


def attach(words: dict) -> list[str]:
    return list(dict.fromkeys(str(f) for row in words.get("follow_ups") or [] for f in row.get("attach") or []))


def end(out: dict, state: dict, file) -> dict | None:
    """The answer of a step that finished a form: what the chat does first, without the words the reply has. None for any other answer."""
    words = next((x for x in (out, out.get("then") or {}) if isinstance(x, dict) and (x.get("compared") or {}).get("passed") and "say_first" in x), None)
    if words is None:
        return None
    left = {k: v for k, v in {**out, **words}.items() if k not in ("then", "say_first", "say_last", "open_it", "reused", "follow_ups", "compared", "next", "behind", "library_offer")}
    files = attach(words)
    left.update({**({"attach": files} if files else {}), "details": keep(words, file)})
    if "changeform.py" in str(left.get("canvas")):
        return {"left": {**left, "next": "do canvas: it prints the reply, whole, and that is the one that is sent"}, "reply": None}
    first = [*(["do canvas first"] if "canvas" in left else []), *(["attach each file of attach to the reply"] if files else []), "send the reply below, whole, and nothing of yours beside it"]
    return {"left": {**left, "next": ", then ".join(first)}, "reply": lines(state, words, [words.get("behind")], words.get("library_offer"))}


def show(folder: pathlib.Path, parts: list, mine: bool = False) -> None:
    """The reply, whole, between its marks, and each line of it kept for form-design's reply_check.py (its replycheck.FILE): a chat gave the placeholder line of two
    questions and two replies out in no words at all, though this printed it."""
    words = [str(x) for x in parts if x]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "reply.json").write_text(json.dumps({"lines": [x.strip() for part in words for x in part.split("\n") if x.strip()]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    check = pathlib.Path(siblings.find(str(pathlib.Path(__file__).resolve().parents[1]), "form-design", subdir="scripts", markers=["reply_check.py"])) / "reply_check.py"
    print(f"Before you send the reply below, once: python3 {shlex.join([str(check), str(folder)])} - <<'REPLY' ... your whole reply ... REPLY. It prints READY, or each "
          "line that is left out: only a reply it calls READY is sent.")
    print("The reply, whole, as it is, from its first line; nothing of yours before it, " + ("in it but one line after its first, on what you changed, " if mine else "in it ") + "or after it:\n")
    print("\n\n".join(words) + f"\n{END}")
