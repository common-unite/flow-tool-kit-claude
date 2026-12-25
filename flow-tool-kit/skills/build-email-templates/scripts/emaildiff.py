"""What new words change in an email the org has: said line by line, so a yes to an update is a yes to what is named (issue 732).

What it compares, each of them in order: the subject; every line of words, the hidden preview text at the top with them; the words only Outlook shows (in its conditional comments),
named as such; each merge field that starts or stops, by its field; every link and picture with its caption and where it leads, Outlook's too; the look and the layout (colors,
fonts, spacing, the page's tags, its title); whether it is active. A merge is what is written as one: braces spelled as character references (&#123;) are words, and merge nothing.
They are told apart before the page is read, since reading it makes them the same. A template has no sender, no reply-to and nobody it goes to: those are the flow's and the org's, and an update of these three fields cannot change them."""
from __future__ import annotations

import collections
import difflib
import html
import re
from html.parser import HTMLParser

ENDS_A_LINE = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "tr", "table", "ul", "ol", "blockquote", "center", "hr"}
A_MERGE = re.compile(r"\{\{\{?[^{}]*\}?\}\}|\{![^{}]*\}|\{[^{}\s]+\}")  # as build-template's chatbuild.same_html knows one: a test holds the two together
OPEN, SHUT = "\ue07b", "\ue07d"  # the braces of a merge, once it is known for one; every brace that is left is a character
MERGED = re.compile(f"{OPEN}+[^{OPEN}{SHUT}]*{SHUT}+")
A_STYLE = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.S | re.I)
A_NOTE = re.compile(r"<!--(?!\s*\[if\b).*?-->", re.S | re.I)  # a comment nobody sees, Outlook neither
IF_OUTLOOK = re.compile(r"^\s*(\[if[^\]]*\])>(.*?)(?:<!\[endif\]\s*)?$", re.S | re.I)
LEADS = ("href", "src", "background", "action", "poster", "cite", "srcset")
IN_A_STYLE = re.compile(r"url\(\s*['\"]?([^)'\"]*)['\"]?\s*\)", re.I)
FIELDS = {"Subject", "HtmlValue", "IsActive", "Body"}  # what an update of an email changes


class Page(HTMLParser):
    """One email taken apart: its lines, its links and pictures as (what it is, its caption, where it leads), and all else it is written with."""

    def __init__(self, markup, known=False):
        super().__init__(convert_charrefs=True)
        self.text, self.goes, self.look, self.open, self.unseen, self.title = [""], [], [], [], None, ""
        self.outlook, self.notes = [], []
        self.feed(str(markup or "") if known else merges_known(markup))
        self.close()
        self.goes = [(what, squeezed(caption), where) for what, caption, where in self.goes]
        self.lines = [x for x in map(squeezed, self.text) if x]

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "title", "script"):
            self.unseen = tag
        if tag == "br" or tag in ENDS_A_LINE:  # words that stand loose before a table are a line of their own (issue 762)
            self.text.append("")
        said = {k: v or "" for k, v in attrs}
        for k in LEADS:
            if k in said:
                self.goes.append(["link" if k in ("href", "action", "cite") else "picture", said.get("alt", ""), said[k].strip()])
                if tag == "a" and k == "href":
                    self.open.append(self.goes[-1])
        self.goes += [["picture", "", x] for x in IN_A_STYLE.findall(said.get("style", ""))]
        self.look.append((tag, *sorted((k, re.sub(r"\s+|;(?=$)", "", v).lower()) for k, v in said.items() if k not in LEADS and k != "alt")))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == self.unseen:
            self.unseen = None
        if tag == "a" and self.open:
            self.open.pop()
        if tag in ENDS_A_LINE:
            self.text.append("")

    def handle_data(self, data):
        if self.unseen == "title":
            self.title = squeezed(self.title + data)
            return
        if self.unseen:
            self.look.append((self.unseen, squeezed(data)))
            self.goes += [["picture", "", x] for x in IN_A_STYLE.findall(data)]
            return
        self.text[-1] += data
        for link in self.open:
            link[1] += data

    def handle_comment(self, data):
        """Outlook shows what stands in a conditional one: words, links and look of its own there. Any other is a note in the code, which nobody sees."""
        block = IF_OUTLOOK.match(data)
        if not block:
            self.notes.append(squeezed(data))
            return
        inside = Page(block[2], True)
        self.outlook += inside.lines
        self.goes += [[f"{what} only Outlook shows", caption, where] for what, caption, where in inside.goes]
        self.look += [("outlook", block[1]), *(("outlook", *x) for x in inside.look)]

    def unknown_decl(self, data):
        pass


def merges_known(markup) -> str:
    """The page with the braces of every merge marked. In a style sheet a pair of single braces is a rule and no merge."""
    def one(m):
        return m[0].replace("{", OPEN).replace("}", SHUT)
    text = A_STYLE.sub(lambda m: m[1] + re.sub(r"\{\{\{?[^{}]*\}?\}\}|\{![^{}]*\}", one, m[2]) + "\ue000" + m[3], str(markup or ""))
    return "".join(x if n % 2 else A_MERGE.sub(one, x) for n, x in enumerate(re.split(r"(<style\b[^>]*>.*?\ue000)", text, flags=re.S | re.I))).replace("\ue000", "")


def as_written(text: str) -> str:
    return text.replace(OPEN, "{").replace(SHUT, "}")


def for_people(named):
    """How a line is shown: a merge by its label, and braces that merge nothing as they are."""
    def one(text: str) -> str:
        return MERGED.sub(lambda m: named(as_written(m[0])), text)
    return one


def squeezed(text: str) -> str:
    return re.sub(r"[\s\u200b\u200c\u00a0\u034f\ufeff]+", " ", text).strip()


def lines(markup: str) -> list[str]:
    """The email's words, a line for each line a person sees, its merges as they are written."""
    return [as_written(x) for x in Page(markup).lines]


NOTHING_ELSE = "  Nothing else in the email differs: the whole email before and after was compared, tag by tag."


def said(before: dict, after: dict, named, proved: bool = False) -> list[str]:
    """Everything that is not the same in two records of one email, each thing once. `named`: a line as a person reads it, its merges by their labels. `proved`: the change is one the last gate
    holds to what was asked for, tag by tag (emailgate.every, before any request is written), so its look is not left to the preview: what it does is said beside this, with NOTHING_ELSE
    after it (issue 784: "its look" on a link taken off sent the chat to write a comparison of its own after every change)."""
    if other := sorted(k for k in after if k not in FIELDS and after[k] != before.get(k)):
        raise ValueError(f"an update changes the subject, the words and whether it is active, never {', '.join(other)}")
    out, one = [], named
    named = for_people(one)
    if before.get("Subject") != after.get("Subject"):
        was, now = apart(merges_known(before.get("Subject")), merges_known(after.get("Subject")), named)
        out.append(f"Subject: \"{was}\" becomes \"{now}\".")
    if before.get("HtmlValue") != after.get("HtmlValue"):
        old, new = Page(before.get("HtmlValue")), Page(after.get("HtmlValue"))
        page = [*of_lines(old.lines, new.lines, named), *(f"Only in Outlook: {x}" for x in of_lines(old.outlook, new.outlook, named)), *of_links(old.goes, new.goes, named)]
        page += of_merges(*(collections.Counter(MERGED.findall(merges_known(x.get("Subject")) + " " + merges_known(A_NOTE.sub("", str(x.get("HtmlValue") or ""))))) for x in (before, after)), one)
        if old.title != new.title and before.get("Subject") == after.get("Subject"):  # the subject is its title
            page.append(f"The page's title: \"{named(old.title)}\" becomes \"{named(new.title)}\".")
        if not proved and (set(old.look) != set(new.look) or old.look != new.look and (not page or len(old.lines) == len(new.lines))):
            page.append("Its look: the colors, fonts or spacing are the ones in the preview.")
        if old.notes != new.notes:
            page.append("A note in the page's code changes, which nobody sees in the email.")
        out += page or [] if proved else page or ["No word of it changes: only how the page is written."]
    if (before.get("Body") or "") != (after.get("Body") or ""):  # what a mail program that shows no HTML has
        out += [f"In its plain-text copy: {x}" for x in of_lines(*(list(filter(None, map(squeezed, str(x.get("Body") or "").splitlines()))) for x in (before, after)), named)]
    if before.get("IsActive") is False and after.get("IsActive") is not False:
        out.append("It is not active now, and it is made active.")
    return out


def of_merges(old, new, named) -> list[str]:
    """Each merge field that is in one and not in the other, or in more places, by its label and its field."""
    def called(merge: str) -> str:
        text = as_written(merge)
        field, label = text.strip("{!}").strip().rpartition(".")[2], named(text).strip("[]")
        return f"{label} ({field})" if label != text else text
    starts, stops = [m for m in new if m not in old], [m for m in old if m not in new]
    more, fewer = [m for m in new if 0 < old[m] < new[m]], [m for m in old if 0 < new[m] < old[m]]
    return [f"{what}: {', '.join(map(called, ones))}." for what, ones in (("Starts showing the answer to", starts), ("No longer shows the answer to", stops),
                                                                         ("Shows in more places", more), ("Shows in fewer places", fewer)) if ones]


def of_lines(old: list[str], new: list[str], named) -> list[str]:
    out = []
    gone, come = list((collections.Counter(old) - collections.Counter(new)).elements()), list((collections.Counter(new) - collections.Counter(old)).elements())
    stay = [[x for x in every if x not in left] for every, left in ((old, gone), (new, come))]
    for line in list(come):  # the same answer under another label, or in another sentence
        same = next((x for x in gone if MERGED.findall(x) and MERGED.findall(x) == MERGED.findall(line)), None) or next((x for x in gone if named(x) == named(line)), None)
        if same is not None:
            gone.remove(same)
            come.remove(line)
            was, now = apart(same, line, named)
            out.append(f"\"{label(same, line, named) if was == named(same) else was}\" becomes \"{label(line, same, named) if now == named(line) else now}\".")
    for line in list(come):  # a line with some of its words changed is one thing, not one added and one taken out
        near = max(gone, key=lambda x: alike(x, line), default="")
        if near and alike(near, line) >= 0.5 and max(alike(near, x) for x in come) == alike(near, line):
            gone.remove(near)
            come.remove(line)
            was, now = apart(near, line, named)
            out.append(f"\"{was}\" becomes \"{now}\".")
    out += [f"Added: \"{named(x)}\"" for x in come] + [f"Taken out: \"{named(x)}\"" for x in gone]
    if stay[0] != stay[1]:
        out.append("The same lines, in another order." if not out else "The lines that stay are in another order.")
    return out


def alike(a: str, b: str) -> float:
    """How much two lines have in common, as a share of the shorter one's words, in their order: a sentence put in or taken out leaves all the others."""
    a, b = a.split(), b.split()
    return sum(m.size for m in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks()) / max(1, min(len(a), len(b)))


def of_links(old: list, new: list, named) -> list[str]:
    """Each link and picture that leads somewhere else, by its caption, with both addresses; each one added, taken out or put under other words."""
    out = []
    gone, come = list((collections.Counter(old) - collections.Counter(new)).elements()), list((collections.Counter(new) - collections.Counter(old)).elements())
    stay = [[x for x in every if x not in left] for every, left in ((old, gone), (new, come))]
    for alike in (1, 2):  # the same caption, then the same address
        for now in list(come):
            was = next((x for x in gone if x[0] == now[0] and x[alike] == now[alike]), None)
            if was is None:
                continue
            gone.remove(was)
            come.remove(now)
            called = f" \"{named(now[1])}\"" if now[1] else ""
            if alike == 1:
                a, b = apart(was[2], now[2], named)
                out.append(f"The {now[0]}{called} leads to {b or 'nowhere'}, and it led to {a or 'nowhere'}." if now[0].startswith("link") else f"The {now[0]}{called} is {b or 'none'}, and it was {a or 'none'}.")
            else:
                a, b = apart(was[1], now[1], named)
                out.append(f"The {now[0]} to {named(now[2])} is \"{b}\", and it was \"{a}\"." if now[0].startswith("link") else f"The {now[0]} {named(now[2])} is described as \"{b}\", and it was \"{a}\".")
    for how, ones in (("added", come), ("taken out", gone)):
        out += [f"A {what} {how}: {named(where)}" + (f", \"{named(caption)}\"" if caption else "") for what, caption, where in ones]
    if stay[0] != stay[1]:
        out.append("The links and pictures that stay are in another order: " + ", ".join((f"\"{named(caption)}\" to " if caption else "") + named(where) for _, caption, where in stay[1]) + ".")
    return list(dict.fromkeys(out))


def apart(was: str, now: str, named) -> tuple[str, str]:
    """Both as a person reads them; with each merged field as it is written where they would read the same, and which is plain text where that is the same too."""
    if named(was) != named(now) or was == now:
        return named(was), named(now)
    a, b = as_written(was), as_written(now)
    return (a, b) if a != b else tuple(a + (" (as plain text)" if len(MERGED.findall(x)) < len(MERGED.findall(y)) else "") for x, y in ((was, now), (now, was)))


def label(line: str, other: str, named) -> str:
    """The words before the answer where only they differ; else the whole line."""
    a, b = MERGED.split(line, maxsplit=1), MERGED.split(other, maxsplit=1)
    return a[0].strip().rstrip(":") if a[0].strip() and b[0].strip() and a[1:] == b[1:] and a[0].strip().rstrip(":") != b[0].strip().rstrip(":") else named(line)
