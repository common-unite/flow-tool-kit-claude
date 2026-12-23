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
                     r"|\b(?:receive|get|sent you|send you)\b[^.!?]*\be-?mail\b[^.!?]*\b(?:confirm|copy|receipt|shortly|soon|minutes)")
STANDS = re.compile(r"(?i)(?:we|you|our|your|the|it|they|if|someone|a|please)\b")
# What only looks like one: a sentence that says no email comes ("We will not send a confirmation email.", never "If you do not get one"),
# and one that sends the person to their email for something else ("Please check your email for the interview date.")
_NOT = r"(?:not|never|won't|don't|doesn't|isn't|aren't|can't|cannot|no longer)"
SAYS_NONE = re.compile(rf"(?i)^(?!.*\b(?:if|unless|until|when|in case)\b).*(?:\b{_NOT} (?:\w+ ){{0,2}}(?:send|sent|sending|e-?mail|e-?mailed|get|receive|expect)\b|\bno (?:confirmation |automatic |automated )*(?:e-?mail|copy|receipt|confirmation)\b)")
FOR_ELSE = re.compile(r"(?i)\b(?:check|watch|look in)\b[^.!?]*\b(?:inbox|e-?mail)\b for (?!(?:(?:a|an|the|your|our|its) )?(?:\w+ ){0,2}(?:confirm\w*|copy|receipt|e-?mail|message|link)\b)")
CLAUSE = re.compile(r",?\s+(?:and|but|so)\s+(?=(?:we|you|our|your|the|it|they|if|someone)\b)", re.I)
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


def _cuts(sentence: str) -> tuple[list[tuple[int, int]], int | None]:
    """The parts of a sentence that promise an email, and where what is left of it begins when its beginning goes. "Look for a confirmation
    email, and we will be in touch before the workshop." keeps its second half, which stands on its own."""
    joins = [m.span() for m in CLAUSE.finditer(sentence)]
    parts = list(zip([0, *(end for _, end in joins)], [*(start for start, _ in joins), len(sentence)]))
    kept = [part for part in parts if not promises(sentence[slice(*part)])]
    if kept == parts or not kept or not STANDS.match(sentence[kept[0][0]:]):
        return [(0, len(sentence))], None
    end = len(sentence.rstrip(".!?"))
    cuts = [(0, kept[0][0])] if kept[0][0] else []
    cuts += [(one[1], other[0]) for one, other in zip(kept, kept[1:]) if parts.index(other) > parts.index(one) + 1]
    cuts = [(a, b) if a == 0 else (a, b - len(re.match(r",?\s+(?:and|but|so)\s+$|", sentence[a:b][-6:])[0])) for a, b in cuts]
    return cuts + ([(kept[-1][1], end)] if kept[-1][1] < end else []), kept[0][0] or None


def cut(markup: str, theirs: str = "") -> tuple[str, list[str], list[str]]:
    """(the text without the sentences that promise an email, those sentences, the ones that stay). Only those words go: every link, picture
    and style around them is as it was (issue 689). One stays when it is the source's own (`theirs`), or when a link would go with it."""
    units = _units(markup)
    pieces, at = [piece for piece, _ in units], [n for n, (_, shown) in enumerate(units) for _ in shown]
    words = "".join(shown for _, shown in units)
    linked, inside = set(), False
    for n, piece in enumerate(pieces):
        inside = True if re.match(r"(?i)<a\s", piece) else False if re.match(r"(?i)</a\b", piece) else inside
        linked |= {n} if inside else set()
    dropped, stay, start = [], [], 0
    for gap in [*re.finditer(r"(?<=[.!?])\s+|\s*\n\s*", words), None]:
        begin, stop, start = start, gap.start() if gap else len(words), gap.end() if gap else len(words)
        sentence = words[begin:stop]
        if not promises(sentence) and not any(map(promises, CLAUSE.split(sentence))):  # "no letter comes, but you will get a confirmation email"
            continue
        cuts, first = _cuts(sentence)
        gone = {at[begin + i] for a, b in cuts for i in range(a, b)}
        if theirs and " ".join(sentence.lower().split()) in theirs or gone & linked:
            stay.append(sentence)
            continue
        dropped.append(sentence)
        if cuts == [(0, len(sentence))]:  # the space that joined it to its neighbor goes with it
            space = range(stop, start) if gap and "\n" not in gap[0] else range(len(words[:begin].rstrip(" ")), begin)
            gone |= {at[i] for i in space if words[i] == " "}
        if first is not None:
            pieces[at[begin + first]] = pieces[at[begin + first]].upper()
        for n in gone:
            pieces[n] = CUT if not pieces[n].startswith("<") or len(pieces[n]) == 1 or re.match(r"(?i)<br\b", pieces[n]) else pieces[n]
    left, before = "".join(pieces), None
    while left != before:
        before, left = left, re.sub(rf"(?is)<(\w+)\b[^>]*>[\s{CUT}]*{CUT}[\s{CUT}]*</\1\s*>", CUT, left)
    return left.replace(CUT, ""), dropped, stay


def without_promise(text: str) -> tuple[str, list[str]]:
    """(the words without what promises an email, the sentences changed), for a text with no markup."""
    left, changed, _ = cut(html.escape(text.strip(), quote=False))
    return html.unescape(left), changed


def settle_promise(plan: dict, sends: bool, source: str = "") -> list[str]:
    """The confirmation page never promises an email nobody sends (issue 674: a chat build leaves the emails off, and its page said
    "Look for a confirmation email from us"). What the draft wrote is taken out of the plan's message; the source form's own words
    stay (`source`: everything the source says), and so do a sentence that holds a link and a message with nothing else in it. Every
    one is a line for the build question. [] when the emails are on or nothing is promised."""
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
