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
import emailexact
import emailexpect
import emaillook
import letterhead as lh
from emailwords import ADDRESS, HIDES, PHONE, STORED, bare, stored

TEXT, HIDDEN, OUTLOOK, SUBJECT, PLAIN, TITLE = "the text", "the hidden preview text", "what only Outlook shows", "the subject", "the plain-text copy", "the page's title"
ENDS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "tr", "table", "tbody", "ul", "ol", "blockquote", "center", "hr", "body", "head", "html", "section", "article", "header", "footer", "dl", "dt", "dd"}
VOID = {"br", "img", "hr", "input", "meta", "link", "col", "wbr", "area", "base", "source"}
A_FIELD = re.compile(r"\{\{\{[^{}]*?\.?(\w+)\}\}\}")
ADDRESSES = re.compile(f"{ADDRESS.pattern}|{PHONE.pattern}", ADDRESS.flags)
Line = collections.namedtuple("Line", "place text links pictures answers bold said", defaults=((), ()))  # `bold`: for each word whether it is; `said`: what each picture shows
STOPS = ".,;:!?()[]\"'"
QUIET = {"link", "bold", "plain", "picture", "no_picture"}  # what is done to a line that keeps every word it has
HEAVY = {"b", "strong", "h1", "h2", "h3", "h4", "h5", "h6", "th"}
WEIGHT = re.compile(r"font-weight\s*:\s*(bold|bolder|normal|lighter|\d+)", re.I)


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
        self.place, self.lines, self.off, self.hid, self.title, self.over, self.heavy = place, [], None, [], "", None, []
        self.new()
        self.feed(str(markup or ""))
        self.close()
        self.new()

    def new(self) -> None:
        if getattr(self, "words", None) or getattr(self, "links", None) or getattr(self, "pictures", None):
            text = tight("".join(self.words))
            if text or self.links or self.pictures:
                self.lines.append(Line(self.where, text, tuple((tight(t), h) for t, h in self.links), tuple(self.pictures), tuple(A_FIELD.findall(text)), by_word(self.words, self.weights), tuple(self.shows)))
        self.words, self.weights, self.shows, self.links, self.pictures, self.open, self.where = [], [], [], [], [], None, HIDDEN if self.hid and self.place == TEXT else self.place

    def handle_starttag(self, tag, attrs):
        said = {k: v or "" for k, v in attrs}
        if tag in ("style", "script", "title"):
            self.off = tag
        if tag not in VOID:
            how = WEIGHT.search(said.get("style", ""))
            now = how[1].lower() in ("bold", "bolder") or how[1].isdigit() and int(how[1]) >= 600 if how else tag in HEAVY or bool(self.heavy and self.heavy[-1][1])
            self.heavy.append((tag, now))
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
            self.weights.append(False)
        if tag == "a" or tag.startswith("v:") and said.get("href"):
            self.links.append(["", said.get("href", "").strip()])
            self.open = self.links[-1] if tag == "a" else self.open
        for k in ("src", "background"):
            if said.get(k):
                self.pictures.append(said[k].strip())
                self.shows.append(tight(said.get("alt", "")))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if any(t == tag for t, _ in self.heavy):
            while self.heavy.pop()[0] != tag:
                pass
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
            self.weights.append(bool(self.heavy and self.heavy[-1][1]))
            if self.open is not None:
                self.open[0] += data

    def handle_comment(self, data):
        if block := re.match(r"\s*\[if[^\]]*\]>(.*?)(?:<!\[endif\]\s*)?$", data, re.S | re.I):
            self.new()
            self.lines += Reader(block[1], OUTLOOK).lines

    def unknown_decl(self, data):
        pass


def by_word(words: list[str], weights: list[bool]) -> tuple:
    """For each word of a line whether any of it is bold."""
    out, last = [], " "
    for text, bold in zip(words, weights):
        for x in re.finditer(r"\s+|\S+", text):
            if x[0].isspace():
                last = " "
            elif not re.search(r"\w", x[0]) and last != " ":
                pass  # a point is no word: whether it is bold is not seen
            elif last == " " and not (out and re.fullmatch(r"[.,;:!?)]+", x[0])):  # as `tight` reads it: a point that stands off is of the word before it
                out.append(bold)
                last = "x" if re.search(r"\w", x[0]) else "-"
            elif last == "-":  # a mark, then the word
                out[-1], last = bold, "x"
            else:
                out[-1] = out[-1] or bold
    return tuple(out)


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
    for by, old, new in ops:
        if by in QUIET:
            continue
        if by == "points":
            text = re.sub(rf"(\{{\{{\{{[^{{}}]*?\.){re.escape(old)}(?=\}}\}}\}})", lambda m: m[1] + new, text)
            continue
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


def pairs(asked: dict, key: str) -> list[tuple[str, str]]:
    return [(tight(stored(a)), flat(stored(b)) if str(b).lstrip().startswith("<") else tight(stored(b))) for a, b in asked.get(key) or []]


def letters(links) -> collections.Counter:
    """What each address is said by, letter by letter: one link may stand in pieces, where other tags open and close among its words."""
    return collections.Counter((h, c) for t, h in links for c in t if not c.isspace())


def links_asked(line: Line, ops: list, asked: dict) -> list[tuple[str, str]] | None:
    """The links a line has once the ones that were asked for are put in, moved or taken off: worked out from what the person said and the line as it was. None where they do not fit it."""
    out = list(line.links)
    for by, words, href in ops:
        if by != "link":
            continue
        want = next(((w, to) for w, to in pairs(asked, "link") if emaillook.called(w).casefold() == tight(words).casefold() or any(w.casefold() in t.casefold() and t == tight(words) for t, _ in line.links)), None)
        if want is None:
            return None
        to = None if want[1].casefold() == "off" else emaillook.leads_to(want[1] or want[0])
        if (href if href != "off" else None) != to:
            return None
        held = [n for n, (t, _) in enumerate(out) if want[0].casefold() == t.casefold()] or [n for n, (t, _) in enumerate(out) if want[0].casefold() in t.casefold()]
        if held:
            n = held[0]
            out[n:n + 1] = [] if to is None else [(out[n][0], to)]
        elif to is not None:
            out += [(tight(words), to)] * max(1, len(re.findall(r"(?<!\w)" + re.escape(tight(words)) + r"(?!\w)", line.text)))
    return out


def shows(what: str, said: str, src: str) -> bool:
    """Whether a picture is the one they named: by its description, or by its file."""
    want, name = what.strip().casefold(), re.split(r"[?#]", src)[0].rpartition("/")[2].casefold()
    return bool(want) and (want in said.casefold() or want in name)


def bold_faults(line: Line, other: Line, ops: list, asked: dict) -> bool:
    """Whether a line that keeps its words has another one bold, or one less, than was asked for."""
    want, words = list(line.bold), [w.casefold().strip(".,;:!?()\"'") for w in line.text.split()]
    now = [w.casefold().strip(".,;:!?()\"'") for w in other.text.split()]
    if len(words) != len(want) or len(now) != len(other.bold):
        return line.bold != other.bold
    for by, old, _ in ops:
        if by not in ("bold", "plain"):
            continue
        said = [w.casefold().strip(".,;:!?()\"'") for w in tight(stored(old)).split()]
        at = next((n for n in range(len(words)) if words[n:n + len(said)] == said), None)
        if at is None:
            return True
        want[at:at + len(said)] = [by == "bold"] * len(said)
    if words == now:
        return tuple(want) != other.bold
    new = [(old, to) for by, old, to in ops if by not in QUIET]
    if len(new) != 1 or {by for by, _, _ in ops} - QUIET - {"after", "change"}:
        return False  # more than one change of words, or a whole new line as they gave it
    old = [w.casefold().strip(".,;:!?()\"'") for w in tight(stored(new[0][0])).split()]
    at = [n for n in range(len(words)) if words[n:n + len(old)] == old]
    if len(at) != 1 or len(now) < len(words) - len(old):
        return False
    left, right = at[0] + len(old) * any(by == "after" for by, _, _ in ops), len(words) - at[0] - len(old)  # the words before those that change, and after them, are as they were
    return want[:left] != list(other.bold[:left]) or right and want[-right:] != list(other.bold[-right:])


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
        return any(emaillinks.agree(new, emaillook.leads_to(b) or str(b)) in ("exact", "within") for _, b in asked.get("change") or [])  # the words of a link that has another address now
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
    if by == "points":
        return [bare(old), new] in [[bare(a), b.strip("{}")] for a, b, _ in asked.get("points") or []]
    if by == "link":
        return any((a := emaillook.called(words).casefold()) and a in old.casefold() for words, _ in pairs(asked, "link"))
    if by in ("bold", "plain"):
        return old in given(by)
    if by == "after":
        return any(a.casefold() in old.casefold() and new == f"{old} {b}" for a, b in pairs(asked, "after"))
    if by == "below":
        return not old and new in {b for _, b in pairs(asked, "below")}
    if by == "move":  # it goes from one place and comes back in another, the same words
        return any(a.casefold() in (old or new).casefold() for a, _ in pairs(asked, "move")) and ["move", op[2], op[1]] in ops
    if by in ("picture", "no_picture"):
        return bool(asked.get(by)) and not old and not new
    if by == "drawn":
        return new in given("drawn")
    if by == "copy":  # another copy of words that change: it loses no word that they do not
        alone = lambda words: collections.Counter({w: n for w, n in ((w, sum(k for x, k in words.items() if x.strip(STOPS) == w)) for w in {x.strip(STOPS) for x in words}) if w})
        less, more = (sum((alone(removed(*((a, b) if n == 0 else (b, a)))) for x, a, b in ops if x != "copy"), collections.Counter()) for n in (0, 1))
        return alone(removed(old, new)) <= less and alone(removed(new, old)) <= more  # and it says no word that they do not
    return False


def goes(before: dict, after: dict) -> list[str]:
    was, now, out = read(before), read(after), []
    there = {x.text.casefold() for x in now}
    links, pictures = {h for x in now for _, h in x.links}, {p for x in now for p in x.pictures}
    left = collections.Counter(x.text.casefold() for x in was if x.text and x.place == TEXT) - collections.Counter(x.text.casefold() for x in now if x.place == TEXT)
    for x in was:
        if x.text and x.place != TITLE and x.text.casefold() not in there:
            out.append(("" if x.place == TEXT else f"In {x.place}: ") + f"\"{STORED.sub(lambda m: f'[{lh.label_for(m[1])}]', x.text)}\"")
        out += [f"A link to {h}" for _, h in x.links if h not in links] + [f"A picture, {p}" for p in x.pictures if p not in pictures]
        if x.place == TEXT and x.text.casefold() in there and left[x.text.casefold()] > 0:  # it is said once less
            out.append(f"\"{STORED.sub(lambda m: f'[{lh.label_for(m[1])}]', x.text)}\", in one of its places")
    both = [[x.text.casefold() for x in every if x.place == TEXT and x.text] for every in (was, now)]
    once = [[t for t in x if x.count(t) == 1 and all(y.count(t) == 1 for y in both)] for x in both]
    stay = {t for m in difflib.SequenceMatcher(None, *once, autojunk=False).get_matching_blocks() for t in once[0][m.a:m.a + m.size]}
    out += [f"\"{STORED.sub(lambda m: f'[{lh.label_for(m[1])}]', x.text)}\" stays, in another place" for x in was if x.place == TEXT and x.text.casefold() in once[0] and x.text.casefold() not in stay]
    return list(dict.fromkeys(out))


def every(requests: list[dict], gates: dict) -> None:
    for r in requests:
        if r.get("object") == "EmailTemplate" and r.get("kind") != "read":
            before, after, claim = gates.get(r["step"], (None, {}, None))
            sent = {k: v for k, v in (r.get("body") or {}).items() if k in ("Subject", "HtmlValue", "Body")}
            if claim and "drawn" not in claim and "approved" not in claim and not claim.get("asks"):
                raise Unsure(["the whole email: what was asked for did not come with it"])
            last(before, {**(after if claim else {}), **sent}, claim)


def placed(now: list[Line], n: int, c: dict, asked: dict, at) -> list[str]:
    """A line that was to go below another one stands right below it, others that were to go there between the two aside."""
    for by, _, new in c["ops"] if c["was"] is None else []:
        if by not in ("below", "move"):
            continue
        under = [a.casefold() for a, b in pairs(asked, "below") if b == new] if by == "below" else [b.casefold() for a, b in pairs(asked, "move") if a.casefold() in new.casefold()]
        come = {b.casefold() for _, b in pairs(asked, "below")} | {tight(stored(x)).casefold() for x in asked.get("beside") or []}
        above = next((x for x in reversed(now[:n]) if x.place == now[n].place and x.text.casefold() not in come - set(under)), None)
        if under and not any(not u or above is not None and u in above.text.casefold() for u in under):
            return [f"a line of {at(now, n)} is not where it was to go"]
    return []


KINDS = ("change", "link", "bold", "plain", "after", "below", "move", "picture", "no_picture")
WHOLE = ("subject", "heading", "paragraphs", "add", "show", "contact", "points")


def every_ask(claim: dict, asks: dict) -> list[str]:
    """What was asked for, as it was given to the change, against what each step of it says it was asked: none is left out, and none is there that was not asked for."""
    steps = [s["claim"] for s in claim["steps"]] if "steps" in claim else [claim]
    said = [(k, v) for k, v in asks["steps"]] if asks.get("steps") is not None else [(k, v) for k in KINDS for v in asks.get(k) or []]
    done = [(k, v) for c in steps for k in KINDS for v in (c.get("asked") or {}).get(k) or []]
    words = lambda x: tight(stored(" => ".join(map(str, x)) if isinstance(x, (list, tuple)) else str(sorted(x.items())) if isinstance(x, dict) else str(x))).casefold()
    left, renames = [(k, words(v)) for k, v in said], [(words(v[0]), words(v[1])) for k, v in said if k == "change" and v[1].strip()]

    def renamed(text: str) -> str:  # words as they were before a change that was asked for first (emailedit.in_new_words)
        for old, new in renames:
            text = text if new in text else text.replace(old, new)
        return text
    for k, v in done:
        one = next((x for x in left if x == (k, words(v))), None) or next((x for x in left if x[0] == k and renamed(x[1]) == renamed(words(v))), None)
        if one is None:
            return ["a change nobody asked for"]
        left.remove(one)
    if left:
        return [f"{len(left)} of what was asked for was not done"]
    if any(asks.get(k) and not any((c.get("asked") or {}).get(k) == asks[k] for c in steps) for k in WHOLE):
        return ["a part of what was asked for was not done"]
    return []


def last(before: dict | None, after: dict, claim: dict | None) -> None:
    """Of more than one step, each by itself against the email as the one before left it, and what the last one leaves is what would be sent."""
    if claim and claim.get("asks") and before is not None and ("steps" in claim or "lines" in claim) and (left := every_ask(claim, claim["asks"])):
        raise Unsure(left)
    if not claim or "steps" not in claim:
        return one(before, after, claim)
    if before is None or not claim["steps"]:
        raise Unsure(["the whole email: what was asked for was not worked out"])
    now, added = before, []
    for step in claim["steps"]:
        one(now, step["after"], {**step["claim"], "asked": {**(step["claim"].get("asked") or {}), "beside": list(added)}})
        added += [v[1] for k in ("after", "below") for v in (step["claim"].get("asked") or {}).get(k) or []]
        now = step["after"]
    if any(str(now.get(k) or "") != str(after.get(k) or "") for k in ("Subject", "HtmlValue", "Body")):
        raise Unsure(["it is not what the changes that were asked for make of it"])


def one(before: dict | None, after: dict, claim: dict | None) -> None:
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
    exact = [*emailexpect.faults(before, after, claim), *emailexact.faults(before, after, claim)]  # what was asked for, worked out by itself, the plain-text version too; and each tag and character
    every_line, was, now = now, [x for x in was if x.place != PLAIN], [x for x in now if x.place != PLAIN]
    allowed = {bare(x).casefold() if re.fullmatch(r"\w+", x) else x.strip() for x in claim.get("may_go") or []}
    ways = dict(map(tuple, claim.get("leads") or []))
    gone, come = collections.defaultdict(list), collections.defaultdict(list)
    for x in claim["lines"]:
        if x.get("button"):  # its address alone: "leads"
            continue
        if x["was"] is not None:
            gone[x["place"], tight(x["was"])].append(x)
        if x["now"]:
            come[x["place"], tight(x["now"])].append(x)
    every_op = [op for x in claim["lines"] for op in x["ops"]]
    for x in claim["lines"]:
        where = x["place"]
        if x["was"] is not None and not x.get("button") and replayed(tight(x["was"]), x["ops"]) != tight(x["now"] or ""):
            faults.append(f"a line in {where}: other words of it change too")
        if not x["ops"] and x["was"] != x["now"] or any(not asked_for(op, claim.get("asked") or {}, every_op) for op in x["ops"]):
            faults.append(f"a line in {where}: a change nobody asked for")

    def at(lines: list[Line], n: int) -> str:
        return f"{lines[n].place}, line {sum(x.place == lines[n].place for x in lines[:n + 1])}"
    lost, found = [], []
    for x in claim["lines"]:  # a line that moves is the same line in two places: which of two that changed places went is not for a comparison to say
        for lines, words, held, into in ((was, x["was"], gone, lost), (now, x["now"], come, found)):
            if words and ["move", *((words, "") if lines is was else ("", words))] in [[op[0], tight(op[1]), tight(op[2])] for op in x["ops"]] and (line := next((y for y in lines if (y.place, y.text) == (x["place"], tight(words))), None)):
                if lines is now:
                    faults += placed(every_line, next(n for n, y in enumerate(every_line) if y is line), x, claim.get("asked") or {}, at)
                lines[:] = [y for y in lines if y is not line]
                held[line.place, line.text].remove(x)
                into.append((line, x))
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
                faults += placed(now, n, found[-1][1], claim.get("asked") or {}, at)
            elif any(x.text == now[n].text and x.place == now[n].place for x in was[i:j]) or not now[n].text:
                found.append((now[n], None))
            else:
                faults.append(f"a line of {at(now, n)} is new")
    for (place, _), left in [*gone.items(), *come.items()]:
        faults += [f"a line in {place}: what was to change in it did not"] * len([x for x in left if x["was"] != x["now"] and not x.get("links_only") or any(op[0] in QUIET for op in x["ops"])])
    # links, pictures and answers: line by line, each as often as it was
    after_of = {id(c): line for line, c in found if c is not None}
    quiet = [line for line, c in found if c is None]
    for line, c in lost:
        ops, asked = (c or {}).get("ops") or [], claim.get("asked") or {}
        other = after_of.get(id(c)) if c is not None else next((x for x in quiet if x.text == line.text and x.place == line.place), None)
        if other is None and (gone_to := next((new for by, _, new in reversed([[b, n, o] for b, o, n in ops]) if by == "move"), None)):
            other = next((x for x, d in found if d is not None and d["was"] is None and ["move", "", gone_to] in d["ops"] and x.place == line.place), None)
        other = other or Line(line.place, "", (), (), ())
        if other.text and bold_faults(line, other, ops, asked):
            faults.append(f"what is bold in a line in {line.place} is another word")
        by_link = [op for op in ops if op[0] == "link"]
        if by_link:
            want, new = links_asked(line, by_link, asked), [x for x in other.links if emaillook.leads_to(x[0]) == x[1] and x[0] not in line.text]
            if want is None or letters(other.links) != letters([*want, *new]):
                faults.append(f"a link of a line in {line.place} is not the one that was asked for")
        for what, a, b in (("a link", [ways.get(h, h) for _, h in line.links], [h for _, h in other.links]), ("a picture", line.pictures, other.pictures), ("an answer", line.answers, other.answers)):
            if what == "a link" and by_link:
                continue  # worked out above, each one
            back = collections.Counter(a) - collections.Counter(b)
            if what == "a picture" and any(op[0] == "no_picture" for op in ops):
                faults += [f"a picture of a line in {line.place} goes"] * any(not any(shows(w, said, x) for w in asked.get("no_picture") or []) for x, said in zip(line.pictures, line.said) if x in back)
                continue
            if any((bare(x).casefold() if what == "an answer" else x) not in allowed and x not in allowed and not any(ways.get(h) == x and h in allowed for h in ways) for x in back):
                faults.append(f"{what} of a line in {line.place} goes")
            more = collections.Counter(b) - collections.Counter(a)
            if what == "a link":  # an address in words that came in is a link by itself
                more -= collections.Counter(h for t, h in other.links if emaillook.leads_to(t) == h and t not in line.text)
            if what != "an answer" and more and not (c or {}).get("new_links"):
                faults += [f"{what} of a line in {line.place} is new"] * bool(more)
    for line, c in found:
        if c is None and not line.text:  # a line that is a picture alone
            more = collections.Counter(line.pictures) - collections.Counter(p for x in was for p in x.pictures)
            faults += [f"a picture in {line.place} is new"] * any(p not in {str(x.get("src")).strip() for x in (claim.get("asked") or {}).get("picture") or []} for p in more)
        elif c is not None and c["was"] is None and {op[0] for op in c["ops"]} & {"below"}:
            faults += [f"a link in a new line of {line.place} is not one of its addresses"] * any(emaillook.leads_to(t) != h for t, h in line.links)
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
        for n, x in enumerate(every_line):
            if x.place in (HIDDEN, OUTLOOK) and not any(old in y.text for y in every_line if y.place == TEXT) and re.search(r"(?<!\w)" + re.escape(old) + r"(?!\w)", x.text) and not any(old in tight(stored(b)) for _, _, b in every_op):
                faults.append(f"{at(every_line, n)}, still has the old words")
    faults += exact
    if faults:
        raise Unsure(list(dict.fromkeys(faults)))
