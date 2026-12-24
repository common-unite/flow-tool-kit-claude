"""What a payment page's question is (issue 743): a card's or a bank account's own detail, a plain question about the payment, or neither for sure.

    detail(label, paying)    "number", "expiry", "security code", "holder", "type" or "bank" when the question asks for one, else ""
    ordinary(label)          "amount", "quantity", "fund" or "billing name" when it is surely that, else "" (a billing address part is planrules')

A detail goes to the payment step and is never a question of the form. Only an ordinary question a spec dropped with the payment is put back; anything in between is
left out and named, for the person to say. The lists of ORDINARY are on the page for them (form-migrate's conversion-rules.md, Payments): change both together.
The builder does not read this file: it has a stop of its own (cardstop.py). Python 3 standard library only.
"""
from __future__ import annotations

import re

# A card nobody pays with. Its words go before a label is read, so "Library card number" and "Name for the memorial card" are the form's own
OTHER_CARD = re.compile(r"\b(?:library|membership|member|id|identity|identification|insurance|medicare|medicaid|health|green|report|student|punch|loyalty|business|social security|"
                        r"vaccin\w+|immuni[sz]ation|blue|score|sim|medical|residen\w+|voter|union|key|access|tribute|greeting|acknowledge?ment|memorial|honou?r|holiday|sympathy|thank you|"
                        r"note|place|name|trading|recipe|playing|time|index|rate|comment|birthday|post)\s+cards?\b")
OTHER_PAPER = re.compile(r"\b(?:licen[cs]es?|passports?|visas?|permits?|certificat\w+|certified|insurance|memberships?|polic(?:y|ies)|registrations?|contracts?|coverage|ids?|leases?|warrant(?:y|ies)|"
                         r"medications?|vaccin\w+|terms?|office)\b")
OTHER_CODE = re.compile(r"\b(?:gate|doors?|building|alarm|entry|house|garage|locks?|email|text|sms|phone|social)\b")
NUMBER = r"(?:numbers?|nos?|nums?|nbr|digits?|#)"
CARD = {
    "security code": re.compile(r"\b(?:cvv|cvc|cvn|csc)\d?\b|\bcard\W+(?:\w+\W+){0,2}?(?:security|verification|identification|cv)\b|\b(?:security|verification)\W+(?:\w+\W+){0,4}?cards?\b|"
                                r"\b(?:3|4|three|four)\W+(?:digits?|numbers?)\W+(?:\w+\W+){0,4}?(?:back|front|code|card)\b|\bcode\W+(?:\w+\W+){0,4}?(?:back|front|card)\b"),
    "expiry": re.compile(r"\bcards?\W+(?:\w+\W+){0,4}?(?:exp\w*|good through|valid (?:thru|until|to))\b|\bexp(?:ir\w+)?\b\W+(?:\w+\W+){0,5}?cards?\b|\b(?:good|valid)\W+thru\b|\bexp(?:ir\w+)?\W+(?:date\W+)?mm\b"),
    "holder": re.compile(r"\bcard\W*(?:holder|owner)s?\b|\bnames?\b\W+(?:\w+\W+){0,6}?card\b|\b(?:appears?|printed|shown|written)\W+on\W+(?:\w+\W+){0,3}?card\b"),
    "type": re.compile(r"\bcard\W+(?:type|brand|network|issuer|company|kind)\b|\b(?:type|kind|brand)\W+of\W+(?:\w+\W+){0,2}?card\b|\bwhich\W+(?:credit|debit|payment)\W+card\b"),
    "number": re.compile(rf"\bcard(?:\W*s)?\W*(?:\w+\W+)??{NUMBER}(?!\w)|\bcc\W*(?:{NUMBER}(?!\w)|exp)|\b(?:numbers?|digits?)\W+(?:on|from|of|for)\W+(?:(?!cards)\w+\W+){{0,6}}?card\b|"
                         r"^\W*(?:please\W+)?(?:(?:enter|your|the|type)\W+)*(?:credit|debit|payment)\W*(?:(?:or|/|and)\W*(?:credit|debit)\W*)?card\W*$"),
}
EXPIRY = re.compile(r"\bexp(?:iry|iration|ires|iring)?\b\W+(?:date\W+)?(?:month|year|mm|yy|yyyy)\b|\b(?:month|year)\W+(?:of\W+)?(?:expir\w+|exp)\b")
SECURITY = re.compile(r"\bsecurity\W+(?:code|number|digits?)\b")
BANK = re.compile(rf"\b(?:routing|aba|transit)\W+(?:transit\W+)?(?:{NUMBER}(?!\w)|code)|\brouting\b\W*$|\biban\b|\bsort\W+code\b|\b(?:swift|bic)\W+(?:code|{NUMBER})|"
                  rf"\b(?:bank|checking|savings|debit|deposit|ach|echeck)\b.{{0,30}}?\b(?:account|acct|a/c)\W*{NUMBER}(?!\w)|\b(?:account|acct)\W*{NUMBER}(?!\w).{{0,30}}?\b(?:bank|checking|savings|debit|deposit|ach)\b|"
                  r"\bnames?\W+on\W+(?:\w+\W+){0,2}?bank\W+account\b")
ACCOUNT = re.compile(rf"\b(?:account|acct)\W*(?:{NUMBER}(?!\w)|holder|type)|\bname\W+on\W+(?:\w+\W+)?account\b")
# On a payment page the parts of a card have no other words: "MM", "YY", "Code", "Expiration Date"
BARE = re.compile(r"\W*(?:(?:enter|your|the|please|select|choose)\W+)*(?:exp(?:iry|iration|ires)?\W*(?:date)?|mm(?:\W*yy(?:yy)?)?|yy(?:yy)?|(?:(?:security|verification)\W+)?code)\W*")


def words(text) -> str:
    """A label or a field's API name in small words: "ccNumber__c" is "cc number"."""
    text = re.sub(r"(?:\*?__[a-z]\b|\*__)", " ", str(text or ""))
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", text).replace("_", " ").casefold().replace("\u2019", "'")
    return re.sub(r"\b(credit|debit)card", r"\1 card", " ".join(re.sub(r"\bcardn", "card n", text).split()))


def detail(label, paying: bool = False) -> str:
    """Which detail of a card or a bank account the words ask for, wherever they say it. `paying`: the question sits in a payment or billing part, where the parts of
    a card go by shorter names."""
    said = OTHER_CARD.sub(" ", words(label))
    for kind, pattern in CARD.items():
        if pattern.search(said):
            return kind
    if EXPIRY.search(said) and not OTHER_PAPER.search(said):
        return "expiry"
    if SECURITY.search(said) and not OTHER_CODE.search(said):
        return "security code"
    if BANK.search(said) or paying and ACCOUNT.search(said):
        return "bank"
    return ("security code" if "code" in said else "expiry") if paying and BARE.fullmatch(said) else ""


# The closed list of what a payment page asks that is surely the form's own. Every word of the label has to be on its line, and one of its first words is there
FILL = "a an the your my our this of for to in is are you i we would will like want do please enter select choose pick type what which how much usd dollars".split()
PAID = "payment pay paid paying donation donate donating gift give giving contribution contribute membership registration annual yearly monthly one time grand order total ticket program event".split()
ORDINARY = {
    "amount": ("amount total subtotal due dues fee fees price cost balance much".split(), [*PAID, "other", "custom", "today"]),
    "quantity": ("quantity qty many number".split(), "tickets seats guests tables items copies people quantity order".split()),
    "fund": ("fund designation designate designated campaign".split(), [*PAID, "support", "supporting", "apply", "applied", "directed", "general"]),
    "billing name": ("billing".split(), "name first last middle full contact organization company".split()),
}


def ordinary(label) -> str:
    """Which of the closed list the question surely is, or "": with one word that is not on the list nobody can be sure."""
    said = re.findall(r"[a-z0-9]+", words(label).replace("$", " "))
    if not said or detail(label, True):
        return ""
    for kind, (first, rest) in ORDINARY.items():
        if set(said) & set(first) and set(said) <= {*first, *rest, *FILL}:
            if kind == "billing name" and "name" not in said or kind == "quantity" and set(said) & {"many", "number"} and not set(said) & set(rest):
                continue
            return kind
    return ""
