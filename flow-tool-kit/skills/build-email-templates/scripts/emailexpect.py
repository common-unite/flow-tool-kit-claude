"""What an email has to be after one thing was asked of it, worked out from the email as it was and from what the person asked, and from nothing the change says of itself (issue 773: a change that did
nothing, or did it to other words, was let through where it said that it had done it).

    faults(before, after, claim)   [what is not as it was asked]. Of `claim` only "asked", the ask itself, and "body_says", what the question says of the plain-text version, are read

Each kind of ask has its own expectation: the words of every line a person sees, in their order, with where each character leads and whether it is bold; the subject; the plain-text version. The email that
would be written has to be that one. Nothing here is taken from the files that make a change (emailedit.py, emailways.py, emailbody.py). Python 3 standard library only.
"""
from __future__ import annotations

import collections
import difflib
import functools
import html as _html
import re
from html.parser import HTMLParser

import letterhead as lh

# its own, so that a fault in the files that make the edit is none here
STORED = re.compile(r"\{\{\{" + re.escape(lh.SUBMISSION) + r"\.(\w+)\}\}\}")
HIDES = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|mso-hide\s*:\s*all|max-height\s*:\s*0(?:px)?\s*(?:!important\s*)?(?:;|$)|opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)", re.I)  # of a style: nobody sees it


def bare(name: str) -> str:
    return name.split("__")[-2] if name.endswith("__c") else name


def stored(text: str) -> str:
    """The answers of a plan, {{Field}}, as the org keeps them; one that is so already stays."""
    return re.sub(r"\{\{\{[^{}]*\}\}\}|\{\{[^{}]*\}\}", lambda m: m[0] if m[0].startswith("{{{") else lh.merge_lightning(m[0]), str(text))

BLOCKS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "tr", "table", "tbody", "ul", "ol", "blockquote", "center", "hr", "body", "head", "html", "section", "article", "header", "footer"}
ALONE = {"br", "img", "hr", "input", "meta", "link", "col", "wbr", "area", "base", "source"}
BOXES = {"td", "th", "div", "body", "blockquote", "ul", "ol"}
AS_ONE = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " ", **{c: "-" for c in "\u2010\u2011\u2012\u2013\u2014"}}
NOTHING = "\u200b\u200c\u034f\ufeff\u00ad"
A_FIELD = re.compile(r"\{\{\{[^{}]*\}\}\}")
FIELDS: dict[str, str] = {}
STOP = re.compile(r"[.?!\u2026]+[\"')\]]*$")
ANOTHER = re.compile(r"[.?!\u2026]+[\"')\]]*\s+(?=[A-Z0-9\"'(])")
SCHEME = re.compile(r"(?:https?://|mailto:|tel:|sms:)", re.I)
BULLET = re.compile(r"\s*(?:[-*+\u2022\u2023\u2043\u25aa\u25cf\u25e6\u2013\u2014]|\d{1,3}[.)])(?:[ \t\u00a0]+|$)")
AN_ADDRESS = re.compile(r"(?:https?://|www\.)[^\s<>\"]*[^\s<>\".,;:!?)]|[\w.+'-]+@[\w-]+(?:\.[\w-]+)+|\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,}\b(?:/[^\s<>\"]*[^\s<>\".,;:!?)])?")
THE_TEXT, THE_SUBJECT, THE_PLAIN = "the text", "the subject", "the plain-text version"
Char = collections.namedtuple("Char", "c href bold link")


def one_letter(field: str) -> str:
    m = STORED.fullmatch(field)
    return FIELDS.setdefault(bare(m[1]).casefold() if m else re.sub(r"\s+", "", field), chr(0x100000 + len(FIELDS)))


def simple(text) -> str:
    """Words as they are compared: one kind of quote, dash and space, and one character for a merge field."""
    text = A_FIELD.sub(lambda m: one_letter(m[0]), stored(str(text or "")))
    return " ".join("".join(AS_ONE.get(c, c) for c in text if c not in NOTHING).split())


def as_words(text) -> str:
    """What a person gave, which may be a piece of HTML."""
    text = str(text or "")
    return simple(" ".join(_html.unescape(re.sub(r"<br\b[^>]*>", " ", re.sub(r"</?(?:a|b|strong|i|em|u|s|span|font)\b[^>]*>", "", text))).split()) if not text.lstrip().startswith("<") else
                  _html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</?(?:a|b|strong|i|em|u|s|span|font)\b[^>]*>", "", text))))


class Row:
    """One line that a person sees."""

    def __init__(self, tag: str, box: int, item: int):
        self.tag, self.box, self.item, self.chars, self.pictures = tag, box, item, [], []

    @property
    def text(self) -> str:
        return "".join(x.c for x in self.chars)

    def like(self) -> tuple:
        return (re.sub(r" (?=[.,;:!?)])", "", self.text), tuple((x.c, x.href, x.bold) for x in self.chars if x.c != " "), tuple(self.pictures))


class Page(HTMLParser):
    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.rows, self.quiet, self.up, self.buttons, self.n, self.raw, self.pictures = [], [], [], [], 0, [], []  # `quiet`: what nobody sees, or only Outlook shows
        self.feed(str(markup or ""))
        self.close()
        self.ends()

    def ends(self) -> None:
        if self.raw or self.pictures:
            tags = [t for t, *_ in self.up]
            tag = next((t for t in reversed(tags) if t in ("p", "li") or re.fullmatch(r"h[1-6]", t)), tags[-1] if tags else "")
            row = Row(tag, next((n for t, n, *_ in reversed(self.up) if t in BOXES - {"ul", "ol"}), 0), next((n for t, n, *_ in reversed(self.up) if t in ("ul", "ol")), 0) if "li" in tags else 0)
            text, at = "".join(c for c, *_ in self.raw), 0
            for m in [*A_FIELD.finditer(text), None]:
                for c, *how in self.raw[at:m.start() if m else len(text)]:
                    c = AS_ONE.get(c, c)
                    if c in NOTHING or c.isspace() and (not row.chars or row.chars[-1].c == " "):
                        continue
                    row.chars.append(Char(" " if c.isspace() else c, *how))
                if m:
                    row.chars.append(Char(one_letter(m[0]), *self.raw[m.start()][1:]))
                    at = m.end()
            while row.chars and row.chars[-1].c == " ":
                row.chars.pop()
            row.pictures = self.pictures
            if row.chars or row.pictures:
                (self.quiet if any(hid for *_, hid in self.up) else self.rows).append(row)
        self.raw, self.pictures = [], []

    def handle_starttag(self, tag, attrs):
        said = {k: v or "" for k, v in attrs}
        if tag in BLOCKS:
            self.ends()
        if tag == "br":
            self.raw.append((" ", None, False, 0))
        if tag == "img":
            self.pictures = [*self.pictures, (said.get("src", "").strip(), said.get("alt", "").strip())]
        if tag in ALONE:
            return
        self.n += 1
        weight = re.search(r"font-weight\s*:\s*(bold|bolder|normal|lighter|\d+)", said.get("style", ""), re.I)
        above = self.up[-1] if self.up else ("", 0, None, False, 0, False)
        bold = (weight[1].lower() in ("bold", "bolder") or weight[1].isdigit() and int(weight[1]) >= 600) if weight else tag in ("b", "strong", "th") or bool(re.fullmatch(r"h[1-6]", tag)) or above[3]
        href, link = (said.get("href", "").strip(), self.n) if tag == "a" else (above[2], above[4])
        hid = above[5] or "hidden" in said or bool(HIDES.search(said.get("style", ""))) or tag in ("style", "script", "title")
        if hid and not above[5] and tag not in BLOCKS:  # hidden in the middle of a line: its words are none of the line
            pass
        self.up.append((tag, self.n, href, bold, link, hid))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.ends()
        if any(t == tag for t, *_ in self.up):
            while self.up.pop()[0] != tag:
                pass

    def handle_data(self, data):
        above = self.up[-1] if self.up else ("", 0, None, False, 0, False)
        if above[5] and above[0] not in BLOCKS and not any(hid for t, *_, hid in self.up if t in BLOCKS):
            return
        self.raw += [(c, above[2], above[3], above[4]) for c in data]

    def handle_comment(self, data):
        if of := re.match(r"\s*\[if[^\]]*\]>(.*?)(?:<!\[endif\]\s*)?$", data, re.S | re.I):
            inner = Page(of[1])
            self.quiet += [*inner.rows, *inner.quiet]
        for m in re.finditer(r"""<(v:\w+)\b[^>]*\bhref\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*>(.*?)</\1\s*>""", data, re.S | re.I):
            self.buttons.append((as_words(re.sub(r"</?\w[^>]*>", " ", m[4])), _html.unescape(m[2] if m[2] is not None else m[3]).strip()))

    def unknown_decl(self, data):
        pass


@functools.lru_cache(maxsize=32)
def page(markup: str) -> Page:
    """One email, read once: nothing here changes a line it read."""
    return Page(markup)


def places(text: str, words: str) -> list[int]:
    """Where these words stand in a line: in these letters, else in others; whole words, and none that is a part of an address or of a number."""
    whole_ones = [m.span() for m in AN_ADDRESS.finditer(text)]
    for fold in (str, str.casefold):
        have, want = fold(text), fold(words)
        out = [m.start() for m in re.finditer(re.escape(want), have)] if want else []
        if out := [a for a in out if not (re.match(r"\w", want) and a and re.match(r"\w", have[a - 1]) or re.search(r"\w$", want) and re.match(r"\w", have[a + len(want):a + len(want) + 1])
                                        or any(a < q and p < a + len(want) and not (a <= p and q <= a + len(want)) for p, q in whole_ones)
                                        or want[0].isdigit() and re.search(r"\d[.,:]$", have[max(0, a - 2):a]) or want[-1].isdigit() and re.match(r"[.,:]\d", have[a + len(want):]))]:
            return out
    return []


class NotSo(Exception):
    pass


def the_one(rows: list[Row], words: str) -> tuple[int, int, int]:
    """(which line, from, to) of the one place these words stand in."""
    for fold in (False, True):
        found = [(n, a, a + len(words)) for n, r in enumerate(rows) for a in places(r.text, words) if fold or r.text[a:a + len(words)] == words]
        if len(found) > 1:
            raise NotSo("the words it was asked for are there more than once")
        if found:
            return found[0]
    raise NotSo("the words it was asked for are not there")


def differ(a: list[Row], b: list[Row]) -> bool:
    return [r.like() for r in a] != [r.like() for r in b]


def address_of(words: str, to: str) -> str:
    """Where a link that was asked for leads."""
    said = str(to or words).strip()
    if SCHEME.match(said):
        return said
    if "@" in said and " " not in said and "/" not in said:
        return "mailto:" + said
    number = re.sub(r"\s*(?:,\s*)?(?:ext(?:ension|n)?\.?|x)\s*\d+$", "", said, flags=re.I)
    if re.fullmatch(r"\+?[\d\s().\u2010-\u2015-]+", number):
        return "tel:" + "+" * number.startswith("+") + re.sub(r"\D", "", number)
    return "https://" + said


def core(address: str) -> str:
    """An address without what may stand before it and after it."""
    return re.sub(r"^(?:https?://|mailto:|tel:|sms:)?(?:www\.)?", "", str(address).strip(), flags=re.I).rstrip("/").casefold()


def is_address(text: str) -> bool:
    return bool(re.fullmatch(r"(?:https?://|mailto:|tel:|sms:|www\.)\S+|[\w.+'-]+@[\w-]+(?:\.[\w-]+)+|(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?", str(text).strip(), re.I))


def put(row: Row, a: int, z: int, new: str) -> Row:
    """The line with other words from there to there. What is in both, at either end, is what it was."""
    out, old = Row(row.tag, row.box, row.item), row.chars[a:z]
    out.pictures, out.chars = row.pictures, [*row.chars[:a], *(Char(c, None, None, -1) for c in new), *row.chars[z:]]
    return out


def fits(want: Row, now: Row) -> bool:
    """Whether a line has these words, and every character that was there leads where it did and is as bold; a new one (link -1) is held to that in emailexact.py."""
    x, y = [c for c in want.chars if c.c != " "], [c for c in now.chars if c.c != " "]
    spaces = lambda t: re.sub(r" (?=[.,;:!?)])", "", " ".join(t.split()))
    touched = {c.link for c in want.chars if c.link > 0} - {c.link for c in want.chars if c.link > 0 and c.href is not None}
    return spaces(want.text) == spaces(now.text) and want.pictures == now.pictures and len(x) == len(y) and all(p.link == -1 or p.link in touched or (p.href, p.bold) == (q.href, q.bold) for p, q in zip(x, y))


# ---------------------------------------------------------------- one kind of ask each: (the lines there were, the lines there are, what was asked)
def change(was: list[Row], now: list[Row], ask, more: dict) -> None:
    old, new = simple(ask[0]), as_words(ask[1])
    subject = [simple(x) for x in more["subject"]]
    hits = {}
    for exact in (True, False):
        hits = {n: x for n, r in enumerate(was) if (x := [a for a in places(r.text, old) if not exact or r.text[a:a + len(old)] == old])}
        top = [a for a in places(subject[0], old) if not exact or subject[0][a:a + len(old)] == old]
        if hits or top:
            break
    if is_address(ask[0]) and is_address(ask[1]):
        return readdressed(was, now, ask, hits, more)
    if any(len(x) > 1 for x in hits.values()) or len({was[n].text for n in hits}) > 1 or len(top) > 1:
        raise NotSo("the words it was asked for are there more than once")
    quiet = [[r.text for r in p.quiet if places(r.text, old)] for p in more["pages"]]
    if not hits and not top and quiet[0] and (len(quiet[1]) < len(quiet[0]) or places(new, old)):
        pass  # in what nobody sees alone
    elif not hits and not top and not more["in_plain"](old) and not any(places(x, new) for x in (subject[0], *(r.text for r in was)) if new):
        raise NotSo("the words it was asked for are not there")
    want = []
    for n, r in enumerate(was):
        if n in hits:
            a = hits[n][0]
            r = put(r, a, a + len(old), new)
            if any(c.link > 0 for c in was[n].chars[a:a + len(old)]):  # an address that is another one: its link follows it, which emailexact.py holds to its words
                links = {c.link for c in was[n].chars[a:a + len(old)]}
                r.chars = [c._replace(link=-1) if c.link in links else c for c in r.chars]
            if not r.text.strip() and not r.pictures:
                continue
        want.append(r)
    if len(want) != len(now) or not all(map(fits, want, now)):
        raise NotSo("the words are not the ones that were asked for, or not they alone")
    if top:
        squeeze = lambda t: re.sub(r" (?=[.,;:!?)])", "", " ".join(t.split()))
        if squeeze(subject[1]) != squeeze(subject[0][:top[0]] + new + subject[0][top[0] + len(old):]):
            raise NotSo("the subject does not say what was asked for")
    elif subject[0] != subject[1]:
        raise NotSo("the subject is another one")


def readdressed(was, now, ask, hits, more) -> None:
    old, new = core(ask[0]), core(ask[1])
    leads = lambda h: h is not None and re.split(r"[?#]", core(h))[0].rstrip("/") == re.split(r"[?#]", old)[0].rstrip("/") and ("?" not in old or core(h) == old)
    pages = more["pages"]
    ends = [h for p in pages for h in [*(c.href for r in p.rows for c in r.chars if c.href is not None), *(h for _, h in p.buttons)]]
    here = any(leads(h) for h in ends[:sum(len([c for c in r.chars if c.href is not None]) for r in pages[0].rows) + len(pages[0].buttons)])
    if len(was) != len(now):
        raise NotSo("a line comes or goes with an address")
    for r, s in zip(was, now):
        its = {c.link for c in r.chars if leads(c.href)}
        if not its and not places(r.text, simple(ask[0])) and r.like() != s.like():
            raise NotSo("another line changes with an address")
    theirs = [(c.href, d.href) for r, s in zip(was, now) if len(r.chars) == len(s.chars) for c, d in zip(r.chars, s.chars)] + [(a[1], b[1]) for a, b in zip(pages[0].buttons, pages[1].buttons)]
    if any(leads(a) and not core(b or "").startswith(new) or not leads(a) and a != b for a, b in theirs) or old not in new and any(leads(h) for h in [*(c.href for s in now for c in s.chars), *(h for _, h in pages[1].buttons)]):
        raise NotSo("a link does not lead where it was asked to")
    if not here and not hits and not more["in_plain"](simple(ask[0])) and simple(more["subject"][0]) == simple(more["subject"][1]) and not any(new in core(h or "") or new in r.text.casefold() for r in was for h in {c.href for c in r.chars}):
        raise NotSo("the address it was asked for is not there")
    if any(places(s.text, simple(ask[0])) for s in now) and simple(ask[0]) not in simple(ask[1]):
        raise NotSo("the old address still stands there")


def link(was, now, ask, more) -> None:
    words, to = simple(ask[0]), None if str(ask[1]).strip().casefold() == "off" else address_of(ask[0], ask[1])
    exact = [(n, a) for n, r in enumerate(was) for a in places(r.text, words) if r.text[a:a + len(words)] == words]
    found = exact or [(n, a) for n, r in enumerate(was) for a in places(r.text, words)]
    if not found:
        raise NotSo("the words it was asked for are not there")
    size = len(re.sub(r"\s*(?:,\s*)?(?:ext(?:ension|n)?\.?|x)\s*\d+$", "", words, flags=re.I)) if re.match(r"tel:", to or "") else len(words)
    if to is None:
        found = [(n, a) for n, a in found if any(c.link for c in was[n].chars[a:a + len(words)])]
    in_links = [{c.link for c in was[n].chars[a:a + size] if c.c != " "} for n, a in found]
    loose = [x for x, its in zip(found, in_links) if its == {0}]
    if any(len(x) > 1 and 0 in x for x in in_links):
        raise NotSo("a link starts among the words it was asked for")
    want = [Row(r.tag, r.box, r.item) for r in was]
    for r, w in zip(was, want):
        w.chars, w.pictures = list(r.chars), r.pictures
    led, before = set(), [b for b in more["pages"][0].buttons]
    if loose and to is not None:
        for n, a in loose:
            want[n].chars[a:a + size] = [c._replace(href=to) for c in want[n].chars[a:a + size]]
    elif not loose:
        for (n, _), its in zip(found, in_links):
            led |= {(c.href, "".join(x.c for x in was[n].chars if x.link == c.link)) for c in was[n].chars if c.link in its}
            want[n].chars = [c._replace(href=to) if c.link in its else c for c in want[n].chars]
        if len({h for h, _ in led}) > 1:
            raise NotSo("the words it was asked for are more than one link")
    if differ(want, now):
        raise NotSo("a link is not the one that was asked for, or not it alone")
    then = [(w, to if any(h == x and w.casefold() == said.casefold() for x, said in led) else h) for w, h in before]
    if then != more["pages"][1].buttons:
        raise NotSo("a button only Outlook shows does not lead where it was asked to")


def weigh(was, now, words: str, bold: bool) -> None:
    n, a, z = the_one(was, simple(words))
    r = Row(was[n].tag, was[n].box, was[n].item)
    r.pictures, r.chars = was[n].pictures, [c._replace(bold=bold) if a <= k < z else c for k, c in enumerate(was[n].chars)]
    if differ([*was[:n], r, *was[n + 1:]], now):
        raise NotSo("what is bold is not what was asked for, or not that alone")


def after(was, now, ask, more) -> int:
    n, a, z = the_one(was, simple(ask[0]))
    new, before = as_words(ask[1]), [as_words(x) for x in more["beside"]]
    if len(was) != len(now):
        raise NotSo("a line comes or goes with a sentence")
    text, at = was[n].text, z
    for at in range(z, len(text) + 1):
        said = text[z:at]
        for x in before:
            said = said.replace(" " + x, "", 1) if said.endswith(x) else said
        if STOP.search(text[:at]) and not ANOTHER.search(said) and fits(put(was[n], at, at, " " + new), now[n]) and (at == len(text) or text[at] == " ") and not any(text[at:].startswith(" " + x) for x in before):
            break
    else:
        raise NotSo("the new sentence is not right after the one it was asked for")
    if differ([*was[:n], *was[n + 1:]], [*now[:n], *now[n + 1:]]):
        raise NotSo("another line changes with a sentence")
    return at


def below(was, now, ask, more) -> None:
    n, _, _ = the_one(was, simple(ask[0]))
    new, before = as_words(ask[1]), [as_words(x) for x in more["beside"]]
    at = n + 1
    while at < len(was) and was[at].text in before:
        at += 1
    if len(now) != len(was) + 1 or differ(was, [*now[:at], *now[at + 1:]]) or now[at].text != new:
        raise NotSo("the new line is not right below the one it was asked for, or not alone")


def move(was, now, ask, more) -> None:
    n, _, _ = the_one(was, simple(ask[0]))
    line, rest = was[n], [*was[:n], *was[n + 1:]]
    if str(ask[1]).strip():
        to = the_one(was, simple(ask[1]))[0]
        at = to + 1 if to < n else to
        if to == n:
            raise NotSo("a line does not go below itself")
    elif line.item:
        at = next(k for k, r in enumerate(was) if r.item == line.item)
    else:
        head = next((k for k, r in enumerate(was) if re.fullmatch(r"h[1-6]", r.tag)), -1)
        at = next((k for k, r in enumerate(was) if k > head and r.tag == line.tag and r.box == line.box and not r.item), n)
    if differ([*rest[:at], line, *rest[at:]], now):
        raise NotSo("a line is not where it was asked to go, or not it alone")


def picture(was, now, ask, more) -> None:
    of = (str(ask.get("src") or "").strip(), str(ask.get("alt") or "").strip())
    new = [n for n, r in enumerate(now) if of in r.pictures and not r.chars]
    if len(now) != len(was) + 1 or not any(not differ(was, [*now[:n], *now[n + 1:]]) for n in new):
        raise NotSo("the picture that was asked for is not there, or not it alone")
    if ask.get("below") and not any(n and places(now[n - 1].text, simple(ask["below"])) for n in new):
        raise NotSo("the picture is not where it was asked to go")


def no_picture(was, now, what: str, more) -> None:
    want = str(what).strip().casefold()
    names = lambda src, alt: [alt.casefold(), re.split(r"[?#]", src)[0].rpartition("/")[2].casefold()]
    mine = {p for r in was for p in r.pictures if any(want in x for x in names(*p) if x)}
    exact = {p for p in mine if any(want in (x, x.rpartition(".")[0]) for x in names(*p) if x)}
    mine = exact or mine
    if len({src for src, _ in mine}) != 1:
        raise NotSo("the picture it was asked for is no one picture")
    want_rows = []
    for r in was:
        out = Row(r.tag, r.box, r.item)
        out.chars, out.pictures = r.chars, [p for p in r.pictures if p not in mine]
        want_rows += [out] if out.chars or out.pictures else []
    if differ(want_rows, [r for r in now if r.chars or r.pictures]):
        raise NotSo("the picture that was asked for is still there, or not it alone goes")


def whole(was: list[Row], now: list[Row], asked: dict, more: dict) -> None:
    """Asks that say a whole thing: each of them is there. What else changes is held to them by the other half (emailexact.py)."""
    every, html = [r.text for r in now], more["html"]
    loose = lambda t: re.sub(r"\s+", "", t).casefold()
    joined = loose(" ".join(every))
    if asked.get("subject") and simple(more["subject"][1]) != simple(asked["subject"]):
        raise NotSo("the subject is not the one that was asked for")
    if asked.get("heading") and not any(re.fullmatch(r"h[1-6]", r.tag) and loose(r.text) == loose(as_words(asked["heading"])) for r in now):
        raise NotSo("the heading is not the one that was asked for")
    fields = lambda text: {bare(m).casefold() for m in STORED.findall(str(text))}
    stems = {re.sub(r"(?:_lines|_list)?(?:__c)?$", "", f) for f in fields(html[1])}
    if any(loose(as_words(x)) not in joined for x in [*(asked.get("paragraphs") or []), *(asked.get("add") or [])]):
        raise NotSo("words that were asked for are not there")
    if any(re.sub(r"(?:_lines|_list)?(?:__c)?$", "", bare(x).casefold()) not in stems for x in asked.get("show") or []):
        raise NotSo("an answer that was asked for is not there")
    if asked.get("contact") and loose(simple(asked["contact"])) not in joined:
        raise NotSo("who to write to is not there")
    for field, new, label in asked.get("points") or []:
        if any(simple(label).casefold().rstrip(":") in r.text.casefold() and one_letter("{{{x.%s}}}" % field) in r.text for r in now):
            raise NotSo("a line still shows another answer")


# ---------------------------------------------------------------- the plain-text version
class NotExact(Exception):
    """It cannot be changed in one of the two exact ways: then it stays, and the question says so."""


class Plain:
    """The plain-text version with one ask done to it: words that are in it once, on one line, are others; or one whole line goes, comes or moves."""

    def __init__(self, body: str):
        self.rows = [[x, e, False] for x, e in re.findall(r"([^\r\n]*)(\r\n|\n|\r|$)", body) if x or e]  # the last: only its words are held to
        self.end, self.open = next((e for _, e, _ in self.rows if e), "\n"), bool(self.rows) and not self.rows[-1][1]

    @staticmethod
    def letters(row: str) -> tuple[str, list[tuple[int, int]]]:
        """(a line as it is compared, where each letter of that stands in it)."""
        out, at = "", []
        for m in re.finditer(r"\{\{\{[^{}]*\}\}\}|\s+|.", row):
            c = one_letter(m[0]) if len(m[0]) > 3 and m[0][0] == "{" else " " if m[0].isspace() else AS_ONE.get(m[0], m[0])
            if c not in NOTHING:
                out, at = out + c, [*at, m.span()]
        return out, at

    def once(self, words: str) -> tuple[int, int, int]:
        found = []
        for n, (row, *_) in enumerate(self.rows):
            text, at = self.letters(row)
            found += [(n, at[a][0], at[a + len(words) - 1][1]) for a in places(text, words) if text[a:a + len(words)] == words]
        if len(found) != 1:
            raise NotExact
        return found[0]

    def line(self, words: str) -> int:
        found = [n for n, (row, *_) in enumerate(self.rows) if words and words in (simple(row), simple(row[len(self.mark(n)):]))]
        if len(found) != 1:
            raise NotExact
        return found[0]

    def mark(self, n: int) -> str:
        m = BULLET.match(self.rows[n][0])
        return m[0] if m else ""

    def unnumbered(self, *rows: int) -> None:
        if any(re.search(r"\d", self.mark(n)) for n in rows):
            raise NotExact

    def says(self, n: int) -> bool:
        return 0 <= n < len(self.rows) and self.rows[n][0].strip() != ""

    def in_a_list(self, n: int) -> bool:
        return self.says(n - 1) or self.says(n + 1) or self.mark(n) != "" and [bool(self.mark(k)) for k in range(len(self.rows))].count(True) == 1

    def drop(self, n: int) -> None:
        after_it = [r for r in self.rows[n + 1:] if r[0].strip()]
        self.rows.pop(n)
        if n < len(self.rows) and not self.says(n) and not self.says(n - 1):
            self.rows.pop(n)
        elif not after_it and n > 0 and not self.says(n - 1):
            self.rows.pop(n - 1)

    def insert(self, n: int, text: str, above: bool, tight: bool, loose: bool = False) -> None:
        self.rows[n][1] = self.rows[n][1] or self.end
        new = [[text, self.end, loose]]
        gap = [] if tight else [["", self.end, False]]
        at = n if above else n + 1
        self.rows = self.rows[:at] + (new + gap if above else gap + new) + self.rows[at:]

    def is_now(self, text: str) -> bool:
        if self.open and self.rows and self.rows[-1][1]:
            self.rows[-1][1] = ""
        theirs = [(x, e) for x, e in re.findall(r"([^\r\n]*)(\r\n|\n|\r|$)", text) if x or e]
        return len(theirs) == len(self.rows) and all(e == f and (x == y or loose and simple(x) == simple(y) and not re.search(r"\s{2,}|\s$", x)) for (x, e), (y, f, loose) in zip(theirs, self.rows))

    # ---- one kind of ask each
    def change(self, old: str, new: str) -> None:
        n, a, z = self.once(old)
        row, come = self.rows[n][0], stored(new).split()
        if come:
            have = [(a + m.start(), a + m.end()) for m in re.finditer(r"\S+", row[a:z])]
            if len(have) == len(old.split()):
                front = 0
                while front < min(len(have), len(come)) - 1 and simple(row[slice(*have[front])]) == simple(come[front]):
                    front += 1
                have, come = have[front:], come[front:]
                back = 0
                while back < min(len(have), len(come)) - 1 and simple(row[slice(*have[-1 - back])]) == simple(come[-1 - back]):
                    back += 1
                a, z, come = have[0][0], have[len(have) - 1 - back][1], come[:len(come) - back]
            self.rows[n][0] = row[:a] + " ".join(come) + row[z:]
            return
        mark, left, right = self.mark(n), row[:a], row[z:]
        if re.match(r"[ \t]", right) and (left == mark or re.search(r"\s$", left) or not left.strip()):
            right = re.sub(r"^[ \t]+", "", right)
        elif left != mark and re.match(r"\s*$|[.,;:!?)]", right):
            left = re.sub(r"[ \t]+$", "", left)
        if (left + right).strip() in ("", mark.strip()):
            self.unnumbered(n)
            self.drop(n)
        else:
            self.rows[n][0] = left + right

    def after(self, held: str, more: str) -> None:
        n, _, z = self.once(held)
        self.rows[n][0] = self.rows[n][0][:z] + " " + " ".join(stored(more).split()) + self.rows[n][0][z:]

    def below(self, anchor: str, more: str, above: bool = False, loose: bool = False) -> None:
        n = self.line(anchor)
        self.unnumbered(n)
        self.insert(n, self.mark(n) + " ".join(stored(more).split()), above, self.in_a_list(n), loose)

    def moves(self, line: str, other: str, above: bool) -> None:
        n, to = self.line(line), self.line(other)
        self.unnumbered(n, to)
        row, tight = self.rows[n][0], self.in_a_list(to)
        self.drop(n)
        self.insert(self.line(other), row, above, tight)

    def address(self, old: str, new: str, goes_on: bool) -> None:
        found = []
        for n, (row, *_) in enumerate(self.rows):
            for m in re.finditer(re.escape(old), row, re.I):
                before, behind = row[:m.start()], row[m.end():]
                scheme = re.search(r"(?:https?://|mailto:|tel:)$", before, re.I)
                if re.match(r"[\w%@-]|/[^\s)]|\.\w", behind) or not goes_on and behind[:1] in ("?", "#", "&") and behind[:1]:
                    continue
                if not scheme and re.search(r"[\w@./-]$", before):
                    if before.casefold().endswith("www."):
                        raise NotExact
                    continue
                found.append((n, scheme.start() if scheme and SCHEME.match(new) else m.start(), m.end()))
        if len(found) > 1:
            raise NotExact
        for n, a, z in found:
            self.rows[n][0] = self.rows[n][0][:a] + new + self.rows[n][0][z:]


def in_plain(held: Plain, kind: str, ask, was: list[Row], now: list[Row], more: dict) -> None:
    """The ask done to the plain-text version, by what the two emails show of it."""
    if kind in ("bold", "plain", "picture", "no_picture"):
        return
    if kind == "link" or kind == "change" and is_address(ask[0]) and is_address(ask[1]):
        if kind == "change":
            return held.address(str(ask[0]).strip(), str(ask[1]).strip(), True)
        olds = {c.href for r in was for a in places(r.text, simple(ask[0])) for c in r.chars[a:a + len(simple(ask[0]))] if c.href}
        to = None if str(ask[1]).strip().casefold() == "off" else address_of(ask[0], ask[1])
        for old in olds - {to}:
            mail = [SCHEME.sub("", x) for x in (old, to or "") if x.casefold().startswith("mailto:")]
            old_one = SCHEME.sub("", old) if old.casefold().startswith("mailto:") else old
            stays = any(c.href and core(re.split(r"[?#]", c.href)[0]) == core(re.split(r"[?#]", old)[0]) for r in now for c in r.chars)
            if to is None or stays or len(mail) == 1:
                if any(old_one.casefold() in r[0].casefold() for r in held.rows):
                    raise NotExact
            else:
                held.address(*(mail or (old, to)), False)
        return
    if kind == "change":
        old = simple(ask[0])
        hits = [r.text[a:a + len(old)] for r in was for a in places(r.text, old)]
        top = [t[a:a + len(old)] for t in [simple(more["subject"][0])] for a in places(t, old)]
        there = any(places(held.letters(r[0])[0], (hits or top or [old])[0]) for r in held.rows)
        if hits and [r.like() for r in was] == [r.like() for r in now] or not hits and not there:
            return
        return held.change((hits or top or [old])[0], ask[1])
    if kind == "after":
        n, a, _ = the_one(was, simple(ask[0]))
        return held.after(was[n].text[a:after(was, now, ask, more)], ask[1])
    if kind == "below":
        n, _, _ = the_one(was, simple(ask[0]))
        while n + 1 < len(was) and was[n + 1].text in [as_words(x) for x in more["beside"]]:
            n += 1
        return held.below(was[n].text, ask[1])
    if kind == "move":
        if [r.text for r in was] == [r.text for r in now]:
            return
        line = was[the_one(was, simple(ask[0]))[0]].text
        if str(ask[1]).strip():
            return held.moves(line, was[the_one(was, simple(ask[1]))[0]].text, False)
        return held.moves(line, now[[r.text for r in now].index(line) + 1].text, True)
    old, new = [r.text for r in was if r.text], [r.text for r in now if r.text]
    codes = difflib.SequenceMatcher(None, old, new, False).get_opcodes()
    outs, ins = [], []
    for how, i, j, k, m in codes:
        if how == "equal":
            continue
        same = min(j - i, m - k) if how == "replace" else 0
        pairs = [(i + x, k + x) for x in range(same)] if j - i == m - k else nearest(old, new, range(i, j), range(k, m))
        for p, q in pairs:
            n = held.line(old[p])
            held.rows[n] = [(held.mark(n) if simple(held.rows[n][0]) != old[p] else "") + new[q], held.rows[n][1], True]
        outs += [p for p in range(i, j) if p not in {x for x, _ in pairs}]
        ins += [q for q in range(k, m) if q not in {y for _, y in pairs}]
    for q in ins:
        if q:
            held.below(new[q - 1], new[q], loose=True)
        else:
            held.below(new[1], new[0], above=True, loose=True)
    for p in outs:
        n = held.line(old[p])
        held.unnumbered(n)
        held.drop(n)


def nearest(old: list[str], new: list[str], some, others) -> list[tuple[int, int]]:
    """Which line is which in other words, where more of them come than go."""
    out, left = [], list(others)
    for p in some:
        best = max(left, key=lambda q: difflib.SequenceMatcher(None, old[p].split(), new[q].split(), False).ratio(), default=None)
        if best is not None and difflib.SequenceMatcher(None, old[p].split(), new[best].split(), False).ratio() >= .3:
            out.append((p, best))
            left = [q for q in left if q > best]
    return out


def the_plain(before: dict, after_it: dict, asked: dict, says: list[str]) -> str | None:
    """The plain-text version is the one it was with the ask done to it in that exact way, to the byte; or it is as it was, and the question says so."""
    a, b = (str(x.get("Body") or "") for x in (before, after_it))
    if not a.strip():
        return None if a == b else "it is new"
    if a == b and says:
        return None
    if says:
        return "the question says that it stays as it was, and it does not"
    kind, ask, was, now, more = parts(before, after_it, asked)
    held = Plain(a)
    try:
        in_plain(held, kind, ask, was, now, more)
    except (NotExact, NotSo, IndexError, ValueError):
        return "it stays as it was, and the question does not say so" if a == b else "it is not changed in one of the ways that are exact"
    return None if held.is_now(b) else "it does not change with the rest, and the question does not say so" if a == b else "it is not the one that was asked for, or not that alone"


ONE_BY_ONE = {"change": change, "link": link, "bold": lambda w, n, a, m: weigh(w, n, a, True), "plain": lambda w, n, a, m: weigh(w, n, a, False), "after": after, "below": below, "move": move,
              "picture": picture, "no_picture": no_picture}


def parts(before: dict, after_it: dict, asked: dict) -> tuple:
    """(what kind of ask it is, the ask, the lines before, the lines after, the rest)."""
    asks = [(k, v) for k in ONE_BY_ONE for v in asked.get(k) or []]
    if len(asks) > 1:
        raise NotSo("more than one thing was asked for in one step")
    pages = [page(str(x.get("HtmlValue") or "")) for x in (before, after_it)]
    body = re.split(r"[\r\n]+", str(before.get("Body") or ""))
    more = {"subject": [str(x.get("Subject") or "") for x in (before, after_it)], "pages": pages, "beside": asked.get("beside") or [], "html": [str(x.get("HtmlValue") or "") for x in (before, after_it)],
            "in_plain": lambda words: any(places(simple(r), words) for r in body)}
    return (*(asks[0] if asks else ("whole", None)), pages[0].rows, pages[1].rows, more)


def faults(before: dict, after_it: dict, claim: dict) -> list[str]:
    asked, out = claim.get("asked") or {}, []
    try:
        kind, ask, was, now, more = parts(before, after_it, asked)
        if kind == "whole":
            whole(was, now, asked, more)
        else:
            ONE_BY_ONE[kind](was, now, ask, more)
            if kind != "change" and more["subject"][0] != more["subject"][1]:
                raise NotSo("the subject changes too")
    except NotSo as no:
        return [f"{THE_TEXT}: {no}"]
    if why := the_plain(before, after_it, asked, claim.get("body_says") or []):
        out.append(f"{THE_PLAIN}: {why}")
    return out
