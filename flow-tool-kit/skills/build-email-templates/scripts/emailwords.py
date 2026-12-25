"""The words of an email as a person sees them, and where each stands in its HTML: so words are looked for in what is seen and nowhere else, and every tag, address and merge field keeps
its very bytes (issue 762: "www" was changed in a link's address, "contact2" in the name of a merge field, and "May" in "you may").

    Words(markup)              its text, a character for each one that is seen. A merge field is one character, a <br> a line break, a tag none
        .find(old, loose)      [(from, to)] where these words stand: whole words, never a part of an address or of a number; `loose`: in capitals or not
        .reworded(a, z, new)   the markup with these words there: a word that is in both stays where it is, with its tags around it
    hides(tag), unseen_spans(markup)   what nobody sees
    alike(old)                 words as they are compared; ADDRESS: what is one word whatever is in it
    written(text)              words of a plan as they stand in the HTML of an email in the org

Nothing here reads an org or a file. Python 3 standard library only.
"""
from __future__ import annotations

import difflib
import html as _html
import re

import letterhead as lh

STORED = re.compile(r"\{\{\{" + re.escape(lh.SUBMISSION) + r"\.(\w+)\}\}\}")
A_MERGE = r"\{\{\{[^{}]*\}\}\}|\{\{[^{}]*\}\}|\{![^{}]*\}"
UNSEEN = r"<(?P<unseen>style|script|title)\b[^>]*>.*?</(?P=unseen)\s*>"
A_TAG = r"</?[a-z!?](?:\"[^\"]*\"|'[^']*'|[^'\">])*>"
IF_OUTLOOK = r"<!--\s*\[if[^\]]*\]>(?:\s*<!-->)?|(?:<!--\s*)?<!\[endif\](?:--)?>"  # what stands between the two is words too, for those who see it
TOKEN = re.compile(rf"{IF_OUTLOOK}|<!--.*?-->|{UNSEEN}|{A_TAG}|{A_MERGE}|&(?:#\d+|#x[0-9a-f]+|[a-z][a-z0-9]*);|.", re.S | re.I)
PLAIN = re.compile(rf"{A_MERGE}|.", re.S)
ADDRESS = re.compile(r"(?:https?://|www\.)[^\s<>\"]*[^\s<>\".,;:!?)]|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,}\b(?:/[^\s<>\"]*[^\s<>\".,;:!?)])?")
INLINE_CLOSED, INLINE_OPEN = r"(?:</(?:a|b|strong|i|em|u|s|span|font)\s*>)+", r"(?:<(?:a|b|strong|i|em|u|s|span|font)\b[^>]*>)+$"
EMPTY = re.compile(r"<(b|strong|i|em|u|s|span|font|small|big|mark)\b[^>]*></\1\s*>", re.I)
A_HREF = re.compile(r"""(\bhref\s*=\s*)(?:"([^"]*)"|'([^']*)')""", re.I)
HIDES = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|mso-hide\s*:\s*all|max-height\s*:\s*0(?:px)?\s*(?:!important\s*)?(?:;|$)|opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)", re.I)  # of a style: nobody sees it
A_STYLE = re.compile(r"""\bstyle\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
VOID = ("br", "img", "hr", "input", "meta", "link", "col", "wbr", "area", "base", "source")
MERGES: dict[str, str] = {}  # a merge field as it is compared: the one character that stands for it


def hides(tag: str) -> bool:
    """Whether what a tag holds is seen by nobody."""
    style = A_STYLE.search(tag)
    return bool(style and HIDES.search(style[1] if style[1] is not None else style[2])) or bool(re.search(r"\shidden(?=[\s=>])", re.sub(r"""\"[^\"]*\"|'[^']*'""", "", tag), re.I))


def unseen_spans(markup: str) -> list[tuple[int, int]]:
    """Where what nobody sees stands: from its tag to the one that ends it."""
    out, held, start = [], [], 0
    for m in re.finditer(rf"<!--.*?-->|{A_TAG}", markup, re.S | re.I):
        tag = re.match(r"<(/?)([\w:]+)", m[0])
        if not tag or tag[2].lower() in VOID or m[0].endswith("/>"):
            continue
        name = tag[2].lower()
        if held:
            if name == held[0]:
                held.pop() if tag[1] else held.append(name)
                if not held:
                    out.append((start, m.end()))
        elif not tag[1] and hides(m[0]):
            held, start = [name], m.start()
    return out


def bare(name: str) -> str:
    return name.split("__")[-2] if name.endswith("__c") else name


def written(text: str) -> str:
    text = str(text).strip()
    out = stored(text if text.startswith("<") else re.sub(r"[ \t\r]*\n[ \t]*", "<br />", _html.escape(text)))  # a line that ends is one there too
    return re.sub(r"\s*/>", " />", out).replace("&#160;", "&nbsp;")


def stored(text: str) -> str:
    """The merge fields of a plan as the org keeps them; one that is so already stays."""
    return re.sub(r"\{\{\{[^{}]*\}\}\}|[^{]+|\{\{[^{}]*\}\}|\{", lambda m: m[0] if m[0].startswith("{{{") else lh.merge_lightning(m[0]), str(text))


def one_character(merge: str) -> str:
    field = STORED.fullmatch(stored(merge))
    key = bare(field[1]).casefold() if field else re.sub(r"\s+", "", merge)
    return MERGES.setdefault(key, chr(0xF0000 + len(MERGES)))


def alike(text: str) -> str:
    """Words as they are compared: a curled quote is a straight one."""
    return re.sub("[\u201c\u201d]", '"', re.sub("[\u2018\u2019]", "'", re.sub(A_MERGE, lambda m: one_character(m[0]), str(text))))


def words_in(text: str) -> list[str]:
    return re.findall(rf"(?:{A_MERGE}|\S)+", str(text))


PHONE = re.compile(r"(?<![\w.])\+?\(?\d[\d\s().\-\u2010-\u2013/]{5,}\d(?!\w)")
AN_ADDRESS = re.compile(r"[^\s@]@[^\s@]|https?://|www\.|\d[\d\s().\-]{5,}\d")  # a word that is one


def numbers_whole(words: list[str]) -> list[tuple[int, int]]:
    """Where each word stands, a telephone number written with spaces as one."""
    out, line, at = [], " ".join(words), 0
    starts = [sum(len(w) + 1 for w in words[:n]) for n in range(len(words))]
    calls = [m.span() for m in PHONE.finditer(line)]
    while at < len(words):
        end = at + 1
        if of := next((c for c in calls if starts[at] <= c[0] < starts[at] + len(words[at])), None):
            while end < len(words) and starts[end] < of[1]:
                end += 1
        out.append((at, end))
        at = end
    return out


class Words:
    def __init__(self, markup, html: bool = True, plan: bool = False, unseen: bool = False):
        """`html`: False for a subject, which is only words. `plan`: its merge fields are as a plan writes them, {{X}}. `unseen`: with what is
        hidden in it, for a copy that is hidden itself."""
        self.markup, self.html, self.plan = str(markup or ""), html, plan
        seen, self.at, self.within, self.links, open_one = [], [], [], [], None
        hidden = unseen_spans(self.markup) if html and not unseen else []
        for m in (TOKEN if html else PLAIN).finditer(self.markup):
            token, (a, z) = m[0], m.span()
            if any(p <= a < q for p, q in hidden):
                continue
            if re.fullmatch(A_MERGE, token):
                character = one_character(token)
            elif html and len(token) > 1 and token[0] == "<":
                tag = re.match(r"<(/?)([\w:]+)", token)
                name = tag[2].lower() if tag else ""
                if name == "a" and not tag[1]:
                    open_one = len(self.links)
                    self.links.append({"open": (a, z), "shut": None})
                elif name == "a" and open_one is not None:
                    self.links[open_one]["shut"], open_one = (a, z), None
                if name != "br":
                    continue
                character, a = "\n", z  # it is a tag: whatever goes beside it, it stays
            elif html and len(token) > 1:
                character = _html.unescape(token)
                character = character if len(character) == 1 else "\ufffd"
            else:
                character = token
            seen.append(alike(character))
            self.at.append((a, z))
            self.within.append(open_one)
        self.text = "".join(seen)

    def find(self, old: str, loose: bool = False) -> list[tuple[int, int]]:
        words = alike(old).split()
        if not words:
            return []
        whole = [m.span() for m in ADDRESS.finditer(self.text)]
        out = []
        for m in re.finditer(r"\s+".join(map(re.escape, words)), self.text, re.I if loose else 0):
            a, z = m.span()
            before, after = self.text[max(0, a - 2):a], self.text[z:z + 2]
            if re.match(r"\w", self.text[a]) and re.search(r"\w\Z", before) or re.match(r"\w", self.text[z - 1]) and re.match(r"\w", after):
                continue
            if self.text[a].isdigit() and re.search(r"\d[.,:]\Z", before) or self.text[z - 1].isdigit() and re.match(r"[.,:]\d", after):
                continue
            if any(a < q and p < z and not (a <= p and q <= z) for p, q in whole):
                continue
            out.append((a, z))
        return out

    def anchors(self) -> list[tuple[str, str, tuple[int, int]]]:
        """[(where it leads, its words, where its tag stands)] of each link."""
        out = []
        for n, link in enumerate(self.links):
            href = A_HREF.search(self.markup[link["open"][0]:link["open"][1]])
            held = [k for k, x in enumerate(self.within) if x == n]
            out.append((_html.unescape(href[2] if href[2] is not None else href[3]) if href else "", self.said(held[0], held[-1] + 1) if held else "", link["open"]))
        return out

    def said(self, a: int, z: int) -> str:
        """These words as they are written there."""
        return re.sub(r"\s+", " ", "".join(_html.unescape(self.markup[p:q]) if q > p else " " for p, q in self.at[a:z])).strip()

    def reworded(self, a: int, z: int, new: str) -> str:
        text, edits, gone = self.text, [], set()
        had = [(a + m.start(), a + m.end()) for m in re.finditer(r"\S+", text[a:z])]
        come = [new.strip()] if (drawn := self.html and re.match(rf"{A_TAG}", new.strip(), re.I) and new.strip().endswith(">")) else words_in(new)

        def put(at: int, words: str) -> None:
            edits.append((at, at, words))

        def write(words: list[str]) -> str:
            text = " ".join(words)
            text = _html.escape(text) if self.html and not drawn else text
            return text if self.plan else stored(text)

        def out(s: int, e: int) -> None:
            gone.update(range(s, e))
            space = lambda n: text[n].isspace()
            if e < len(text) and space(e) and (s == 0 or space(s - 1)):
                while e < len(text) and space(e):
                    gone.add(e)
                    e += 1
            elif (e == len(text) or text[e] in ".,;:!?)") and s and space(s - 1):
                while s and space(s - 1):
                    s -= 1
                    gone.add(s)
        if not drawn:
            had = [(had[p][0], had[q - 1][1]) for p, q in numbers_whole([text[s:e] for s, e in had])]
            come = [" ".join(come[p:q]) for p, q in numbers_whole(come)]
        steps = []
        for how, i, j, k, m in difflib.SequenceMatcher(None, [text[s:e] for s, e in had], [alike(w) for w in come], False).get_opcodes():
            own = [[n for n in some if AN_ADDRESS.search(w[n])] for some, w in ((range(i, j), [text[s:e] for s, e in had]), (range(k, m), come))] if how == "replace" else [[], []]
            if not drawn and len(own[0]) == len(own[1]) == 1 and (j - i > 1 or m - k > 1):  # one address is another one: it goes where the first stood, in its link
                (x,), (y,) = own
                steps += [(("replace" if x > i and y > k else "delete" if x > i else "insert"), i, x, k, y)] if x > i or y > k else []
                steps.append(("replace", x, x + 1, y, y + 1))
                steps += [(("replace" if j > x + 1 and m > y + 1 else "delete" if j > x + 1 else "insert"), x + 1, j, y + 1, m)] if j > x + 1 or m > y + 1 else []
            else:
                steps.append((how, i, j, k, m))
        for how, i, j, k, m in steps:
            if how == "replace":
                s, e = had[i][0], had[j - 1][1]
                if not drawn and len({self.within[n] for n in range(s, e)}) > 1:  # a stop or a bracket after a link is none of its words
                    first, last = come[k], come[m - 1]
                    while e - s > 1 and self.within[e - 1] is None and text[e - 1] in ".,;:!?)" and last.endswith(text[e - 1]) and len(last) > 1:
                        e, last = e - 1, last[:-1]
                        come[m - 1] = last
                    first = come[k]
                    while e - s > 1 and self.within[s] is None and text[s] in "([\"'" and first.startswith(text[s]) and len(first) > 1:
                        s, first = s + 1, first[1:]
                        come[k] = first
                free = next((n for n in range(s, e) if self.within[n] is None), s) if len({self.within[n] for n in range(s, e)}) > 1 else s
                put(self.at[free][0], write(come[k:m]))
                gone.update(range(s, e))
            elif how == "delete":
                out(had[i][0], had[j - 1][1])
            elif how == "insert" and i == 0:  # before the first of them, and before the tags that open there
                at = self.at[had[0][0]][0]
                opened = re.search(INLINE_OPEN, self.markup[:at], re.I) if self.html else None
                put(opened.start() if opened else at, write(come[k:m]) + " ")
            elif how == "insert" and i == len(had):
                at = self.at[had[-1][1] - 1][1]
                shut = re.compile(INLINE_CLOSED, re.I).match(self.markup, at) if self.html else None
                put(shut.end() if shut else at, " " + write(come[k:m]))
            elif how == "insert":
                p, q = self.at[had[i - 1][1]]
                put(*((p, " " + write(come[k:m])) if q > p else (self.at[had[i][0]][0], write(come[k:m]) + " ")))
        for n, link in enumerate(self.links):  # a link with no words left is no link: it goes whole, and what goes is asked about (emailedit.py)
            held = [k for k, x in enumerate(self.within) if x == n and not text[k].isspace()]
            if held and link["shut"] and gone.issuperset(held) and not re.search(r"<img\b", self.markup[link["open"][1]:link["shut"][0]], re.I) \
                    and not any(link["open"][1] <= at <= link["shut"][0] for at, _, _ in edits):
                edits += [(*link["open"], ""), (*link["shut"], "")]
        edits += [(*self.at[n], "") for n in gone if self.at[n][1] > self.at[n][0]]
        parts, at = [], 0
        for p, q, words in sorted(edits, key=lambda e: (e[0], e[1])):
            parts += [self.markup[at:p], words]
            at = max(at, q)
        out = "".join([*parts, self.markup[at:]])
        while self.html and (left := next((m for m in EMPTY.finditer(out) if m[0] not in self.markup), None)):  # a tag that held only words that went is not left behind, empty
            out = out[:left.start()] + out[left.end():]
        return out
