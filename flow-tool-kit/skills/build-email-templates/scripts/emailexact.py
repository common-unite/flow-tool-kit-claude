"""The other half of the last gate (emailgate.py): what differs between an email and the one that would be written, tag by tag and character by character (issue 773: words, links and pictures were
counted line by line, so a color that went with a tag, an apostrophe written another way, an empty bullet and a paragraph lost from the plain-text copy all passed).

    faults(before, after, claim)   [what is not explained, its kind and its place]. `claim["edits"]`: each span that is another one, what stands there now, and what was asked for that it does.

The email as it was with those spans in it has to be the email that would be written, to the byte. In each span the text has to be the text that was there with the named words changed and nothing else,
as it is written there; every tag has to be the very one it was, in its place, but for the one that was asked for. What was asked for is
worked out by itself in emailexpect.py, and the plain-text version there. Nothing here is taken from
emailedit.py, which made the change. Python 3 standard library only.
"""
from __future__ import annotations

import collections
import html as _html
import itertools
import re

import emaillook
from emailwords import STORED, bare, stored

THE_TEXT, THE_SUBJECT = "the text", "the subject"
MERGE = r"\{\{\{[^{}]*\}\}\}"
PART = re.compile(rf"<!--.*?-->|<!\[endif\](?:--)?>|</?[a-z](?:\"[^\"]*\"|'[^']*'|[^'\">])*>|{MERGE}|&(?:#\d+|#x[0-9a-f]+|[a-z][a-z0-9]*);|.", re.S | re.I)
WORD_PART = re.compile(rf"{MERGE}|.", re.S)
NO_WIDTH = "\u200b\u200c\u034f\ufeff\u00ad"
WHOLE = {"heading", "body", "drawn", "left", "only", "subject"}  # new words for all of it: what stood on the old ones goes with them
OF_A_LINE = {"a", "b", "strong", "i", "em", "u", "s", "span", "font", "small", "big", "sub", "sup", "mark", "br"}
OPENS_A_LINE = {"p", "li"}
EMPTY = ("br", "img", "hr", "wbr", "input")
WEIGHT = re.compile(r"\s*font-weight\s*:\s*[\w-]+\s*(?:!important\s*)?(?:;|(?=\"|'|$))", re.I)
HREF = re.compile(r"""(\bhref\s*=\s*)(?:"([^"]*)"|'([^']*)')""", re.I)
OURS = '<span style="font-weight: normal">'
MOST = 200  # ways to read one change that are looked at


def is_tag(x: str) -> bool:
    return len(x) > 1 and x[0] == "<"


def key(x: str) -> str:
    """What one character, or one merge field, is compared as."""
    if x.startswith("{{{"):
        field = STORED.fullmatch(x)
        return "{" + (bare(field[1]).casefold() if field else re.sub(r"\s+", "", x)) + "}"
    x = _html.unescape(x)
    return " " if x.isspace() else "" if x in NO_WIDTH else {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'}.get(x, x)


def keys(words) -> list[str]:
    """The same of words as a person gave them, with no spaces."""
    return [k for x in WORD_PART.findall(stored(str(words or ""))) if (k := key(x)).strip()]


def said(markup: str) -> list[str]:
    return [k for x in PART.findall(markup) if not is_tag(x) and (k := key(x)).strip()]


def alike(a: list[str], b: list[str]) -> bool:
    return "".join(a).casefold() == "".join(b).casefold()


# ---------------------------------------------------------------- the text of one piece
# One character of a text: ["as it was", its bytes, its key, its number]; ["new", its key]; or ["gap"], where words were taken out or put in.
def as_it_was(parts: list[str]) -> list[tuple]:
    return [("was", x, key(x), n) for n, x in enumerate(parts)]


def spots(text: list[tuple], wanted: list[str]) -> list[tuple[int, int]]:
    """Where these words stand: whole words, unless they are part of one everywhere."""
    seen = [n for n, x in enumerate(text) if x[0] != "gap" and x[1 if x[0] == "new" else 2].strip()]
    chars = [text[n][1 if text[n][0] == "new" else 2] for n in seen]
    if not wanted:
        return []
    for fold in (str, str.casefold):
        want, have = [fold(x) for x in wanted], [fold(x) for x in chars]
        found = [i for i in range(len(have) - len(want) + 1) if have[i:i + len(want)] == want]

        def cut(i: int) -> bool:
            j = i + len(want)
            left = i and seen[i] == seen[i - 1] + 1 and re.match(r"\w", have[i]) and re.match(r"\w", have[i - 1])
            return bool(left or j < len(have) and seen[j] == seen[j - 1] + 1 and re.match(r"\w", have[j]) and re.match(r"\w", have[j - 1]))
        if found := [i for i in found if not cut(i)] or found:
            return [(seen[i], seen[i + len(want) - 1] + 1) for i in found]
    return []


def shared(old: str, new: str) -> tuple[int, int]:
    """How many characters two wordings begin with alike, and end with: whole words, which keep their bytes."""
    a, b = str(old).split(), str(new).split()
    n = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    a, b = a[n:], b[n:]
    m = next((k for k, (x, y) in enumerate(zip(reversed(a), reversed(b))) if x != y), min(len(a), len(b)))
    return sum(len(keys(x)) for x in str(old).split()[:n]), sum(len(keys(x)) for x in a[len(a) - m:])


def done(text: list[tuple], op: list) -> list[list[tuple]]:
    """The text with one thing done to it, once for each place it could be."""
    by, old, new = op
    if by in ("link", "bold", "plain", "picture", "no_picture"):
        return [text]
    if by == "points":
        return [[*text[:n], ("new", "{" + bare(new).casefold() + "}"), *text[n + 1:]] for n, x in enumerate(text) if x[0] == "was" and x[2] == "{" + bare(old).casefold() + "}"]
    want, put = keys(old), said(stored(new)) if str(new).lstrip().startswith("<") else keys(new)
    left, right = (0, 0) if by in WHOLE or str(new).lstrip().startswith("<") else shared(old, new)
    out = []
    for a, z in spots(text, want)[:MOST]:
        held = [n for n in range(a, z) if text[n][0] != "gap" and text[n][1 if text[n][0] == "new" else 2].strip()]
        start = held[left - 1] + 1 if left else a
        end = held[len(held) - right] if right else z
        start = min(start, end)
        out.append([*text[:start], ("gap", start, end), *(("new", k) for k in put[left:len(put) - right]), ("gap", start, end), *text[end:]])
    return out


def matched(text: list[tuple], parts: list[str]) -> list[int | None] | None:
    """For each character of what stands there now, which one it was, None for a new one; or None where they are not the same but for the changes."""
    ids = {x: chr(0xE000 + n) for n, x in enumerate(dict.fromkeys(parts))}
    by_key = collections.defaultdict(str)
    for x, i in ids.items():
        by_key[key(x)] += i
    space = f"[{by_key[' ']}]*" if by_key[" "] else ""
    any_space = f"({space})" if space else "()"
    out, kept, n = [], [], 0
    beside = set()  # a space beside a gap may be there or not
    for n, x in enumerate(text):
        if x[0] == "gap":
            for step in (-1, 1):
                k = n + step
                while 0 <= k < len(text) and text[k][0] == "was" and text[k][2] == " ":
                    beside.add(k)
                    k += step
    for n, x in enumerate(text):
        if x[0] == "gap":
            out.append(any_space)
            kept.append(None)
        elif x[0] == "new":
            if not by_key.get(x[1]):
                return None
            out.append(f"([{by_key[x[1]]}]){space}")
            kept.append(None)
        elif n not in beside:
            if x[1] not in ids:
                return None
            out.append(f"({ids[x[1]]})")
            kept.append(x[3])
    m = re.fullmatch("".join(out), "".join(ids[x] for x in parts))
    if not m:
        return None
    of: list = [None] * len(parts)
    for n, was in enumerate(kept, 1):
        if was is not None:
            of[m.start(n)] = was
    return of


def ways(text: list[tuple], ops: list) -> list[list[tuple]]:
    every = [text]
    for op in ops:
        every = list(itertools.islice((y for x in every for y in done(x, op)), MOST))
    return every


# ---------------------------------------------------------------- the tags of one piece
class Tag:
    """A tag with what it holds: its bytes, from which character of the text to which, and where its tags stand among all of them."""

    def __init__(self, opens: str, start: int, at: int):
        self.opens, self.shuts, self.start, self.end, self.at, self.shut_at = opens, None, start, start, at, None
        name = re.match(r"<(/?)([\w:]+)", opens)
        self.name = ((name[1] or "") + name[2]).lower() if name else ""


def tags_of(parts: list[str]) -> tuple[list[Tag], list[str]]:
    """(the tags, the characters of the text)."""
    out, up, text, n = [], [], [], 0
    for x in parts:
        if not is_tag(x):
            text.append(x)
            continue
        tag = Tag(x, len(text), n)
        n += 1
        if tag.name.startswith("/") and any(t.name == tag.name[1:] for t in up):
            while (of := up.pop()).name != tag.name[1:]:
                pass
            of.shuts, of.end, of.shut_at = x, len(text), tag.at
            continue
        out.append(tag)
        if tag.name and not tag.name.startswith("/") and tag.name not in EMPTY and not x.endswith("/>"):
            up.append(tag)
    return out, text


def weightless(tag: str) -> str:
    """A tag without its weight."""
    tag = re.sub(r"\bstyle\s*=\s*(\"[^\"]*\"|'[^']*')", lambda m: "style=" + m[1][0] + re.sub(r"[;\s]+$", "", WEIGHT.sub("", m[1][1:-1])) + m[1][0], tag, flags=re.I)
    return re.sub(r"\s+style=(?:\"\"|'')", "", tag)


def href(tag: str) -> str:
    m = HREF.search(tag)
    return _html.unescape(m[2] if m[2] is not None else m[3]).strip() if m else ""


def attribute(tag: str, name: str) -> str:
    m = re.search(rf"""\b{name}\s*=\s*(?:"([^"]*)"|'([^']*)')""", tag, re.I)
    return _html.unescape(m[1] if m[1] is not None else m[2]).strip() if m else ""


class Asked:
    """What was asked for, as the tags are held to it."""

    def __init__(self, claim: dict):
        asked = claim.get("asked") or {}
        self.links = [(words, None if str(to).strip().casefold() == "off" else emaillook.leads_to(to or words)) for words, to in asked.get("link") or []]
        self.bold, self.plain = asked.get("bold") or [], asked.get("plain") or []
        self.pictures = {str(x.get("src") or "").strip() for x in asked.get("picture") or []} - {""}
        self.no_pictures = [str(x).strip().casefold() for x in asked.get("no_picture") or []]
        self.leads = {str(a): str(b) for a, b in claim.get("leads") or []}
        self.may_go = {str(x).strip() for x in claim.get("may_go") or []}

    def link(self, words: list[str], to: str | None) -> bool:
        """Whether these words, or a part of them, were to lead there."""
        text = "".join(words).casefold()
        return any(where == to and (mine := "".join(keys(emaillook.called(w))).casefold()) and (text in mine or mine in text) for w, where in self.links)

    def of(self, which: list, words: list[str]) -> bool:
        text = "".join(words).casefold()
        return bool(text) and any(text in "".join(keys(w)).casefold() for w in which)

    def no_picture(self, tag: str) -> bool:
        name = re.split(r"[?#]", attribute(tag, "src"))[0].rpartition("/")[2].casefold()
        return any(x and (x in attribute(tag, "alt").casefold() or x in name) for x in self.no_pictures)


def explained(was: str, now: str, ops: list, asked: Asked) -> str | None:
    """What of one piece is another one and was not asked for; None where nothing is."""
    old, new = PART.findall(was), PART.findall(now)
    (tags, text), (tags_now, text_now) = tags_of(old), tags_of(new)
    if not (every := ways(as_it_was(text), ops)):
        return "the words that were to change are not there"
    why = "a character of the text that is none of the words that were to change"
    for way in every:
        if not now.strip():  # it goes whole: every word of it was named, and every picture
            if any(x[0] == "new" or x[0] == "was" and x[2].strip() for x in way):
                continue
            if any(t.name == "img" and not (asked.no_picture(t.opens) or attribute(t.opens, "src") in asked.may_go) for t in tags):
                return "a picture"
            return None
        of = matched(way, text_now)
        if of is None:
            continue
        why = the_tags(tags, tags_now, text, text_now, way, of, ops, asked)
        if why is None:
            return None
    return why


def the_tags(tags: list[Tag], tags_now: list[Tag], text: list[str], text_now: list[str], way: list[tuple], of: list, ops: list, asked: Asked) -> str | None:
    does = {op[0] for op in ops}
    stay = sorted(x[3] for x in way if x[0] == "was" and x[2].strip())
    if any(x[0] == "gap" for x in way):
        before = lambda n: sum(k < n for k in stay)
        after = lambda n: sum(k is not None and bool(key(text_now[i]).strip()) for i, k in enumerate(of[:n]))
    else:
        before = after = int
    place = lambda t, at: (at(t.start), at(t.end), t.opens, t.shuts)
    left, came = collections.Counter(place(t, before) for t in tags), collections.Counter(place(t, after) for t in tags_now)

    def beyond(every: list[Tag], at, more: collections.Counter) -> list[Tag]:
        out = []
        for t in every:
            if more[place(t, at)] > 0:
                more[place(t, at)] -= 1
                out.append(t)
        return out
    gone, new = beyond(tags, before, left - came), beyond(tags_now, after, came - left)
    words = lambda t, of_it: [k for x in of_it[t.start:t.end] if (k := key(x)).strip()]
    given = any(op[0] in WHOLE | {"change", "below"} and str(op[2]).lstrip().startswith("<") for op in ops) or "drawn" in does
    swapped = {}
    for t in list(gone):
        for x in list(new):
            if (before(t.start), before(t.end), t.name, t.shuts) != (after(x.start), after(x.end), x.name, x.shuts):
                continue
            to, was = href(x.opens), href(t.opens)
            if (t.name == "a" or t.name.startswith("v:")) and HREF.sub("", t.opens) == HREF.sub("", x.opens) and to and (asked.leads.get(was) == to or "link" in does and asked.link(words(t, text), to)) \
                    or does & {"bold", "plain"} and weightless(t.opens) == weightless(x.opens) and asked.of([*asked.bold, *asked.plain], words(t, text)):
                swapped[t.at] = x.opens
                gone.remove(t)
                new.remove(x)
                break
    for t in gone:
        empty = before(t.start) == before(t.end)
        fine = t.name == "a" and ("link" in does and any(op[0] == "link" and op[2] == "off" and alike(keys(op[1]), words(t, text)) for op in ops) and asked.link(words(t, text), None)
                                  or empty and words(t, text) and not does <= {"link", "bold", "plain"} or "no_picture" in does and not words(t, text)) \
            or t.name in ("b", "strong") and "plain" in does and weightless(t.opens) == f"<{t.name}>" and asked.of(asked.plain, words(t, text)) \
            or t.opens == OURS and "bold" in does and asked.of(asked.bold, words(t, text)) \
            or t.name == "img" and ("no_picture" in does and asked.no_picture(t.opens) or attribute(t.opens, "src") in asked.may_go) \
            or t.name in OF_A_LINE and empty and (does & WHOLE or given or t.name != "a" and "change" in does and words(t, text))
        if not fine:
            return "a tag, or a part of how it looks, goes"
    for t in new:
        mine, to = words(t, text_now), href(t.opens)
        inside = after(t.start) == after(t.end) and any(x[0] == "gap" for x in way)
        an_address = t.name == "a" and t.opens == f'<a href="{_html.escape(to)}">' and inside and emaillook.leads_to("".join(map(_html.unescape, text_now[t.start:t.end]))) == to
        fine = t.name == "a" and "link" in does and t.opens == f'<a href="{_html.escape(to)}">' and asked.link(mine, to) or an_address \
            or t.opens == "<strong>" and "bold" in does and asked.of(asked.bold, mine) or t.opens == OURS and "plain" in does and asked.of(asked.plain, mine) \
            or t.opens == "<br />" and inside and does - {"link", "bold", "plain"} or t.name in OF_A_LINE and inside and given
        if not fine or t.shuts is None and t.name not in EMPTY:
            return "a tag, or a part of how it looks, is new"
    out = {id(t) for t in gone}, {id(t) for t in new}
    order = [sorted([(t.at, swapped.get(t.at, t.opens)) for t in every if id(t) not in drop] + [(t.shut_at, t.shuts) for t in every if id(t) not in drop and t.shuts]) for every, drop in ((tags, out[0]), (tags_now, out[1]))]
    return None if [x for _, x in order[0]] == [x for _, x in order[1]] else "the tags stand in another order"


# ---------------------------------------------------------------- a line that is new
def a_new_line(before: str, now: str, ops: list, asked: Asked, moved: list) -> str | None:
    """Whether one more line is what was asked for: its tags are ones the email has, or a plain paragraph's."""
    by, _, text = ops[0]
    if by == "move":
        for n, (was, others) in enumerate(moved):
            if was == now or explained(was, now, others, asked) is None and others:
                del moved[n]
                return None
        return "a line that was to move is not the one it was"
    tags, words = tags_of(PART.findall(now))
    if by == "picture":
        shown = [t for t in tags if t.name == "img"]
        if len(shown) != 1 or attribute(shown[0].opens, "src") not in asked.pictures or any(key(x).strip() for x in words):
            return "a picture that is not the brand kit's"
        tags.remove(shown[0])
    elif not alike([k for x in words if (k := key(x)).strip()], keys(text)):
        return "its words are not the ones that were asked for"
    outer = [t for t in tags if t.name not in OF_A_LINE and t.name != "img"]
    if not outer or any(t.shuts is None or t.start or t.end != len(words) or t.opens not in before and t.opens != "<p>" for t in outer) or not any(t.name in OPENS_A_LINE for t in outer):
        return "it is in no paragraph like the others"
    for t in tags:
        if t in outer or t.opens in ("<br />", "<br/>", "<br>") or by not in ("below", "picture"):
            continue
        to = href(t.opens)
        if not (t.name == "a" and t.opens == f'<a href="{_html.escape(to)}">' and emaillook.leads_to("".join(map(_html.unescape, words[t.start:t.end]))) == to):
            return "a tag of it was not asked for"
    if by not in ("below", "picture") and any(t.name == "img" and t.opens not in before for t in tags):
        return "a picture in it is new"
    return None


# ---------------------------------------------------------------- all of it
def bullets(markup: str) -> int:
    """How many list items say nothing."""
    out = 0
    for m in re.finditer(r"<li\b[^>]*>((?:(?!</?li\b).)*)</li\s*>", markup, re.S | re.I):
        out += not said(m[1]) and not re.search(r"<img\b", m[1], re.I)
    return out


def faults(before: dict, after: dict, claim: dict) -> list[str]:
    was, now, asked = str(before.get("HtmlValue") or ""), str(after.get("HtmlValue") or ""), Asked(claim)
    out, edits, lists = [], [(e["a"], e["z"], e["now"], e["ops"]) for e in claim.get("edits") or []], [tuple(x) for x in claim.get("lists") or []]
    inside = lambda a, z: next((x for x in lists if x[0] <= a and z <= x[1]), None)
    parts, at = [], 0
    for a, z, x in sorted([(a, z, x) for a, z, x, _ in edits if not inside(a, z)] + [(a, z, "") for a, z in lists], key=lambda e: e[:2]):
        if a < at:
            return ["two changes of one place"]
        parts += [was[at:a], x]
        at = z
    if "".join([*parts, was[at:]]) != now:
        return [f"{THE_TEXT}: something outside the words that were to change"]
    for a, z in lists:  # a list goes only once every item of it has
        left, at = "", a
        for x, y, put, _ in sorted(e for e in edits if inside(e[0], e[1]) == (a, z)):
            left, at = left + was[at:x] + put, y
        left += was[at:z]
        if said(left) or re.search(r"<img\b", left, re.I):
            out.append(f"{THE_TEXT}: a list that is not empty goes")
    moved = [(was[a:z], [op for op in ops if op[0] != "move"]) for a, z, x, ops in edits if not x and any(op[0] == "move" for op in ops)]
    for a, z, x, ops in edits:
        if a == z:
            why = a_new_line(was, x, ops, asked, moved)
        elif was[a:z] == x:
            why = None
        else:
            why = explained(was[a:z], x, ops, asked)
        if why:
            out.append(f"{THE_TEXT}: {why}")
    if moved:
        out.append(f"{THE_TEXT}: a line that was to move is not there any more")
    if bullets(now) > bullets(was):
        out.append(f"{THE_TEXT}: an empty bullet is left behind")
    subject = str(before.get("Subject") or ""), str(after.get("Subject") or "")
    if subject[0] != subject[1] and not any(matched(w, WORD_PART.findall(subject[1])) is not None for w in ways(as_it_was(WORD_PART.findall(subject[0])), claim.get("subject_ops") or [])):
        out.append(f"{THE_SUBJECT}: other words of it change too")
    return out
