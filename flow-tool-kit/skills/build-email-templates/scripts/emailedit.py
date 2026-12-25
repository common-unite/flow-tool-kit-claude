"""A change to an email the org has: the email as it is, with what was asked for put in, and nothing else of it touched (issue 762: one sentence was asked for, and the email was drawn
again without the link in its footer).

    edited(there, draft, asks)     (subject, HTML, {"was": [pieces], "now": [pieces]}): the org's email with the asks in it. `draft` is the email as it would be drawn new: an answer or
                                   a line that is asked for and is not there yet is taken from it, and nothing more
    outside(before, after, piece)  what differs between the two that is in none of those pieces: anything here is a fault, and nothing is asked for
    lost(before, after)            each link, picture and merged answer of one that the other has not: edited() raises Leaves for one nobody named
    in_words(text, change)         one change in the words of an email that is not in the org yet

asks: {"subject", "heading": the new one; "change": [[the words now, the new words]]; "paragraphs": whole paragraphs; "opening": they are a staff notice's first lines; "add": lines;
"show": answers; "only": these answers and no other; "texts": what filled a blank; "again": show the choices the way that was said now;
"use": which email it is; "keep": {what would leave: the line to keep it in}; "let": what may leave}.

Every piece is found in the HTML as it stands, so what is between them stays byte for byte. Nothing here reads an org or a file. Python 3 standard library only.
"""
from __future__ import annotations

import collections
import difflib
import html as _html
import re

import emaildiff
import letterhead as lh
import emaillinks
from emailgate import HIDDEN, OUTLOOK, PLAIN, SUBJECT, TEXT, TITLE, flat, removed, tight
from emailwords import A_HREF, ADDRESS, PHONE, STORED, TOKEN, Words, alike, bare, stored, unseen_spans, words_in, written

BLOCKS = "p|li|div|h[1-6]|td|blockquote"
A_BLOCK = re.compile(rf"<({BLOCKS})\b[^>]*>((?:(?!</?(?:{BLOCKS}|ul|ol|table|tr|tbody)\b).)*)</\1\s*>", re.S | re.I)  # one with no other inside it
INLINE = re.compile(r"</?(?:a|b|strong|i|em|u|s|span|font|small|big|sub|sup|br|img|label|code|mark|abbr|center|[vwo]:\w+)\b", re.I)
HOLDS = re.compile(r"<(/?)(td|th|div|body|blockquote)\b[^>]*>", re.I)
ALIKE = .6  # how near some sentences are to the new words to be the ones they are about
ANSWER, WORDS, WHERE = "answer", "words", "where"  # what is asked about: an answer, a sentence, where a link leads now
# what a footer says of itself, where it stands in the same cell as the words above it
A_FOOTER = re.compile(r"©|\(c\)\s*\d{4}|\ball rights reserved\b|\bunsubscribe\b|\bprivacy\b|\bp\.?\s?o\.? box\b|\b\d{5}(?:-\d{4})?\b|"
                      r"\b\d+\s+(?:[\w.'-]+\s+){1,4}?(?:street|st|avenue|ave|lane|ln|road|rd|drive|dr|boulevard|blvd|way|court|ct|place|pl|suite|highway|hwy)\b", re.I)


class NotThere(ValueError):
    """The words to change are in no one place of the email. `words`: what it says, a line each."""

    def __init__(self, why: str, words: list[str], old: str = ""):
        super().__init__(why)
        self.words, self.old = words, old


class Leaves(ValueError):
    """What the new words would take out and nobody named: each is asked about, and stays or goes as they say. `items`: [(what it is, the address or the field, its words)]."""

    def __init__(self, use: str, items: list[tuple[str, str, str]]):
        super().__init__(f"the new words leave out {'; '.join(k for _, k, _ in items)}")
        self.use, self.items = use, items


class NotShown(ValueError):
    """A copy of the words that change, or its place, that cannot be changed with them. `place`: which one it is, where its own words can be given."""

    def __init__(self, why: str, place: str = ""):
        super().__init__(why)
        self.place = place


def plain(markup) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", str(markup or "")))).strip()


def answers(markup, lists=()) -> set:
    """The answers it merges, one answer the same whether its own field shows it or the one that lists its choices (`lists`: {that one: its own})."""
    lists = {bare(k): bare(v) for k, v in dict(lists).items()}
    return {lists.get(m, m) for m in map(bare, STORED.findall(str(markup or "")))}


def near(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, plain(a).casefold().split(), plain(b).casefold().split(), False).ratio()


class Block:
    """One paragraph, heading or cell with no other inside it, or words that stand in none (`tag` is "" then)."""

    def __init__(self, markup: str, tag: str, whole: tuple[int, int], inner: tuple[int, int]):
        self.tag, self.whole, self.inner = tag.lower(), whole, inner
        self.all, self.held, self.opens, self.shuts = markup[whole[0]:whole[1]], markup[inner[0]:inner[1]], markup[whole[0]:inner[0]], markup[inner[1]:whole[1]]


def blocks_of(markup: str) -> list[Block]:
    out, at = [], 0
    for m in [*A_BLOCK.finditer(markup), None]:
        start = None
        for t in TOKEN.finditer(markup, at, m.start() if m else len(markup)):  # the words between them, up to any tag that is not one of a line
            of_a_line = t[0][0] != "<" or len(t[0]) == 1 or INLINE.match(t[0])
            if of_a_line and start is None:
                start = t.start()
            elif not of_a_line and start is not None:
                out.append((start, t.start()))
                start = None
        if start is not None:
            out.append((start, m.start() if m else len(markup)))
        if m:
            out.append(m)
            at = m.end()
    return [Block(markup, x[1], x.span(), x.span(2)) if isinstance(x, re.Match) else Block(markup, "", x, x) for x in out
            if isinstance(x, re.Match) or Words(markup[x[0]:x[1]], unseen=True).text.strip() or A_HREF.search(markup[x[0]:x[1]])]


class Email:
    """The HTML of one email and what is changed in it: (start, end, what stands there now, the block it is of)."""

    def __init__(self, markup: str):
        self.markup, self.edits, self.title, self.said, self.named = str(markup or ""), [], None, [], set()
        self.ops, self.leads, self.anchors, self.as_said, self.new_links, self.kept_lines, self.open = {}, {}, [], set(), set(), set(), []
        notes = [m.span() for m in re.finditer(r"<!--.*?-->", self.markup, re.S)]
        hidden = unseen_spans(self.markup)
        note = {}
        for b in blocks_of(self.markup):
            note[b] = next((self.markup[a:z] for a, z in notes if a <= b.whole[0] < z), "")
            b.unseen = any(a <= b.inner[0] and b.inner[1] <= z for a, z in hidden) or not Words(b.held).text.strip() and bool(Words(b.held, unseen=True).text.strip())
        self.blocks = [b for b, x in note.items() if not x or re.match(r"<!--\s*\[if", x)]
        self.notes = {b: note[b] for b in self.blocks}
        self.seen = [b for b in self.blocks if not note[b]]
        self.shown = [b for b in self.seen if not b.unseen and Words(b.held).text.strip()]
        self.lines = [b for b in self.shown if b.tag in ("p", "li")]
        self.copies = [b for b in self.blocks if (note[b] or b.unseen) and self.words(b).text.strip()]  # what nobody sees beside the words it is a copy of
        self.elsewhere = [m.span() for m in re.finditer(r"<!--\s*\[if\s+!mso[^\]]*\]>(?:<!-->|\s*-->).*?<!\[endif\]", self.markup, re.S | re.I)]  # what Outlook is not shown

    def place(self, block) -> str:
        return OUTLOOK if self.notes.get(block) else HIDDEN if block.unseen else TEXT

    def words(self, block) -> Words:
        return Words(self.now(block), unseen=block.unseen)

    def heading(self):
        return next((b for b in self.shown if re.fullmatch(r"h[1-6]", b.tag)), None)

    def cell(self, block) -> int:
        """Where the cell that holds a block opens."""
        held = []
        for m in HOLDS.finditer(self.markup, 0, block.whole[0]):
            if not m[1]:
                held.append((m[2].lower(), m.start()))
            elif any(tag == m[2].lower() for tag, _ in held):
                while held.pop()[0] != m[2].lower():
                    pass
        return held[-1][1] if held else -1

    def body(self) -> list[Block]:
        """The paragraphs of the email itself: those in the cell of its heading, or of the first of them after it, down to what a footer says there (issue 762: a whole new paragraph took
        the footer out with the rest)."""
        head = self.heading()
        after = [b for b in self.lines if head is None or b.whole[0] > head.whole[0]]
        cells = [self.cell(b) for b in after]
        of = self.cell(head) if head and self.cell(head) in cells else cells[0] if head and cells else \
            max(cells, key=lambda c: sum(len(plain(b.held).split()) for b, x in zip(after, cells) if x == c and not A_FOOTER.search(plain(b.held))), default=None)  # with no heading, where the most is said
        ours = [b for b in after if self.cell(b) == of]
        looks = ours[0].opens if ours else ""
        while len(ours) > 1 and (A_FOOTER.search(plain(ours[-1].held)) or A_HREF.search(ours[-1].held) or ours[-1].tag == ours[0].tag and ours[-1].opens != looks):
            ours.pop()
        return ours

    def now(self, block) -> str:
        """What a block says after the changes so far."""
        return next((x for _, _, x, b in self.edits if b is block), block.held)

    def put(self, block, inner: str, by: str = "", old: str = "", new: str = "") -> None:
        """`by`, `old`, `new`: what was asked for that this does, in words, for the last gate (emailgate.py)."""
        self.edits = [e for e in self.edits if e[3] is not block]
        empty = not Words(inner, unseen=block.unseen).text.strip() and not re.search(r"<img\b", inner, re.I)
        whole = empty and block.tag not in ("td", "")
        self.edits.append((*(block.whole if whole else block.inner), "" if empty else inner, block))
        if by:
            self.ops.setdefault(block, []).append([by, old, new])

    def after(self, block, inner: str, before: bool = False, by: str = "drawn") -> None:
        """One more paragraph beside this one, written as it is; in what only Outlook shows too, where this one is not shown there."""
        self.beside(block, inner, before, by)
        if any(a <= block.whole[0] < z for a, z in self.elsewhere):
            words = Words(block.held).text.split()
            twin = next((b for b in self.copies if self.notes[b] and Words(b.held, unseen=True).text.split() == words), None)
            if twin is None:
                raise NotShown("what only Outlook shows has no line to put the new one beside")
            self.beside(twin, inner, before, by)

    def beside(self, block, inner: str, before: bool, by: str) -> None:
        model = block if block.tag in ("p", "li") else next(iter(self.lines), None)
        opened = model.opens if model else "<p>"
        inside = block.tag == "td"
        at = (block.inner if inside else block.whole)[0 if before else 1]
        self.edits.append((at, at, f"{opened}{inner}</{model.tag if model else 'p'}>", None))
        self.anchors.append((self.edits[-1], self.place(block), by, inner))

    def bare_lists(self) -> list[tuple[int, int]]:
        """Each list all of whose lines were taken out: it goes with them."""
        out = []
        for m in re.finditer(r"<(ul|ol)\b[^>]*>((?:(?!</?(?:ul|ol)\b).)*)</\1\s*>", self.markup, re.S | re.I):
            inside = [e for e in self.edits if m.start(2) <= e[0] and e[1] <= m.end(2)]
            if inside and any(e[3] is not None and e[3].tag == "li" for e in inside) and not any(e[2] for e in inside):
                left, at = "", m.start(2)
                for a, z, *_ in sorted(inside, key=lambda e: e[:2]):
                    left, at = left + self.markup[at:a], z
                if not Words(left + self.markup[at:m.end(2)]).text.strip():
                    out.append(m.span())
        return out

    def text(self) -> str:
        lists = self.bare_lists()
        edits = [e for e in self.edits if not any(a <= e[0] and e[1] <= z for a, z in lists)] + [(a, z, "") for a, z in lists]
        out, at = [], 0
        for a, z, x, *_ in sorted([*edits, *([self.title] if self.title else [])], key=lambda e: e[:2]):  # two at one place stay in the order they were put
            out += [self.markup[at:a], x]
            at = z
        return "".join([*out, self.markup[at:]])

    def pieces(self) -> dict:
        """Each paragraph that was changed, taken out or put in, whole, before and after: one only Outlook shows, as one. `said`: what the question says of how it was done. `lines`: the same
        in words alone, with what was asked for that each does, for the last gate."""
        was, now, lines = [], [], []
        for edit in self.edits:
            _, _, x, block = edit
            if block is None:
                place, by, inner = next((p, by, inner) for e, p, by, inner in self.anchors if e is edit)
                now.append(f"<!--[if mso]>{x}<![endif]-->" if place == OUTLOOK else x)
                lines.append({"place": place, "was": None, "now": flat(inner), "ops": [[by, "", flat(inner)]]})
                continue
            note = re.match(r"<!--\s*\[if[^\]]*\]>", self.notes[block])
            cover = (lambda text: f"{note[0]}{text}<![endif]-->") if note else (lambda text: text) if block.tag else (lambda text: f"\n<br>{text}")
            was.append(cover(block.all))
            now += [cover(block.opens + x + block.shuts)] if x or block.tag == "td" else []
            lines.append({"place": self.place(block), "was": flat(shown_of(block, block.held)), "now": flat(shown_of(block, x)) or None, "ops": self.ops.get(block, []), "links_only": flat(block.held) == flat(x)})
        was += [re.match(r"<[^>]*>", self.markup[a:z])[0] + "</ul>" for a, z in self.bare_lists()]
        return {"was": was, "now": now, "said": self.said, "lines": lines}


def shown_of(block, inner: str) -> str:
    """The words of a block without what is hidden in it, unless it is all hidden."""
    if block.unseen:
        return re.sub(r"(<[^>]*?)\sstyle\s*=\s*(?:\"[^\"]*\"|'[^']*')", r"\1", re.sub(r"\shidden(?=[\s=>])", " ", inner))
    for a, z in reversed(unseen_spans(inner)):
        inner = inner[:a] + inner[z:]
    return inner


def alike_ones(one: dict, other: dict) -> bool:
    """Whether one email is a copy of the other with a few words changed."""
    a, b = (" ".join(plain(x.held) for x in Email(e.get("HtmlValue")).shown) for e in (one, other))
    return bool(a) and near(_html.escape(a), _html.escape(b)) >= .8


def words_of(there: dict) -> list[str]:
    mail = Email(there.get("HtmlValue"))
    return [f"Subject: {there.get('Subject') or ''}", *(plain(b.held) for b in mail.seen if plain(b.held))]


def edited(there: dict, draft: dict, asks: dict, reaches=lambda text: False, lists=()) -> tuple[str, str, dict]:
    """`reaches(text)`: whether a line says who to write to. `lists`: {the field that lists an answer's choices: the answer}."""
    def said(markup) -> set:
        return answers(markup, lists)
    subject, mail, new = str(there.get("Subject") or ""), Email(there.get("HtmlValue")), Email(draft.get("HtmlValue"))
    was_subject, mail.subject_ops, mail.plain, mail.plain_ops = subject, [], str(there.get("Body") or ""), []
    keep, let = asks.get("keep") or {}, {alike_key(x) for x in asks.get("let") or []}
    if asks.get("subject"):
        subject = stored(asks["subject"])
        mail.subject_ops.append(["subject", was_subject, subject])
    if asks.get("heading"):
        if not (head := mail.heading()):
            raise NotThere("the email in the org has no heading to change. Ask them whether to draw the whole email again (--redraw)", words_of(there))
        text = written(asks["heading"])
        mail.put(head, fitted(mail.now(head), text), "heading", flat(mail.now(head)), flat(text))
    for old, words in asks.get("change") or []:
        subject = change(mail, there, subject, old, words)
    paragraphs(mail, there, [written(x) for x in asks.get("paragraphs") or []], bool(asks.get("opening")), reaches, keep, let, asks)
    if asks.get("only"):
        wanted = said(draft.get("HtmlValue")) | said(draft.get("Subject"))
        for b in mail.lines:
            if (has := said(b.held)) and not has & wanted:
                mail.put(b, "", "only", flat(mail.now(b)), "")
                mail.named |= has
    shown, asked = said(mail.text()), {bare(x) for x in asks.get("show") or []}
    lines, texts = {plain(written(x)) for x in asks.get("add") or []}, [plain(x).casefold() for x in asks.get("texts") or [] if x]
    for b in new.lines:
        has, words = said(b.held) & asked, plain(b.held)
        there_now = {plain(mail.now(x)) for x in mail.lines} | {plain(e[2]) for e in mail.edits if e[3] is None}
        if has and asks.get("again") and (held := next((x for x in mail.lines if said(mail.now(x)) == said(b.held)), None)):
            if STORED.findall(mail.now(held)) != STORED.findall(b.held):
                mail.named |= set(STORED.findall(mail.now(held)))  # the same answer by its other field
                mail.put(held, b.held, "drawn", flat(mail.now(held)), flat(b.held))
        elif words in there_now:
            continue
        elif has - shown or words in lines:
            beside(mail, new, b, said, reaches)
        elif any(x in words.casefold() for x in texts):
            if held := next((x for x in mail.lines if near(mail.now(x), b.held) >= ALIKE), None):
                mail.named |= {x for x in addresses_in(held.held) if re.match(r"mailto:|tel:", x, re.I)}  # who to write to is what they gave
                mail.new_links.add(held)
                mail.put(held, fitted(mail.now(held), b.held), "drawn", flat(mail.now(held)), flat(b.held))
            else:
                beside(mail, new, b, said, reaches)
    if (who := str(asks.get("contact") or "").strip()) and flat(_html.escape(who)) not in flat(mail.text()):
        subject = to_write(mail, there, subject, who, reaches)
    if was_subject != subject and (title := re.search(r"<title\b[^>]*>(.*?)</title>", mail.markup, re.S | re.I)) and _html.unescape(title[1]).strip() == was_subject.strip():
        mail.title = (*title.span(1), _html.escape(subject))
    if not mail.open:
        follow(mail)
        links_follow(mail, keep, str(asks.get("use") or ""))
    left_out(mail, there, subject, asks, lists)
    how_many_places(mail)
    pieces = mail.pieces()
    pieces["lines"] += claimed(mail, there, was_subject, subject)
    pieces.update({"may_go": sorted(mail.named | set(asks.get("let") or []) | set(keep)), "leads": [list(x) for x in mail.leads.items()], "as_said": sorted(mail.as_said),
                   "asked": {"keep": sorted(keep), **{k: asks.get(k) for k in ("subject", "heading", "change", "paragraphs", "let", "only", "contact")}, "drawn": [x for b in new.lines for x in (flat(b.held),)] + [flat(written(x)) for x in keep.values() if x] + sorted(mail.kept_lines)}})
    for line in pieces["lines"]:
        line["new_links"] = any(flat(shown_of(b, b.held)) == line["was"] for b in mail.new_links) or any(re.match(r"\s*<", str(x)) for x in [*(asks.get("paragraphs") or []), asks.get("heading") or "", *(n for _, n in asks.get("change") or [])])
    if mail.plain != str(there.get("Body") or ""):
        pieces["Body"] = mail.plain
    return subject, mail.text(), pieces


def to_write(mail: Email, there: dict, subject: str, who: str, reaches) -> str:
    """Who to write to, where no line of the email has it: in place of the one address that the email's own line on it has, else a line of its own."""
    lines, new = [b for b in mail.shown if reaches(plain(mail.now(b)))], emaillinks.tokens(who)
    held = {t for b in lines for t in emaillinks.tokens(Words(mail.now(b)).text)}
    if len(held) == len(new) == 1 and {k for k, _ in held} == {new[0][0]}:
        old = next(iter(held))[1]
        out = change(mail, there, subject, old, new[0][1])
        for ops in mail.ops.values():
            for op in ops:
                if op[0] in ("change", "address"):
                    op[0] = "contact" if new[0][1] in op[2] else op[0]
        return out
    if held:
        raise NotThere(f"the email says more than one address or number to write to ({', '.join(sorted(x for _, x in held))}), so which one becomes {who} is not known: ask them, and give it with --change", words_of(there))
    if not (mail.lines or mail.heading()):
        raise NotThere("the email in the org has no paragraph to put it beside. Ask them whether to draw the whole email again (--redraw)", words_of(there))
    line = _html.escape(f"Questions? Write to {who}." if new and new[0][0] == "mail" else f"Questions? Contact {who}.")
    mail.kept_lines.add(flat(line))
    mail.after((mail.body() or mail.lines or [mail.heading()])[-1], line)
    return subject


def claimed(mail: Email, there: dict, was: str, subject: str) -> list[dict]:
    """The subject, the page's title and the plain-text copy, as the last gate reads them."""
    out = [{"place": SUBJECT, "was": was, "now": subject, "ops": mail.subject_ops}] if was != subject or mail.subject_ops else []
    if mail.title:
        out.append({"place": TITLE, "was": was, "now": subject, "ops": mail.subject_ops})
    before, after = (list(filter(str.strip, x.splitlines())) for x in (str(there.get("Body") or ""), mail.plain))
    if before != after:
        for how, i, j, k, m in difflib.SequenceMatcher(None, before, after, False).get_opcodes():
            if how == "equal":
                continue
            for n in range(max(j - i, m - k)):
                a, b = before[i + n] if i + n < j else None, after[k + n] if k + n < m else None
                ops = [op for op in mail.plain_ops if a and flat(op[1]) in flat(a)] if a is not None else [op for op in mail.plain_ops if b and flat(op[2]) == flat(b)]
                out.append({"place": PLAIN, "was": a, "now": b, "ops": ops})
    return out


def how_many_places(mail: Email) -> None:
    """Words that changed in more places than one: each place is named."""
    where: dict = {}
    for by, old, new in mail.subject_ops:
        where.setdefault((old, new), []).append(SUBJECT) if by == "change" else None
    for block, ops in mail.ops.items():
        for by, old, new in ops:
            if by != "drawn" and old:
                where.setdefault((old, new), []).append(mail.place(block))
    for by, old, new in mail.plain_ops:
        where.setdefault((old, new), []).append(PLAIN) if old else None
    for (old, new), places in where.items():
        if len(places) > 1:
            each = list(dict.fromkeys(places))
            mail.said.append(f"\"{for_eyes(old)}\" is in {' and in '.join(each)}: it changes in both." if len(each) == len(places) == 2 else
                             f"\"{for_eyes(old)}\" is in {len(places)} places ({', '.join(each)}): it changes in all of them.")


def for_eyes(text: str) -> str:
    return STORED.sub(lambda m: f"[{lh.label_for(m[1])}]", text)


def follow(mail: Email) -> None:
    """Every copy of words that change changes with them: the hidden preview text, what only Outlook shows, and the plain-text copy (issue 762: Outlook's readers were told two weeks, everybody else
    three). One that has words that change in a sentence of its own is a stop, with where it is."""
    changed = [(b, Words(b.held), mail.words(b)) for b in mail.shown if any(e[3] is b for e in mail.edits)]
    standing = [flat(mail.now(b)) for b in mail.shown if not any(e[3] is b for e in mail.edits)]

    def stands(sentence: str) -> bool:
        """Whether a line that does not change says it too: then it is a copy of that one."""
        return any(flat(_html.escape(sentence)) in x for x in standing)
    for copy in mail.copies:
        if mail.ops.get(copy):
            continue  # what was asked for was in it, and was changed there
        held = Words(copy.held, unseen=copy.unseen)
        for block, was, now in changed:
            text, new = was.said(0, len(was.text)), now.said(0, len(now.text)) if now.text.strip() else ""
            if text == new:
                continue
            here = Words(mail.now(copy), unseen=copy.unseen)
            if stands(here.said(0, len(here.text))):
                continue
            if here.text.split() == was.text.split():
                mail.put(copy, here.reworded(0, len(here.text), new) if new else "", "copy", text, new)
                continue
            for old, words in [*((o, n) for _, o, n in mail.ops.get(block, []) if len(o.split()) > 1), *phrases(text, new)]:
                here = Words(mail.now(copy), unseen=copy.unseen)
                if hits := [x for x in here.find(old) if not stands(sentence_at(here, *x))]:
                    a, z = hits[0]
                    mail.put(copy, here.reworded(a, z, words), "copy", here.said(a, z), words)
            if stale(Words(mail.now(copy), unseen=copy.unseen).said(0, 10 ** 6) if mail.now(copy) else "", text, new, stands):
                raise NotShown(f"{mail.place(copy)} has a copy of words that change, in words of its own: \"{for_eyes(held.said(0, len(held.text)))}\"", mail.place(copy))
    if not mail.plain.strip():
        return
    for block, was, now in changed:
        text, new = was.said(0, len(was.text)), now.said(0, len(now.text)) if now.text.strip() else ""
        for old, words in [*((o, n) for _, o, n in mail.ops.get(block, []) if len(o.split()) > 1), (text, new), *phrases(text, new)]:
            here = Words(mail.plain, html=False)
            if old and old != words and (hits := [x for x in here.find(old) if not stands(sentence_at(here, *x))]):
                a, z = hits[0]
                mail.plain = here.reworded(a, z, words)
                mail.plain_ops.append(["copy", old, words])
        for line in mail.plain.splitlines():
            if text != new and stale(line, text, new, stands):
                raise NotShown(f"{PLAIN} has a copy of words that change, in words of its own: \"{for_eyes(line.strip())}\"", PLAIN)
    for _, _, by, inner in mail.anchors:
        mail.plain = mail.plain.rstrip() + "\n\n" + flat(inner)
        mail.plain_ops.append([by, "", flat(inner)])


def phrases(was: str, now: str) -> list[tuple[str, str]]:
    """Each run of words that is another one now, with the word before it and the word after it: ("in two weeks", "in three weeks")."""
    a, b, out = words_in(was), words_in(now), []
    if difflib.SequenceMatcher(None, a, b, False).ratio() < ALIKE:
        return []
    for how, i, j, k, m in difflib.SequenceMatcher(None, a, b, False).get_opcodes():
        if how in ("replace", "delete"):
            for left, right in ((1, 1), (1, 0), (0, 1)):
                x, y = a[max(0, i - left):j + right], b[max(0, k - left):m + right]
                if len(x) > 1:
                    out.append((" ".join(x).rstrip(".,;:!?"), " ".join(y).rstrip(".,;:!?")))
    return out


def sentence_at(held: Words, a: int, z: int) -> str:
    """The sentence some words stand in."""
    start = max((m.end() for m in re.finditer(r"[.?!\u2026][\"')]*\s+|\n", held.text[:a])), default=0)
    end = re.compile(r"[.?!\u2026]+(?=\s|$)|\n|$").search(held.text, max(a, z - 1)).end()
    return held.said(start, max(end, z)).strip()


def stale(copy: str, was: str, now: str, stands) -> bool:
    """Whether a copy still has a word that goes, in a sentence that is about the same thing."""
    def alone(words) -> set:
        return {w.strip(".,;:!?()[]\"'") for w in words} - {""}
    gone = alone(removed(was, now)) if now else alone(flat(was).casefold().split())
    gone -= alone(flat(now).casefold().split())
    for one in pieces_of(copy):
        words = flat(one).casefold().split()
        if gone & alone(words) and not stands(one) and (near(_html.escape(one), _html.escape(was)) >= ALIKE or len(words) > 2 and " ".join(words) in flat(was).casefold()) and near(_html.escape(one), _html.escape(now)) < 1:
            return True
    return False


def links_follow(mail: Email, keep: dict, use: str) -> None:
    """A link whose words are its own address leads to the new one when they change (issue 762: a new number still called the old one). Where that cannot be told it is asked."""
    stay, open_ones = {alike_key(k) for k in keep}, []
    for _, _, now, block in [e for e in mail.edits if e[3] is not None]:
        old, new = Words(block.held, unseen=True).anchors(), Words(now, unseen=True).anchors()
        spots = []
        for how, i, j, k, m in difflib.SequenceMatcher(None, [h for h, _, _ in old], [h for h, _, _ in new], False).get_opcodes():
            for n in range(m - k):
                href, words, span = new[k + n]
                was = old[i + n] if n < j - i else None
                state = emaillinks.agree(words, href)
                if was is None and state != "no" or was and (was[1] == words and was[0] == href or state != "no"):
                    continue
                before = emaillinks.agree(was[1], was[0]) if was else "exact"
                if before == "no" and was[0] == href:
                    continue  # it was so before
                leads = emaillinks.led(href, was[1], words) if was and was[0] == href else None
                if leads:
                    spots.append((span, href, leads, words))
                elif alike_key(href) in stay:
                    mail.as_said.add(href)
                else:
                    open_ones.append((WHERE, href, words))
        for (a, z), href, leads, words in sorted(spots, reverse=True):
            tag = A_HREF.sub(lambda m: f"{m[1]}\"{_html.escape(leads)}\"", now[a:z], count=1)
            now = now[:a] + tag + now[z:]
            mail.leads[href] = leads
            mail.named.add(href)
            mail.said.append(f"The link on \"{for_eyes(words)}\" leads to {leads} now, and it led to {href}.")
        if spots:
            mail.put(block, now)
    if open_ones:
        raise Leaves(use, open_ones)
    mail.said[:] = dict.fromkeys(mail.said)


def left_out(mail: Email, there: dict, subject: str, asks: dict, lists) -> None:
    """Each link, picture and answer that would leave a line: named by what they asked for it goes, and any other is asked about first, though another line has it too. One they want to keep is
    put back as a line of its own."""
    keep, let = asks.get("keep") or {}, {alike_key(x) for x in asks.get("let") or []}
    named = let | {alike_key(k) for k in mail.named}
    stay, back, open_ones, twins = {alike_key(k): line for k, line in keep.items()}, set(), {}, {bare(k): bare(v) for k, v in dict(lists).items()}

    def leaving(was: str, now: str) -> list[tuple[str, str, str, bool]]:
        one = [collections.Counter(twins.get(bare(m), bare(m)) for m in STORED.findall(x)) for x in (was, now)]
        full = {twins.get(bare(m), bare(m)): m for m in STORED.findall(was)}
        out = [(ANSWER, full[m], lh.label_for(full[m])) for m in one[0] - one[1]]
        goes = [collections.Counter((what.partition(" only")[0], emaildiff.as_written(where)) for what, _, where in emaildiff.Page(x).goes if where) for x in (was, now)]
        words = {emaildiff.as_written(where): emaildiff.as_written(caption) for _, caption, where in emaildiff.Page(was).goes}
        return out + [("link" if what.startswith("link") else "picture", where, words[where]) for what, where in goes[0] - goes[1] if mail.leads.get(where) is None]
    texts = {what: " ".join([subject, mail.text()]).count("{{{%s.%s}}}" % (lh.SUBMISSION, what)) for what in STORED.findall(" ".join([str(there.get("Subject") or ""), mail.markup]))}
    spots = [(b, b.held, mail.now(b)) for b in dict.fromkeys(e[3] for e in mail.edits if e[3] is not None) if b not in mail.copies]
    for b, was, now in [*spots, (None, str(there.get("Subject") or ""), subject)]:
        for what, key, words in leaving(was, now):
            if alike_key(key) in stay:
                if alike_key(key) not in back:
                    back.add(alike_key(key))
                    line = written(stay[alike_key(key)]) if what == ANSWER else element(there.get("HtmlValue"), key)
                    mail.kept_lines.add(flat(line))
                    mail.after(b or mail.heading() or next(iter(mail.lines)), line)
            elif alike_key(key) not in named:
                of = SUBJECT if b is None else for_eyes(Words(was).said(0, 10 ** 6))
                open_ones.setdefault(alike_key(key), (what, key, f"in {SUBJECT}" if b is None else f"in \"{of}\"") if what == ANSWER and texts.get(key) else (what, key, "" if what == ANSWER else words))
    if open_ones or mail.open:
        raise Leaves(str(asks.get("use") or ""), [*mail.open, *sorted(open_ones.values(), key=lambda x: x[0] == ANSWER)])


def alike_key(x: str) -> str:
    text = str(x).strip()
    return bare(text).casefold() if re.fullmatch(r"\w+", text) else tight(re.sub(r"\{\{\{[^{}]*?\.(\w+)\}\}\}", r"{{\1}}", text)).casefold()


def element(markup: str, address: str) -> str:
    """The link or the picture that leads there, as it is written."""
    held = re.escape(_html.escape(address)) + "|" + re.escape(address)
    found = re.search(rf"<a\b[^>]*(?:{held})[^>]*>(?:(?!</a\b).)*</a\s*>|<img\b[^>]*(?:{held})[^>]*>", str(markup or ""), re.S | re.I)
    return found[0] if found else _html.escape(address)


def fitted(now: str, text: str) -> str:
    """A paragraph in new words: with its links and its bold where the words they stand on are still there."""
    if re.search(r"<[a-z]", text, re.I) or not re.search(r"<[a-z]", now, re.I) or not Words(now).text.strip():
        return text
    held = Words(now)
    out = held.reworded(0, len(held.text), _html.unescape(text))
    return out if plain(out).split() == plain(text).split() else text


def addresses_in(markup: str) -> list[str]:
    return [_html.unescape(m[2] if m[2] is not None else m[3]) for m in A_HREF.finditer(markup)]


def an_address(text: str) -> bool:
    return bool(ADDRESS.fullmatch(text.strip()) or re.match(r"(?:mailto|tel|sms|https?):\S+$", text.strip(), re.I))


def change(mail: Email, there: dict, subject: str, old: str, words: str) -> str:
    """One change of words wherever a person sees them: in the one paragraph that has them, in the subject where that has them too, and in the copies nobody has to look for. A merge field
    changes only where it is what was named; where a link leads follows its words (links_follow)."""
    if an_address(old) and an_address(words) and (done := readdressed(mail, subject, old, words)) is not None:
        return done
    of_subject = Words(subject, html=False)

    def places(loose: bool) -> tuple[list, dict]:
        return of_subject.find(old, loose), {b: x for b in mail.blocks if (x := mail.words(b).find(old, loose))}

    def how_many(top: list, held: dict) -> int:
        """Two copies of one paragraph are one place."""
        return len(top) + sum(max(len(held[b]) for b in held if plain(mail.now(b)) == text) for text in {plain(mail.now(b)) for b in held if b in mail.shown})
    top, held = places(False)
    if not top and not held:
        top, held = places(True)
        if how_many(top, held) > 1:
            raise NotThere(f"\"{old}\" is not in the email in these letters, and in others it is there more than once: give it as it is written, with more of the words around it", words_of(there), old)
        if top or held:
            b = next(iter(held), None)
            written_so = of_subject.said(*top[0]) if top else mail.words(b).said(*held[b][0])
            mail.said.append(f"\"{old}\" is written \"{written_so}\" there, in other letters: that is the one that changes.")
    else:
        if len(old.split()) > 1:  # a copy that opens a sentence with them has them in other letters
            held.update({b: x for b in mail.copies if b not in held and (x := mail.words(b).find(old, True))})
        if not top and (other := of_subject.find(old, True)):
            mail.said.append(f"The subject has \"{of_subject.said(*other[0])}\", in other letters: it stays as it is.")
    if len(top) > 1 or len({plain(mail.now(b)) for b in held if b in mail.shown}) > 1 or any(len(x) > 1 for b, x in held.items() if b in mail.shown):
        raise NotThere(f"\"{old}\" is in the email more than once: give more of the words around it", words_of(there), old)
    if not top and not held and len(hits := Words(mail.plain, html=False).find(old)) == 1:  # the plain-text copy has words of its own
        mail.plain = Words(mail.plain, html=False).reworded(*hits[0], words)
        mail.plain_ops.append(["change", old, words])
        return subject
    if not top and not held:
        if words.strip() and (place := next((s for s in sentences(mail, subject) if Words(s, html=False).find(words)), None)):
            mail.said.append(f"The email does not say \"{old}\", and it says \"{words}\" already: \"{place}\".")
            return subject
        near_it = max(sentences(mail, subject), key=lambda s: difflib.SequenceMatcher(None, alike(old).casefold(), alike(s).casefold(), False).find_longest_match().size, default="")
        led = " It is where a link leads, and no word of it: give the words of the link." if an_address(old) and any(emaillinks.same(old, x) for x in addresses_in(mail.markup)) else ""
        raise NotThere(f"\"{old}\" is not in the email: give the words as it has them.{led} The nearest it has: \"{near_it}\"", words_of(there), old)
    mail.named |= {bare(x) for x in STORED.findall(stored(old))}
    for b in held:
        while hits := [x for x in mail.words(b).find(old, b in mail.copies or not mail.words(b).find(old))][:1]:
            here, (a, z) = mail.words(b), hits[0]
            put = words[:1].upper() + words[1:] if b in mail.copies and here.said(a, z)[:1].isupper() and old[:1].islower() else words
            now = here.reworded(a, z, put)
            if not words.strip():  # the words of a link, taken out by name
                mail.named |= set(addresses_in(mail.now(b))) - set(addresses_in(now))
            same = now == mail.now(b)
            mail.put(b, now, "change", here.said(a, z), put)
            if same or Words(words, html=False).find(old, True) or b in mail.shown:
                break
    if top:
        mail.subject_ops.append(["change", of_subject.said(*top[0]), words])
        return of_subject.reworded(*top[0], words).strip()
    return subject


def readdressed(mail: Email, subject: str, old: str, new: str) -> str | None:
    """An address they gave a new one for: where a link leads there, with what follows its ? kept, and wherever it is written. None where no link does."""
    old, new, count = old.strip(), new.strip(), 0

    def moved(held: str) -> str:
        kind = re.match(r"(?:https?://|mailto:|tel:|sms:)?", held, re.I)[0]
        put = new if re.match(r"https?://|mailto:|tel:|sms:", new, re.I) else kind + new
        path, mark, rest = re.match(r"([^?#]*)([?#]?)(.*)", held, re.S).groups()
        if re.match(r"https?://(?:www\.)", held, re.I) and not re.match(r"(?:https?://)?www\.", old + new, re.I) and emaillinks.web(old).split("/")[0] == emaillinks.web(new).split("/")[0]:
            put = re.sub(r"^(https?://)(?!www\.)", r"\1www.", put, flags=re.I)
        return put + ("/" if path.endswith("/") and not put.endswith("/") and new.count("/") <= 2 else "") + (mark + rest if "?" not in put and "#" not in put else "")
    for b in mail.blocks:
        now, spots = mail.now(b), []
        for href, words, span in Words(now, unseen=True).anchors():
            if emaillinks.same(old, href):
                spots.append((span, href, moved(href), words))
        if not spots:
            continue
        for (a, z), href, leads, words in sorted(spots, reverse=True):
            label = emaillinks.relabelled(words, href, leads) if emaillinks.agree(words, href) in ("exact", "within") else None
            shut = re.compile(r"</a\s*>", re.I).search(now, z)
            inner = now[z:shut.start()] if shut else ""
            if label and label != words and inner:
                here = Words(inner, unseen=True)
                now = now[:z] + here.reworded(0, len(here.text), label) + now[shut.start():]
            now = now[:a] + A_HREF.sub(lambda m: f"{m[1]}\"{_html.escape(leads)}\"", now[a:z], count=1) + now[z:]
            mail.leads[href] = leads
            mail.named.add(href)
            count += 1
            line = f"The link on \"{for_eyes(label or words)}\" leads to {leads} now, and it led to {href}." if words else f"A link leads to {leads} now, and it led to {href}."
            mail.said += [line] if line not in mail.said else []
        was, here = flat(shown_of(b, mail.now(b))), flat(shown_of(b, now))
        mail.put(b, now, *(("address", was, here) if was != here else ()))
    if not count:
        return None
    for b in mail.blocks:
        while hits := [x for x in mail.words(b).find(old) if mail.words(b).said(*x) != new]:
            here = mail.words(b)
            now = here.reworded(*hits[0], new)
            if now == mail.now(b):
                break
            mail.put(b, now, "change", old, new)
            count += 1
    top = Words(subject, html=False)
    if hit := top.find(old):
        mail.subject_ops.append(["change", old, new])
        subject, count = top.reworded(*hit[0], new), count + 1
    if count > 1:
        mail.said.append(f"\"{old}\" is in {count} places, where links lead and in words: it changes in all of them.")
    return subject


def pieces_of(text: str) -> list[str]:
    """The sentences of a text, and never two in one: a stop after "Dr." makes one too many, which is put right by what the new words cover (answers_to)."""
    return [x.strip() for x in re.findall(r"\S.*?(?:[.?!\u2026]+[\"'\u201d\u2019)]*(?=\s|$)|$)", text, re.S) if x.strip()]


def sentences(mail: Email, subject: str) -> list[str]:
    return [x for text in (subject, *(plain(mail.now(b)) for b in mail.shown)) for x in re.split(r"(?<=[.?!])\s+", text) if x]


def answers_to(held: Words, text: str) -> tuple[float, tuple[int, int], list[str]]:
    """(how near, from where to where, what is in there that the new words do not cover): the run of sentences the new words are a new wording of. Wherever a sentence may end is tried, so a stop
    after "Dr." or in "9 a.m." ends nothing by itself (issue 762: "9 a.m." took the next sentence, the fee, with it)."""
    ends = [m.span() for m in re.finditer(r"\S.*?(?:[.?!\u2026]+[\"')]*(?=\s|$)|$)", held.text, re.S)]
    new = alike(text).split()
    best = (0.0, (0, 0), 0)
    for i in range(len(ends)):
        for j in range(i, len(ends)):
            words = held.text[ends[i][0]:ends[j][1]].split()
            score = difflib.SequenceMatcher(None, [w.casefold() for w in words], [w.casefold() for w in new], False).ratio()
            if (round(score, 6), j - i) > (round(best[0], 6), best[2]):
                best = (score, (ends[i][0], ends[j][1]), j - i)
    score, (a, z), _ = best
    if not score:
        return best[0], (a, z), []
    words = [(a + m.start(), a + m.end()) for m in re.finditer(r"\S+", held.text[a:z])]
    codes = difflib.SequenceMatcher(None, [held.text[s:e].casefold().rstrip(".,;:!?") for s, e in words], [w.casefold().rstrip(".,;:!?") for w in new], False).get_opcodes()
    same = {n for how, i, j, _, _ in codes if how == "equal" for n in range(i, j)}
    left = []
    for s, e in ends:
        inside = [n for n, (p, q) in enumerate(words) if s <= p and q <= e]
        if len(inside) == 1 and re.fullmatch(r"[A-Za-z]{1,3}\.", held.text[s:e]) and any(how == "replace" and i <= inside[0] < j and m - k >= j - i for how, i, j, k, m in codes):
            continue  # an initial, or a "Dr.", that is another one now
        if inside and (not same & set(inside) or len(inside) > 2 and len(same & set(inside)) < len(inside) / 3):
            left.append((words[inside[0]][0], words[inside[-1]][1]))
    for how, i, j, k, m in codes:  # and a part of a sentence that has nothing in its place
        if how == "replace" and PHONE.fullmatch(held.text[words[i][0]:words[j - 1][1]].strip(".,;:!?")) and PHONE.search(" ".join(new[k:m])):
            continue  # one number, in another's place
        lost = held.text[words[i][0]:words[j - 1][1]] if how in ("delete", "replace") else ""
        if lost and (j - i) - (m - k) >= 3 or how == "delete" and re.search(r"\d", lost):
            if not any(p <= words[i][0] and words[j - 1][1] <= q for p, q in left):
                left.append((words[i][0], words[j - 1][1]))
    left = [x for x in left if not any(y != x and y[0] <= x[0] and x[1] <= y[1] for y in left)]
    return score, (a, z), [held.said(p, q) for p, q in left]


def paragraphs(mail: Email, there: dict, given: list[str], opening: bool, reaches, keep: dict, let: set, asks: dict) -> None:
    """Whole paragraphs: each takes the place of the sentences it is a new wording of, and nothing beside them. What it does not cover stays, or is asked about by name: it never goes unasked.
    Only the paragraphs of the email itself are looked at: its header and its footer are none of them."""
    body, stay = mail.body(), {alike_key(k) for k in keep}
    of = {mail.cell(b) for b in body}
    looked = [*body, *(b for b in mail.lines if b not in body and mail.cell(b) in of and b.whole[0] > body[0].whole[0] and not A_FOOTER.search(plain(b.held)))]  # with the line on who to write to
    done, unmatched, placed, open_ones, touched = [], [], None, [], set()

    def gone(words: list[str]) -> list[str]:
        """Of these the ones they said may go; the ones to keep are given back; any other is asked about."""
        back = []
        for x in words:
            if alike_key(x) in stay:
                back.append(x)
                mail.named |= {bare(m) for m in STORED.findall(x)}  # it goes to a line of its own
            elif alike_key(x) in let:
                mail.named |= {bare(m) for m in STORED.findall(x)}
            else:
                mail.named |= {bare(m) for m in STORED.findall(x)}  # asked about with the sentence
                open_ones.append((WORDS, re.sub(r"\{\{\{[^{}]*?\.(\w+)\}\}\}", r"{{\1}}", x), for_eyes(x)))
        return back
    for text in given:
        same = [b for b in mail.lines if flat(mail.now(b)) == flat(text)]
        if same:
            touched |= set(same)
            placed = same[0] if same[0] in body else placed
            continue  # it says so already
        new = flat(text)
        tried = [(*answers_to(mail.words(b), new), b) for b in looked if not any(x in flat(mail.now(b)) for x in done)]
        score, (a, z), left, b = max(tried, key=lambda x: x[0], default=(0, (0, 0), [], None))
        if score < ALIKE:
            unmatched.append((text, placed))
            continue
        twins = [t[3] for t in tried if t[3] is not b and flat(mail.now(t[3])) == flat(mail.now(b))]
        if any(t[0] == score and t[3] is not b and t[3] not in twins for t in tried):
            raise NotThere(f"\"{for_eyes(new)}\" could be a new wording of more than one paragraph: give the words that change with --change", words_of(there), new)
        back = gone(left)
        for x in (b, *twins):
            here = mail.words(x)
            old = here.said(a, z)
            mail.put(x, here.reworded(a, z, text if text.startswith("<") else _html.unescape(text)) if (a, z) != (0, len(here.text)) or not text.startswith("<") else text, "body", old, new)
        for x in back:
            mail.kept_lines.add(flat(x))
            mail.after(b, written(x) if "{{{" not in x else _html.escape(x))
        done.append(new)
        placed, touched = b, touched | {b, *twins}
    if unmatched:
        head = mail.heading()
        if len(unmatched) == len(given) and not opening and not touched:
            own = [b for b in body if not answers(b.held) and not A_HREF.search(b.held) and (not reaches(plain(b.held)) or any(reaches(plain(t)) for t in given))]
            for b in own:
                words = mail.words(b).said(0, 10 ** 6)
                if not gone([words]) and alike_key(words) in let:
                    mail.put(b, "", "left", words, "")
        for text, near_by in unmatched:
            if near_by is not None:
                mail.after(near_by, text, by="body")
            elif head is not None or body or mail.lines:
                mail.after(head or (body or mail.lines)[0], text, before=head is None, by="body")
            else:
                raise NotThere("the email in the org has no paragraph to put it beside. Ask them whether to draw the whole email again (--redraw)", words_of(there))
    mail.open = list(dict.fromkeys(open_ones))  # asked about with the links and the answers, in one question (left_out)


def beside(mail: Email, new: Email, block, said, reaches) -> None:
    """A line of the draft, where the draft has it: after the line before it that both have, else before the one after it, else last."""
    at = new.lines.index(block)
    same = {plain(b.held): b for b in mail.lines}
    known = {frozenset(said(b.held)): b for b in mail.lines if said(b.held)}

    def held(b):
        return same.get(plain(b.held)) or known.get(frozenset(said(b.held)))
    before = next((x for b in reversed(new.lines[:at]) if (x := held(b)) is not None), None)
    behind = next((x for b in new.lines[at + 1:] if (x := held(b)) is not None), None)
    lines = mail.body() or mail.lines
    if before is not None or behind is not None:
        mail.after(before if before is not None else behind, block.held, before=before is None)
    elif lines:
        contact = next((b for b in lines[1:] if reaches(plain(b.held))), None)
        mail.after(contact or lines[-1], block.held, before=contact is not None)
    elif head := mail.heading():
        mail.after(head, block.held)
    else:
        raise NotThere("the email in the org has no paragraph to put it beside. Ask them whether to draw the whole email again (--redraw)", [plain(mail.markup)])


def in_words(text: str, old: str, words: str, loose: bool = False) -> str | None:
    """A text of a plan with that change wherever it has these words, or None where it has not."""
    held, count = Words(text, html=text.lstrip().startswith("<"), plan=True), 0
    for a, z in reversed(held.find(old, loose)):
        held, count = Words(held.reworded(a, z, words), html=held.html, plan=True), count + 1
    return held.markup.strip() if count else None


# ---------------------------------------------------------------- nothing else
def counted(markup) -> dict:
    page = emaildiff.Page(markup)
    return {"line": collections.Counter([*page.lines, *(f"(only in Outlook) {x}" for x in page.outlook)]), "link or picture": collections.Counter(map(tuple, page.goes)),
            "answer": collections.Counter(STORED.findall(str(markup or ""))), "look": collections.Counter(page.look), "note": collections.Counter(page.notes)}


def outside(before: str, after: str, pieces: dict) -> list[str]:
    """What the two do not have alike once the pieces that were changed are taken away on both sides: read from the two emails themselves, never from what was meant."""
    a, b, was, now = map(counted, (before, after, "".join(pieces["was"]), "".join(pieces["now"])))
    out = []
    for what in a:
        left, right = a[what] - was[what], b[what] - now[what]
        for how, some in (("gone", left - right), ("new", right - left)):
            out += [f"{what} {how}: {emaildiff.as_written(' '.join(filter(None, map(str, x))) if isinstance(x, tuple) else str(x))[:200]}" for x in some]
    return out


def leaves(before: dict, after: dict, lists=()) -> list[tuple[str, str, str]]:
    """(link, picture or answer; where it leads or its field; its words) of each that one has and the other has not, or has fewer times."""
    a, b = (emaildiff.Page(x.get("HtmlValue")).goes for x in (before, after))
    ways = [collections.Counter((what, where) for what, _, where in x if where) for x in (a, b)]
    words = {(what, where): caption for what, caption, where in reversed(a)}
    gone = {where: ("link" if what.startswith("link") else "picture", emaildiff.as_written(where), emaildiff.as_written(words[what, where])) for what, where in reversed(ways[0]) if ways[0][what, where] > ways[1][what, where]}
    texts = [" ".join(str(x.get(k) or "") for k in ("Subject", "HtmlValue")) for x in (before, after)]
    return [*reversed(gone.values()), *((ANSWER, m, lh.label_for(m)) for m in dict.fromkeys(STORED.findall(texts[0])) if not answers("{{{%s.%s}}}" % (lh.SUBMISSION, m), lists) <= answers(texts[1], lists))]


def lost(before: dict, after: dict, lists=()) -> list[str]:
    return [f"the answer to {words}" if what == ANSWER else f"the {what} {where}" for what, where, words in leaves(before, after, lists)]
