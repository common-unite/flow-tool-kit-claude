"""Whose answer a name, email, phone or organization question asks for: the applicant's own, or another party's.

"Organization Name" under "Referral" is the organization that referred the person, never the applicant's own (issue 666:
it landed on the packaged Company field, and beside the applicant's own organization it took that field from it). The label
alone cannot tell, so the section's title, the questions before it and the question that shows it are read too.

    read([{"label", "titles", "section", "shown_by"}, ...])  # one party or None for each question, in the form's order
    of_document(ir) / of_plan(plan)                          # the same, from ir.json or plan.json
    named("referrer", "Email")                               # "Referrer Email": the words a field of its own is named by
    same("referrer", "Organization Name", "Referring Organization")  # an org field that asks the same of the same party
    reject(entry, "referrer")                                # the plan's meaning_check: why the applicant's fields do not fit

A party is "referrer", "reference", "emergency contact" or "other organization". A label that says whose it is wins ("Your
Organization", "Reference Phone"); then the section's title; then the question right before. A person's question after a
question about a referral is the applicant's when the form asks theirs nowhere else. In doubt an organization is never the
applicant's: a field of its own costs less than another organization saved as theirs.

Python 3 standard library only.
"""
from __future__ import annotations

import re

_ORG_WORDS = r"(?:organi[sz]ation|company|business|agency|employer)"
PARTIES = (
    ("emergency contact", re.compile(r"\bemergency\b", re.I)),
    ("referrer", re.compile(r"\breferr(?:ed|ers?|ing|als?)\b(?!\s*(?:codes?|numbers?|id)\b)", re.I)),
    ("reference", re.compile(r"\breferences?\b(?!\s*(?:codes?|numbers?|no\b|id\b|#|materials?|documents?))|\breferees?\b|\brecommenders?\b", re.I)),
    ("other organization", re.compile(rf"\b(?:an)?other {_ORG_WORDS}", re.I)),
)
# "Organization Name" shown by "How did you hear about us? = An organization" is who told them, never the applicant's own (issue 717)
_HEARD = re.compile(r"\bhow (?:did|do) you (?:first |originally )?(?:hear|learn|find out|know)\b", re.I)
PREFIX = {"emergency contact": "Emergency Contact", "referrer": "Referrer", "reference": "Reference", "other organization": "Other"}
# The label says it is the applicant's: "Your Employer", "Client First Name" (not "Your Reference's Phone", read first)
_OWN = re.compile(r"\b(?:your|my|applicant|client|participant|student|patient|member|volunteer)(?:'s|s)?\b", re.I)
# "Contact Information and Emergency Contact" names two people, so its labels decide; "Personal and Professional References" one
_JOINED = re.compile(r"\s*(?:\b(?:and|or)\b|[&/,])\s*", re.I)
_WHICH = re.compile(r"\W*(?:personal|professional|work|business|academic|character|school)\W*", re.I)
_KINDS = (("organization", re.compile(rf"\b{_ORG_WORDS}\b", re.I)), ("email", re.compile(r"\be-?mail\b", re.I)),
          ("phone", re.compile(r"\b(?:phone|telephone|mobile|cell)\b", re.I)),
          ("name", re.compile(r"\b(?:first|last|full|given|family|middle|legal|contact(?:'s)?|person(?:'s)?|sur)\s*name\b|^\W*name\W*$", re.I)),
          ("title", re.compile(r"^\W*(?:job )?title\W*$", re.I)))
_THEIRS = re.compile(r"\bcontact\b|\btheir\b", re.I)
_CARRIES_ON = re.compile(r"^\W*if\b|\brelationship\b", re.I)
# The words that say whose, never what: left out when a question is compared with a field
WHOSE = {"referral", "referrals", "referrer", "referrers", "referred", "referring", "reference", "references", "referee", "referees",
         "recommender", "emergency", "contact", "contacts", "person", "their", "another", "other", "s"}
# The applicant's own packaged fields, by the kind of question they hold
OWN_FIELDS = {"organization": ("Company__c",), "email": ("Contact1_Email__c", "Company_Email__c"),
              "phone": ("Contact1_Phone__c", "Contact1_MobilePhone__c", "Company_Phone__c"),
              "name": ("Contact1_First_Name__c", "Contact1_Last_Name__c", "Company__c"), "title": ("Contact1_Title__c",)}


def party(text) -> str | None:
    """The other party these words name, or None."""
    return next((name for name, words in PARTIES if words.search(str(text or ""))), None)


def kind(label) -> str | None:
    """organization, email, phone, name or title, or None: the questions an applicant's own packaged field would take."""
    label = str(label or "")
    return next((k for k, words in _KINDS if words.search(label)), "name" if party(label) and re.search(r"\bname\b", label, re.I) else None)


def _titled(titles) -> str | None:
    """The party a section is about, by its own title or one it sits under; a nearer title about the applicant wins."""
    for title in titles or ():
        found = party(title)
        if found:
            first, *more = _JOINED.split(title)
            return found if not more or not _OWN.search(title) and (party(first) or _WHICH.fullmatch(first)) else None
        if _OWN.search(str(title or "")):
            return None
    return None


def read(questions: list[dict]) -> list[str | None]:
    kinds = [kind(q.get("label")) for q in questions]
    said = [party(q.get("label")) for q in questions]
    own = [bool(_OWN.search(str(q.get("label") or ""))) and not s for q, s in zip(questions, said)]
    titled = [None if s or o else _titled(q.get("titles")) for q, s, o in zip(questions, said, own)]
    run: list = [None] * len(questions)  # the party the questions right before are about
    now, section = None, object()
    for i, q in enumerate(questions):
        if q.get("section") != section:
            now, section = None, q.get("section")
        shown = party(q.get("shown_by"))
        now = said[i] or (shown if shown in ("referrer", "other organization") else None) or now
        if own[i] or not (said[i] or kinds[i] or _CARRIES_ON.search(str(q.get("label") or ""))):
            now = None
        run[i] = now or ("referrer" if _HEARD.search(str(q.get("shown_by") or "")) and not own[i] else None)
    # What the form surely asks the applicant: no title, neighbor or label gives it to anyone else
    asked = {k for k, s, t, r in zip(kinds, said, titled, run) if k and not (s or t or r)}
    # A section titled for a referral whose person the form asks nowhere else is the respondent's own ("Referral": they refer)
    respondents = {q.get("section") for q, k, t in zip(questions, kinds, titled)
                   if k == "name" and t in ("referrer", "other organization") and "name" not in asked}
    out: list = []
    ended = None
    for i, q in enumerate(questions):
        k, found = kinds[i], said[i]
        if k and not found and not own[i]:
            if titled[i]:
                found = None if q.get("section") in respondents else titled[i]
            elif run[i] and ended != q.get("section"):
                theirs = run[i] != "emergency contact" if k == "organization" else k in asked or bool(_THEIRS.search(str(q.get("label") or "")))
                found = run[i] if theirs else None
                ended = None if theirs else q.get("section")  # the applicant's own question ends the other party's
        elif found or not run[i]:
            ended = None
        out.append(found if k else None)
    return out


def of_document(document: dict) -> dict[str, str]:
    """{field id: party} from ir.json: titles from the structure, and the question or choice that shows each one."""
    nodes = {key: n for n in document.get("structure") or [] for key in (n.get("label"), n.get("id")) if key}
    labels = {f.get("id"): str(f.get("label") or "") for f in document.get("fields") or []}
    for f in document.get("fields") or []:
        for o in f.get("options") or []:
            labels.setdefault(o.get("id"), f"{f.get('label')} {o.get('label')}")
    shown: dict = {}
    for rule in document.get("conditions") or []:
        words = " ".join(labels.get(r) or labels.get(str(r).partition("::")[0], "") for r in rule.get("references") or [])
        shown[rule.get("element_id")] = f"{shown.get(rule.get('element_id'), '')} {words}".strip()
    questions = []
    for f in document.get("fields") or []:
        path = [p for p in str(f.get("section_path") or "").split("/") if p]
        titles = []
        for depth in range(len(path), 0, -1):
            node = nodes.get("/".join(path[:depth])) or nodes.get(path[depth - 1]) or {}
            titles += [str(node.get("label") or path[depth - 1]), shown.get(node.get("id")) or ""]
        questions.append({"label": f.get("label"), "titles": [t for t in titles if t], "section": f.get("section_path"),
                          "shown_by": shown.get(f.get("id"))})
    return {f["id"]: p for f, p in zip(document.get("fields") or [], read(questions)) if p}


def of_plan(plan: dict) -> dict[int, str]:
    """{id(the plan's question): party}, from plan.json's section titles and questions."""
    entries, questions = [], []
    asked = {f.get("source_id"): str(f.get("label") or "") for page in plan.get("pages") or [] for s in page.get("sections") or []
             for f in s.get("fields") or [] if f.get("source_id")}
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            title = str(section.get("Header_Title__c") or section.get("Title__c") or "")
            who = str(section.get("common_said") or "")  # the spec's own word for whose section it is, whatever its title says (patterns.named_as)
            titles = [] if who == "contact" else [*(x for x in PREFIX if x == who.rstrip("s").replace("_", " ")), title, str(page.get("Page_Label__c") or "")]
            for f in section.get("fields") or []:
                entries.append(f)
                questions.append({"label": f.get("label"), "titles": titles, "section": id(section),
                                  "shown_by": " ".join([str((f.get("condition") or {}).get("show_when") or ""), *(
                                      asked.get(c.get("source_id")) or "" for c in (f.get("condition") or {}).get("conditions") or [])])})
    return {id(f): p for f, p in zip(entries, read(questions)) if p}


def named(who: str, label) -> str:
    """The label with whose it is in front, unless it says so: the words a field of its own is named by."""
    label = str(label or "").strip()
    return label if party(label) else f"{PREFIX[who]} {label}"


def _what(text) -> set:
    words = {re.sub(r"^(?:organi[sz]ation|company|business|agency|employer)s?$", "organization", w) for w in re.findall(r"[a-z0-9]+", str(text or "").lower())}
    left = words - WHOSE - {"the", "of", "your", "you", "c"}
    return left - {"name"} if "organization" in left else left


def same(who: str, label, field_label) -> bool:
    """Whether an org field asks this question of the same party ("Referring Organization" for the referrer's name)."""
    return party(field_label) == who and _what(label) == _what(field_label) != set()


def reject(entry: dict, who: str) -> None:
    """Keep the applicant's own fields off this question: each named in its meaning_check with the reason, so neither the
    field ladder nor the build's check offers one."""
    check = entry.setdefault("meaning_check", {})
    told = check.setdefault("rejected", [])
    have = {str(r.get("field")).removeprefix("FlowToolKit__") for r in told if isinstance(r, dict)}
    told += [{"field": f"FlowToolKit__{name}", "why": f"a different meaning: the applicant's own, and this asks about the {who}"}
             for name in OWN_FIELDS.get(kind(entry.get("label")) or "", ()) if name not in have]
