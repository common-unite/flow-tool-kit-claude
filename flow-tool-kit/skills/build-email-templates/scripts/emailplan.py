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

import apiname
from letterhead import MERGE, merges  # what a merge is: the renderer's own rule

N = "FlowToolKit__"
FIRST, LAST, EMAIL, PHONE = "Contact1_First_Name__c", "Contact1_Last_Name__c", "Contact1_Email__c", "Contact1_Phone__c"
SAMPLES = {FIRST: "Jordan", LAST: "Rivera", EMAIL: "jordan@example.org", PHONE: "555-0142"}
RESUME = "{{" + N + "Internal_Resume_Link__c}}"
WORDS = ("Email_Template_Body_Confirmation__c", "Confirmation_Page_Message__c")  # the form's own words after a submission, the email's first
FIELD = re.compile(r"[A-Za-z]\w*__c")
ASIDE = re.compile(r"\s*\((?:please\s+)?(?:check|select|choose|pick|mark|tick)\b[^)]*\)", re.I)  # "(check all that apply)" is for the form, not the email


def bare(name) -> str:
    """A field's name with no package's or form's prefix."""
    return str(name or "").split(".")[-1].replace("*__", "").removeprefix(N)


def choices(options) -> list[str]:
    return [str(o.get("value", o.get("label")) if isinstance(o, dict) else o) for o in options or []]


def of_design(design: dict | None) -> list[dict]:
    """The questions whose answers are on the Form Submission, in the design's own order."""
    out, held = [], {c.get("key"): c for c in (design or {}).get("components") or [] if isinstance(c, dict)}
    for page in (design or {}).get("pages") or []:
        for section in page.get("sections") or []:
            component = held.get(section.get("component")) or {}
            for f in section.get("fields") or []:
                on = bare(f.get("object") or component.get("object") or section.get("object") or "Form_Submission__c")
                if on == "Form_Submission__c" and FIELD.fullmatch(str(f.get("field") or "").replace("*__", N)):
                    out.append({"field": str(f["field"]).replace("*__", N), "label": str(f.get("label") or ""), "options": choices(f.get("options")), "required": bool(f.get("required")),
                                "new": bool(f.get("new_field")), "several": f.get("control") == "MultiPicklist"})
    return out


CONTACT_ASKS = ((FIRST, "First Name"), (LAST, "Last Name"), (EMAIL, "Email"), (PHONE, "Phone"))  # what the package's own contact component asks
CONTACT_COMPONENT = N + "Primary_Contact_Default"


def shows_contact(row: dict) -> bool:
    """Whether a section shows the package's contact component. Its name stays on a section that holds a form of its own, where it shows nothing."""
    return row.get(N + "FormQualifiedApiName__c") == CONTACT_COMPONENT and not row.get(N + "FormConfigJSON__c") and not row.get(N + "Form_Component__r")


def of_sections(rows: list[dict]) -> list[dict]:
    """The same, from the form's sections as the org keeps them: each one's questions are JSON, inside JSON."""
    out = []

    def look(node, asked=False):
        if isinstance(node, str) and node.lstrip()[:1] in ("{", "["):
            try:
                node = json.loads(node)
            except ValueError:
                return
        if isinstance(node, list):
            for x in node:
                look(x, asked)
        elif isinstance(node, dict):
            held = {bare(k): v for k, v in node.items()}
            if asked and held.get("fieldName__c"):
                several = str(held.get("picklistType__c") or "")
                out.append({"field": str(held["fieldName__c"]).replace("*__", N), "label": str(held.get("customLabel__c") or ""), "required": bool(held.get("required__c")), "new": True,
                            "options": [x.strip() for x in str(held.get("picklistOptionOverrides__c") or "").split(";") if x.strip()], "several": "multi" in several.lower()})
                return
            for k, v in node.items():
                look(v, bare(k) == "fields__r")
    look(rows)
    if any(shows_contact(r) for r in rows):
        out += [{"field": N + f, "label": label, "required": False, "new": True, "options": [], "several": False} for f, label in CONTACT_ASKS if N + f not in [q["field"] for q in out]]
    return [q for q in out if FIELD.fullmatch(q["field"])]


def plain(text) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text or "").lower()))


FOR = re.compile(r"(confirmation|staff|saved|resume):\s*(?=\S)")


def for_email(text) -> tuple[str | None, str]:
    """(the one email an answer is for, the answer): "staff:Bed size" is the staff notice's alone, "Bed size" is every email's."""
    m = FOR.match(str(text).strip())
    return (m[1], str(text).strip()[m.end():]) if m else (None, str(text))


ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# An address is taken only from the instruction it belongs to: a verb that leads to it in its own sentence ("contact us at ...", "Email ..."), or a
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
    """The addresses a rich text gives to write to, never one that only stands in it (a sample answer, where a copy goes)."""
    out = []
    for words in paragraphs(text):
        for m in ADDRESS.finditer(words):
            before = re.sub(r"\0(?:\s*(?:,|/|&|\b(?:or|and|o|y)\b))*", "", ADDRESS.sub("\0", words[:m.start()]))  # "a@... or b@...": both are given
            *earlier, own = re.split(r"(?<=[.?!])\s+", before)
            asked = bool(earlier and re.search(ABOUT + r"[^.?!]*[.?!]$", earlier[-1], re.I))
            if NOT_REAL.search(own) or ELSEWHERE.search(own) or m[0].casefold().startswith(("noreply", "no-reply", "donotreply")):
                continue
            if ENDS.search(own) or LEADS.search(own) and (asked or not LABEL.fullmatch(own)) or asked and not own.strip():
                out.append(m[0])
    return out


def write_to(design: dict | None, form: dict) -> str | None:
    """The address the form itself gives for questions: in its own words after a submission, else its contact, else in the words of its design.
    One that stands anywhere else is nobody's to propose, and of two nobody knows which."""
    template = (design or {}).get("template") or {}

    def look(node) -> list[str]:
        if isinstance(node, dict):
            return [x for k, v in node.items() if not NOT_WORDS.search(str(k)) for x in look(v)]
        return [x for v in node for x in look(v)] if isinstance(node, list) else contacts_in(node) if isinstance(node, str) else []
    for given in (*(contacts_in(template.get(k) or form.get(N + k)) for k in WORDS), ADDRESS.findall(str(((design or {}).get("intake") or {}).get("contact") or "")),
                  look({k: v for k, v in (design or {}).items() if k != "emails"})):
        if every := {x.casefold(): x for x in given}:
            return next(iter(every.values())) if len(every) == 1 else None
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
        said = plain(text)
        found = [q for q in known if plain(q["label"]) == said] or [q for q in known if plain(ASIDE.sub("", q["label"])) == said] or [q for q in known if said and said in plain(q["label"])]
        if len({q["field"] for q in found}) == 1:
            out.append(found[0])
        else:
            lost.append(str(text))
    return out, lost


def spellings(q: dict) -> list[str]:
    """How the org may have this field: as written ("new": a field of the org's own, or a name read from the org), else the package's own, which a design often names without its prefix."""
    return [q["field"]] if q["field"].startswith(N) or q.get("new") else [q["field"], N + q["field"]]


def stored(q: dict, have) -> str:
    return next((n for n in spellings(q) if n in have), q["field"])


def paragraphs(markup) -> list[str]:
    """The words of a rich text, a paragraph each."""
    parts = re.split(r"</p>|<br\s*/?>\s*<br\s*/?>|</li>|</h\d>|</div>", str(markup or ""), flags=re.I)
    out = [re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in parts]
    return [re.sub(r"\s*\u2014\s*", ", ", x) for x in out if x]


def asked_in_words(q: dict) -> str:
    """The question as an email says it before its answer: "Where do you garden?" or "Location of garden:"."""
    label = ASIDE.sub("", q["label"]).strip().rstrip(":").strip() or dict(CONTACT_ASKS).get(bare(q["field"])) or re.sub(r"_+", " ", bare(q["field"]).removesuffix("__c"))
    return label if label.endswith("?") else label + ":"


def label_of(q: dict) -> str:
    return asked_in_words(q).rstrip(":")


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
        body.append(f"Questions? Write to {contact}.")
    return {"subject": f"We received your {form}", "heading": heading, "body": body}


def staff(form: str, people: dict, shown: list[str]) -> dict:
    name = " ".join("{{" + people[p] + "}}" for p in (FIRST, LAST) if people.get(p))
    body = [f"Name: {name}"] if name else []
    body += [f"{label}: {{{{{people[p]}}}}}" for p, label in ((EMAIL, "Email"), (PHONE, "Phone")) if people.get(p)]
    return {"subject": f"New {form}" + (f": {name}" if name else ""), "heading": f"New {form}",
            "body": [*body, *shown, "To see every answer, open Form Submission {{Name}} in Salesforce."]}


def resume() -> dict:
    return {"subject": "Pick up your form where you left off", "heading": "Your answers are saved",
            "body": ["Use the button below to return to your form on any device. Everything you entered is still there.",
                     "The link works once and for seven days. If you did not ask for it, you can ignore this email."],
            "button": {"label": "Continue your form", "url": RESUME}}


ENDINGS = {"confirmation": "_Confirmation", "saved": "_Resume_Link", "resume": "_Resume_Link", "staff": "_Staff_Notification"}


SHARED = ("saved", "resume")  # one for the whole organization, worded for any form


def names_for(form: str, uses, in_design: dict, named: dict, there, org: str, usable=()) -> dict:
    """{email: its developer name}: the one its drawing has, else the one the form names already and the org lacks, else the form's own. A resume
    email is the organization's: the one the form names, there (`usable`) or not, else the one named for the organization."""
    out = {}
    for use in uses:
        drawn, held = (in_design.get(use) or {}).get("name"), named.get(use)
        out[use] = drawn or (held if held and (held not in there or use in SHARED and held in usable) and apiname.valid(held)
                             else apiname.make(org if use in SHARED else form, ending=ENDINGS[use]))
    return out


def with_shown(email: dict, lines: list[tuple[str, str]], contact_in) -> dict:
    """The email with each answer that was asked for, before who to write to. One its heading or its words show already is not said twice."""
    body = [str(x) for x in email.get("body") or []]
    has = {bare(m) for m in merges(" ".join([str(email.get("heading") or ""), *body]))}
    at = next((n for n, x in enumerate(body) if n and contact_in(x)), len(body))
    return {**email, "body": [*body[:at], *(t for f, t in lines if bare(f) not in has), *body[at:]]}


def compose(form: dict, design: dict | None, kit: dict, uses: list[str], names: dict, several: list[dict], also: list[dict], people: dict, contact_in, *, way: str = "lines",
            staff_to=(), contact=None, given: dict | None = None, assets: dict | None = None) -> tuple[dict, list[str]]:
    """(the plan, what is said about its words). `form` is the Form Template's row. The questions carry their stored names."""
    design, given = design or {}, given or {}
    drawn, called, told = design.get("emails") or {}, form.get("Name"), []
    known = {bare(q["field"]): q["field"] for q in [*several, *also]} | people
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
        return [(q["field"], f"{asked_in_words(q)} {{{{{q['field']}}}}}") for q in asks if bare(q["field"]) not in apart(use)]
    address = contact or write_to(design, form)
    emails: dict = {}
    for use in uses:
        lines = shown_in(use)
        rest = [t for f, t in lines if f not in people.values()]  # the ones no email shows by itself
        made = dict(drawn[use]) if isinstance(drawn.get(use), dict) else None
        if made:  # drawn on the canvas, or written by hand, and approved: its words stay, and what was asked for now is added
            pass
        elif use == "confirmation":
            made = confirmation(called, kept, people, rest, contact_in, contact)
            if source and not given.get(use):
                told.append("The confirmation's words are the form's own " + ("confirmation email text." if source == WORDS[0] else "confirmation page message."))
        elif use == "staff":
            made = staff(called, {p: f for p, f in people.items() if bare(f) not in apart("staff")}, rest)
        else:
            made = {**resume(), "shared": True, "label": names[use].replace("_", " ")[:80]}
        made = {**made, **{k: v for k, v in (given.get(use) or {}).items() if k in ("subject", "heading", "body", "button")}, "name": names[use]}
        if use not in SHARED:
            made = with_shown(made, lines, contact_in)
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
    head = {**({"site": site, "site_label": re.sub(r"^https://(?:www\.)?|/.*$", "", site)} if site else {}), **({"email": contact} if contact else {}), **(drawn.get("letterhead") or {})}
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
