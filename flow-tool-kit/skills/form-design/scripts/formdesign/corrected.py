"""Every refusal of a compact spec carries the lines that put it right, and a corrected spec is written beside the one it was run with (issue 741).

A live chat was told to "type the source id of its first question on the line under it", typed it, and was refused for the same line again. Now a
refusal is a Refusal: its words, and the ways to put it right, each a list of edits of the spec's own lines. With one way that loses nothing the
spec typed, the run applies it and checks the whole spec again before it says so. One that only takes something out is shown, never applied.
Nor is a guess at what an answer means: a close choice, another number, a "not" more or less. With several, the choice is the person's or the chat's: each is printed as the exact lines to
write. With none, nothing in the spec or the source holds the answer (the person's own dates, a file that was not read), and the refusal says it.

    errors.append(refuse("line 9: ...", [word(9, "| onse", "once")]))
    spec, done, left = settle(text, errors, check)

Python 3 standard library only.
"""
from __future__ import annotations

import collections
import difflib
import re

FILE = "spec-corrected.txt"


class Refusal(str):
    """An error's words, with `ways`: the lists of edits that each put it right."""
    ways: list = []
    guess = False  # its ways are what was perhaps meant: the person's to choose, also when there is one


def refuse(words: str, *ways) -> Refusal:
    out = Refusal(words)
    out.ways = [w for w in ways if w]
    return out


def ask(words: str, *ways) -> Refusal:
    """A refusal whose ways each give a rule another question or another answer: printed to choose from, never applied."""
    out = refuse(words, *ways)
    out.guess = True
    return out


# ---- the edits: each names a line of the spec as it was written
def word(line, old, new=None) -> tuple:
    """One "| setting" of a line: another in its place, none, or (old None) one more."""
    return ("word", line, old, new)


def ref(line, new: str) -> tuple:
    """What a line starts with: the question it names, or its title after "section:" or "page:"."""
    return ("ref", line, new)


def cut(line) -> tuple:
    return ("cut", line)


def head(key: str, value) -> tuple:
    """A head line, written, replaced or (None) taken out."""
    return ("head", key, value)


def own(page_line, title: str, question) -> tuple:
    """A question in a section of its own at the end of a page; those of one title share it."""
    return ("own", page_line, title, str(question))


def end(*lines) -> tuple:
    """Whole lines after the spec's last."""
    return ("end", *lines)


def body(*lines) -> tuple:
    """Every page, section, question and drop line written again."""
    return ("body", *lines)


START = re.compile(r"^(\s*(?:page|section|drop)\s*:)?(.*)$", re.I)


def _parts(raw: str) -> tuple[str, list]:
    start, rest = START.match(raw).groups()
    return start or "", [p.strip() for p in rest.split("|")]


def _joined(start: str, parts: list) -> str:
    return f"{start.rstrip()} {' | '.join(parts)}".strip() if start else " | ".join(parts)


def apply(text: str, edits: list) -> str:
    """The spec with these edits, each on the line it names; one that finds nothing there changes nothing."""
    raw = text.splitlines()
    now, after, more, gone = {n: line for n, line in enumerate(raw, 1)}, {}, [], set()
    first = next((n for n, line in now.items() if re.match(r"\s*(page|section|drop)\s*:", line, re.I)), len(raw) + 1)
    pages = [n for n, line in now.items() if re.match(r"\s*page\s*:", line, re.I)]
    heads: list = []
    for edit in edits:
        kind, at = edit[0], edit[1] if len(edit) > 1 else None
        if kind == "cut":
            gone.add(at)
        elif kind == "ref" and at in now:
            start, parts = _parts(now[at])
            now[at] = _joined(start, [edit[2], *parts[1:]])
        elif kind == "word" and at in now:
            start, parts = _parts(now[at])
            old, new = edit[2], edit[3]
            spot = next((n for n, p in enumerate(parts) if n and old is not None and p == old), None)
            if old is None:
                parts += [new] if new not in parts else []
            elif spot is not None:
                parts[spot:spot + 1] = [new] if new and new not in parts else []
            now[at] = _joined(start, parts)
        elif kind == "head":
            key, value = at, edit[2]
            here = [n for n, line in now.items() if n < first and line.partition(":")[0].strip().lower() == key]
            gone.update(here if value is None else here[:-1])
            if value is not None and here:
                now[here[-1]] = f"{key}: {value}"
            elif value is not None and f"{key}: {value}" not in heads:
                heads.append(f"{key}: {value}")
        elif kind == "own":
            page = max([n for n in pages if n <= (at or 0)], default=pages[-1] if pages else len(raw))
            last = min([n for n in pages if n > page], default=len(raw) + 1) - 1
            while last > page and (last in gone or not now[last].strip() or re.match(r"\s*drop\s*:", now[last], re.I)):
                last -= 1
            group = after.setdefault(last, {}).setdefault(edit[2], [])
            group += [edit[3]] if edit[3] not in group else []
        elif kind == "end":
            more += [line for line in edit[1:] if line not in more]
        elif kind == "body":
            gone.update(n for n in now if n >= first)
            more += list(edit[1:])
    out: list = []
    for n, line in now.items():
        if n == first:
            out += heads
        out += [] if n in gone else [line]
        for title, ids in after.get(n, {}).items():
            out += [f"section: {title}", *ids]
    return "\n".join([*out, *(heads if first > len(raw) else []), *more]) + "\n"


def lines(text: str, edits: list) -> list[str]:
    """The lines a way writes, as they are typed: what is new in the spec, and what is taken out of it."""
    before, after = text.splitlines(), apply(text, edits).splitlines()
    said = [d for d in difflib.ndiff(before, after) if d[:2] in ("- ", "+ ") and d[2:].strip()]
    new = [d[2:].strip() for d in said if d[0] == "+"]
    cuts = {before[e[1] - 1].strip() for e in edits if e[0] == "cut" and isinstance(e[1], int) and e[1] <= len(before)}
    return [f"write: {line}" for line in new] + [f"take out: {d[2:].strip()}" for d in said if d[0] == "-" and (not new or d[2:].strip() in cuts)]


LISTED = {"prefill": ";", "brand": ";", "objects": ",", "signers": ",", "add": ","}  # a head line of several entries, each its own
LESS = (None, "always", "new", "text")  # what a setting is replaced by when nothing was meant: the setting is gone


def stated(text: str) -> collections.Counter:
    """Everything a spec says, each with whose it is: a head line's entries; a page's, a section's and a question's title or id with each setting; what
    a page or a section says of the questions on it; each drop with its reason."""
    out: collections.Counter = collections.Counter()
    page, section, body = "", "", False
    over: dict = {"page": [], "section": []}
    for raw in text.splitlines():
        start, parts = _parts(raw)
        kind, name, opts = start.partition(":")[0].strip().lower(), parts[0], parts[1:]
        if not raw.strip():
            continue
        if kind == "page":
            body, page, section = True, name, ""
            over = {"page": opts, "section": []}
        elif kind == "section":
            body, section, over["section"] = True, name, opts
        elif kind != "drop" and not body:
            key, _, value = raw.partition(":")
            key = key.strip().lower()
            out.update((key, x.strip()) for x in (value.split(LISTED[key]) if key in LISTED else [value]))
            continue
        else:
            kind = kind or "question"
        out.update([((kind, name), ""), *(((kind, name), o) for o in opts)])
        if kind == "question":
            out.update(((kind, name), f"{where}: {o}") for where, held in over.items() for o in held if not o.lower().startswith("button "))
    return out


def loses(text: str, way: list) -> bool:
    """True when something the spec says is not in the corrected one, on the same page, section or question (a rule, a button, a required, a mapping, a
    title): such a correction is shown to the chat, never made for it. A setting nothing reads, put right by the one it was meant to be, is said still."""
    renamed = apply(text, [e for e in way if e[0] == "ref"])
    lost = stated(renamed) - stated(apply(text, way))
    for e in way:
        if e[0] == "word" and e[3] in LESS and (e[2] is not None or e[3] == "always"):
            return True
        if e[0] == "word" and e[2] is not None:
            start, parts = _parts(renamed.splitlines()[e[1] - 1])
            kind = start.partition(":")[0].strip().lower() or "question"
            lost -= collections.Counter([((kind, parts[0]), e[2])])
            lost = collections.Counter({k: n for k, n in lost.items() if kind == "question" or k[1] != f"{kind}: {e[2]}"})
        elif e[0] == "head" and e[2] is not None:
            entries = lambda t: [k for k in stated(t).elements() if k[0] == e[1]]  # noqa: E731
            if (e[1], e[2]) in (("payment", "always"), ("library", "none")) and entries(text) or len(entries(apply(text, way))) < len(entries(text)):
                return True
            lost = collections.Counter({k: n for k, n in lost.items() if k[0] != e[1] and k[1] != e[2]})
    return bool(lost)


NUMBER = re.compile(r"[-+$<>]*\d[\d.,]*%?")
NOT = re.compile(r"\b(?:not|no|non|never|without|except)\b|n't\b")


def another(old, new) -> bool:
    """Whether two wordings differ in a number, a sign or a "not": near as they look, they say two things ("child_1", "child_2")."""
    old, new = (re.sub("[\u2010-\u2014]", "-", str(x)).casefold() for x in (old, new))
    words = [set(re.findall(r"[^\W\d_]+", x)) for x in (old, new)]
    turned = any(f"{p}{w}" in b for a, b in (words, words[::-1]) for w in a for p in ("un", "non", "dis", "in", "im"))
    return NUMBER.findall(old) != NUMBER.findall(new) or len(NOT.findall(old)) != len(NOT.findall(new)) or turned


def guessed(text: str, way: list) -> bool:
    raw = text.splitlines()
    for e in way:
        if e[0] == "word" and e[2] is not None and e[3] is not None and another(e[2], e[3]):
            return True
        if e[0] == "ref" and isinstance(e[1], int) and e[1] <= len(raw) and another(_parts(raw[e[1] - 1])[1][0], e[2]):
            return True
        if e[0] == "head" and e[2] is not None:
            was = next((line.partition(":")[2] for line in raw if line.partition(":")[0].strip().lower() == e[1]), None)
            if was is not None and another(was, e[2]):
                return True
    return False


def applies(text: str, error) -> bool:
    """Whether a refusal's correction is made for the chat: its one way, which is no guess about an answer and loses nothing the spec says."""
    ways = getattr(error, "ways", [])
    return len(ways) == 1 and not error.guess and not loses(text, ways[0]) and not guessed(text, ways[0])


ROUNDS = 60  # one refusal at a time: putting one right often ends others that only came of it


def settle(text: str, errors: list, check) -> tuple[str, list, list]:
    """(the corrected spec, [(refusal, the lines that put it right)], the refusals left): each refusal with one answer that loses nothing in turn, `check(text)` running
    the whole spec again after it. The spec is "" when none had one."""
    now, done, tried = text, [], set()
    for _ in range(ROUNDS):
        error = next((e for e in errors if applies(now, e) and (str(e), now) not in tried), None)
        if error is None:
            break
        tried.add((str(error), now))
        after = apply(now, error.ways[0])
        if after == now:
            continue
        done.append((error, lines(now, error.ways[0])))
        now, errors = after, check(after)
    return ("" if now == text else now), done, errors


def said(text: str, error) -> list[str]:
    """What to print under a refusal: its one correction, or each way to choose from."""
    ways = [lines(text, w) for w in getattr(error, "ways", [])]
    ways = [w for w in ways if w]
    if not ways:
        return []
    if len(ways) == 1 and not loses(text, error.ways[0]) and not applies(text, error):
        return [f"Only if that is what was meant, the person's own words deciding: {'; '.join(ways[0])}"]
    if len(ways) == 1 and loses(text, error.ways[0]):
        return [f"Put right what it names, or without it: {'; '.join(ways[0])}"]
    if len(ways) == 1:
        return [f"FIX: {line}" for line in ways[0]]
    return ["CHOOSE one, the person's own words deciding:"] + [f"  {n}. " + "; ".join(w) for n, w in enumerate(ways, 1)]


# ---- what was most likely meant
def near(said, words, least: float = 0.6) -> str | None:
    """The one of `words` closest to what was written, or None when none is close or two are as close."""
    words = list(words)
    low = {str(w).casefold(): w for w in reversed(words)}
    typed = str(said).strip().casefold()
    hit = difflib.get_close_matches(typed, list(low), 2, least)
    like = [difflib.SequenceMatcher(None, w, typed).ratio() for w in hit]  # the order get_close_matches compares in
    return low[hit[0]] if hit and like[1:] != like[:1] else None


RULE = re.compile(r"^(?:only\s+)?(?:show(?:n|s)?|visible|display(?:ed)?|ask(?:ed)?)?\s*(?:only\s+)?(?:when|if|where)\s+(.+?)\s*(!=|<>|==|=|:|\bis not\b|\bisn't\b|\bis\b|\bequals\b)\s*(.+)$", re.I)


def rule(said: str) -> str | None:
    """A show rule in other words as the spec writes one: "if grade is 5th" is "show when grade = 5th"."""
    m = RULE.match(str(said).strip())
    if not m:
        return None
    other = m[2].lower() in ("!=", "<>", "is not", "isn't")
    return f"show when {m[1].strip()} {'!=' if other else '='} {m[3].strip()}"


def setting(line, said: str, words, starts=()) -> list:
    """A setting nothing in a spec is called: the one it was meant to be, else the line without it. `starts`: settings that take words after them."""
    fixed = rule(said)
    if fixed:
        return [word(line, said, fixed)]
    first, _, rest = said.partition(" ")
    begin = near(first.rstrip(":="), starts) if rest else None
    if begin:
        return [word(line, said, f"{begin} {rest.strip()}")]
    return [word(line, said, near(said, words))]
