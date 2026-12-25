"""What an answer to the one question says beside yes and no: which form is meant, and what goes in a blank. Python 3 standard library only."""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import re
import shlex

import emailplan as ep  # noqa: E402
from emailbase import ADDRESS, A_NUMBER, DIFFERS, ME, NUMBER, WORDS, in_quotes, shown, told, words


MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
A_FORM = r"(?:\s+(?:one|form|version|application|record)\b)"
OLD_ONE, OTHER_ONE = re.compile(rf"\b(?:oldest|older|old|earlier|original|previous){A_FORM}|\b(?:oldest|older)(?=\W*$)|\bmade first\b", re.I), re.compile(rf"\bother{A_FORM}|\bthe other(?=\W*$)", re.I)
NEW_ONE = re.compile(rf"\b(?:newest|newer|new|latest|most recent){A_FORM}|\b(?:newest|newer|latest|most recent)(?=\W*(?:$|,))|\bmade last\b", re.I)
PLACES = ("first", "second", "third", "fourth", "fifth", "sixth")
IN_A_ROW = re.compile(rf"\b(?:({'|'.join(PLACES)}|last)|([1-9])(?:st|nd|rd|th)){A_FORM}|\b(?:form|number|option)\s+([1-9])\b", re.I)
LEFT_ALONE = re.compile(r"\b(?:leave|keep|ignore|not|never|don'?t|do not|without)\b[^.;!?]*$", re.I)
AS_IT_IS = re.compile(r"\s*(?:(?:can|should|will|must)\s+)?(?:stays?|remains?|is (?:left|fine|not)|as it is|alone)\b", re.I)


def made_words(made: str) -> str:
    """How a person writes the day and the time a form was made, as a pattern."""
    at = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", made or "")
    if not at:
        return r"(?!)"
    month = MONTHS[int(at[2]) - 1]
    name, day = rf"{month[:3]}(?:{month[3:]})?\.?", rf"0?{int(at[3])}(?:st|nd|rd|th)?"
    clock = rf"(?:,? (?:at )?{at[4]}:{at[5]}(?: ?UTC)?)"
    return rf"(?:\b(?:on )?(?:the one |the form )?(?:made )?(?:on )?(?:{at[1]}-{at[2]}-{at[3]}|{name} {day}(?:,? {at[1]})?|{day} (?:of )?{name}(?: {at[1]})?){clock}?|\b{at[4]}:{at[5]}(?: ?UTC)?)(?!\d)"


def which_said(cb, state: dict, words: str, file: str = "email.json") -> dict | None:
    """What an answer that says which form, where several have the name, leads to; None for every other answer, which the one yes function reads. It is neither a
    yes nor a refusal: nothing is sent on it, and the question stays open (issue 732, with the yes of issue 723)."""
    ones = state.get("same_name") or []
    if sum(x["this_one"] for x in ones) != 1 or (state.get("question") or {}).get("answered"):
        return None
    words = str(words or "").replace("\u2019", "'")
    order = sorted(ones, key=lambda x: (x["created"], x["id"]))
    here, others = next(x for x in ones if x["this_one"]), [x for x in ones if not x["this_one"]]
    said, spans = set(), []  # the forms the answer points to, and where

    def points(pattern, to) -> None:
        for m in re.finditer(pattern, words, re.I) if isinstance(pattern, str) else pattern.finditer(words):
            before = LEFT_ALONE.search(words[:m.start()])
            after = AS_IT_IS.match(words, m.end())
            spans.append((before.start() if before else m.start(), after.end() if after else m.end()))
            if not before and not after:
                said.update(x["id"] for x in to)
    older = [x for x in order if x is not here and order.index(x) < order.index(here)]
    points(OLD_ONE, [order[0]] if len(order) == 2 or re.search(r"\b(?:oldest|made first|original)\b", words, re.I) else older or [order[0]])
    points(NEW_ONE, [order[-1]])
    points(OTHER_ONE, others)
    shown, unclear = [here, *others], []  # as the question has them: this one, then the others
    for m in IN_A_ROW.finditer(words):
        at = PLACES.index(m[1].lower()) if m[1] and m[1].lower() != "last" else -1 if m[1] else int(m[2] or m[3]) - 1
        if at < len(ones):  # the place in the question, and the place by when each was made: where they differ, only the person knows
            either = {x[at]["id"]: x[at] for x in ((shown,) if m[3] else (shown, order))}
            points(re.escape(m[0]), list(either.values()))
            unclear += list(either.values()) if len(either) > 1 else []
    for x in ones:
        points(rf"\b{re.escape(x['id'][:15])}\w*", [x])
        alike = [o for o in ones if o["created"][:10] == x["created"][:10]]
        for m in re.finditer(made_words(x["created"]), words, re.I):
            if len(alike) == 1 or x["created"][11:16] in m[0]:
                points(re.escape(m[0]), [x])
    if not spans or re.search(r"\b(?:delete|remove|rename|deactivate)\b", words, re.I):
        return None
    meant = [x for x in ones if x["id"] in said]
    if meant and (here not in meant or unclear):
        if len(meant) == 1:
            return {"form_id": meant[0]["id"], "next": f"they mean another form of this name, so this question is over and nothing was sent. Run {ME} all --out {file} --form-id {meant[0]['id']} "
                                                        "and ask the question it prints. It is no refusal: say nothing about a yes"}
        return {"tell_them": "Which one do you mean? " + " ".join(f"The one {x['made']}, {x['emails']}." for x in meant),
                "next": "say tell_them, and end the turn. On their answer, " f"{ME} all --out {file} --form-id " "<its id>: " + ", ".join(f"{x['id']} {x['made']}" for x in meant)}
    if cb.why_not(state, words) is None:
        return None  # a yes that says which form as well: the yes function takes it, whole
    rest = words
    for a, b in sorted(spans, reverse=True):
        rest = rest[:a] + rest[b:]
    why = cb.why_not(state, rest) if re.search(r"\w", rest) else None
    if why and not why.startswith("There is no yes"):
        return None  # something else in it speaks against the list, and that is what the yes function says
    return {"tell_them": f"That is the one this is for, {here['made']}. {cb.ask_short(state)}", "question": state["question"]["id"],
            "next": f"say tell_them, and end the turn: nothing was sent and nothing was refused. Their next message is the answer: the same go command, with --question {state['question']['id']}"}


# What an answer may say to leave a blank out, or to fill it, and be the go-ahead the question says it is (issue 732: "Leave that line out." was shown as a failed step, and the yes was asked
# for again). Only these, and a yes beside them: the shared reader of a yes judges the whole answer with them (yes_to's "alone"), so one word more is no go-ahead.
def left_out(open_ones: list[dict]) -> list[str]:
    """Every way to leave out all the blanks there are: "it" is said of one, "them" of several."""
    if not open_ones:
        return []
    one, two = len(open_ones) == 1, len(open_ones) == 2
    kinds = {x["kind"] for x in open_ones}
    nouns = ["line", "sentence", *(["number", "phone number", "phone line"] if kinds == {NUMBER} else ["address", "email address", "contact"] if kinds == {ADDRESS} else ["blank"])]
    things = ["it", "that", "this", "that one", *(f"{a} {n}" for a in ("the", "that") for n in nouns)] if one else \
        ["them", "them all", "all of them", "those", "these", *(["both", "both of them", "them both"] if two else []), *(f"{a} {n}s" for a in ("the", "those", "these", "both" if two else "all", "all the") for n in ("line", "sentence", "blank"))]
    said = [w for x in things for w in (f"leave {x} out", f"leave out {x}", f"leaving {x} out", f"go ahead without {x}", f"go without {x}", f"without {x}", f"create {'it' if one else 'them'} without {x}",
                                        *((f"skip {x}", f"omit {x}", f"drop {x}") if " " in x and x not in ("them all", "all of them", "both of them", "them both") else ()))]  # "drop it" may be all of it
    return [f"{a}{w}{b}" for w in said for a in ("", "just ", "you can ") for b in ("", " then")]


def filled_in(blank: dict, value: str) -> list[str]:
    """Every way to give one blank its number or its address."""
    own = blank["blank"].strip("[]").strip()
    nouns = [*(["number", "phone", "phone number"] if blank["kind"] == NUMBER else ["address", "email", "email address", "contact", "contact address"]), *([own] if own else [])]
    acts = ["use", "put", "put in", "add", "fill in", *(["call", "with"] if blank["kind"] == NUMBER else ["write to", "email", "contact", "with"])]
    return [value, *(f"{a} {value}" for a in ("it's", "it is", "that's", "that is", "that would be", *acts)), f"put {value} in", f"put {value} there", f"use {value} there",
            *(f"{a}{n} {b} {value}" for a in ("", "the ", "our ", "my ", "that ") for n in nouns for b in ("is", "should be")), *(f"{value} is {a} {n}" for a in ("the", "our") for n in nouns),
            *(f"{a} {n} {value}" for a in ("use", "with", "add") for n in nouns)]


A_DATE = re.compile(r"\d{4}-\d\d-\d\d")


def values_said(open_ones: list[dict], words: str) -> list[tuple[dict, str]]:
    """[(a blank, the one number or address this answer has for it)]; none where there are two of either, or two blanks for one."""
    out = []
    address = ep.addresses.one_in(words)[0]
    numbers = {m[0].strip(" .-") for m in A_NUMBER.finditer(re.sub(r"\S+@\S+", " ", words)) if sum(c.isdigit() for c in m[0]) >= 7 and not A_DATE.search(m[0])}
    for kind, value in ((NUMBER, numbers.pop() if len(numbers) == 1 else None), (ADDRESS, address)):
        mine = [x for x in open_ones if x["kind"] == kind]
        if value and len(mine) == 1:
            out.append((mine[0], value))
    return out


def as_plain(cb, state: dict, words: str) -> bool:
    """Whether the answer is a yes, or leaves every blank out, and says nothing more."""
    return bool(cb.yes_pattern(state).match(cb.without_org(cb.plain(words), cb.org_names(state), cb.repeats(state))))


def only_filled(old: dict, new: dict, values: list[str]) -> bool:
    """Whether a draft with its blanks filled asks for the very changes the question named: the same requests, but for the words of its emails, and no other line in the list."""
    def bare(state):
        return [{**r, "body": {k: v for k, v in (r.get("body") or {}).items() if k not in ("Subject", "HtmlValue")}} if r.get("object") == "EmailTemplate" else r for r in state["requests"]]
    was, now = old["question"]["text"].splitlines(), new["question"]["text"].splitlines()
    of_blanks = {x["asked"] for x in old["blanks"]}
    gone = [x for x in was if x not in now and x not in of_blanks and not x.startswith("Tell me ")]
    more = [x for x in now if x not in was and not (x.startswith(DIFFERS) and any(v in x for v in values))]
    return not gone and not more and not new.get("blanks") and json.dumps(bare(old), sort_keys=True) == json.dumps(bare(new), sort_keys=True)


def with_their_words(cb, state: dict, words: str, path: pathlib.Path, run) -> tuple[dict | None, dict | None]:
    """An answer to a question that has blanks: (the state their yes is recorded in, None) or (None, what is printed in its place). A number or an address goes in; where it fills every
    blank and the shared reader of a yes finds nothing else in the answer, that is the go-ahead, for the changes the question named and no other. `run`: chatemail's own main, for the draft with it in."""
    open_ones, me = state.get("blanks") or [], f"{ME} all --out {shlex.quote(str(path))}"
    if not open_ones or state["question"].get("answered") or as_plain(cb, state, words):
        return state, None
    given = values_said(open_ones, words)
    if not given and cb.NO.match(words.strip().replace("\u2019", "'")):
        if not any(cb.plain(x) in cb.plain(words) for x in left_out(open_ones)):
            return state, None  # a no to all of it
        return None, {"tell_them": f"Nothing is sent yet. {next(x for x in state['question']['text'].splitlines() if x.startswith('Tell me '))}", "question": state["question"]["id"],
                      "next": "say tell_them, and end the turn: \"no\" and the blank in one answer can be read two ways. Their next message is the answer: the same go command"}
    if not given:
        free = [x["blank"] for x in open_ones if x["kind"] == WORDS]
        if not free:
            return state, None
        return None, {"still_open": free, "question": state["question"]["id"],
                      "next": f"nothing was sent, and nothing was refused. What their answer says for {' and '.join(free)}, and whatever else it asks for, goes in now: {me} "
                              + " ".join(f"--fill {in_quotes(b + '=<what they say>')}" for b in free) + " <what else changes>, once, then the new draft and its question. It says nothing for it: ask what goes there, or whether to leave it out, and end the turn"}
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        run(["all", "--out", str(path), *(y for x, v in given for y in (["--contact", v] if x["contact"] else ["--fill", f"{x['blank']}={v}"]))])
    out, every = json.loads(said.getvalue()), len(given) == len(open_ones)
    alone = [p for x, v in given for p in filled_in(x, v)]
    trial = {**state, "yes_to": {**state["yes_to"], "alone": alone}}
    new = cb.load(path) if "ask" in out else None
    if new and every and cb.why_not(trial, words) is None and only_filled(state, new, [v for _, v in given]):
        told = [f"{x['blank'].strip('[]').capitalize() or 'Who to write to'}: {v}, as you said it." for x, v in given]
        return cb.sealed({**trial, **{k: new[k] for k in ("requests", "ids", "hand_over") if k in new}, "then_say": [*told, *(new.get("then_say") or [])]}), None
    why = "one more blank is open" if not every else "their answer has more in it than that, or the list is another one with it"
    return None, {"say_with_it": f"{' and '.join(v for _, v in given)} is in the draft now.", **out,
                  "next": (f"nothing was sent, and nothing was refused: {why}. What else they asked for goes in first: {me} <what changes>. " if new else "") + str(out.get("next") or "")}


def not_taken(cb, state: dict, error, file: str) -> dict:
    """An answer that starts nothing, as what to say. It is what a person may well answer, and no failure of anything (issue 732)."""
    first, _, rest = str(error).replace("<this file>", file).replace("chatbuild.py yes", "chatemail.py go").partition("\n")
    if not isinstance(error, cb.NotTaken):
        return {"tell_them": first, "next": rest or "say tell_them, and end the turn"}
    if state["question"].get("answered"):
        return {"tell_them": first, "next": "say tell_them and end the turn. Do not ask it again"}
    return {"tell_them": f"{first}\n{rest.splitlines()[-1]}", "question": state["question"]["id"],
            "next": f"they asked for a change in that answer: {ME} all --out {file} <what changes>, then the new draft and its question. Else say tell_them, word for word, never the list again, and end the "
                    f"turn: their next message, whole, is the answer: {ME} go {file} --question {state['question']['id']} --words \"<their whole message>\""}
