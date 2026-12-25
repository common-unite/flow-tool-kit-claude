"""The last gate before an email is written (issue 762). It reads the email as it is and as it would be, each by itself and with none of the reading of emailedit.py, which made the change, and lets it
through only when it can show that nothing but what was asked for differs: in the text, in the hidden preview text, in what only Outlook shows, in the subject and in the plain-text copy; every link,
picture and answer counted line by line.

    every(requests, gates)         the one call before a question: each write of an email in the requests goes through last(). One that comes with nothing to show for it does not
    last(before, after, claim)     nothing, or Unsure. `claim`: what the change says it did ({"lines": [...], "asked": {...}}), or {"drawn": True, "told": the question's own lines}
    goes(before, after)            [what the email says now that the other does not], as a question says it
    read(record)                   [Line]: one email, each line with where it is, its links, its pictures and its answers

What it finds is said by its kind and its place and never by the words of the email. Python 3 standard library only.
"""
from __future__ import annotations

import collections
import difflib
import html as _html
import re
from html.parser import HTMLParser

import emaillinks
import letterhead as lh
from emailwords import ADDRESS, HIDES, PHONE, STORED, bare, stored

TEXT, HIDDEN, OUTLOOK, SUBJECT, PLAIN, TITLE = "the text", "the hidden preview text", "what only Outlook shows", "the subject", "the plain-text copy", "the page's title"
ENDS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "tr", "table", "tbody", "ul", "ol", "blockquote", "center", "hr", "body", "head", "html", "section", "article", "header", "footer", "dl", "dt", "dd"}
VOID = {"br", "img", "hr", "input", "meta", "link", "col", "wbr", "area", "base", "source"}
A_FIELD = re.compile(r"\{\{\{[^{}]*?\.?(\w+)\}\}\}")
ADDRESSES = re.compile(f"{ADDRESS.pattern}|{PHONE.pattern}", ADDRESS.flags)
Line = collections.namedtuple("Line", "place text links pictures answers")


class Unsure(Exception):
    """What differs and was not shown to be asked for: its kind and its place, a line each."""

    def __init__(self, faults: list[str]):
        super().__init__("; ".join(faults))
        self.faults = faults


def tight(text: str) -> str:
    text = " ".join(re.sub(r"[\u200b\u200c\u034f\ufeff\u00ad]", "", _html.unescape(str(text))).split())
    return re.sub(r"\s+(?=[.,;:!?)])", "", re.sub(r"[\u2018\u2019]", "'", re.sub(r"[\u201c\u201d]", '"', text)))


class Reader(HTMLParser):
    def __init__(self, markup: str, place: str = TEXT):
        super().__init__(convert_charrefs=True)
        self.place, self.lines, self.off, self.hid, self.title, self.over = place, [], None, [], "", None
        self.new()
        self.feed(str(markup or ""))
        self.close()
        self.new()

    def new(self) -> None:
        if getattr(self, "words", None) or getattr(self, "links", None) or getattr(self, "pictures", None):
            text = tight("".join(self.words))
            if text or self.links or self.pictures:
                self.lines.append(Line(self.where, text, tuple((tight(t), h) for t, h in self.links), tuple(self.pictures), tuple(A_FIELD.findall(text))))
        self.words, self.links, self.pictures, self.open, self.where = [], [], [], None, HIDDEN if self.hid and self.place == TEXT else self.place

    def handle_starttag(self, tag, attrs):
        said = {k: v or "" for k, v in attrs}
        if tag in ("style", "script", "title"):
            self.off = tag
        if tag in ENDS:
            self.new()
            self.over = None
        hides = tag not in VOID and ("hidden" in said or HIDES.search(said.get("style", "")))
        if hides or self.hid and tag == self.hid[0]:
            if not self.hid:
                self.over = None if tag in ENDS else (self.words, self.links, self.pictures, self.open, self.where)  # hidden in the middle of a line: the line goes on after it
                self.hid = [tag]
                if self.over:
                    self.words = []
                self.new()
            else:
                self.hid.append(tag)
        if tag == "br":
            self.words.append(" ")
        if tag == "a" or tag.startswith("v:") and said.get("href"):
            self.links.append(["", said.get("href", "").strip()])
            self.open = self.links[-1] if tag == "a" else self.open
        for k in ("src", "background"):
            if said.get(k):
                self.pictures.append(said[k].strip())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == self.off:
            self.off = None
        if tag == "a":
            self.open = None
        if tag in ENDS:
            self.new()
        if self.hid and tag == self.hid[0]:
            last = len(self.hid) == 1
            self.hid.pop()
            if last:
                self.new()
                if self.over:
                    (self.words, self.links, self.pictures, self.open, self.where), self.over = self.over, None

    def handle_data(self, data):
        if self.off == "title":
            self.title += data
        elif not self.off:
            self.words.append(data)
            if self.open is not None:
                self.open[0] += data

    def handle_comment(self, data):
        if block := re.match(r"\s*\[if[^\]]*\]>(.*?)(?:<!\[endif\]\s*)?$", data, re.S | re.I):
            self.new()
            self.lines += Reader(block[1], OUTLOOK).lines

    def unknown_decl(self, data):
        pass


def read(record: dict) -> list[Line]:
    page = Reader(record.get("HtmlValue"))
    out = [plain_line(SUBJECT, record.get("Subject")), *([plain_line(TITLE, page.title)] if tight(page.title) else []), *page.lines]
    return out + [plain_line(PLAIN, x) for x in str(record.get("Body") or "").splitlines() if tight(x)]


def plain_line(place: str, text) -> Line:
    text = tight(text or "")
    return Line(place, text, (), (), tuple(A_FIELD.findall(text)))


def flat(markup: str) -> str:
    """One line's words, as they are compared here."""
    return tight(" ".join(x.text for x in Reader(markup).lines))


def replayed(text: str, ops: list) -> str | None:
    """The line with what was done to it done again, by the words alone; None where the words are not there."""
    for _, old, new in ops:
        old, new = tight(stored(old)), tight(stored(new))
        if old not in text:
            return None
        whole = re.search(r"(?<!\w)" + re.escape(old) + r"(?!\w)", text)
        a = whole.start() if whole else text.index(old)
        text = tight(text[:a] + new + text[a + len(old):])
    return text


def removed(old: str, new: str) -> collections.Counter:
    a, b = tight(stored(old)).casefold().split(), tight(stored(new)).casefold().split()
    return collections.Counter(w for how, i, j, _, _ in difflib.SequenceMatcher(None, a, b, False).get_opcodes() if how in ("replace", "delete") for w in a[i:j])


def as_a_plan(text: str) -> str:
    return tight(re.sub(r"\{\{\{[^{}]*?\.(\w+)\}\}\}", r"{{\1}}", text))


def asked_for(op: list, asked: dict, ops: list) -> bool:
    """Whether one thing that was done is one that was asked for: from what they said, word for word, and not from what the change says of itself."""
    by, old, new = op
    old, new = tight(stored(old)), tight(stored(new))

    def given(key) -> set:
        held = asked.get(key) or []
        return {flat(stored(x)) if str(x).lstrip().startswith("<") else tight(stored(x)) for x in ([held] if isinstance(held, str) else held)}
    if by == "change":
        return any(old.casefold() == tight(stored(a)).casefold() and new.casefold() == (flat(b) if str(b).startswith("<") else tight(stored(b))).casefold() for a, b in asked.get("change") or [])
    if by == "address":
        return bool(asked.get("change"))  # where each one leads is checked for itself
    if by == "contact":  # one address in the place of another, and it is the one they gave
        a, b = (emaillinks.tokens(x) for x in (old, new))
        return len(b) >= 1 and set(b) - set(a) <= set(emaillinks.tokens(str(asked.get("contact") or ""))) and not removed(ADDRESSES.sub("", old), ADDRESSES.sub("", new))
    if by in ("heading", "subject"):
        return new in given(by)
    if by == "body":
        them = set(new.casefold().split())
        gone = [x for x in re.split(r"(?<=[.?!])\s+(?=[A-Z\d$\"'{])", old) if len(x.split()) > 2 and 3 * sum(w in them for w in x.casefold().split()) < len(x.split())]
        said = {tight(x) for k in ("let", "keep") for x in asked.get(k) or []}
        return new in given("paragraphs") and all(as_a_plan(x) in said for x in gone)  # a sentence that is none of the new words goes only by its name
    if by == "left":
        return as_a_plan(old) in {tight(x) for x in asked.get("let") or []}
    if by == "only":
        return bool(asked.get("only") and A_FIELD.search(old))
    if by == "drawn":
        return new in given("drawn")
    if by == "copy":  # another copy of words that change: it loses no word that they do not
        return any(removed(old, new) <= removed(a, b) for x, a, b in ops if x not in ("copy",))
    return False


def goes(before: dict, after: dict) -> list[str]:
    was, now, out = read(before), read(after), []
    there = {x.text.casefold() for x in now}
    links, pictures = {h for x in now for _, h in x.links}, {p for x in now for p in x.pictures}
    for x in was:
        if x.text and x.place != TITLE and x.text.casefold() not in there:
            out.append(("" if x.place == TEXT else f"In {x.place}: ") + f"\"{STORED.sub(lambda m: f'[{lh.label_for(m[1])}]', x.text)}\"")
        out += [f"A link to {h}" for _, h in x.links if h not in links] + [f"A picture, {p}" for p in x.pictures if p not in pictures]
    return list(dict.fromkeys(out))


def every(requests: list[dict], gates: dict) -> None:
    for r in requests:
        if r.get("object") == "EmailTemplate" and r.get("kind") != "read":
            before, after, claim = gates.get(r["step"], (None, {}, None))
            sent = {k: v for k, v in (r.get("body") or {}).items() if k in ("Subject", "HtmlValue", "Body")}
            last(before, {**(after if claim else {}), **sent}, claim)


def last(before: dict | None, after: dict, claim: dict | None) -> None:
    claim = claim or {}
    if "approved" in claim:  # what was asked about and approved, once more
        if any(v != after.get(k) for k, v in claim["approved"].items()):
            raise Unsure(["it is not what was approved"])
        return
    if claim.get("drawn"):
        if unsaid := [x for x in goes(before, after) if x not in str(claim.get("told") or "")] if before else []:
            raise Unsure([f"the whole email is another one, and the question leaves out {len(unsaid)} of what goes"])
        return
    if before is None or "lines" not in claim:
        raise Unsure(["the whole email: what was asked for was not worked out"])
    was, now, faults = read(before), read(after), []
    allowed = {bare(x).casefold() if re.fullmatch(r"\w+", x) else x.strip() for x in claim.get("may_go") or []}
    ways = dict(map(tuple, claim.get("leads") or []))
    gone, come = collections.defaultdict(list), collections.defaultdict(list)
    for x in claim["lines"]:
        if x["was"] is not None:
            gone[x["place"], tight(x["was"])].append(x)
        if x["now"]:
            come[x["place"], tight(x["now"])].append(x)
    every_op = [op for x in claim["lines"] for op in x["ops"]]
    for x in claim["lines"]:
        where = x["place"]
        if x["was"] is not None and replayed(tight(x["was"]), x["ops"]) != tight(x["now"] or ""):
            faults.append(f"a line in {where}: other words of it change too")
        if not x["ops"] and x["was"] != x["now"] or any(not asked_for(op, claim.get("asked") or {}, every_op) for op in x["ops"]):
            faults.append(f"a line in {where}: a change nobody asked for")

    def at(lines: list[Line], n: int) -> str:
        return f"{lines[n].place}, line {sum(x.place == lines[n].place for x in lines[:n + 1])}"
    lost, found = [], []
    for how, i, j, k, m in difflib.SequenceMatcher(None, was, now, False).get_opcodes():
        if how == "equal":
            continue
        for n in range(i, j):
            held = gone.get((was[n].place, was[n].text))
            if held:
                lost.append((was[n], held.pop()))
            elif any(x.text == was[n].text and x.place == was[n].place for x in now[k:m]) or not was[n].text:
                lost.append((was[n], None))
            else:
                faults.append(f"a line of {at(was, n)} goes")
        for n in range(k, m):
            held = come.get((now[n].place, now[n].text))
            if held:
                found.append((now[n], held.pop()))
            elif any(x.text == now[n].text and x.place == now[n].place for x in was[i:j]) or not now[n].text:
                found.append((now[n], None))
            else:
                faults.append(f"a line of {at(now, n)} is new")
    for (place, _), left in [*gone.items(), *come.items()]:
        faults += [f"a line in {place}: what was to change in it did not"] * len([x for x in left if x["was"] != x["now"] and not (x.get("links_only"))])
    # links, pictures and answers: line by line, each as often as it was
    after_of = {id(c): line for line, c in found if c is not None}
    quiet = [line for line, c in found if c is None]
    for line, c in lost:
        other = after_of.get(id(c)) if c is not None else next((x for x in quiet if x.text == line.text and x.place == line.place), None)
        other = other or Line(line.place, "", (), (), ())
        for what, a, b in (("a link", [ways.get(h, h) for _, h in line.links], [h for _, h in other.links]), ("a picture", line.pictures, other.pictures), ("an answer", line.answers, other.answers)):
            back = collections.Counter(a) - collections.Counter(b)
            if any((bare(x).casefold() if what == "an answer" else x) not in allowed and x not in allowed and not any(ways.get(h) == x and h in allowed for h in ways) for x in back):
                faults.append(f"{what} of a line in {line.place} goes")
            if what != "an answer" and (more := collections.Counter(b) - collections.Counter(a)) and not (c or {}).get("new_links"):
                faults += [f"{what} of a line in {line.place} is new"] * bool(more)
    # what a link says and where it leads
    odd = {(tuple(emaillinks.tokens(t)), h) for x in was for t, h in x.links if emaillinks.agree(t, h) == "no"}  # it was so before
    for n, x in enumerate(now):
        for t, h in x.links:
            if emaillinks.agree(t, h) == "no" and (tuple(emaillinks.tokens(t)), h) not in odd and h not in (claim.get("as_said") or []):
                faults.append(f"a link in {at(now, n)} says one address and leads to another")
    # no copy keeps the old words
    for by, old, new in every_op:
        old, new = tight(stored(old)), tight(stored(new))
        if by == "drawn" or not old or re.search(r"(?<!\w)" + re.escape(old) + r"(?!\w)", new) or len(old.split()) < 2 and by != "change":
            continue
        for n, x in enumerate(now):
            if x.place in (HIDDEN, OUTLOOK, PLAIN) and not any(old in y.text for y in now if y.place == TEXT) and re.search(r"(?<!\w)" + re.escape(old) + r"(?!\w)", x.text) and not any(old in tight(stored(b)) for _, _, b in every_op):
                faults.append(f"{at(now, n)}, still has the old words")
    if faults:
        raise Unsure(list(dict.fromkeys(faults)))
