"""The texts a respondent or an email recipient reads that Flow Tool Kit fills in by itself when a plan leaves them out.

What the package does with a new Form Template:

- Confirmation Page Message and Email Template Body (Confirmation), left blank, get the package's stock text (the flow
  Form Template Before Insert Set Defaults): an application's "now under review" message with bracketed placeholders, and
  a five-paragraph email that promises a follow-up.
- Review Page Subtitle, left out, gets its field default.

Nobody saw any of them on the design, so the build never leaves one in and never leaves one blank:

- the confirmation message is the plan's (form-design writes it and draws it); a plan without one stops the build;
- the review subtitle is the plan's, else writtenform.review_subtitle, which the canvas draws too;
- the email body is the plan's own, else the words of the confirmation email the canvas drew (emails.confirmation), else,
  on a form that sends none, the confirmation message. The package prints the body as stored, with no merge, so a
  sentence that reads a merge is left out and a name on its own ("Thank you, {{First_Name}}.") loses only the merge.
  When no sentence is left, the build stops and names the sentences, because a blank body is filled with the stock one.

Python 3 standard library only.
"""
from __future__ import annotations

import html
import re

MESSAGE, SUBTITLE, BODY = "Confirmation_Page_Message__c", "Review_Page_Subtitle__c", "Email_Template_Body_Confirmation__c"
KEYS = (MESSAGE, SUBTITLE, BODY)
# How each stock text begins (the package's field default and its before-insert flow)
STOCK = {MESSAGE: "Application Submitted! Thank you for submitting your application to", SUBTITLE: "Please review the information below.",
         BODY: "Thank you for submitting your information. We have received your form successfully."}
WRITE = ("Write it from the form and everything else you were given (the source, the website, the program, the organization), promising "
         "only what one of them confirms, draw it so the person sees it, then build")
# A merge in any spelling a plan may hold ({{X}}, {{{X}}}, {!X}): the stored email body resolves none of them
MERGE = re.compile(r"\{\{\{?[^{}]*\}?\}\}|\{![^{}]*\}")
FIRST_NAME = re.compile(r",?\s*\{\{\{?[^{}]*First_?Name[^{}]*\}?\}\}(?:\s*\{\{\{?[^{}]*Last_?Name[^{}]*\}?\}\})?(?=\s*[.,!?:]|\s*$)")
LABEL = re.compile(r"\{\{\s*\$Label\.[^{}]+\}\}")  # a Form Label: words, which the form shows
INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿­"))  # drawn as nothing
GREETING = re.compile(r"(?i)(dear|hi|hello)\W*$")


def given(plan: dict, key: str):
    """The plan's own value for a Form Template field, with or without the package's prefix."""
    template = plan.get("template") or {}
    return template[key] if template.get(key) is not None else template.get("FlowToolKit__" + key)


def plain(markup) -> str:
    """Rich text as one line of words: tags out, a space where a paragraph or line ended."""
    text = re.sub(r"(?is)<!--.*?-->|<(style|script)\b.*?</\1\s*>", "", str(markup or ""))
    text = re.sub(r"(?i)<br\s*/?>|</(p|li|h[1-6]|div|ul|ol)>", " ", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text)).translate(INVISIBLE).replace(" ", " ")
    return re.sub(r"\s+", " ", text).strip()


def is_stock(key: str, value) -> bool:
    return STOCK[key].lower() in plain(value).lower()


def paragraphs(markup) -> list[str]:
    """The paragraphs of one rich text (or plain) value, each as words."""
    parts = re.split(r"(?i)</(?:p|li|h[1-6]|div)>|<br\s*/?>|\n{2,}", str(markup or ""))
    return [p for p in (plain(part) for part in parts) if p]


def has_words(text: str) -> bool:
    return bool(re.search(r"\w", text))


def sentences(text: str) -> tuple[list[str], list[str]]:
    """(kept, left out) of one paragraph: a name on its own goes, any other sentence that reads a merge goes whole."""
    kept, out = [], []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        short = FIRST_NAME.sub("", sentence).strip()
        if MERGE.search(short) or (short != sentence and (not has_words(short) or GREETING.fullmatch(short))):
            out.append(sentence)
        elif has_words(short):
            kept.append(short)
    return kept, out


def without_merges(text: str) -> str:
    return " ".join(sentences(text)[0])


def _words(markup) -> list[str]:
    return [w for w in map(without_merges, paragraphs(markup)) if w]


def _sources(plan: dict) -> list[str]:
    """The paragraphs the email body is written from: the drawn email's, then the confirmation message's."""
    email = (plan.get("emails") or {}).get("confirmation") or {}
    return [p for item in [*(email.get("body") or []), given(plan, MESSAGE)] for p in paragraphs(item)]


def _body(plan: dict) -> str:
    """The email body as rich text, or "" when no sentence of the drawn email or of the confirmation message is left
    without a merge. A heading alone is not a body."""
    email = (plan.get("emails") or {}).get("confirmation") or {}
    heading, body = _words(email.get("heading")), [w for item in email.get("body") or [] for w in _words(item)]
    words = heading + body if body else _words(given(plan, MESSAGE))
    out = "".join(f"<p>{html.escape(w, quote=False)}</p>" for w in words)
    button = email.get("button") or {}
    label, url = without_merges(plain(button.get("label"))), str(button.get("url") or "")
    if out and label and url.startswith("https://") and not MERGE.search(url):
        out += f'<p><a href="{html.escape(url)}">{html.escape(label, quote=False)}</a></p>'
    return out


def fields(plan: dict) -> dict:
    """The email body the build writes for a plan that does not write its own. The message is the plan's, and the review
    subtitle comes with the template's switches (writtenform.template_settings)."""
    body = "" if plain(given(plan, BODY)) else _body(plan)
    return {BODY: body} if body else {}


def asks_email(plan: dict) -> bool:
    return any(f.get("control") == "FormattedInput" and f.get("variant") == "email" for page in plan.get("pages") or []
               for s in page.get("sections") or [] for f in s.get("fields") or [])


def only_merges(value) -> bool:
    """True when nothing but merges would show: blank whenever the answers they read are. A Form Label is words."""
    text = plain(value)
    return bool(text) and not LABEL.search(text) and not has_words(MERGE.sub("", text))


# A sentence that says an email is on its way by itself. "We will email you about the next step" is a person's own promise, and stays.
PROMISE = re.compile(r"(?i)confirmation e-?mail|e-?mail(?:ed)? (?:you )?(?:a |your )?(?:confirmation|copy|receipt)|\b(?:check|watch|look in)\b[^.!?]*\b(?:inbox|e-?mail(?! address))\b"
                     r"|\b(?:look|watch) (?:out )?for\b[^.!?]*\be-?mail\b|\be-?mail from us\b|\b(?:receive|get|sent|send)\b[^.!?]*\b(?:confirmation|copy|receipt)\b[^.!?]*\b(?:by |in an? )?e-?mail\b"
                     r"|\b(?:receive|get|sent you|send you)\b[^.!?]*\be-?mail\b[^.!?]*\b(?:confirm|copy|receipt|shortly|soon|minutes)"
                     r"|\b(?:confirmation|copy|receipt|summary|e-?mail)\b[^.!?]*\b(?:on (?:its|the) way\b|(?:arrives?|coming|comes?|follows?) (?:by|in|to) (?:your |an? )?(?:e-?mail|inbox)\b)")  # live (issue 821)
# What only looks like one: a sentence that says no email comes ("We will not send a confirmation email.", never "If you do not get one"),
# and one that sends the person to their email for something else ("Please check your email for the interview date.")
_NOT = r"(?:not|never|won't|don't|doesn't|isn't|aren't|can't|cannot|no longer)"
SAYS_NONE = re.compile(rf"(?i)^(?!.*\b(?:if|unless|until|when|in case)\b).*(?:\b{_NOT} (?:\w+ ){{0,2}}(?:send|sent|sending|e-?mail|e-?mailed|get|receive|expect)\b|\bno (?:confirmation |automatic |automated )*(?:e-?mail|copy|receipt|confirmation)\b)")
FOR_ELSE = re.compile(r"(?i)\b(?:check|watch|look in)\b[^.!?]*\b(?:inbox|e-?mail)\b for (?!(?:(?:a|an|the|your|our|its) )?(?:\w+ ){0,2}(?:confirm\w*|copy|receipt|e-?mail|message|link)\b)")
# Taking a promise out (issue 699). One rule: only what is a promise and nothing else goes, as a whole sentence or as a clause with its own subject. Every
# word of it has to be one of the words below, so whatever else a sentence says ("Keep your receipt and ...") is never lost: it stays whole and is named.
_BE = r"(?:will|would|can|could|should|must|may|might|is|are|was|were|has|have|had|do|does|did)\b"
CLAUSE = re.compile(rf"(?:;\s+|,\s+so\s+|,?\s+(?:and|but)\s+)(?=(?:we|you|they|it|someone)(?:'|’|\s+)[a-z]|if\s)"  # a pronoun is a subject by itself; a noun is one after a comma, before a verb
                    rf"|(?:;\s+|,\s+(?:and|but|so)\s+)(?=(?:our|your|the|an?)\s+(?:(?!(?:we|you|they|it|our|your|the|an?|that|which|who)\b)[\w'’-]+\s+){{1,4}}?{_BE})", re.I)
_ANSWERS = r"(?:answers|responses|submission|application|registration|request|form|sign-?up|order|donation|entry|information|details|survey|rsvp|enrollment)"
_NUMBER = r"(?:an?|the next|few|couple of|one|two|three|five|ten|fifteen|twenty|thirty|\d+(?:\s?(?:-|\u2013|to|or)\s?\d+)?)"
_PLAIN = [(re.compile(pattern, flags), to) for pattern, flags, to in (  # what may go with a promise, each said as a word the promise is made of
    (r"\bfrom (?:the |our )?(?!(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b|(?:January|February|March|April|May|June|July|August|September|October|November|December)\b)"
     r"[A-Z][\w&'’-]*(?: (?:(?:of|the|and|for|&) ){0,2}[A-Z][\w&'’-]*)*", 0, "soon"),
    (r"\bfrom (?:us|our (?:team|staff|office))\b", re.I, "soon"),
    (rf"\b(?:(?:with)?in |after )?(?:about )?(?:{_NUMBER} )+(?:business |working )?(?:moment|minute|hour|day)s?(?: or (?:two|so))?\b", re.I, "soon"),
    (rf"\b(copy|summary|record|receipt|confirmation|e-?mail|message) (?:of|for|about|with|(?:to )?confirm(?:s|ing)?|that confirms) (?:your|the|this) (?:\w+ )?{_ANSWERS}\b", re.I, r"\1"),
    (r"\b(?:at|to) the (?:e-?mail )?address (?:that )?you (?:gave|provided|entered|used|listed|shared)(?: us)?\b", re.I, "soon"),
    (r"\bfor your records\b", re.I, "soon"))]
_SOON = r"(?:please|then|also|soon|shortly|now|today|just|automatically)"
_BAG = rf"(?:an?|the|your|our|this|for|in|by|on|at|to|via|with|of|you|e-?mails?|inbox|mailbox|message|confirmation|automatic|automated|separate|copy|receipt|spam|junk|folder|too|{_SOON})"
_MAIL = r"\b(?:e-?mails?|inbox|mailbox|message|confirmation|copy|receipt|spam|junk)\b"
_SAID = re.compile(rf"""(?:{_SOON}\ )*(?:
      (?:you\ (?:can|should|may)\ |(?:don't|do\ not)\ forget\ to\ |(?:be|make)\ sure\ to\ )?(?:look(?:\ out)?|watch(?:\ out)?|check(?!\ \w+\ (?:copy|receipt|message))|expect|keep\ an\ eye(?:\ out)?(?:\ on)?)(?:\ {_BAG})+
    | you(?:'ll|\ will|\ should|\ can\ expect(?:\ to)?)?(?:\ {_SOON})*(?:\ (?:receive|get|be\ (?:sent|emailed|receiving|getting))|(?<=\ expect))(?:\ {_BAG})+
    | (?:we|our\ (?:team|office|system))(?:'ll|'ve|'re|\ will|\ have|\ are)?(?:\ {_SOON})*(?:\ be)?\ (?:sends?|sent|sending|e-?mail|e-?mailed|e-?mailing)(?:\ {_BAG})+
    | (?:an?|the|your|our)(?:\ {_BAG})+?\ (?:will|should|is|has)(?:\ {_SOON})*(?:\ (?:be|been|being))?\ (?:sent|emailed|arrive|follow|come|coming|on\ (?:its|the)\ way)(?:\ {_BAG})*)""", re.I | re.X)
_MORE = re.compile(rf"(?:an?|the|your|our|in|by|spam|junk|{_SOON})(?: {_BAG})*", re.I)  # "..., and your spam folder"
_DANGLES = re.compile(r"(?i)\b(?:from|for|with|of|to|at|in|by|on|via|your|our|the|an?|and|or|but|if|about|within)\W*$")
_HANGS = re.compile(r"(?i)\W*(?:if|when|once|after|before|unless|until|while|because|since|as|although|though|both|either|neither|not only|whether)\b[^,]*$")
# What is left may not speak of what went: "You will get a confirmation email. It has your ticket number."
_IT = r"(?:it|its|they|them|one|these|those|(?:the|this|that|your|our) (?:e-?mail(?! address)|message|link|copy|receipt|confirmation))"
SPEAKS_OF_IT = re.compile(rf"(?i)\W*(?:{_IT}|this|that)\b|.*\b{_IT}\b")
_NEXT_SPEAKS = re.compile(rf"(?i)\W*(?:it|its|they|these|those|(?:this|that) (?:e-?mail|message|link|copy|receipt|is|will|has|may|can|should))\b|\W*(?:if|when|once|until|unless)\b.*\b(?:it|one|them)\b"
                          r"|.*\b(?:the|this|that|your|our) (?:confirmation )?e-?mail\b(?! address)")
_SHORT = re.compile(r"(?i)(?:\b(?:dr|mr|mrs|ms|st|prof|rev|jr|sr|inc|ltd|co|no|vs|etc|approx|dept)|\b[a-z](?:\.[a-z])*|(?:^|\n)\W*(?:step )?\d+)\.$")
BLOCK = re.compile(r"(?i)</?(?:p|li|ul|ol|div|h[1-6]|br)\b")
CUT = "\x00"  # where something was taken out of a text, until what it leaves empty is gone too


def promises(sentence: str) -> bool:
    said = sentence.replace("\u2019", "'")
    return bool(PROMISE.search(said)) and not SAYS_NONE.search(said) and not (FOR_ELSE.search(said) and not re.search(r"(?i)confirmation e-?mail|\b(?:receive|get|sent?)\b", said))


def _units(markup: str) -> list[tuple[str, str]]:
    """[(a piece of the markup, the words it shows)]: a tag shows none, and the end of a paragraph or a line is a line's end."""
    out, last = [], "\n"
    for piece in re.findall(r"(?is)<!--.*?-->|<(?:style|script)\b.*?</(?:style|script)\s*>|<[^>]+>|&#?\w+;|.", markup):
        shown = ("\n" if BLOCK.match(piece) else "") if piece.startswith("<") and len(piece) > 1 else html.unescape(piece).translate(INVISIBLE).replace("\xa0", " ")
        if shown.isspace():
            shown = "\n" if BLOCK.match(piece) else " "
            shown = "" if last == "\n" or shown == last else shown
        last = shown or last
        out.append((piece, shown))
    return out


def _nothing_else(text: str) -> bool:
    """Whether a sentence or a clause is a promise of an email and says nothing else: every word is known, and each part of it is one."""
    said = " ".join(text.replace("’", "'").split())
    if not promises(said) or _DANGLES.search(said):
        return False
    for pattern, to in _PLAIN:
        said = pattern.sub(to, said)
    first, *more = re.split(r",? (?:and|or) |, ", re.sub(r"^((?:please|soon|shortly|then)), ", r"\1 ", said.rstrip(".!"), flags=re.I))
    return bool(_SAID.fullmatch(first)) and all(_SAID.fullmatch(x) or _MORE.fullmatch(x) and (re.search(_MAIL, x, re.I) or re.fullmatch(_SOON, x, re.I)) for x in more)


def _sentences(words: str) -> list[tuple[int, int, int]]:
    """[(where a sentence begins, where it ends, where the next begins)]. A dot after "Dr", "5 p.m" or a step's number ends none, nor does one before
    a small letter."""
    out, start = [], 0
    for gap in re.finditer(r"(?<=[.!?])\s+|\s*\n\s*", words):
        if "\n" not in gap[0] and (_SHORT.search(words[start:gap.start()]) or words[gap.end():gap.end() + 1].islower()):
            continue
        out.append((start, gap.start(), gap.end()))
        start = gap.end()
    return [*out, (start, len(words), len(words))]


def _cuts(sentence: str) -> tuple[list[tuple[int, int]], int | None] | None:
    """The parts of a sentence that go, and where what is left begins when its beginning went; None when it stays as it is. "Look for a confirmation
    email, and we will be in touch before the workshop." keeps its second half. The word that joined a kept clause to the ones before it stays with it."""
    end = len(sentence.rstrip(".!? "))
    joins = [m.span() for m in CLAUSE.finditer(sentence)]
    parts = list(zip([0, *(stop for _, stop in joins)], [*(start for start, _ in joins), end]))
    goes = [_nothing_else(sentence[slice(*part)]) for part in parts]
    if all(goes) or _nothing_else(sentence):
        return [(0, len(sentence))], None
    if not any(goes) or any(promises(sentence[slice(*part)]) and not gone for part, gone in zip(parts, goes)):
        return None
    first = goes.index(False)
    for n, (part, gone) in enumerate(zip(parts, goes)):
        text = sentence[slice(*part)]
        before, after = n and goes[n - 1], n + 1 < len(parts) and goes[n + 1]
        if not gone and (any(goes[:n]) and SPEAKS_OF_IT.match(text) or before and re.search(r"(?i)\bso\s+$", sentence[:part[0]]) or after and (_HANGS.match(text) or _DANGLES.search(text))):
            return None
    cuts = [(0, parts[first][0])] if first else []
    cuts += [(parts[n - 1][1], parts[n][1]) for n in range(first + 1, len(parts)) if goes[n]]
    return cuts, parts[first][0] if first else None


def cut(markup: str, theirs: str = "") -> tuple[str, list[str], list[str]]:
    """(the text without what promises an email, the sentences that changed, the ones that promise one and stay). Only those words go: every link,
    picture and style around them is as it was (issue 689). A sentence stays, whole, when it is the source's own (`theirs`), when a link would go with
    it, when it says anything else in the same clause, or when what is left would hang: half a line, a list's lead-in, a next sentence about "it"."""
    units = _units(markup)
    pieces, at = [piece for piece, _ in units], [n for n, (_, shown) in enumerate(units) for _ in shown]
    words = "".join(shown for _, shown in units)
    linked, inside = set(), False
    for n, piece in enumerate(pieces):
        inside = True if re.match(r"(?i)<a\s", piece) else False if re.match(r"(?i)</a\b", piece) else inside
        linked |= {n} if inside else set()
    dropped, stay = [], []
    spans, following = _sentences(words), None  # following: the next sentence that is still there, so the last one is settled first
    for n in reversed(range(len(spans))):
        begin, stop, start = spans[n]
        sentence, after, following = words[begin:stop], following, (begin, stop)
        if not promises(sentence) and not any(map(promises, CLAUSE.split(sentence))):  # "no letter comes, but you will get a confirmation email"
            continue
        cuts, first = _cuts(sentence) or ([], None)
        whole, before = cuts == [(0, len(sentence))], words[:begin].rstrip()
        gone = {at[begin + i] for a, b in cuts for i in range(a, b)}
        rest = words[slice(*after)] if after else ""
        half = "\n" in words[:begin][len(before):] and before[-1:] not in tuple(".!?:") and sentence[:1].islower() or words[stop:start].startswith("\n") and sentence[-1:] not in tuple(".!?") and (
            words[start:start + 1].islower())
        leads = whole and before.endswith(":") and not (after and re.search(r"(?i)<li\b", between := "".join(pieces[at[stop - 1]:at[after[0]]])) and not re.search(r"(?i)</[uo]l\b", between))
        if not cuts or theirs and " ".join(sentence.lower().split()) in theirs or gone & linked or half or leads or _NEXT_SPEAKS.match(rest):
            stay.insert(0, sentence)
            continue
        dropped.insert(0, sentence)
        if whole:  # the space that joined it to its neighbor goes with it
            following = after
            space = range(stop, start) if stop < start and "\n" not in words[stop:start] else range(len(words[:begin].rstrip(" ")), begin)
            gone |= {at[i] for i in space if words[i] == " "}
        if first is not None:
            pieces[at[begin + first]] = pieces[at[begin + first]].upper()
        for i in gone:
            pieces[i] = CUT if not pieces[i].startswith("<") or len(pieces[i]) == 1 or re.match(r"(?i)<br\b", pieces[i]) else pieces[i]
    left, before = "".join(pieces), None
    while left != before:
        before, left = left, re.sub(rf"(?is)<(\w+)\b[^>]*>(?:\s|&nbsp;|{CUT})*{CUT}(?:\s|&nbsp;|{CUT})*</\1\s*>", CUT, left)
    # The line a sentence had to itself goes with it, and leaves no empty one
    left = re.sub(rf"(?i)<br\s*/?>[\s{CUT}]*{CUT}[\s{CUT}]*(?=<br\b)", "", re.sub(rf"(?i)(<(?:p|li|div)\b[^>]*>)[\s{CUT}]*{CUT}[\s{CUT}]*<br\s*/?>", r"\1", left))
    return left.replace(CUT, ""), dropped, stay


def without_promise(text: str) -> tuple[str, list[str]]:
    """(the words without what promises an email, the sentences changed), for a text with no markup."""
    left, changed, _ = cut(html.escape(text.strip(), quote=False))
    return html.unescape(left), changed


def settle_promise(plan: dict, sends: bool, source: str = "") -> list[str]:
    """The confirmation page never promises an email nobody sends (issue 674: a chat build leaves the emails off, and its page said
    "Look for a confirmation email from us"). What the draft wrote is taken out of the plan's message; the source form's own words
    stay (`source`: everything the source says), and so do a sentence that says anything else beside it (see `cut`) and a message with
    nothing else in it. Every one is a line for the build question. [] when the emails are on or nothing is promised."""
    message = given(plan, MESSAGE)
    if sends or not message:
        return []
    left, dropped, stay = cut(str(message), " ".join(plain(source).lower().split()))
    if dropped and has_words(plain(left)):
        template = plan["template"]
        template[MESSAGE if template.get(MESSAGE) is not None else "FlowToolKit__" + MESSAGE] = left
    else:
        stay, dropped = stay + dropped, []
    return ([f"The confirmation page no longer says {_quoted(dropped)}: this build sends no email, so the page does not promise one."] if dropped else []) + (
        [f"The confirmation page says {_quoted(stay)}, and this build sends no email. Turn the confirmation email on before you share the form, or give me other words for the page."] if stay else [])


def _quoted(found: list[str]) -> str:
    return "; ".join(f'"{x}"' for x in dict.fromkeys(found))


def problems(plan: dict) -> list[str]:
    """Why the build stops: a text the package would fill in with its own, or one that is blank or is the stock text."""
    out = []
    values = {key: given(plan, key) for key in KEYS}
    email = (plan.get("emails") or {}).get("confirmation") or {}
    if not plain(values[MESSAGE]):
        out.append(f"template.{MESSAGE} is missing, so the form would show Flow Tool Kit's stock text (an application \"now under "
                   f"review\", with bracketed placeholders). {WRITE}")
    if asks_email(plan) and not email and not plain(values[BODY]) and not str(plan.get("no_email_reason") or "").strip():
        out.append("emails.confirmation is missing on a form that asks for an email, and the stock confirmation email would be the "
                   f"one it sends. {WRITE} (or no_email_reason, when the person said the form sends none)")
    for key in (SUBTITLE, BODY):
        if values[key] is not None and not plain(values[key]):
            out.append(f"template.{key} is blank. Write it, or take the key out and the build writes it")
    out += [f"template.{key} shows only merges ({plain(values[key])}), so it is blank whenever the answers are. {WRITE}"
            for key in (MESSAGE, SUBTITLE) if only_merges(values[key])]
    out += [f"template.{key} is Flow Tool Kit's stock text. {WRITE}" for key in KEYS if is_stock(key, values[key])]
    if email:
        if not plain(email.get("subject")) or only_merges(email.get("subject")):
            out.append(f"emails.confirmation.subject is {'only merges' if plain(email.get('subject')) else 'blank'}. {WRITE}")
        if not any(plain(x) for x in email.get("body") or []):
            out.append(f"emails.confirmation.body is blank. {WRITE}")
        if any(is_stock(BODY, x) for x in [email.get("heading"), *(email.get("body") or [])]):
            out.append(f"emails.confirmation is Flow Tool Kit's stock text. {WRITE}")
    if plain(values[BODY]):
        typed = [x for p in paragraphs(values[BODY]) for x in re.split(r"(?<=[.!?])\s+", p) if MERGE.search(x)]
        if typed:
            out.append(f"template.{BODY} reads a merge, and the package prints this text as typed, braces and all: {_quoted(typed)}. Ask the "
                       "person for these sentences without the merge")
    elif plain(values[MESSAGE]) and not _body(plan):
        lost = [x for p in _sources(plan) for x in sentences(p)[1]]
        out.append("the confirmation email body would be blank, and Flow Tool Kit would fill it with its stock text: the package prints the "
                   f"body as typed, and no sentence is left once the ones that read a merge are out: {_quoted(lost) or 'no words'}. Ask the "
                   f"person for a text with no merge, put it in template.{BODY} (or add a sentence with no merge to the confirmation email "
                   "or message), draw it so they see it, then build")
    return out
