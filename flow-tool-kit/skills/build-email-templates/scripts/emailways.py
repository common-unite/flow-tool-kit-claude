"""What a person can ask of an email besides other words, each put in the email as it is (issue 773: there was no way to make words a link, so the whole email was drawn again, and lines nobody
named moved and went).

    apply(mail, there, asks)   each of these in the asks, with the operation it is for the last gate (emailgate.py):
        "link":     [[the words, where they lead]]   nothing for the address where the words are one; "off" takes the link off
        "bold", "plain": [the words]
        "after":    [[the words, a sentence that goes right after theirs]]
        "below":    [[the words, a paragraph, or an item of their list, below theirs]]
        "move":     [[words of a paragraph, words of the one it goes below, or "" for the first place]]
        "picture":  [{"src", "alt", "below"}]        one of the brand kit's, as the org serves it
        "no_picture": [what it shows]                its description, or the name of its file
    linked_words(mail)         each address in words that were put in is a link
    can_do(), instead_of(what) what there is, and what to do for what there is not, in words

One that fits no one place, or more than one, is a NotThere with what the email says: nothing is guessed. Nothing here reads an org or a file. Python 3 standard library only.
"""
from __future__ import annotations

import html as _html
import re

import emailedit
import emaillinks
import emaillook
from emailgate import OUTLOOK, flat
from emailwords import A_HREF, TOKEN, Words, written

OFF = "off"
ALL = ("link", "bold", "plain", "after", "below", "move", "picture", "no_picture")
TWO = ("link", "after", "below", "move")  # what takes two things, with an arrow between them
OPTIONS = {
    "link": ('--link "<the words>=><an address or a number>"', "make words a link, or give a link another address (the words are an address or a number themselves: --link \"<the words>\"; no link any more: =>off)"),
    "bold": ('--bold "<the words>"', "bold"),
    "plain": ('--plain "<the words>"', "no longer bold"),
    "after": ('--after "<a sentence there>=><the new sentence>"', "a sentence more, in the same paragraph"),
    "below": ('--below "<words of a paragraph or a list item>=><the new one>"', "a paragraph, or a list item, more"),
    "move": ('--move "<words of a paragraph>=><words of the one it goes below>"', "another order (nothing after the arrow: the first place)"),
    "picture": ('--picture "logo"', "the brand kit's logo or banner, at the top (below other words: logo=><those words>)"),
    "no_picture": ('--no-picture "<what it shows>"', "a picture less"),
}
OTHER_WORDS = '--change "<the words now>=><the new words>"', "other words; nothing after the arrow takes out a sentence, a paragraph or a list item"
# What no option does, and what there is in its place: (the words that ask for it, the answer)
THE_BAR = (r"\b(?:(?:name|brand|colou?red|top|green|blue|red) (?:bar|band|strip|header)|bar|letterhead|masthead)\b",
           "The colored bar with your organization's name is at the top of every email I draw, and I cannot take it off one of them from here. Your brand kit decides its color and logo. "
           "Somebody who edits the template in Salesforce can take it out there.")
INSTEAD = (
    THE_BAR,
    (r"\b(?:sender|from (?:name|address|line)|sent (?:from|by)|reply[- ]?to|who it is from|comes? from)\b",
     "Who an email is from is not in the email: Salesforce sends it as the org's Default Workflow User or an organization-wide address, so it is changed in Setup (Process Automation Settings, "
     "Organization-Wide Addresses) or in the flow that sends it. I can change a line in the email that says who writes, such as its last one."),
    (r"\b(?:recipients?|who gets|send (?:it )?to|cc|bcc)\b",
     "Who gets an email is not in the email: it is on the Form Template (Recipients) for a confirmation, and in its flow for a staff notice. I can give you the new file of the staff notice's flow."),
    (r"\b(?:colou?rs?|fonts?|sizes?|bigger|smaller|align\w*|cent(?:er|re)d?|spac\w+|background|italics?|underlin\w+|layout|columns?|look)\b",
     "Colors, fonts, sizes, spacing and italics of an email that is there are not changed from here one by one: they are the brand kit's. I can make words bold or plain, move a paragraph, or draw "
     "the whole email again from the brand kit, and the question then lists everything that would differ."),
    (r"\b(?:attach\w*|pdf|files?)\b",
     "A file is not put on an email from chat. I can add a link to a page or a file on your website, and the answers PDF is a setting of the form (Attach PDF) that is turned on in Setup."),
    (r"\b(?:pictures?|images?|photos?|logo|banner|video|gif)\b",
     "I can put the brand kit's logo or banner in the email, or take a picture out. Any other picture goes into the brand kit first."),
    (r"\b(?:tables?|buttons?)\b", "I cannot add a table or a new button to an email that is there. I can change what a button says and where it leads, take it out, or add a line with a link."),
    (r"\b(?:when|schedul\w+|remind\w*|delay\w*|later|days? (?:before|after))\b",
     "When an email goes out is not in the email: this one is sent as its form's submission comes in. One that goes out on another day needs a scheduled flow of its own, which is not made from chat."),
)


def can_do() -> str:
    """Every change there is an option for, in words for a person."""
    return ("other words, a sentence or a paragraph or a list item more or less, another order, words made a link or no link, where a link leads, bold or plain words, "
            "the brand kit's logo or banner in or a picture out, the subject and the heading")


def instead_of(what: str) -> str:
    """What to say to an ask no option does: what there is in its place."""
    said = [answer for words, answer in INSTEAD if re.search(words, str(what), re.I)]
    return " ".join(said[:2]) if said else f"I cannot do that to the email from here (\"{str(what).strip()}\"). What I can change: {can_do()}."


def no_place(mail, there: dict, words: str, many: bool = False):
    line = f"\"{words}\" is in the email more than once: give more of the words around it" if many else f"\"{words}\" is not in the email: give the words as it has them"
    return emailedit.NotThere(line, emailedit.words_of(there), words)


def places(mail, words: str) -> list[tuple]:
    """[(block, from, to)] wherever a person sees these words: as they are written, else in other letters."""
    for loose in (False, True):
        if out := [(b, a, z) for b in mail.shown for a, z in mail.words(b).find(words, loose)]:
            return out
    return []


def one_place(mail, there: dict, words: str) -> tuple:
    """The one place these words stand in; a paragraph that is there twice word for word is no one place."""
    if not (found := places(mail, words)):
        raise no_place(mail, there, words)
    if len(found) > 1:
        raise no_place(mail, there, words, True)
    return found[0]


def twins(mail, block) -> list:
    """What only Outlook shows of the very same words."""
    said = mail.words(block).text.split()
    return [b for b in mail.copies if mail.notes[b] and Words(mail.now(b), unseen=True).text.split() == said]


def in_outlook(mail, block) -> list:
    """The same; a stop where Outlook has words of its own for it, or a line that has these among others."""
    out, said = twins(mail, block), flat(mail.now(block))
    if any(b not in out and said in flat(mail.now(b)) for b in mail.copies if mail.notes[b]):
        raise emailedit.NotShown(f"{OUTLOOK} has this line in a form of its own, so it cannot be changed with it", OUTLOOK)
    return out


# ---------------------------------------------------------------- links
class Button:
    """A button as Outlook draws it: its address is in a tag of its own, and its words in what that holds."""

    def __init__(self, mail, m, of: str):
        self.a, self.z, self.opens, self.words, self.markup = m.start(), m.end(), m[1], flat(of), m[0]
        href = A_HREF.search(m[1])
        self.href = _html.unescape(href[2] if href[2] is not None else href[3])

    def leads(self, href: str, op) -> tuple:
        return self.a, self.z, A_HREF.sub(lambda m: f"{m[1]}\"{_html.escape(href)}\"", self.opens, count=1) + self.markup[len(self.opens):], OUTLOOK, self.words, op


def outlook_buttons(mail) -> list[Button]:
    return [Button(mail, m, m[3]) for m in re.finditer(r"""(<(v:\w+)\b[^>]*\bhref\s*=\s*(?:"[^"]*"|'[^']*')[^>]*>)(.*?)</\2\s*>""", mail.markup, re.S | re.I)]


def link(mail, there: dict, words: str, to: str) -> None:
    """These words, wherever they stand and are no link yet, lead there; or the one link they are the words of leads there now; or it is one no more."""
    found = places(mail, words)
    if not found:
        raise no_place(mail, there, words)
    off = to.strip().casefold() == OFF
    href = None if off else emaillook.leads_to(to or words)
    if not off and not href:
        raise emailedit.NotThere(no_address(words, to), emailedit.words_of(there))
    if not off and emaillook.called(words) != words:  # the extension stays beside the link, as text
        words = emaillook.called(words)
        found = places(mail, words)
    if not off and emaillinks.agree(words, href) == "no":
        raise emailedit.NotThere(f"\"{words}\" would lead to {href}, which is another address than the one it says. Both change with --change, or give words that are no address", emailedit.words_of(there))
    held = [(b, a, z, anchor_at(mail.words(b), a, z)) for b, a, z in found]
    loose = [x for x in held if x[3] is None]
    if any(x[3] == () for x in held):
        raise emailedit.NotThere(f"a link starts or ends in the middle of \"{words}\": give the words of the link, or words with none in them", emailedit.words_of(there), words)
    if loose and not off:
        for b in dict.fromkeys(x[0] for x in loose):
            spots = sorted((x[1:3] for x in loose if x[0] is b), reverse=True)
            texts = list(dict.fromkeys(mail.words(b).said(a, z) for a, z in spots))  # as they stand there, in its own letters
            for one in (b, *in_outlook(mail, b)):
                now = mail.now(one)
                for a, z in spots:
                    here = Words(now, unseen=one.unseen or one is not b)
                    now = wrapped(here, a, z, f'<a href="{_html.escape(href)}">', "</a>")
                for text in texts:
                    mail.put(one, now, "link", text, href)
        if len(loose) > 1:
            mail.said.append(f"\"{words}\" is in {len(loose)} places: each is a link now.")
        mail.said += [f"\"{words}\" is a link to {href} now."]
        return
    held = [x for x in held if x[3]]
    if not held:
        mail.said.append(f"\"{words}\" is no link: nothing of it changes.")
        return
    if len({x[3][0] for x in held}) > 1 or len({x[0] for x in held}) != len(held):
        raise no_place(mail, there, words, True)
    for b, a, z, (was, said, n) in held:  # by its place among the links of the line: two of them may lead to one address
        if not off and was == href:
            mail.said.append(f"\"{said}\" leads to {href} already.")
            continue
        drawn = [x for x in outlook_buttons(mail) if x.href == was and x.words.casefold() == flat(_html.escape(said)).casefold()]
        if drawn and off:
            raise emailedit.NotShown(f"\"{said}\" is a button, and Outlook draws it as one: it cannot be words alone there. It can lead to another page, or be taken out", OUTLOOK)
        for x in drawn:
            mail.hrefs.append(x.leads(href, ["link", x.words, href]))
            mail.leads[was] = href
            mail.said.append(f"The same button as Outlook draws it leads to {href} too.")
        for one in (*(x for x in in_outlook(mail, b) if not any(d.a <= x.whole[0] < d.z for d in drawn)), b):
            here = Words(mail.now(one), unseen=one.unseen or one is not b)
            it = here.links[n] if n < len(here.links) and len(here.links) == len(mail.words(b).links) else None
            if it is None or not it["shut"] or href_of(here, it) != was:
                raise emailedit.NotShown(f"{mail.place(one)} has this link in a form of its own", mail.place(one))
            now = here.markup
            if off:
                now = now[:it["open"][0]] + now[it["open"][1]:it["shut"][0]] + now[it["shut"][1]:]
            else:
                tag = A_HREF.sub(lambda m: f"{m[1]}\"{_html.escape(href)}\"", now[slice(*it["open"])], count=1)
                now = now[:it["open"][0]] + tag + now[it["open"][1]:]
            mail.put(one, now, "link", said, OFF if off else href)
        mail.named.add(was)
        mails = [x[len("mailto:"):] for x in (was, "" if off else href) if re.match("mailto:", x, re.I)]
        there_too = any(emaillinks.same(was, x) for x, _, _ in Words(mail.text(), unseen=True).anchors())
        mail.for_body.append(("keeps", mails[0] if mails and re.match("mailto:", was, re.I) else was) if off or there_too or len(mails) == 1 else ("address", *(mails or (was, href)), False))
        mail.said.append(f"\"{said}\" is no link any more: it led to {was}." if off else f"The link on \"{said}\" leads to {href} now, and it led to {was}.")


def no_address(words: str, to: str) -> str:
    """Why nothing can lead there, and what to give."""
    what = to or words
    if re.search(r"\{\{|\}\}|\{!", what):
        return (f"a link's address cannot have an answer in it from here (\"{what}\"): it is filled in only as the email goes out, so where it leads cannot be shown. What can be done: the link leads to the page itself, "
                "without the answer, and a line of the email shows the answer beside it (--below \"<words>=><what it is>: {{the field}}\")")
    if re.match(r"mailto:", what, re.I):
        return f"\"{what}\" has no email address in it: give one, such as name@example.org"
    if re.search(r"[\s\"'<>]", what) and re.match(r"https?://|www\.", what, re.I):
        return f"\"{what}\" is no web address: it has a space or a quote in it. Give it as the browser's address bar has it (a space there is %20)"
    if to:
        return f"where \"{words}\" should lead is not known: a web address, an email address or a number, and \"{to}\" is none"
    return f"where \"{words}\" should lead is not known: a web address, an email address or a number"


def href_of(here: Words, link: dict) -> str:
    m = A_HREF.search(here.markup[slice(*link["open"])])
    return _html.unescape(m[2] if m[2] is not None else m[3]) if m else ""


def anchor_at(here: Words, a: int, z: int):
    """(where it leads, its words, its place) of the link these words are in; None where they are in none; () where one starts or ends among them."""
    within = set(here.within[a:z])
    if within == {None}:
        return None
    if len(within) > 1:
        return ()
    n = within.pop()
    mine = [k for k, x in enumerate(here.within) if x == n]
    return href_of(here, here.links[n]), here.said(mine[0], mine[-1] + 1), n


def wrapped(here: Words, a: int, z: int, opens: str, shuts: str, runs: bool = False) -> str:
    """The markup with a tag around these words. Where other tags open or close among them, or for `runs`, each piece between two tags has its own."""
    start, end = here.at[a][0], here.at[z - 1][1]
    inside = here.markup[start:end]
    tags = [m for m in TOKEN.finditer(inside) if len(m[0]) > 1 and m[0][0] == "<"]
    if not runs and nested(inside):
        return here.markup[:start] + opens + inside + shuts + here.markup[end:]
    out, at = [], 0
    for m in [*tags, None]:
        piece = inside[at:m.start() if m else len(inside)]
        out += [opens + piece + shuts if piece.strip() else piece, m[0] if m else ""]
        at = m.end() if m else at
    return here.markup[:start] + "".join(out) + here.markup[end:]


def nested(markup: str) -> bool:
    """Whether every tag that opens in this piece closes in it."""
    up = []
    for m in re.finditer(r"<(/?)([a-z][\w:]*)[^>]*?(/?)>", markup, re.I):
        if m[2].lower() in ("br", "img", "wbr") or m[3]:
            continue
        if not m[1]:
            up.append(m[2].lower())
        elif not up or up.pop() != m[2].lower():
            return False
    return not up


def linked_words(mail) -> None:
    """Each address in the words that were put in is a link, as in an email that is drawn: one the line had before, and one they made no link, stay as they are."""
    alone = []
    for n, (a, z, x, block) in enumerate(mail.edits):
        if not x or block is not None and block.unseen and not mail.notes[block] or block is None and any(e[:3] == (a, z, x) and by == "move" for e, _, by, *_ in mail.anchors):
            continue
        before = flat(block.held) if block is not None else ""
        new = emaillook.linked(x)
        alone += [] if block is not None and block.unseen or block is not None and mail.notes[block] else [y for y in emaillook.left_as_words(x) if y not in emaillook.left_as_words(block.held if block is not None else "")]
        if new == x:
            continue
        had = emaillinks.tokens(before)
        only_words = block is not None and {op[0] for op in mail.ops.get(block, [])} <= {"change", "address", "contact", "copy", "link", "bold", "plain"}  # a number in another's place is as that one was
        for m in re.finditer(r'<a href="([^"]*)">(.*?)</a>', new):
            said = _html.unescape(m[2])
            kind = next((k for k, _ in emaillinks.tokens(said)), "")
            if m[0] not in x and (said.casefold() in {t.casefold() for _, t in had} or only_words and kind in {k for k, _ in had} or said in mail.no_links):
                new = new.replace(m[0], m[2])
        mail.edits[n] = (a, z, new, block)
        if block is None:
            mail.anchors = [((mail.edits[n], *rest) if e[:3] == (a, z, x) and e[3] is None else (e, *rest)) for e, *rest in mail.anchors]
    mail.said += [no_link_line(x) for x in dict.fromkeys(alone)]


def no_link_line(address: str) -> str:
    return f"\"{emailedit.for_eyes(address)}\" is words and no link: an answer is a part of it, so where it leads is known only once it is filled in."


# ---------------------------------------------------------------- bold
BOLD = re.compile(r"font-weight\s*:\s*(bold|bolder|normal|lighter|\d+)", re.I)


def weights(here: Words, block) -> list[bool]:
    """Whether each character is bold: by its tags and their styles, and by the block it stands in."""
    def heavy(tag: str, now: bool) -> bool:
        if m := BOLD.search(tag):
            return m[1].lower() in ("bold", "bolder") or m[1].isdigit() and int(m[1]) >= 600
        return True if re.match(r"<(?:b|strong|h[1-6]|th)\b", tag, re.I) else now
    up, out, at = [("", heavy(block.opens, False))], [], {a: k for k, (a, z) in enumerate(here.at) if z > a}
    out = [False] * len(here.text)
    for m in TOKEN.finditer(here.markup):
        tag = re.match(r"<(/?)([a-z][\w:]*)", m[0], re.I) if len(m[0]) > 1 else None
        if m.start() in at:
            out[at[m.start()]] = up[-1][1]
        elif tag and tag[2].lower() not in ("br", "img", "wbr") and not m[0].endswith("/>"):
            if not tag[1]:
                up.append((tag[2].lower(), heavy(m[0], up[-1][1])))
            elif any(x == tag[2].lower() for x, _ in up[1:]):
                while up.pop()[0] != tag[2].lower():
                    pass
    return out


NOT_BOLD = '<span style="font-weight: normal">'


def weighing(tag: str, weight: str) -> str:
    """A tag with this weight, and the rest of it as it was."""
    if BOLD.search(tag):
        return BOLD.sub(f"font-weight: {weight}", tag)
    style = re.search(r"""(\bstyle\s*=\s*)(["'])(.*?)\2""", tag, re.I | re.S)
    if not style:
        return f'{tag[:-1]} style="font-weight: {weight}">'
    held = style[3].rstrip()
    return tag[:style.start(3)] + held + ("" if not held or held.endswith(";") else ";") + (" " if held else "") + f"font-weight: {weight}" + tag[style.end(3):]


def weigh(mail, there: dict, words: str, bold: bool) -> None:
    b, a, z = one_place(mail, there, words)
    for one in (b, *in_outlook(mail, b)):
        here = Words(mail.now(one), unseen=one.unseen or one is not b)
        now = weights(here, one)
        want = [k for k in range(a, z) if not here.text[k].isspace() and now[k] != bold]
        if not want:
            mail.said.append(f"\"{words}\" is {'bold' if bold else 'not bold'} already.")
            return
        start, end = here.at[a][0], here.at[z - 1][1]
        around = re.search(r"<(b|strong|i|em|u|span|font|a)\b[^>]*>$", here.markup[:start], re.I)
        shut = re.compile(rf"</{around[1]}\s*>", re.I).match(here.markup, end) if around else None
        tries = []
        if around and shut:  # one tag holds these words alone
            alone = lambda put: here.markup[:around.start()] + put[0] + here.markup[start:end] + put[1] + here.markup[shut.end():]
            if around[0].lower() in ("<b>", "<strong>") and not bold or around[0] == NOT_BOLD and bold:
                tries.append(alone(("", "")))
            elif BOLD.search(around[0]) or not bold and around[1].lower() in ("b", "strong"):  # how else it looks stays: its color and its size are the tag's too
                tries.append(alone((weighing(around[0], "bold" if bold else "normal"), shut[0])))
        tries.append(wrapped(here, a, z, "<strong>", "</strong>") if bold else wrapped(here, a, z, NOT_BOLD, "</span>", runs=True))

        def right(out: str) -> bool:
            then = weights(Words(out, unseen=one.unseen or one is not b), one)
            return all(then[k] == (bold if a <= k < z else now[k]) for k in range(len(then)) if not here.text[k].isspace())
        if not (out := next(filter(right, tries), None)):
            raise emailedit.NotShown(f"how \"{words}\" is made {'plain' if bold else 'bold'} there is not one of the ways I can change", mail.place(one))
        mail.put(one, out, "bold" if bold else "plain", words, words)
    mail.said.append(f"\"{words}\" is {'bold' if bold else 'no longer bold'}.")


# ---------------------------------------------------------------- more, less, another order
SHORT = {"dr", "mr", "mrs", "ms", "st", "vs", "etc", "e.g", "i.e", "a.m", "p.m", "u.s"}  # a point after one of these may end nothing, nor after one letter ("J. Rivera"); after "No" only where a number follows
A_STOP = re.compile(r"[.?!\u2026]+[\"')\]\u2019\u201d]*(?=\s|$)")


def sentence_end(text: str, a: int, z: int, put_in=()) -> int | None:
    """Where the sentence with these words ends, None where that is not certain: a stop at the end of the line, or one before a capital, after a word that is no short form (issue 773: a sentence was
    put in the middle of "Ask for Dr. Rivera"). `put_in`: the sentences this chat put in: one of them after the stop says that it was one (issue 784)."""
    more = [" ".join(emailedit.alike(x).split()) for x in put_in if x.strip()]
    given = re.search(r"[.?!\u2026]+[\"')\]\u2019\u201d]*$", text[a:z])
    for m in A_STOP.finditer(text, a + given.start() if given else z):
        if "\n" in text[z:m.start()]:
            return None  # another line, and no stop at the end of this one
        rest = text[m.end():].strip()
        if not rest or any(" ".join(rest.split()).startswith(x) for x in more):
            return m.end()
        last = re.search(r"(\S*)$", text[:m.start()])[1].strip("(\"'[\u2018\u201c").casefold()
        short = m[0][0] == "." and (last in SHORT or re.fullmatch(r"[a-z]", last) or last == "no" and re.match(r"\d", rest)) or m[0].startswith(("..", "\u2026"))
        if re.match(r"[a-z]", rest) and (short or not (given and m.end() == z)):
            continue  # it goes on, after a short form that was the end of the words they gave too (issue 784: "Check-in opens at 8:30 a.m." of "... a.m. at the gate.")
        if short and not (given and m.end() == z and last not in ("dr", "mr", "mrs", "ms", "st", "no") and len(last) > 1):  # they gave it whole: "Doors open at 9 a.m."
            return None
        return m.end() if not re.match(r"[a-z]", rest) else None
    return None


def after(mail, there: dict, words: str, more: str) -> None:
    """One more sentence right after the one these words are in, or end in: right after that sentence itself, ahead of any put there before."""
    b, a, z = one_place(mail, there, words)
    here, more = mail.words(b), more.strip()
    if (end := sentence_end(here.text, a, z, mail.put_in)) is None:
        raise emailedit.NotThere(f"where the sentence with \"{words}\" ends is not certain in \"{emailedit.for_eyes(here.said(0, len(here.text)))}\": give the whole sentence the new one goes after, with its stop. "
                                 "Where that is no way to say it, a line of its own goes below it (--below)", emailedit.words_of(there), words)
    held = here.said(a, end)
    mail.put(b, here.reworded(a, end, f"{held} {more}"), "after", held, f"{held} {more}")  # each copy of it follows (emailedit.follow)


def below(mail, there: dict, words: str, more: str) -> None:
    b, _, _ = one_place(mail, there, words)
    if b.tag not in ("p", "li") and not re.fullmatch(r"h[1-6]", b.tag):
        raise emailedit.NotThere(f"\"{words}\" stands in a cell of its own ({'the header or the footer' if b not in mail.body() else 'no paragraph'}), so nothing goes below it. Give words of a paragraph", emailedit.words_of(there), words)
    mail.after(b, written(more), by="below")


def a_list(mail, block) -> int:
    """Where the list an item is of opens."""
    up = [0]
    for m in re.finditer(r"<(/?)(?:ul|ol)\b", mail.markup[:(block.unit or block.whole)[0]], re.I):
        up.append(m.start()) if not m[1] else up.pop() if len(up) > 1 else None
    return up[-1]


def move(mail, there: dict, words: str, under: str) -> None:
    b, _, _ = one_place(mail, there, words)
    body = mail.body()
    to = one_place(mail, there, under)[0] if under.strip() else None
    if to is b:
        raise emailedit.NotThere(f"\"{words}\" and \"{under}\" are in the same paragraph. A sentence goes to another place with --change, twice: out there, and in here", emailedit.words_of(there), words)
    head = mail.heading()
    item = lambda x: x.tag == "li" or bool(x.unit)
    beside = [x for x in mail.lines if x is not b and item(x) == item(b) and mail.cell(x) == mail.cell(b) and (a_list(mail, x) == a_list(mail, b) if item(b) else x.tag == b.tag)]
    first = to if to is not None else next((x for x in (beside if item(b) else body) if x is not b), None)
    if first is None or b.tag not in ("p", "li") or first not in beside and not (first is head and not item(b)) or not item(b) and a_list(mail, b) != a_list(mail, first):
        raise emailedit.NotThere(f"\"{words}\" cannot go there: only a paragraph of the email's own words goes below another one of them, and an item below another of its list", emailedit.words_of(there), words)
    order = [x for x in mail.lines if x in beside or x is b or x is to or not item(b) and mail.cell(x) == mail.cell(b)]  # a list between two paragraphs is between them
    if order.index(b) == (0 if to is None else order.index(to) + 1 if to in order else 0) and (to is not head or first is head and all(x.whole[0] > b.whole[0] for x in beside)):
        mail.said.append(f"\"{emailedit.for_eyes(flat(mail.now(b)))}\" is there already.")
        return
    said = flat(mail.now(b))
    if any(said in flat(mail.now(x)) for x in mail.copies if mail.notes[x]):
        raise emailedit.NotShown(f"{OUTLOOK} has its own copy of that paragraph, in an order of its own", OUTLOOK)
    inner = mail.now(b)
    spot = (first.unit or first.whole)[1 if to is not None else 0]
    whole = b.unit or b.whole
    if any(e[3] is None and whole[0] <= e[0] < whole[1] for e in mail.edits):
        raise emailedit.NotShown(f"something new was put in \"{words}\", so it does not move with it", mail.place(b))
    mail.moved[b] = inner
    mail.put(b, "", "move", said, "")
    mail.edits.append((spot, spot, mail.markup[whole[0]:b.inner[0]] + inner + mail.markup[b.inner[1]:whole[1]], None))
    mail.anchors.append((mail.edits[-1], mail.place(b), "move", inner, (first, to is None)))
    mail.for_body.append(("move", said, flat(mail.now(first)), to is None))
    mail.said.append(f"\"{emailedit.for_eyes(said)}\" is {'below' if to is not None else 'above'} \"{emailedit.for_eyes(flat(mail.now(first)))}\" now.")


# ---------------------------------------------------------------- pictures
def picture(mail, there: dict, asked: dict) -> None:
    lines, head = mail.body() or mail.lines, mail.heading()
    to = one_place(mail, there, asked["below"])[0] if asked.get("below") else head or (lines[0] if lines else None)
    if to is None or to.tag not in ("p", "li") and to is not head:
        raise emailedit.NotThere("there is no paragraph to put the picture beside", emailedit.words_of(there), asked.get("below") or "")
    wide = "max-width: 160px" if asked.get("role") == "logo" else "width: 100%"
    tag = f'<img src="{_html.escape(asked["src"])}" alt="{_html.escape(asked.get("alt") or "")}" style="display: block; {wide}; height: auto" />'
    mail.after(to, tag, before=not asked.get("below"), by="picture")
    mail.said.append(f"The brand kit's {asked.get('role') or 'picture'} is {'below' if asked.get('below') else 'above'} \"{emailedit.for_eyes(flat(mail.now(to)))}\".")


def no_picture(mail, there: dict, what: str) -> None:
    """The one picture with this description, or this name of its file, goes; its place with it where nothing else is in it."""
    want = what.strip().casefold()
    every = []
    for b in mail.blocks:
        for m in re.finditer(r"<img\b[^>]*>", mail.now(b), re.I):
            said = {k.lower(): _html.unescape(v or w) for k, v, w in re.findall(r"""\b(src|alt)\s*=\s*(?:"([^"]*)"|'([^']*)')""", m[0], re.I)}
            every.append((b, m, said.get("src", ""), said.get("alt", "")))
    outside = [m for m in re.finditer(r"<img\b[^>]*>", mail.markup, re.I) if not any(b.inner[0] <= m.start() < b.inner[1] for b in mail.blocks)]
    names = lambda src, alt: {alt.casefold(), re.split(r"[?#]", src)[0].rpartition("/")[2].casefold(), re.split(r"[?#]", src)[0].rpartition("/")[2].rpartition(".")[0].casefold()} - {""}
    mine = [x for x in every if want in names(x[2], x[3])] or [x for x in every if any(want in n for n in names(x[2], x[3]))]
    if len({x[2] for x in mine}) != 1 or outside and not mine:
        have = "; ".join(dict.fromkeys(f"\"{alt or 'no description'}\" ({re.split(r'[?#]', src)[0].rpartition('/')[2]})" for _, _, src, alt in every)) or "none I can take out by itself"
        raise emailedit.NotThere(f"\"{what}\" is {'more than one picture' if mine else 'no picture'} of the email. Its pictures: {have}{'. ' + THE_BAR[1] if re.search(THE_BAR[0] + '|banner|header', what, re.I) else ''}", emailedit.words_of(there), what)
    for b in dict.fromkeys(x[0] for x in mine):
        now = mail.now(b)
        for _, m, src, alt in sorted((x for x in mine if x[0] is b), key=lambda x: -x[1].start()):
            left, right = now[:m.start()], now[m.end():]
            opened, shut = re.search(r"<a\b[^>]*>\s*$", left, re.I), re.match(r"\s*</a\s*>", right, re.I)
            if opened and shut:  # a link that held the picture alone
                mail.named |= set(emailedit.addresses_in(opened[0]))
                left, right = left[:opened.start()], right[shut.end():]
            now = left + right
            mail.named.add(src)
        mail.put(b, now, "no_picture", "", "")
    mail.said.append(f"The picture \"{mine[0][3] or what}\" is taken out.")


def apply(mail, there: dict, asks: dict) -> None:
    does = {"after": after, "below": below, "link": link, "bold": lambda m, t, w: weigh(m, t, w, True), "plain": lambda m, t, w: weigh(m, t, w, False), "picture": picture, "no_picture": no_picture, "move": move}
    for k, does_it in does.items():
        for one in asks.get(k) or []:
            try:
                does_it(mail, there, *(one if k in TWO else [one]))
            except (emailedit.NotThere, emailedit.NotShown) as no:  # what to type instead, and what not to try again
                no.option, no.of = OPTIONS[k][0], (k, one[0] if k in TWO else one if isinstance(one, str) else one["role"])
                raise
