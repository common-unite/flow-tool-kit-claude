"""What an answer to the one question says beside yes and no: which form is meant, and what goes in a blank. Python 3 standard library only."""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import re
import shlex

import emailplan as ep  # noqa: E402
import plainyes  # noqa: E402  shared: the one rule for a yes
import emaildiff  # noqa: E402
from emailbase import ADDRESS, A_NUMBER, ME, NUMBER, by_label, in_quotes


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
    return None  # this one, said in other words: the one line says which it is (will_do)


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


def with_their_words(cb, state: dict, words: str, path: pathlib.Path, run) -> dict | None:
    """What is printed in place of an answer that has a number or an address for a blank, or None where the one gate reads it. It goes in the draft, which is then another email than the one the question
    showed: so it is asked about again, and no answer ever writes what no question showed (issue 784). `run`: chatemail's own main, for the draft with it in."""
    open_ones, me = state.get("blanks") or [], f"{ME} all --out {shlex.quote(str(path))}"
    if not open_ones or state["question"].get("answered") or cb.why_not(state, words) is None or not (given := values_said(open_ones, words)):
        return None
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        run(["all", "--out", str(path), *(y for x, v in given for y in (["--contact", v] if x["contact"] else ["--fill", f"{x['blank']}={v}"]))])
    out = json.loads(said.getvalue())
    return {"say_with_it": f"{' and '.join(v for _, v in given)} is in the draft now.", **out,
            "next": (f"nothing was sent, and nothing was refused: the email is another one with that in it, so its question is new. If their answer asks for more than that, it goes in first: {me} <what changes>. " if "ask" in out else "")
                    + str(out.get("next") or "")}


def what_of(state: dict, r: dict) -> list[str]:
    """What the question lists of one change, or the words of an email that is made: never its name alone (issue 784: "only this, as I listed" was said of an email with words the person had not seen)."""
    if listed := [x for x in (state.get("listed") or {}).get(r["step"]) or [] if x.strip()]:
        return listed
    body = r.get("body") or {}
    if r.get("object") != "EmailTemplate" or not body.get("HtmlValue"):
        return []
    return [f"Subject: \"{by_label(str(body.get('Subject') or ''))}\"", "It says: " + " / ".join(by_label(x) for x in emaildiff.lines(body["HtmlValue"]) if x.strip())]


def will_do(cb, state: dict) -> str:
    """All that a yes writes from here, in short, from the requests themselves: each one that is not done yet, by its own title (issue 784)."""
    left = [r for r in state.get("requests") or [] if r["kind"] != "read" and r["step"] not in (state.get("done") or [])]
    says = lambda r, title: ". ".join([title, *(" ".join(x.split()).rstrip(".") for x in what_of(state, r))])  # noqa: E731
    how = lambda r, title: (f"give {title.replace(' for ', ' to ', 1)}" if r.get("object") == "PermissionSetAssignment" else f"give {title}" if r.get("object") == "FieldPermissions" else
                            f"{'change' if r['kind'] == 'update' else 'make'} {title}")
    lines = list(dict.fromkeys(says(r, how(r, title[:1].lower() + title[1:])) for r in left for title in [cb.title(r)]))
    here = next((x for x in state.get("same_name") or [] if x["this_one"]), None)
    blanks = [x["blank"] for x in state.get("blanks") or [] if str(x["blank"] or "").strip()]
    return (f"in {state['org']}, " + "; ".join(lines) + ", as I listed" + (f", for the form made {here['made'].removeprefix('made ')}" if here else "")
            + (f", and leave out what has {' and '.join(blanks)} in it" if blanks else ""))


def with_what_it_does(cb, org, change: dict) -> dict:
    """The change with what its yes writes, kept with its question for the one gate (samechange.does): never told from the question's text."""
    if change.get("question"):
        change["question"]["does"] = [will_do(cb, {**(change.get("keep") or {}), "org": org.words, "requests": change["requests"]})]
    return change


def not_taken(cb, state: dict, error, file: str, words: str) -> dict:
    """An answer that starts nothing, as what to say. It is what a person may well answer, and no failure of anything (issue 732). Whether it asks for a change or says yes in other words is the chat's to
    read: neither writes (issue 784)."""
    out = re.sub(r"-fix(?=\.json'?$)", "", file)  # the file that puts a difference right is written by the command of the other one
    said = cb.samechange.with_file(str(error), state, file).replace("chatbuild.py yes", "chatemail.py go").replace("chatemail.py all", f"{ME} all")
    first, _, rest = said.partition("\n")
    asked = state["question"]
    fills = "".join(f" --contact {in_quotes('<what they say>')}" if x["contact"] else f" --fill {in_quotes(x['blank'] + '=<what they say>')}" for x in state.get("blanks") or [] if str(x["blank"] or "").strip())
    change = f"{ME} all --out {out} <what changes>" + (f" (what they give for a blank:{fills})" if fills else "") + ", once, then the new draft and its question"
    answer = f"their next message, whole, is the answer: {ME} go {file} --question {asked['id']} --words \"<their whole message>\""
    if getattr(error, "whole", None) or isinstance(error, cb.NotThis) and not asked.get("answered"):  # what a yes writes is not what they were last asked about: the question that is open, whole
        return {"ask": asked["text"], "question": asked["id"], "next": f"nothing was sent: that answer is not to this question, or is older than it. Say ask, word for word, and end the turn: {answer}. What they ask for that is not in this one is a "
                f"new ask: {change}"}
    if not isinstance(error, cb.NotTaken):
        return {"tell_them": first, "next": rest or "say tell_them, and end the turn"}
    if asked.get("answered"):
        more = "" if plainyes.is_plain_no(words) else f" If their answer asks for a change, that is a new ask of its own: {change}. What they declined is no longer in it, and of a draft that was never written nothing is: give there all of what they still want."
        return {"tell_them": first, "next": f"say tell_them and end the turn. Do not ask it again.{more}"}
    return {"tell_them": plainyes.one_line(words, will_do(cb, state)) if not plainyes.is_plain(words) else f"{first}\n{rest.splitlines()[-1]}", "question": asked["id"],
            "next": f"nothing was sent. Their answer adds or changes something, or takes an option the question offered: {change}, and say nothing of tell_them. Else say tell_them, word for word, never the list "
                    f"again, and end the turn: {answer}"}
