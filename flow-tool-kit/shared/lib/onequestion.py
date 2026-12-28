"""The one question before anything is written, whatever it is: a new form, a change to one, fields, a permission set, an email, a theme, a build by Claude Code (issues 826 and 827).

About thirty places each worded their own, so one was put right and the next still showed API names, asked two things, or asked again in other words, and the yes was compared with one of them. Here the words
are made once:

    at most MOST short statements, each by the names people see       what would be written, what would not, what will look different
    one line that asks, with the only question mark                   "Shall I build it in <org>?"

    put(says, do, what, org, ...)      {"text", "asks"}: the question, and its own words a yes may say back (plainyes). lead: the short shape of a form and of an email (fit)
    fit(says, used)                    those statements inside LINES, ROOM and LINE: fewer names first, then the least needed line; what does not fit is counted, never left unsaid
    brief(name), shorter(line)         a long name, or a long line, cut to size
    again(question, why)               the very same words, with one line above them that says why
    own(question)                      its words without that line
    with_line(text, line)              one more thing to know, above the line that asks
    folded(lines)                      a line set in under another, as part of it
    named(text)                        an API name said as a person reads it
    listed(names)                      "a, b and c"
    refused(reply)                     the line for a reply that was no plain yes

A caller gives facts; no other script writes a line that asks to go ahead (tests/skills/build-template/test_one_question_827.py). API names, values and how to do something are for the reply after the write.
Python 3 standard library only.
"""
from __future__ import annotations

import re

import plainyes

MOST = 12
LINES, ROOM, LINE = 8, 150, 30  # the short shape: statements, words in all, words in one line. Anybody reads that before a yes, and nobody read twelve long ones (the walk of issue 826)
LEAD = ("I will make this in ", "I will finish this in ", "I will change this on ")  # how a build's question starts
ENOUGH = ((6, 4, 3), (2, 1))  # how many names a statement shows, tried in this order
QUOTED = re.compile(r'("[^"\n]*"|\u201c[^\u201d\n]*\u201d)')
WHY = re.compile(r"\A(?:[^\n]* I ask again:|Changed since I first wrote this: [^\n]*)\n")  # the one line that can stand above it (whatiswritten.Asked.changed)
IN_BRACKETS = re.compile(r" \((?:API name )?(?:\w+\.)?[A-Za-z]\w*_\w+(?:, on [^()]*)?\)")  # an API name after the label it belongs to
A_NAME = re.compile(r"(?<![\w.])(?:\w+?\.)?(?:[A-Za-z]\w*?__)?([A-Za-z]\w*?)__(?:c|mdt|pc|r|e|x)\b|\b[A-Za-z][A-Za-z0-9]*?__([A-Za-z]\w*)|(?<![\w.@/#-])(?![A-Z0-9_]+\b)([A-Za-z]\w*?_\w+)\b(?![\w.-]*@)")


def named(text) -> str:
    """The words with each API name said as a person reads it."""
    return A_NAME.sub(lambda m: re.sub(r"_v\d+$", "", m[1] or m[2] or m[3]).replace("_", " "), IN_BRACKETS.sub("", str(text or "")))


def plainly(text) -> str:
    """The same with no question mark but in somebody's quoted words: a question has one, at its end."""
    return "".join(x if x[:1] in ('"', "\u201c") and len(x) > 1 else re.sub(r"\?+(?=[\s'\u2019,;:.)]|$)", "", re.sub(r"\?+(?=\s+[A-Z])", ".", x)) for x in QUOTED.split(named(text))).strip()


def listed(names, most: int = 0) -> str:
    names = [str(x) for x in names]
    names = [*names[:most], f"{len(names) - most} more"] if most and len(names) > most + 1 else names
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else ""


def count(text) -> int:
    return len(str(text or "").split())


def brief(name, most: int = 7) -> str:
    found = str(name or "").strip().rstrip(" :*?").split()
    if len(found) <= most:
        return " ".join(found)
    cut = " ".join(found[:most])
    whole = cut[:cut.rfind("(")].strip() if cut.count("(") > cut.count(")") else ""  # never half of what stands in brackets
    return (whole or cut).rstrip(",;:.") + "..."


PARTS = r"; |, (?=its? )"  # what one thing has of its own in a list of changes
BRACKETED = re.compile(r"\([^()]*\)")
SHORT_WORD = re.compile(r"(?:^|\s)(?:[A-Za-z]{1,2}|(?i:dept|assoc|inc|corp|univ|prof|natl|intl|jr|sr))\.$")  # "St. Mary", "J. Doe", "Spring Dept. Form": no sentence ends there


def _apart(text: str, mark: str) -> list[str]:
    """The text at each `mark`, never inside somebody's quoted words or brackets."""
    out, at = [], 0
    for m in re.finditer(mark, text):
        so_far = text[at:m.start()]
        if not (so_far.count('"') % 2 or so_far.count("(") > so_far.count(")") or SHORT_WORD.search(so_far)):
            out.append(so_far)
            at = m.end()
    return [*out, text[at:]]


def sentences(line: str, most: int = LINE - 1) -> list[str]:
    """A long line as several, each of whole sentences."""
    out: list = []
    for x in _apart(line, r"(?<=\.)\s+(?=[A-Z])") if count(line) > most else [line]:
        if out and count(f"{out[-1]} {x}") <= most:
            out[-1] = f"{out[-1]} {x}"
        else:
            out.append(x)
    return out


def shorter(line: str, most: int = LINE - 1) -> str:
    """A line inside `most` words: what stands in brackets gives way first, whole, then whole parts of it, and how many more there are. One part alone that is longer keeps its first whole clauses, and one that has none stays as it is: no line ends in the
    middle of what it says."""
    if count(line) <= most:
        return line
    said = QUOTED.split(line)
    for x in sorted((m[0] for part in said[::2] for m in BRACKETED.finditer(part) if count(m[0]) > 2), key=count, reverse=True):
        said = [part if n % 2 else part.replace(x, "(and more)", 1) for n, part in enumerate(said)]
        if count(whole := "".join(said)) <= most:
            return whole
    if not (cut := _parts_of(line, most)):
        return line
    for n in (7, 5, 3):
        if ":" not in line or ":" in cut:
            return cut
        fewer = QUOTED.sub(lambda m: f"{m[0][0]}{brief(m[0][1:-1], n)}{m[0][-1]}" if count(m[0]) > n else m[0], line)  # its place alone would be left, and nothing of what it is: the words it quotes give way
        cut = fewer if count(fewer) <= most else _parts_of(fewer, most) or cut
    return cut if ":" in cut else fewer


def _parts_of(line: str, most: int) -> str:
    """The whole parts of a line there is room for, and how many more there are. "" when not one clause of it fits."""
    parts, kept = _apart(line, PARTS), []
    while parts and count("; ".join([*kept, parts[0]])) <= most - 3:
        kept.append(parts.pop(0))
    if not kept:
        clauses = _apart(parts.pop(0), ", ")
        while clauses and count(", ".join([*kept, clauses[0]])) <= most - 5:
            kept.append(clauses.pop(0))
        if not kept:
            return ""
        kept = [", ".join(kept) + ", and more" * bool(clauses)]
    return "; ".join(kept) + (f"; and {len(parts)} more." if parts else "")


def spread(line: str, most: int = LINE - 1) -> list[str]:
    """A long line as several, each of whole parts of it."""
    out: list = []
    for part in _apart(line, PARTS) if count(line) > most else [line]:
        if out and count(f"{out[-1]}; {part}") <= most:
            out[-1] = f"{out[-1]}; {part}"
        else:
            out.append(part)
    return [x[:1].upper() + x[1:] for x in out]


def _within(say, names: int):
    """A statement with as many names as one line has room for, and the others counted."""
    given = say(names)
    while names > 1 and isinstance(given, str) and count(given) >= LINE:
        names -= 1
        given = say(names)
    return given


def MORE(n: int) -> str:  # noqa: N802
    return f"And {n} more thing{'' if n == 1 else 's'}: ask, and I list every one."


def fit(says, used: int = 0, most: int = LINES) -> list[str]:
    """says: (rank, statement) each, the statement a text or what gives one text or several for a number of names. Rank 0 is written by the yes, or changes what the person decides: it stays. Of the
    others the highest goes first, before fewer than three names are said, and what is left out is counted. Each line has a dash of its own, which counts as a word does.
    most: the lines there are when anything of rank 3 or over, which is beside the yes, stands among them."""
    says = [(rank, x if callable(x) else (lambda n, x=x: x)) for rank, x in says]
    least = sorted((n for n, (rank, _) in enumerate(says) if rank), key=lambda n: (says[n][0], n))
    room = lambda lines: used + sum(count(x) + 1 for x in lines)  # noqa: E731
    for many in ENOUGH:
        for keep in range(len(least), -1, -1):
            for names in many:
                given = [(_within(x, names), not rank or n in least[:keep]) for n, (rank, x) in enumerate(says)]
                made = [shorter(z) for x, stays in given if stays for line in ([x] if isinstance(x, str) else x or []) if (y := plainly(line)) for z in sentences(y)]
                gone = sum(bool(x) and not stays for x, stays in given)
                made += [MORE(gone)] * bool(gone)
                if len(made) <= (most if any(bool(x) and stays and rank > 2 for (x, stays), (rank, _) in zip(given, says)) else LINES) and room(made) <= ROOM:
                    return made
    made = made[:-1] if gone else made
    kept, left = made[:LINES - 1], made[LINES - 1:]
    while kept and room(kept) + 12 > ROOM:
        left.append(kept.pop())
    return [*kept, MORE(len(left) + gone)]


def _statements(says, most: int = MOST) -> list[str]:
    """Each once, and under each heading once: two forms may each get the same email. What is over the most goes in one line, so that nothing a yes writes is left out of it."""
    seen, under = {}, ""
    for x in (plainly(line) for item in says for line in str(item or "").split("\n")):
        under = under if x.startswith("-") else x
        if x and x != "-":
            seen.setdefault((under, x), x)
    lines = list(seen.values())
    if len(lines) <= most:
        return lines
    rest = [x.removeprefix("- ").rstrip(".") for x in lines[most - 1:]]
    return [*lines[:most - 1], "Also: " + "; ".join(rest) + "."]


def put(says, do: str, what: str = "it", org: str = "", of=(), names=(), by_name: bool = False, lead: str = "", most: int = LINES) -> dict:
    """says: the statements. do, what, org: "Shall I <do> <what> in <org>?". of: what the thing is ("form", "email"), names: what people call it. A yes may say those back, and nothing else.
    by_name: the yes has to name the org, and the last statement says so. lead: the line above the statements, which are then (rank, statement) as `fit` takes them. most: as `fit` has it."""
    bare = re.split(r" \((?:a |production)", org)[0]
    act = " ".join(x for x in (do, plainly(what)) if x)
    asks = {"do": do, "says": act, "what": [*of, *([re.sub(r"^(?:the|this|that|these|those) ", "", what)] if what not in ("", "it", "them") else [])], "names": [x for n in names for x in (plainly(n),) if x],
            "orgs": [x for x in dict.fromkeys((org, org.split(", through ")[0], bare)) if x],
            "kind": "test" if "(a sandbox" in org else "production" if "(production)" in org else None}
    if by_name:
        asks["by_name"] = [bare]
        says = [*_statements(says, MOST - 1), f'To go ahead, name the org in your yes: "yes, {bare}".']
    last = f"Shall I {act}{f' in {org}' if org else ''}?"
    if lead:
        last = f"Shall I {act} in {org.split(', through ')[0]}?" if org else last
        return {"text": "\n".join([lead, *(f"- {x}" for x in fit(says, count(lead) + count(last), most)), last]), "asks": asks}
    return {"text": "\n".join([*(says if by_name else _statements(says)), last]), "asks": asks}


def folded(lines) -> list[str]:
    """One statement for each thing: a line that is set in under another is part of it."""
    out: list = []
    for line in (x for item in lines for x in str(item or "").split("\n") if x.strip()):
        if line.startswith("  ") and out:
            out[-1] = f"{out[-1].rstrip('.')}{'' if out[-1].endswith(':') else ';'} {line.strip()}"
        else:
            out.append(line)
    return out


def own(question) -> str:
    return WHY.sub("", str((question or {}).get("text") if isinstance(question, dict) else question or ""))


def again(question: dict, why: str) -> dict:
    """why: one line, a whole sentence. The words under it are the ones that were asked."""
    return {**{k: v for k, v in question.items() if k != "heard"}, "text": f"{' '.join(plainly(why).split()).rstrip('.')}. I ask again:\n{own(question)}"}


def refused(reply) -> str:
    said = plainyes.quoted(reply)
    return f"You said \"{said}\", which is more than a yes to this question, so nothing was written" if said else "There was no answer, so nothing was written"


def with_line(text: str, line: str) -> str:
    """One more thing to know, above the line that asks; after the words where nothing is asked."""
    *above, last = str(text).split("\n")
    line = f"- {line}" if last.endswith("?") and above and above[-1].startswith("- ") else line
    if len(above) >= MOST and last.endswith("?"):
        above[-1], line = "", f"{above[-1]} {line}"
        above.pop()
    return "\n".join([*above, plainly(line), last]) if last.endswith("?") else f"{text} {line}"


def lines(question) -> list[str]:
    """Its statements, without the line that asks."""
    return own(question).split("\n")[:-1]
