"""The plain-text version of an email (its Body, which some mail programs show), changed with the rest only where that is exact, in two ways (issue 773: rules that guessed took a paragraph out of it, put
one in twice and refused what was asked for):

    words that are in it once, on one line, are other words within that line. A line left with its bullet mark alone goes, with its end
    a line that is one of the email's own, whole, goes, comes or moves as a line, with the bullet mark of the one it stands beside

    follow(body, does)     (the plain-text version after it, [what the question says where it stays as it was]). `does`: what was done to the email, each one of
                           ("words", old, new)   ("then", the words before it, the new sentence)   ("address", old, new, whether a longer one is it too)   ("keeps", an address)   ("line", was, now)   ("out", was)   ("in", new, the line it stands beside, whether above it)   ("move", line, the other one, whether above it)

Anything else leaves all of it as it was, to the byte, and the question says which line keeps its old words. Nothing here stops an ask. Python 3 standard library only.
"""
from __future__ import annotations

import re

from emailwords import A_MERGE, one_character, stored

STAYS = "The plain-text version, which some mail programs show,"
A_MARK = re.compile(r"\s*(?:[-*+\u2022\u2023\u2043\u25aa\u25cf\u25e6\u2013\u2014]|\d{1,3}[.)])(?:[ \t\u00a0]+|$)")
UNIT = re.compile(rf"{A_MERGE}|.", re.S)
ONE = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " ", "\t": " ", **{c: "-" for c in "\u2010\u2011\u2012\u2013\u2014"}}


class NotExact(Exception):
    """`says`: what the question says of it."""

    def __init__(self, says: str):
        super().__init__(says)
        self.says = says


def rows_of(body: str) -> list[list[str]]:
    """[[a line, its end]]"""
    return [[m[1], m[2]] for m in re.finditer(r"([^\r\n]*)(\r\n|\n|\r|$)", body) if m[0]]


def units(text: str) -> tuple[str, list[tuple[int, int]]]:
    """(the text with one character for each it has, a merge field as one; where each stands)."""
    found = list(UNIT.finditer(text))
    return "".join(one_character(m[0]) if len(m[0]) > 1 else ONE.get(m[0], m[0]) for m in found), [m.span() for m in found]


def spots(row: str, words: str) -> list[tuple[int, int]]:
    """Where these words stand in one line: whole words, and never a part of an address or a number."""
    text, at = units(row)
    want = units(stored(words))[0].split()
    if not want:
        return []
    out = []
    for m in re.finditer(" +".join(map(re.escape, want)), text):
        a, z = m.span()
        left, right = text[max(0, a - 2):a], text[z:z + 2]
        if re.match(r"\w", text[a]) and re.search(r"[\w@]$|[\d\w][.,:/-]$", left) and not re.search(r"\s-$", left) or re.match(r"[\w/]", text[z - 1]) and re.match(r"[\w@]|[.,:/-]\w", right):
            continue
        out.append((at[a][0], at[z - 1][1]))
    return out


def same(a: str, b: str) -> bool:
    return units(stored(a))[0].split() == units(stored(b))[0].split()


def mark(row: str) -> str:
    m = A_MARK.match(row)
    return m[0] if m else ""


class Body:
    def __init__(self, body: str):
        self.rows = rows_of(body)
        self.end = next((e for _, e in self.rows if e), "\n")

    def whole(self, words: str) -> int | None:
        """The one line that is these words, with or without a bullet mark."""
        found = [n for n, (x, _) in enumerate(self.rows) if words.strip() and (same(x, words) or same(x[len(mark(x)):], words))]
        return found[0] if len(found) == 1 else None

    def says(self, n: int) -> bool:
        return 0 <= n < len(self.rows) and bool(self.rows[n][0].strip())

    def nearest(self, words: str) -> str:
        """The line that has the most of these words."""
        want = set(units(stored(words))[0].casefold().split())
        best = max((x for x, _ in self.rows if x.strip()), key=lambda x: len(want & set(units(x)[0].casefold().split())), default="")
        return best.strip() if want and 2 * len(want & set(units(best)[0].casefold().split())) >= len(want) else ""

    def still(self, words: str) -> NotExact:
        lines = [x.strip() for x, _ in self.rows if spots(x, words)][:3] or [self.nearest(words)]
        return NotExact(f"{STAYS} still says: {' and '.join(chr(34) + x + chr(34) for x in lines)}" if lines[0] else f"{STAYS} stays as it is: it has these words in a form of its own.")

    def takes_out(self, n: int) -> None:
        """A line and its end; and of two empty lines that would then stand together, one."""
        last = not any(self.says(k) for k in range(n + 1, len(self.rows)))
        del self.rows[n]
        if not self.says(n - 1) and n < len(self.rows) and not self.says(n):
            del self.rows[n]
        elif last and n and not self.says(n - 1):
            del self.rows[n - 1]

    def close(self, n: int) -> bool:
        """Whether that line stands right on another one, as in a list; one that is alone with its bullet mark does."""
        return self.says(n - 1) or self.says(n + 1) or bool(mark(self.rows[n][0])) and sum(bool(mark(x)) for x, _ in self.rows) == 1

    def puts(self, n: int, text: str, above: bool, close: bool) -> None:
        """A line beside that one, right on it in a list and with an empty line between two paragraphs."""
        self.rows[n][1] = self.rows[n][1] or self.end
        between = [] if close else [["", self.end]]
        if above:
            self.rows[n:n] = [[text, self.end], *between]
        else:
            self.rows[n + 1:n + 1] = [*between, [text, self.end]]

    def bulleted(self, n: int, new: str) -> str:
        """These words with the bullet mark of that line. A number is no mark to give again."""
        if re.search(r"\d", mark(self.rows[n][0])):
            raise NotExact(f"{STAYS} does not get the new line \"{new}\": its lines there are numbered.")
        return mark(self.rows[n][0]) + new

    def words(self, old: str, new: str) -> None:
        found = [(n, a, z) for n, (x, _) in enumerate(self.rows) for a, z in spots(x, old)]
        if len(found) != 1:
            raise self.still(old)
        n, a, z = found[0]
        row, was, now = self.rows[n][0], old.split(), stored(new).split()
        if now:  # a word that is in both, before those that change or after them, stays as it is written there
            have = [(a + m.start(), a + m.end()) for m in re.finditer(r"\S+", row[a:z])]
            if len(have) == len(was):
                while have and now and same(row[slice(*have[0])], now[0]) and len(now) > 1 and len(have) > 1:
                    have, now = have[1:], now[1:]
                while have and now and same(row[slice(*have[-1])], now[-1]) and len(now) > 1 and len(have) > 1:
                    have, now = have[:-1], now[:-1]
                a, z = have[0][0], have[-1][1]
            self.rows[n][0] = row[:a] + " ".join(now) + row[z:]
            return
        left, right = row[:a], row[z:]
        if right[:1] in (" ", "\t") and (not left.strip() or left[-1:].isspace() or left == mark(row)):
            right = right.lstrip(" \t")
        elif not right.strip() or right[0] in ".,;:!?)":
            left = left.rstrip(" \t") if left != mark(row) else left
        out = left + right
        if out.strip() and out.strip() != mark(row).strip():
            self.rows[n][0] = out
        elif re.search(r"\d", mark(row)):
            raise self.still(old)
        else:
            self.takes_out(n)

    def address(self, old: str, new: str, longer: bool) -> None:
        """An address that stands there once is another one. `longer`: one that goes on after it, at a ? or a #, is this one too, and keeps what follows."""
        found, odd = [], False
        for n, (row, _) in enumerate(self.rows):
            for m in re.finditer(re.escape(old), row, re.I):
                a, z = m.span()
                scheme = re.search(r"(?:https?://|mailto:|tel:)$", row[:a], re.I)
                if re.match(r"[\w%@-]|/[^\s)]|\.\w" + ("" if longer else r"|[?#&]"), row[z:]):
                    continue
                if not scheme and re.search(r"[\w@./-]$", row[:a]):
                    odd = odd or bool(re.search(r"www\.$", row[:a], re.I))
                    continue
                found.append((n, scheme.start() if scheme and re.match(r"https?://|mailto:|tel:", new, re.I) else a, z))
        if len(found) > 1 or odd:
            raise NotExact(f"{STAYS} still says: {' and '.join(chr(34) + x.strip() + chr(34) for x, _ in self.rows if old.casefold() in x.casefold())}")
        for n, a, z in found:
            self.rows[n][0] = self.rows[n][0][:a] + new + self.rows[n][0][z:]

    def keeps(self, old: str) -> None:
        """An address that is no more where it was, and cannot be told from another place that keeps it."""
        if lines := [x.strip() for x, _ in self.rows if old.casefold() in x.casefold()]:
            raise NotExact(f"{STAYS} still says: {' and '.join(chr(34) + x + chr(34) for x in lines[:3])}")

    def then(self, old: str, more: str) -> None:
        """One more sentence right after these words."""
        found = [(n, z) for n, (x, _) in enumerate(self.rows) for _, z in spots(x, old)]
        if len(found) != 1:
            raise NotExact(f"{STAYS} does not get the new sentence \"{more}\": it has the one before it in a form of its own.")
        (n, z), = found
        self.rows[n][0] = f"{self.rows[n][0][:z]} {' '.join(stored(more).split())}{self.rows[n][0][z:]}"

    def line(self, was: str, now: str) -> None:
        if (n := self.whole(was)) is None:
            raise self.still(was)
        row = self.rows[n][0]
        self.rows[n][0] = (mark(row) if not same(row, was) else "") + stored(now)

    def out(self, was: str) -> None:
        if (n := self.whole(was)) is None or re.search(r"\d", mark(self.rows[n][0])):
            raise self.still(was)
        self.takes_out(n)

    def comes(self, new: str, beside: str, above: bool) -> None:
        if (n := self.whole(beside)) is None:
            raise NotExact(f"{STAYS} does not get the new line \"{new}\": it has the one beside it in a form of its own.")
        self.puts(n, self.bulleted(n, stored(new)), above, self.close(n))

    def moves(self, line: str, beside: str, above: bool) -> None:
        n, to = self.whole(line), self.whole(beside)
        if n is None or to is None or n == to or re.search(r"\d", mark(self.rows[n][0]) + mark(self.rows[to][0])):
            raise NotExact(f"{STAYS} keeps its own order: \"{line}\" stays where it is there.")
        row, close = self.rows[n][0], self.close(to)
        self.takes_out(n)
        self.puts(self.whole(beside), row, above, close)

    def text(self) -> str:
        return "".join(x + e for x, e in self.rows)


def follow(body: str, does: list[tuple]) -> tuple[str, list[str]]:
    if not str(body or "").strip() or not does:
        return str(body or ""), []
    held, says = Body(body), []
    no_end = held.rows[-1][1] == ""
    ways = {"words": held.words, "then": held.then, "line": held.line, "out": held.out, "in": held.comes, "move": held.moves, "address": held.address, "keeps": held.keeps}
    for what, *how in does:
        try:
            ways[what](*how)
        except NotExact as no:
            says.append(no.says)
    if says:  # all of one ask, or none of it
        return body, list(dict.fromkeys(says))
    if no_end and held.rows and held.rows[-1][1]:
        held.rows[-1][1] = ""
    return held.text(), []
