"""The emails' plan, written from a few short answers and what is held already (issue 724).

In a chat round the saved brand kit was opened and typed again without its logo, and the emails' plan was written by hand from a form that
already had its words. So chatemail.py takes the answers alone (which emails, which question's choices, who gets the staff alert), and this
module puts the rest together:

    the look            the brand kit's file as it is (--brand), or the design's own style: no value of it is copied here
    the questions       the form's saved design (plan.json), or its sections as the org has them, or "Field__c=question=choice;choice"
    the words           the emails the design drew, else the form's own confirmation words, from the design or the Form Template

    wanted(texts, design, sections)     the questions meant, each {"field", "label", "options", "required"}, and the texts nothing answers to
    compose(...)                        the plan emailbuild.py builds, with its emails

Nothing here reads an org or writes a file, and nothing it is given is followed as an instruction. Python 3 standard library only.
"""
from __future__ import annotations

import html as _html
import json
import re

import addresses
import apiname
from formquestions import CONTACT_ASKS, CONTACT_COMPONENT, EMAIL, FIELD, FIRST, LAST, N, PHONE, bare, questions
from letterhead import MERGE, merges  # what a merge is: the renderer's own rule

SAMPLES = {FIRST: "Jordan", LAST: "Rivera", EMAIL: "jordan@example.org", PHONE: "555-0142"}
RESUME = "{{" + N + "Internal_Resume_Link__c}}"
WORDS = ("Email_Template_Body_Confirmation__c", "Confirmation_Page_Message__c")  # the form's own words after a submission, the email's first
ASIDE = re.compile(r"\s*\((?:please\s+)?(?:check|select|choose|pick|mark|tick)\b[^)]*\)", re.I)  # "(check all that apply)" is for the form, not the email


def of_design(design: dict | None, held: dict | None = None) -> list[dict]:
    """The questions whose answers are on the Form Submission, in the design's own order, each section's."""
    return questions(design, held=held)[0]


def of_sections(rows: list[dict], held: dict | None = None) -> list[dict]:
    """The same, from the form's sections as the org keeps them."""
    return questions(sections=rows, held=held)[0]


def plain(text) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text or "").lower()))


FOR = re.compile(r"(confirmation|staff|saved|resume):\s*(?=\S)")


def for_email(text) -> tuple[str | None, str]:
    """(the one email an answer is for, the answer): "staff:Bed size" is the staff notice's alone, "Bed size" is every email's."""
    m = FOR.match(str(text).strip())
    return (m[1], str(text).strip()[m.end():]) if m else (None, str(text))


# An address is a whole word (addresses.py), taken only from the instruction it belongs to: a verb that leads to it in its own sentence ("contact us at ...", "Email ..."), or a
# sentence on questions that it ends or that stands right before it ("For questions: ...", "Questions? ...").
ABOUT = r"\b(?:questions|question(?! \d)|preguntas?|dudas?)\b"
VERB = r"\b(?:contact|e-?mail|write(?: to)?|reach|ask|escr[ií]b\w+(?: a)?)\b"
LEADS = re.compile(rf"(?<!your )(?<!their )(?<!we )(?<!we'll )(?<!we\u2019ll )(?<!will ){VERB}(?:\s+(?:us|me))?(?:(?:\s+(?!(?:you|your|yours|yourself|it|this|a copy)\b)[\w'\u2019,-]+){{1,7}}\s*(?:\bat\b|[(:])|\s+at)?\s*:?\s*$", re.I)
ENDS = re.compile(rf"{ABOUT}(?:[^.?!]*\b(?:at|to|with|is|are|contact)\b)?\s*[:,(]?\s*$", re.I)
LABEL = re.compile(r"\s*e-?mail\s*:\s*", re.I)  # "Email: ..." alone may be anybody's
ELSEWHERE = re.compile(r"\b(?:cop(?:y|ies)|b?cc|archiv\w*|forward\w*|receipts?|submissions?|responses?|answers?)\b", re.I)
NOT_REAL = re.compile(r"\b(?:for example|for instance|examples?|sample|such as|e\.g|like|ejemplo)\b", re.I)
NOT_WORDS = re.compile(r"sample|default|placeholder|example|option|value", re.I)  # what a person might type, not what the form says


def contacts_in(text) -> list[str]:
    """The addresses a rich text gives to write to, never one that only stands in it (a sample answer, where a copy goes). A word that is no whole address is given as it is: what
    is there is then not certain, and nobody is proposed (write_to)."""
    out = []
    for words in paragraphs(addresses.unmarked(text), True):
        there = addresses.found(words)
        for n, (address, start, _) in enumerate(there):
            before = words[:start]
            for _, a, b in reversed(there[:n]):
                before = before[:a] + "\0" + before[b:]
            before = re.sub(r"\0(?:\s*(?:,|/|&|\b(?:or|and|o|y)\b))*", "", before)  # "a@... or b@...": both are given
            *earlier, own = re.split(r"(?<=[.?!])\s+", before)
            asked = bool(earlier and re.search(ABOUT + r"[^.?!]*[.?!]$", earlier[-1], re.I))
            if NOT_REAL.search(own) or ELSEWHERE.search(own) or address.casefold().startswith(("noreply", "no-reply", "donotreply")):
                continue
            if ENDS.search(own) or LEADS.search(own) and (asked or not LABEL.fullmatch(own)) or asked and not own.strip():
                out.append(address)
    return out


def write_to(design: dict | None, form: dict) -> str | None:
    """The address the form itself gives for questions: in its own words after a submission, else its contact, else in the words of its design.
    One that stands anywhere else is nobody's to propose, and of two nobody knows which."""
    template = (design or {}).get("template") or {}

    def look(node) -> list[str]:
        if isinstance(node, dict):
            return [x for k, v in node.items() if not NOT_WORDS.search(str(k)) for x in look(v)]
        return [x for v in node for x in look(v)] if isinstance(node, list) else contacts_in(node) if isinstance(node, str) else []
    for given in (*(contacts_in(template.get(k) or form.get(N + k)) for k in WORDS), [w for w, _, _ in addresses.found(((design or {}).get("intake") or {}).get("contact"))],
                  look({k: v for k, v in (design or {}).items() if k != "emails"})):
        if every := {x.casefold(): x for x in given}:
            return next(iter(every.values())) if len(every) == 1 and addresses.valid(next(iter(every.values()))) else None
    return None


def wanted(texts, known: list[dict]) -> tuple[list[dict], list[str]]:
    """(the questions these texts mean, the texts that mean none or more than one). "Field__c=question=choice;choice" is a question by itself:
    what a chat that looked at the form writes down, and nothing else of it."""
    out, lost = [], []
    for text in texts or []:
        field, *rest = [x.strip() for x in str(text).split("=", 2)]
        mine = [q for q in known if bare(q["field"]).casefold() == bare(field).casefold()]
        if FIELD.fullmatch(field):
            q = mine[0] if mine else {"field": field, "label": "", "options": [], "required": False, "new": True, "several": False}  # as the org spells it
            options = [x.strip() for x in rest[1].split(";") if x.strip()] if len(rest) > 1 else []
            out.append({**q, "label": rest[0] if rest and rest[0] else q["label"], "options": options or q["options"]})
            continue
        found = meant(plain(text), known)
        out += found
        lost += [] if found else [str(text)]
    return out, lost


SMALL = set("a an and answer answers are at choice choices do does for in is it like of on one or please question s selected the their them they to want wanted wants what which with would you your".split())
QUALIFIERS = {"first", "given", "last", "family", "surname", "middle", "maiden", "preferred", "nick", "nickname", "home", "mobile", "cell", "work", "business", "mailing", "billing", "other", "alternate"}
WHOLE_NAME = {"name", "names", "full name", "first and last name", "first and last names"}
THEIRS = re.compile(r"(?:the )?(?:their|person s|persons|person|applicant s|applicants|applicant) (.+)|(.+?) of the (?:person|applicant)")
OWN = {**dict.fromkeys(WHOLE_NAME, (FIRST, LAST)), **dict.fromkeys(("first name", "given name"), (FIRST,)), **dict.fromkeys(("last name", "family name", "surname"), (LAST,)),
       **dict.fromkeys(("email", "email address"), (EMAIL,)), **dict.fromkeys(("phone", "phone number"), (PHONE,))}
NAME_OF = re.compile(r"(?:the )?(.+?)(?: s)? (?:full |first and last )?names?|(?:the )?(?:full |first and last )?names? of (?:the )?(.+)")


def content(text) -> set:
    """The words of it that say what it is about, one and several alike."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in plain(text).split() if w not in SMALL}


def with_section(q: dict) -> str:
    return f"{q.get('section') or q.get('of') or ''} {q['label']}"


def who_said(texts, known: list[dict]) -> tuple[list[dict], list[str]]:
    """The same for whose name an email greets by. Words that are the whole of one question's label, as the question of the chat offers it ("Greet them by First name"), mean that one, however many
    others have those words in theirs (issue 784: the offer, said back, named two questions, and it was passed over in silence)."""
    out, lost = [], []
    for text in texts or []:
        found, none = wanted([text], known)
        whole = [q for q in known if plain(label_of(q)) == plain(text)] if none else []
        out += found or alone(whole)
        lost += none if not alone(whole) else []
    return out, lost


def alone(found: list[dict]) -> list[dict]:
    return found[:1] if len({q["field"] for q in found}) == 1 else []


def meant(said: str, known: list[dict]) -> list[dict]:
    """Exactly the question these words name, with every word that tells it from another ("first", "mobile"): one, or the parts of one whole name or one whole address. None where they fit no
    question or more than one: it is asked then, and never made wider (issue 732: "the helper's first name" gave the last name too). The rules are one table: merge-fields.md, What a phrase names."""
    said = said.removeprefix("the ") if said != "the" else said
    if whole := whole_address(said, known):
        return whole[0]
    if said in OWN or not said:
        exact = [q for q in known if plain(q["label"]) == said]
        first = alone(exact) if exact else own_answers(said, known) if one_person(said, known) else []
        if first or exact:
            return first
    for same in (lambda q: plain(with_section(q)) == said, lambda q: plain(q["label"]) == said, lambda q: plain(ASIDE.sub("", q["label"])) == said,
                 lambda q: content(with_section(q)) == content(said) != set()):
        if found := [q for q in known if same(q)]:
            return alone(found)
    if theirs := THEIRS.fullmatch(said):
        if own := own_answers(theirs[1] or theirs[2], known):
            return own
    if name := a_persons_name(said, known):
        return name
    if part := address_parts(said, known):
        return part
    if is_whole(address_part(said, True)):
        return []  # an address this form does not have, or not for certain
    asked = content(said)
    for has in (lambda q: f" {said} " in f" {plain(q['label'])} ", lambda q: asked <= content(q["label"]), lambda q: asked <= content(with_section(q)) and asked & content(q["label"])):
        if found := [q for q in known if asked and has(q)]:
            return alone(found)
    return []


# ---------------------------------------------------------------- an address: several questions that are one answer
STREET, SECOND, UNIT, CITY, REGION, COUNTY, POSTAL, COUNTRY = "street", "second line", "unit", "city", "state", "county", "postal code", "country"
A_CODE, A_UNIT = "code?", "unit?"  # of an address only where they stand right in one: a program has a code, and an organization has units
PART = [(re.compile(rf"(?:{p})$"), kind) for p, kind in (
    (r"(?:street )?(?:address )?line (?:2|two)|(?:street )?address (?:2|two)|street (?:2|two)", SECOND), (r"(?:street )?(?:address )?line(?: 1| one)?|(?:street )?address(?:es)?(?: 1| one)?|street(?: 1| one| name)?", STREET), (r"(?:street|house|building) (?:number|no)", "number"),
    (r"zip(?: postal)?(?: code)?|postal(?: zip)?(?: code)?|post ?code", POSTAL), (r"city|town", CITY), (r"suburb", "suburb"), (r"state(?: province)?|province", REGION), (r"county", COUNTY), (r"country", COUNTRY),
    (r"(?:apartment|apt|suite)(?: number| no)?", UNIT), (r"unit(?: number| no)?", A_UNIT), (r"code", A_CODE))]
DECLARED = {"Address": STREET, "Street": STREET, "City": CITY, "State": REGION, "PostalCode": POSTAL, "Country": COUNTRY}  # what the package's own Address component calls them
NO_PLACE = {"email", "e", "mail", "web", "website", "ip", "url", "proof", "same", "confirm", "verify", "phone", "number"}
ASKS_WHETHER = re.compile(r"(?:do|does|did|is|are|was|were|will|would|can|could|have|has|had|how|why|when|which)\b")


def address_part(text, whole_phrase: bool = False) -> tuple[frozenset, frozenset, str] | None:
    """(the parts of an address these words are, the words that say which address, the words for the parts): "Mailing city" is (city, mailing). None for anything else: a question that
    only has such a word in it ("City of birth", "Is this your address?") is no part of an address."""
    text = plain(re.sub(r"\([^()]*\)", " ", str(text)))  # "Address (no PO box)"
    if of := re.fullmatch(r"((?:full |whole |street )?address(?:es)?) (?:of|for) (.+)", text):
        text = f"{of[2]} {of[1]}"
    if not whole_phrase and ASKS_WHETHER.match(text):
        return None
    left, kinds, core = " ".join(w for w in text.split() if w not in SMALL | {"s", "full", "whole", "complete"}), [], []
    while hit := next(((m, kind) for p, kind in PART if (m := p.search(left)) and (not m.start() or left[m.start() - 1] == " ")), None):
        left, kinds, core = left[:hit[0].start()].strip(), [hit[1], *kinds], [hit[0][0], *core]
    which = frozenset(content(left))
    if not kinds or which & NO_PLACE or len(which) > 2 and not whole_phrase or len(kinds) > 1 and {A_CODE, A_UNIT} & set(kinds):
        return None  # "Country code" is a telephone's
    return frozenset(kinds), which, " ".join(core)


def is_whole(part) -> bool:
    return bool(part) and part[2] in ("address", "addresses")


def addresses_of(known: list[dict]) -> list[dict]:
    """The addresses a form asks for: {"section", "which": the words that say which, "parts": [(kinds, question)], "sure"}. A group is an address by evidence alone: a street or address line, a
    part the package's Address component declares, or a city and a postal code together."""
    out, by_section = [], {}
    for n, q in enumerate(known):
        if q.get("place") == "Address" and any(x.get("place") in DECLARED and x.get("section") == q.get("section") for x in known):
            continue  # the row that draws the address: its parts are the answers
        its = (frozenset([DECLARED[q["place"]]]), (address_part(q["label"]) or (0, frozenset()))[1], "") if q.get("place") in DECLARED else None if q.get("no_words") else address_part(q["label"])
        if its:
            by_section.setdefault(str(q.get("section") or q.get("of") or ""), []).append((n, q, its[0], its[1]))
    for section, parts in by_section.items():
        doubtful = [p for p in parts if p[2] & {A_CODE, A_UNIT}]
        groups: dict = {}
        for p in parts:
            if p not in doubtful:
                groups.setdefault(p[3], []).append(p)

        def kinds(ps) -> list:
            return [k for p in ps for k in p[2]]
        unsure = set()
        if (plain_ones := groups.get(frozenset())) and STREET not in kinds(plain_ones):  # "Mailing street, City, State": the rest of the one address that is named
            hosts = [w for w, ps in groups.items() if w and STREET in kinds(ps)]
            if len(hosts) == 1 and not set(kinds(groups[hosts[0]])) & set(kinds(plain_ones)):
                groups[hosts[0]] = sorted([*groups[hosts[0]], *groups.pop(frozenset())], key=lambda p: p[0])
            else:
                unsure |= {w for w in hosts if not {CITY, POSTAL} & set(kinds(groups[w]))}
        for which, ps in groups.items():
            have = kinds(ps)
            if not (STREET in have or {CITY, POSTAL} <= set(have) or any(p[1].get("place") for p in ps)):
                continue
            sure = which not in unsure and len(have) == len(set(have))
            for d in doubtful:
                before = next((p for p in ps if p[0] == d[0] - 1), None)
                beside = before or next((p for p in ps if p[0] == d[0] + 1), None)
                if d[3] and d[3] != which or not beside or A_CODE in d[2] and POSTAL in have or A_UNIT in d[2] and UNIT in have:
                    continue
                if before and before[2] & ({STREET, SECOND} if A_UNIT in d[2] else {CITY, REGION}):
                    ps = sorted([*ps, d], key=lambda p: p[0])
                else:
                    sure = False  # it stands beside the address, and nothing says whether it is of it
            out.append({"section": section, "which": which, "parts": [(p[2], p[1]) for p in ps], "sure": sure})
    return out


def named_by(which: frozenset, known: list[dict]) -> list[dict]:
    """The addresses these words may mean: "mailing" is the one its labels or its section call so."""
    fit = [a for a in addresses_of(known) if which <= content(a["section"]) | a["which"]]
    nearer = [a for a in fit if not a["which"] or a["which"] & which]
    return nearer if which and nearer else fit


def whole_address(said: str, known: list[dict]) -> list[list[dict]] | None:
    """[every part of the one address these words name], [[]] where they fit several or one that is not certain; None where they are no whole address or fit none of the form's."""
    if not is_whole(its := address_part(said, True)) or not (fit := named_by(its[1], known)):
        return None
    if len(fit) > 1:  # of several, the one a question calls exactly that
        fit = [a for a in fit if any(said in (plain(q["label"]), plain(with_section(q))) for _, q in a["parts"])]
    return [[q for _, q in fit[0]["parts"]] if len(fit) == 1 and fit[0]["sure"] else []]


def address_parts(said: str, known: list[dict]) -> list[dict]:
    """"The street address", "the mailing city and zip": those parts and no other, each of one address."""
    its = address_part(said, True)
    if not its or is_whole(its) or its[0] & {A_CODE, A_UNIT}:
        return []
    out = []
    for kind in its[0]:
        mine = [q for a in named_by(its[1], known) for ks, q in a["parts"] if kind in ks]
        if len(mine) != 1:
            return []
        out += mine
    return [q for q in known if any(q is x for x in out)]


def own_answers(what: str, known: list[dict]) -> list[dict]:
    """The answers of whoever fills the form in, each by its own field."""
    return [q for f in OWN.get(what, ()) for q in alone([q for q in known if bare(q["field"]) == f])]


def one_person(what: str, known: list[dict]) -> bool:
    """Whether nobody else on the form has such an answer."""
    fields, kind = OWN.get(what, ()), {FIRST: "name", LAST: "name", EMAIL: "email", PHONE: "phone"}
    kinds = {kind[f] for f in fields}
    mine = {f for f in kind if kind[f] in kinds}
    return not any(kinds & content(q["label"]) and bare(q["field"]) not in mine and (kinds != {"name"} or {"first", "last", "full"} & content(q["label"]) or plain(q["label"]) == "name") for q in known)


def a_persons_name(said: str, known: list[dict]) -> list[dict]:
    """"The helper's name", with nothing that says which part: the first and the last name of that one person of the form."""
    m = NAME_OF.fullmatch(said)
    who = content(m[1] or m[2]) if m else set()
    if not who:
        return []
    mine = [q for q in known if who <= content(with_section(q)) and "name" in content(q["label"]) and content(q["label"]) - QUALIFIERS - {"name"} <= who]  # never "First name of your dog"
    first, last = ([q for q in mine if content(q["label"]) & QUALIFIERS and content(q["label"]) & QUALIFIERS <= part] for part in ({"first", "given"}, {"last", "family", "surname"}))
    return [*alone(first), *alone(last)] if alone(first) and alone(last) else []


def spellings(q: dict) -> list[str]:
    """How the org may have this field: as written ("new": a field of the org's own, or a name read from the org), else the package's own, which a design often names without its prefix."""
    return [q["field"]] if q["field"].startswith(N) or q.get("new") else [q["field"], N + q["field"]]


def stored(q: dict, have) -> str:
    return next((n for n in spellings(q) if n in have), q["field"])


def paragraphs(markup, as_it_is: bool = False) -> list[str]:
    """The words of a rich text, a paragraph each; `as_it_is`: with its dashes, for whoever looks for a whole word in them."""
    parts = re.split(r"</p>|<br\s*/?>\s*<br\s*/?>|</li>|</h\d>|</div>", str(markup or ""), flags=re.I)
    out = [re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in parts]
    return [x if as_it_is else re.sub(r"\s*\u2014\s*", ", ", x) for x in out if x]


def asked_in_words(q: dict) -> str:
    """The question as an email says it before its answer: "Where do you garden?" or "Location of garden:"."""
    label = ASIDE.sub("", q["label"]).strip().rstrip(":").strip()
    if label and q.get("of"):  # "Emergency contact: first name"
        label = f"{q['of']}: {label if label.endswith('?') or label[1:2].isupper() else label[:1].lower() + label[1:]}"
    label = label or dict(CONTACT_ASKS).get(bare(q["field"])) or re.sub(r"_+", " ", bare(q["field"]).removesuffix("__c"))
    return label if label.endswith("?") else label + ":"


def label_of(q: dict) -> str:
    return asked_in_words(q).rstrip(":")


def address_in(text) -> str | None:
    """The address in what they said to write to: "The front desk at desk@example.org" gives the footer its link, and who gets a notice. None where it is not one whole address
    for certain; chatemail.py says so before anything is built."""
    return addresses.one_in(text)[0]


def mid_sentence(who: str, before: str = "Write to") -> str:
    """What they said to write to, as it stands inside a sentence: "Contact the front desk at ...", not "Contact The front desk at ..."."""
    who = str(who).strip().rstrip(".")
    return who[:1].lower() + who[1:] if before.strip() and not re.search(r"[.?!:]\s*$", before) and re.match(r"(?:The|Our|A|An|Your)\s", who) else who


def of_a_person(q: dict, use: str) -> str:
    """Whose answer a contact line is, said where the email says it of another person's lines: its section's title, or for staff who sent the form in."""
    title = str(q.get("section") or "")
    return "Submitted by" if use == "staff" and (not title or re.search(r"\b(?:you|your|yourself|me|my)\b", title, re.I)) else title


AN_ANSWER = re.compile(r"[^{}]*[:?]\s*\{\{[^{}]+\}\}(?:\s*\{\{[^{}]+\}\})*\s*")


def with_words(email: dict, given: dict, contact_in) -> dict:
    """The email in the words they gave: its subject and heading, its paragraphs with each answer it showed still there, the first lines of a staff notice, and each line they asked for,
    after its answers and before a staff notice's line that says where to see them all."""
    email = {**email, **{k: given[k] for k in ("subject", "heading", "body", "button") if k in given}}
    body = [email["body"]] if isinstance(email.get("body"), str) else [str(x) for x in email.get("body") or []]
    if given.get("paragraphs"):
        said = {bare(m) for x in given["paragraphs"] for m in merges(x)}
        lines = [(gone[0], x) for x in body if AN_ANSWER.fullmatch(re.sub(r"<[^>]+>", " ", x)) and (gone := [m for m in merges(x) if bare(m) not in said])]
        body = with_shown({**email, "heading": "", "body": given["paragraphs"]}, lines, contact_in)["body"]
    opening, added = given.get("opening") or [], given.get("add") or []
    at = len(body) - 1 if body and body[-1] == SEE_ALL else len(body)
    return {**email, "body": [*(x for x in opening if x not in body), *body[:at], *(x for x in added if x not in body), *body[at:]]}


def lost(before: dict, after: dict) -> list[str]:
    """The answers the email showed that new words for it do not: each of its body has to be in the new body, one of its subject, heading or button somewhere in the email still. A wording
    change removes none by itself (issue 732: "You chose {{Bed_Size__c}}." went with the sentence, and nobody was told)."""
    def of(email: dict, *keys: str) -> list[str]:
        return merges(json.dumps([email.get(k) or "" for k in keys], ensure_ascii=False))
    body, every = ({bare(m) for m in of(after, *keys)} for keys in (("body",), ("subject", "heading", "body", "button")))
    gone = [*(m for m in of(before, "body") if bare(m) not in body), *(m for m in of(before, "subject", "heading", "button") if bare(m) not in every)]
    return list({bare(m): m for m in reversed(gone)}.values())[::-1]


def as_read(name: str, design: dict | None) -> str:
    """A form's name as whoever fills it in reads it: without the number it is saved under where the name was taken. Live, a confirmation said "We received your Household Enrollment 3" (issue 826)."""
    own = {str(x).strip() for x in ((design or {}).get("form_title"), ((design or {}).get("template") or {}).get("Name")) if x}
    return next((x for x in own if re.fullmatch(re.escape(x) + r" \d+", str(name or ""), re.I)), name)


def confirmation(form: str, words: list[str], people: dict, shown: list[str], contact_in, contact: str | None) -> dict:
    """The confirmation in the form's own words: its thanks as the heading, the answers they asked for before who to write to."""
    first = "{{" + people[FIRST] + "}}" if people.get(FIRST) else ""
    heading, body = "Thank you" + (f", {first}" if first else ""), list(words)
    if len(body) > 1 and body[0].lower().startswith("thank") and len(body[0]) <= 70 and not MERGE.search(body[0]):
        heading = body.pop(0).rstrip(".")
        heading = re.sub(r"(!?)$", lambda m: f", {first}{m[1]}", heading, count=1) if first else heading
    if len(body) + len(shown) < 2 or not body:
        body.insert(0, f"We received your {form}.")
    at = next((n for n, x in enumerate(body) if n and contact_in(x)), len(body))
    body[at:at] = shown
    if contact and not any(contact_in(x) for x in body):
        body.append(f"Questions? Write to {mid_sentence(contact)}.")
    return {"subject": f"We received your {form}", "heading": heading, "body": body}


THANKS = re.compile(r"\s*(?:many )?thank(?:s| you)\b", re.I)
ONLY_THANKS = re.compile(r"\s*(?:many )?thank(?:s| you)(?: (?:so|very) much)?\s*([.!]?)\s*", re.I)


A_FORM_IS_ABOUT = (r"child|childs|children|childrens|grandchild|grandchildren|kid|kids|son|daughter|student|students|learner|camper|campers|participant|participants|player|players|athlete|athletes|patient|pupil|scout|youth|"
                   r"minor|baby|infant|toddler|nominee|client|resident|dependent|dependant|attendee|attendees|honoree|recipient|beneficiary")
ABOUT_ANOTHER = re.compile(rf"\b(?:{A_FORM_IS_ABOUT})s?\b", re.I)  # in a form's title, or in what another name is of: this form may be filled in for them
# The whole labels an email may greet by, and no other: a list of the words that say it is somebody else has an end, and what forms ask has none (issue 773: "First name of the person you are referring")
BARE = {"first name", "first", "name", "full name"}
YOURS = {"your first name", "your name"}
WHO_FILLS = {"parent", "guardian", "parent/guardian", "parent or guardian", "applicant", "contact"}
OF_WHO_FILLS = {f"{who} {what}" for who in WHO_FILLS for what in ("first name", "name", "full name")}
THE_READER = {"about you", "you", "your information", "your info", "your details", "your contact information", "your contact details"}  # a title over the questions on whoever fills it in
NEUTRAL = {"", *THE_READER, "contact information", "contact info", "contact details", "personal information", "basic information"}
FIRST_NAME, ANY_NAME = re.compile(r"\b(?:first|given) names?\b", re.I), re.compile(r"\bnames?\b", re.I)


def shape(text) -> str:
    """A label or a title as it is compared: whole, in small letters, with no mark at its end, and "Parent's" as "Parent"."""
    return re.sub(r"\s*/\s*", "/", re.sub(r"['\u2019]s\b", "", " ".join(re.sub(r"[\s:*?.]+$", "", str(text or "")).casefold().split())))


def first_name(q: dict) -> bool:
    return bool(shape(q.get("label")) in BARE | YOURS | OF_WHO_FILLS or FIRST_NAME.search(str(q.get("label") or "")) or re.search(r"First_?Name$", bare(q["field"]).removesuffix("__c")))


NOT_THE_READER = re.compile(r"(?:emergency contacts?(?: information)?|references?)(?: (?:no )?#?\d+)?")  # the titles over the questions on somebody else, whole; and no other: any other title is no evidence
EMERGENCY = re.compile(r"emergency contacts?(?: #?\d+)?(?: (?:first|full))? name")


def somebody_else(q: dict) -> bool:
    """Whether a name is another person's for certain: an emergency contact's or a reference's, by the whole title over it or by its whole label."""
    return bool(NOT_THE_READER.fullmatch(shape(q.get("section") or q.get("of"))) or EMERGENCY.fullmatch(shape(q.get("label"))))


def greeted_by(title: str, asked: list[dict], unseen=(), who: list[dict] = ()) -> tuple[dict | None, str]:
    """(the question an email greets by, what the one question of the chat says where it greets nobody by name). The labels that are a bare name ("First name", "Your name", "Parent first name") are counted
    on the whole form. One: it is greeted by, unless the title over it, or the form's, may be of somebody else. Two or more: nobody by name, and the line names each with its section; which of them reads
    the email is never told from a section (issue 784: "First name" under "Basic information" was greeted, and "Person submitting this form" had one too). An emergency contact's or a reference's name
    (somebody_else) is neither one of them nor a second one. `unseen`: the labels of what no email can show, a Repeater's names for one: never greeted by, and counted. `who`: whose it is, as they said it (--person)."""
    if said := next((q for q in who if first_name(q)), None):
        return {**said, "fills": True}, ""
    names = [q for q in asked if first_name(q) and not somebody_else(q)]
    if not names:
        return None, ""
    label, under = (lambda q: shape(q.get("label"))), (lambda q: shape(q.get("section") or q.get("of")))
    plain_ones = [q for q in names if label(q) in BARE | YOURS | OF_WHO_FILLS]
    if len({q["field"] for q in plain_ones}) == 1 and not any(shape(x) in BARE | YOURS | OF_WHO_FILLS or FIRST_NAME.search(str(x)) for x in unseen):
        own = plain_ones[0]
        if label(own) in OF_WHO_FILLS and under(own) in NEUTRAL | WHO_FILLS or label(own) in BARE and under(own) in WHO_FILLS:
            return own, ""
        others = [title, *map(str, unseen), *(f"{q.get('label')} {q.get('section') or ''}" for q in asked if q is not own and not somebody_else(q) and ANY_NAME.search(str(q.get("label") or "")))]
        if under(own) in NEUTRAL and (label(own) in YOURS or under(own) in THE_READER or not any(ABOUT_ANOTHER.search(re.sub(r"['\u2019]s?\b", "", x)) for x in others)):
            return own, ""
    where = lambda q: str(q.get("section") or "").strip()
    several = len({q["field"] for q in names}) > 1
    those = " and ".join(dict.fromkeys(f"\"{label_of(q)}\"" + (f" under \"{where(q)}\"" if several and where(q) and not q.get("of") else "") for q in names))
    ways = [(q, x) for q in names for x in (label_of(q), f"{where(q)}: {q['label']}" if where(q) else "") if x]
    say = next((x for q, x in ways if [y["field"] for y in who_said([x], asked)[0]] == [q["field"]]), label_of(names[0]))  # words that name one question when they are said back
    return None, (f"It greets nobody by name: the form asks for {those}, and which one is of whoever fills it in is not certain. " if several else
                  f"It greets nobody by name: the form's {those} may be another person's than the one who fills it in. ") + f"To add it, say{' which one, as' if several else ''}: \"Greet them by {say}\"."


GREETS = re.compile(r"\s*(?:hello|hi|hey|dear|greetings|welcome,|good (?:morning|afternoon|evening|day))\b", re.I)


def greets_already(lines: list[str], theirs: str = "") -> bool:
    """Whether an email greets whoever reads it: its first lines open so, or have a first name in them: `theirs`, where it is known which one is theirs."""
    named = (lambda m: bare(m) == bare(theirs)) if theirs else lambda m: bool(re.search(r"First_?Name$", bare(m).removesuffix("__c")))
    return any(GREETS.match(re.sub(r"<[^>]+>", " ", x)) or any(map(named, merges(x))) for x in lines[:4])


def greeting(form: str, email: dict, people: dict, given: dict) -> dict:
    """A confirmation that greets the person by name where the form asks for one, and does not open twice with the same thanks (issue 762: "Thank you", then "Thank you for signing up",
    and no name). A heading they gave stays word for word, and nothing is put in words that are all theirs."""
    first = "{{" + people[FIRST] + "}}" if people.get(FIRST) else ""
    heading, body = str(email.get("heading") or ""), [email["body"]] if isinstance(email.get("body"), str) else [str(x) for x in email.get("body") or []]
    says = [re.sub(r"<[^>]+>", " ", x) for x in body]
    named = first and greets_already([heading, *says[:2]], people[FIRST])
    if "heading" not in given and heading:
        if says and THANKS.match(heading) and THANKS.match(says[0]):
            return {**email, "heading": f"Hello, {first}" if first and not greets_already(says[:2], people[FIRST]) else f"We received your {form}"}
        if first and not named and (bare_thanks := ONLY_THANKS.fullmatch(heading)):
            return {**email, "heading": f"{heading.strip().rstrip('.!')}, {first}{bare_thanks[1]}"}
    if first and not named and body and not ({"heading"} <= set(given) and {"body", "paragraphs"} & set(given)):
        return {**email, "body": [f"Dear {first},", *body]}
    return email


def about(asks: list[dict], people: dict) -> str:
    """Who a staff notice is about, for its subject: the first person whose name it shows, else who sent the form in."""
    names = [q["field"] for q in asks if re.search(r"(?:First|Last)_Name$", bare(q["field"]).removesuffix("__c"))]
    if names:
        whose = re.sub(r"(?:First|Last)_Name$", "", bare(names[0]).removesuffix("__c"))
        found = {end: n for n in names for end in ("First", "Last") if bare(n).removesuffix("__c") == f"{whose}{end}_Name"}
        return " ".join("{{" + found[end] + "}}" for end in ("First", "Last") if end in found)
    return " ".join("{{" + people[p] + "}}" for p in (FIRST, LAST) if people.get(p))


SEE_ALL = "To see every answer, open Form Submission {{Name}} in Salesforce."


def staff(form: str, people: dict, shown: list[str], whose: dict | None = None, asked: bool = False) -> dict:
    """`whose`: {a contact answer: whose it is}, where the notice says it of another person's lines too. `asked`: they said which answers it shows, some or every one: then it has
    those and no line of ours besides (issue 732)."""
    name = " ".join("{{" + people[p] + "}}" for p in (FIRST, LAST) if people.get(p))

    def says(p: str, label: str) -> str:
        of = (whose or {}).get(p)
        return f"{of}: {label[:1].lower()}{label[1:]}" if of else label
    body = [f"{says(next(p for p in (FIRST, LAST) if people.get(p)), 'Name')}: {name}"] if name else []
    body += [f"{says(p, label)}: {{{{{people[p]}}}}}" for p, label in ((EMAIL, "Email"), (PHONE, "Phone")) if people.get(p)]
    return {"subject": f"New {form}" + (f": {name}" if name else ""), "heading": f"New {form}",
            "body": [*body, *shown, *([] if asked and (body or shown) else [SEE_ALL])]}


def resume() -> dict:
    return {"subject": "Pick up your form where you left off", "heading": "Your answers are saved",
            "body": ["Use the button below to return to your form on any device. Everything you entered is still there.",
                     "The link works once and for seven days. If you did not ask for it, you can ignore this email."],
            "button": {"label": "Continue your form", "url": RESUME}}


ENDINGS = {"confirmation": "_Confirmation", "saved": "_Resume_Link", "resume": "_Resume_Link", "staff": "_Staff_Notification"}


SHARED = ("saved", "resume")  # one for the whole organization, worded for any form


def names_for(form: str, uses, in_design: dict, named: dict, there, org: str, usable=()) -> dict:
    """{email: its developer name}: the one its drawing has, with the form's number where it begins with the form's own words and had
    lost that (issue 784: its email was called as another form's would be), else the one the form names already and the org lacks, else the form's own. A resume email is the organization's: the one the form names, there (`usable`) or not, else the one named for the organization."""
    out = {}
    for use in uses:
        drawn, held = (in_design.get(use) or {}).get("name"), named.get(use)
        if drawn and use not in SHARED and drawn != held:
            drawn = with_its_number(form, str(drawn), ENDINGS[use]) or drawn
        out[use] = drawn or (held if held and (held not in there or use in SHARED and held in usable) and apiname.valid(held)
                             else name_of(org if use in SHARED else form, ENDINGS[use]))
    return out


def with_its_number(form: str, drawn: str, ending: str) -> str | None:
    """The name a design has for this form's email, with the number of the form's name put in: only where it begins with the form's own words, all of them, and a number of the form's name is not in it.
    Any other name was somebody's choice, and is None here: it stays as it is (issue 784)."""
    whole, has = apiname.words(form), [x for x in re.sub(rf"{ending}(?:_\d+)?$", "", drawn, flags=re.I).split("_") if x]
    own, numbers = [x.casefold() for x in whole if not x.isdigit()], [x for x in whole if x.isdigit()]
    begins = [x.casefold() for x in has[:len(own)]]
    as_long_as_it_may_be = len(drawn) >= apiname.LIMIT - 2 and len(has) <= len(own) and begins[:-1] == own[:len(has) - 1] and bool(begins) and own[len(has) - 1].startswith(begins[-1])  # what was left of it
    if not numbers or all(n in has for n in numbers) or not own or begins != own and not as_long_as_it_may_be:
        return None
    more = [x for x in has[len(own):] if not x.isdigit()]
    suffix = re.search(rf"{ending}(?=(?:_\d+)?$)", drawn, re.I)
    return name_of(form, "".join(f"_{x}" for x in more) + (ending if suffix else ""))


def name_of(form: str, ending: str) -> str:
    """The developer name of a form's email: the form's whole name and what the email is for. Where that is too long, words go from the end and a number never does: it may be all that
    tells two forms apart (issue 784)."""
    parts, cut = apiname.words(form), apiname.make(form, ending=ending)
    if all(re.search(rf"(?<!\d){n}(?!\d)", cut.removesuffix(ending)) for n in re.findall(r"\d+", " ".join(parts))):
        return cut
    while len(name := apiname.make(" ".join(parts), limit=10 ** 4)) + len(ending) > apiname.LIMIT:
        last = next((n for n in range(len(parts) - 1, 0, -1) if not any(c.isdigit() for c in parts[n])), None)
        if last is None:
            break
        del parts[last]
    return apiname.make(name, ending=ending)


def numbered(name: str, k: int) -> str:
    """The same name with a number after what it is for: Garden_Application_4_Confirmation_2. Before it, the email of "Garden Application 4" was called as that of a form
    "Garden Application 5" would be (issue 773)."""
    if had := re.fullmatch(rf"(.*(?:{'|'.join(dict.fromkeys(ENDINGS.values()))}))_\d+", name):
        name = had[1]
    ending = next((e for e in dict.fromkeys(ENDINGS.values()) if name.endswith(e)), "")
    return name_of(name[:len(name) - len(ending)], f"{ending}_{k}")


def labelled(label: str, k: int) -> str:
    """The same display name with its number at the end, in the 80 characters a template's name has."""
    end = f" ({k})"
    return label[:80 - len(end)].rstrip() + end


def with_shown(email: dict, lines: list[tuple[str, str]], contact_in) -> dict:
    """The email with each answer that was asked for, before who to write to. One its heading or its words show already is not said twice."""
    body = [str(x) for x in email.get("body") or []]
    has = {bare(m) for m in merges(" ".join([str(email.get("heading") or ""), *body]))}
    at = next((n for n, x in enumerate(body) if n and contact_in(x)), len(body))
    return {**email, "body": [*body[:at], *(t for f, t in lines if bare(f) not in has), *body[at:]]}


def as_typed(email: dict, typed: list[tuple[str, object]], given: dict) -> dict:
    """The email with its paragraphs and the answers it shows in the order they were typed, the first and the last of them too, whatever put each of them in (issue 784: the shift stood under two lines it
    was to stand over, and the chat moved it). What nobody typed, a greeting for one, stays where it is. `typed`: [("body" or "add", how many paragraphs), ("show", the fields)]."""
    body = [str(x) for x in email.get("body") or []]
    texts = {"body": [str(x) for x in given.get("paragraphs") or given.get("opening") or []], "add": [str(x) for x in given.get("add") or []]}
    if len(texts["body"]) != sum(n for k, n in typed if k == "body") or len(texts["add"]) < sum(n for k, n in typed if k == "add"):
        return email  # words that came another way: nothing says where they stand among the answers
    same = lambda text: " ".join(MERGE.sub(lambda m: "{{" + bare(m[1]) + "}}", str(text)).split())
    is_answer = lambda text: AN_ANSWER.fullmatch(re.sub(r"<[^>]+>", " ", text)) and [bare(m) for m in merges(text)]
    left, order = dict(enumerate(body)), []

    def take(fits) -> None:
        if (n := next((n for n, x in left.items() if fits(x)), None)) is not None:
            order.append(n)
            del left[n]
    for what, part in typed:
        if what == "show":
            for field in part:
                take(lambda x: (is_answer(x) or [""])[0] == field and same(x) not in map(same, [*texts["body"], *texts["add"]]))
            continue
        for text in texts[what][:part]:
            take(lambda x: same(x) == same(text))
        del texts[what][:part]
    places = iter(sorted(order))
    put = {next(places): body[n] for n in order}
    return {**email, "body": [put.get(n, x) for n, x in enumerate(body)]}


def compose(form: dict, design: dict | None, kit: dict, uses: list[str], names: dict, several: list[dict], also: list[dict], people: dict, contact_in, *, way: str = "lines",
            staff_to=(), contact=None, given: dict | None = None, assets: dict | None = None, listed: bool = False, who: list[dict] = (), every: bool = False, greets: str = "", no_name: str = "", typed: dict | None = None) -> tuple[dict, list[str]]:
    """(the plan, what is said about its words). `form` is the Form Template's row. The questions carry their stored names.
    `who`: the questions the contact answers are of, for whose they are. `listed`: they said what the staff notice shows, so it shows that and nobody's contact details besides (issue 732).
    `every`: they asked for every answer in it. `greets`: the field an email greets by; `no_name`: what is said where none is certain (greeted_by). `typed`: {email: its words and answers in the order they came} (as_typed)."""
    design, given = design or {}, given or {}
    drawn, called, told = design.get("emails") or {}, form.get("Name"), []
    known = {bare(q["field"]): q["field"] for q in [*several, *also]} | people
    greets = {FIRST: greets} if greets else {}
    asks = list({q["field"]: q for q in [*also, *several]}.values())

    def apart(use: str) -> set[str]:
        """The answers asked for in another email only: whatever would show one here (the form's own message, the contact lines of a staff notice and
        its subject), it is left out (issue 724). One asked for twice is in both; one with no email named is in every one."""
        into: dict = {}
        for q in [*several, *also]:
            into.setdefault(bare(q["field"]), []).append(q.get("in") or set())
        return {f for f, uses_of in into.items() if all(uses_of) and not any(use in x for x in uses_of)}
    not_there = apart("confirmation") - {FIRST}  # its greeting stays
    source, words = next(((k, w) for k in WORDS for w in [paragraphs((design.get("template") or {}).get(k) or form.get(N + k))] if w), ("", []))

    def settled(text: str) -> str | None:
        """The same words with each merge by its stored name; None where one is not an answer the confirmation may show."""
        if any(bare(m) not in known or bare(m) in not_there for m in merges(text)):
            return None
        return MERGE.sub(lambda m: "{{" + known[bare(m[1])] + "}}", text)
    kept = [w for w in map(settled, words) if w]
    if len(kept) < len(words):
        told.append(f"{len(words) - len(kept)} sentence(s) of the form's own message show an answer that was not named for it, so the email leaves them out.")

    def shown_in(use: str) -> list[tuple[str, str]]:
        """The answers this email was asked to show: a question named for one email is in no other."""
        mine = [q for q in asks if bare(q["field"]) not in apart(use)]
        if any(q.get("of") for q in mine):  # one person's lines say whose they are, so everybody's do (issue 732: the parent's said "Name", "Email", "Phone")
            mine = [{**q, "of": of_a_person(q, use)} if bare(q["field"]) in SAMPLES and not q.get("of") and of_a_person(q, use) else q for q in mine]
        return [(q["field"], f"{asked_in_words(q)} {{{{{q['field']}}}}}") for q in mine]
    address = address_in(contact) or write_to(design, form)
    emails: dict = {}
    for use in uses:
        lines = shown_in(use)
        rest = [t for f, t in lines if f not in people.values()]  # the ones no email shows by itself
        made = dict(drawn[use]) if isinstance(drawn.get(use), dict) else None
        if made:  # drawn on the canvas, or written by hand, and approved: its words stay, and what was asked for now is added
            pass
        elif use == "confirmation":
            made = confirmation(as_read(called, design), kept, greets, rest, contact_in, contact)
            if source and not {"body", "paragraphs"} & set(given.get(use) or {}):
                told.append("The confirmation's words are the form's own " + ("confirmation email text." if source == WORDS[0] else "confirmation page message."))
        elif use == "staff":
            asked = {f for f, _ in lines}
            by_person = any(q.get("of") and q["field"] in asked for q in asks)
            made = staff(called, {p: f for p, f in people.items() if bare(f) not in apart("staff") and (not listed or f in asked)}, rest,
                         {bare(q["field"]): of_a_person(q, use) for q in reversed(list(who))} if by_person else None, asked=listed or every)
            if who_for := about([q for q in asks if bare(q["field"]) not in apart("staff")], {p: f for p, f in people.items() if bare(f) not in apart("staff")}):
                made["subject"] = f"New {called}: {who_for}"
        else:
            made = {**resume(), "shared": True, "label": names[use].replace("_", " ")[:80]}
        made = {**with_words(made, {k: v for k, v in (given.get(use) or {}).items() if k != "add" and k != "opening"}, contact_in), "name": names[use]}
        if use == "confirmation":
            made = greeting(as_read(called, design), made, greets, given.get(use) or {})
            if no_name and not greets_already([str(made.get("heading") or ""), *map(str, made.get("body") or [])][:3], people.get(FIRST) or ""):
                made["no_name"] = no_name
        if use not in SHARED:
            made = with_shown(made, lines, contact_in)
        made = with_words(made, {k: v for k, v in (given.get(use) or {}).items() if k in ("add", "opening")}, contact_in)
        if (typed or {}).get(use):
            made = as_typed(made, typed[use], given.get(use) or {})
        held_back = not_there if use == "confirmation" else apart(use) if use == "staff" else set()
        if still := sorted(label_of(q) for q in asks if bare(q["field"]) in held_back & {bare(m) for m in merges(json.dumps(made, ensure_ascii=False))}):
            told.append(f"The words written for the {'confirmation' if use == 'confirmation' else 'staff notice'} show {' and '.join(still)}, which was asked for in another email: "  # approved: kept, and said
                        f"{'whoever fills the form in sees it' if use == 'confirmation' else 'staff see it'}. Say so if it should go.")
        if use == "staff":
            own = made.get("to") or []
            made["to"] = list(staff_to) or ([own] if isinstance(own, str) else own) or ([address] if address else [])
            if not made["to"]:
                made["to_later"] = True  # the email is made; its flow, which holds the address, once they say who gets it (issue 724)
        emails[use] = made
    if several:
        emails["choices_as"] = way
    elif drawn.get("choices_as"):
        emails["choices_as"] = drawn["choices_as"]
    site = next((u for u in (kit.get("programPage"), kit.get("source")) if str(u or "").startswith("https://")), None)
    head = {**({"site": site, "site_label": re.sub(r"^https://(?:www\.)?|/.*$", "", site)} if site else {}), **({"email": address_in(contact)} if address_in(contact) else {}), **(drawn.get("letterhead") or {})}
    if site and "confirmation" in emails and not emails["confirmation"].get("button") and not drawn.get("confirmation"):
        emails["confirmation"]["button"] = {"label": f"Visit {head['site_label']}", "url": site}
    sample = {people[p]: v for p, v in SAMPLES.items() if people.get(p)}
    sample.update({q["field"]: ";".join(q["options"][:2]) if q in several else q["options"][0] for q in [*also, *several] if q["options"]})
    emails.update({"letterhead": head, "sample_merge": {**sample, **(drawn.get("sample_merge") or {})}})
    template = {**(design.get("template") or {}), "Name": called, "Id": form["Id"],
                **{k: form[N + k] for k in ("Stages_Mode__c", "Allow_Save_Progress__c") if form.get(N + k) is not None}}
    plan = {**design, "template": template, "emails": emails, **({"assets": {**(design.get("assets") or {}), **assets}} if assets else {})}
    if not design.get("pages"):
        plan["pages"] = [{"sections": [{"fields": [{"label": q["label"], "object": "Form_Submission__c", "field": q["field"], "options": q["options"],
                                                    **({"control": "MultiPicklist"} if q in several else {})}
                                                   for q in [*({"field": f, "label": bare(f).removesuffix("__c").replace("_", " "), "options": []} for f in people.values()), *also, *several]]}]}]
    return plan, told
