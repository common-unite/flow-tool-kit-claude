"""The one question about a form's emails and the reply once they are there, for a person who runs a camp or a garden (the walk of issue 826): at most eight short lines before the yes, at most ten after it.

chatemail.everything finds every fact there is, each in its full words, and puts each here once more in few: what is made or changed, what the form does with it, and whether anybody gets it. The full
words stay in the file of the requests, and `details` prints them.

    Said()                 what the question says, and what is left to do after it
    Said.put(...)          the question (onequestion.put)
    after(state, full)     the reply
Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re
import shlex

import plainyes

LINES, WORDS, STEPS = 10, 180, 5
MAKE = "I will make this for "  # then the form, and the org
HEAD, STILL = "Before people get it:", "Still to do:"
FOR_ALL = "Say \"details\" for field names, values and settings."
TRY_IT = "Send yourself one: I sent no test, and I did not check which address it comes from."
GOES = re.compile(r"\b(?:is|are) (?:taken out|gone|removed)\b|\bNo longer shows\b|^(?:Goes|Gone|Taken out)\b", re.I)
QUOTED = re.compile(r'"([^"]*)"')


def _brief(text: str, most: int = 8) -> str:
    words = str(text).split()
    return " ".join(words) if len(words) <= most else " ".join(words[:most]).rstrip(",;:.") + "..."


def change(line: str) -> str:
    """One thing that differs, with the first words of a long text."""
    return QUOTED.sub(lambda m: f'"{_brief(m[1])}"', re.sub(r" \(\w*_\w*\)|\b(?:mailto|tel):", "", line.strip()))


def changes(lines: list[str]):
    """What changes in an email, each on a line of its own. What takes something away comes first where not all of them fit, and the others are counted."""
    lines = [change(x) for x in lines]
    first = sorted(lines, key=lambda x: not GOES.search(x))

    def say(n: int) -> list[str]:
        left = len(lines) - n
        return lines if left <= 0 else [*first[:n], f"And {left} more change{'' if left == 1 else 's'}: ask, and I list every one."]
    return say


def goes(what: list[str], lead: str):
    """What an email says today and will not say any more. Its subject is said beside the new one."""
    texts = [_brief(QUOTED.sub(r"\1", x.strip()), 6) for x in what if not x.strip().startswith("In the subject:")]
    if not texts:
        return lead

    def say(n: int) -> str:
        import onequestion
        return f"{lead} This goes: {onequestion.listed([f'{chr(34)}{x}{chr(34)}' for x in texts], n)}."
    return say


class Said:
    def __init__(self, form: str):
        self.form, self.says, self.todo, self.forms, self.beside, self.live = form, [], [], [], [], False

    def of(self, form: str) -> str:
        """Which form, where there are several: the first line names the one."""
        return "" if form == self.form else f" {form}"

    def add(self, rank: int, statement) -> None:
        if statement and (rank, statement) not in self.says:
            self.says.append((rank, statement))

    def _of_it(self, *lines) -> None:
        """An email, then what was found of it before it was known whether it is new."""
        for rank, x in (*((0, x) for x in lines), *self.beside):
            self.add(rank, x)
        self.beside = []

    def later(self, statement: str) -> None:
        """What is left to do, or to know, once it is there."""
        if statement and statement not in self.todo:
            self.todo.append(statement)

    def which(self, same_name: list[dict]) -> None:
        """Several forms have this name: which of them it is for."""
        import onequestion
        mine = [f"{x['made']}{', the newest' if n == 0 else ''}" for n, x in enumerate(same_name) if x["this_one"]]
        if mine:
            self.add(0, f"{len(same_name)} forms have this name, and this is for all of them." if len(mine) == len(same_name) else
                     f"{len(same_name)} forms have this name. This is for the one{'' if len(mine) == 1 else 's'} {onequestion.listed(mine)}. If you mean another one, say which.")

    def new(self, label: str, forms: str, subject: str) -> None:
        self._of_it(f"A new email, {label}{f', for{x}' if (x := self.of(forms)) else ''}. Subject: {_brief(subject, 12)}")

    def copy(self, label: str, forms: str, now: str, change: list) -> None:
        self._of_it(f"A new email, {label}{f', for{x}' if (x := self.of(forms)) else ''}. It is a copy of {now}, which stays as it is, with this changed:", changes(change))

    def there(self, label: str, asked: bool = False) -> None:
        """asked: they wanted something else in it, and every form of the organization uses it."""
        self.add(1 if asked else 2, f"The email {label} is there already and stays as it is" + (". What you asked for in it is not made: every form of your organization uses it." if asked else "."))
        self._of_it()

    def waits(self, email: str) -> None:
        self.add(1, f"The form does not use the {email} yet: it has no switch, so people would get it at once. Tell me when it should.")
        self.later(f"Tell me when the form should start using the {email}.")

    def better(self, label: str, change: list, unused: bool = False) -> None:
        self._of_it(f"The email {label}, " + ("which I made before and no form uses yet, changes." if unused else "which your org has already, changes. No second one is made."), changes(change))

    def fields(self, new: list[dict]) -> None:
        import onequestion
        if new:
            one = len(new) == 1
            self.add(0, lambda n: f"{len(new)} new field{'' if one else 's'} for the choices of {onequestion.listed(list(dict.fromkeys(f['source_label'] for f in new)), n)}, and the access that opens {'it' if one else 'them'} for you.")

    def uses(self, form: str, n: int, before: list[str]) -> None:
        """n: how many of them. before: what the form named until now."""
        self.forms.append(form)
        self.add(0, f"The form{self.of(form)} uses {'it' if n == 1 else 'them'} from then on{', in place of ' + ' and '.join(before) + ',' if before else ''} and nothing else changes there.")

    def goes_out(self) -> None:
        self.live = True
        self.add(0, LIVE)

    def dark(self, why: str) -> None:
        """Why nobody gets it yet: it is said before the yes, whatever else there is (issue 826)."""
        self.add(0, why)

    def greets_nobody(self, line: str) -> None:
        how = line.partition("To add it, ")[2]
        self.beside.append((2, "It greets nobody by name, as I cannot tell whose name the form asks for." + (f" To add it, {how}" if how else "")))

    def staff(self, lines: list[str], flows: list[dict]) -> None:
        """lines: who gets it, in the full words. flows: those whose file goes with the reply."""
        for x in lines:
            of, nobody, _ = x.partition("Nobody is named")
            self.beside.append((1, f"{of}Nobody is named to get the staff email yet. Tell me who, and you get the file that sends it.") if nobody else (0, self.goes_to(x, flows)))
            if nobody:
                self.later(f"{of}Tell me who gets the staff email, and you get the file that sends it.")

    def goes_to(self, line: str, flows: list[dict]) -> str:
        """Who gets the staff notice, and what it still waits for."""
        to, proposed, _ = line.rstrip(".").partition(", ")
        while re.match(r"\S+@\S+", proposed):  # another address, and no words on where it comes from
            more, _, proposed = proposed.partition(", ")
            to += f", {more}"
        to += " (tell me if it is somebody else)" if proposed else ""
        after = "" if line.startswith("For the form ") else ": you get it after this"
        return f"{to}, once one more file is in your org{after}." + (" Until then today's goes on." if flows[0].get("state") == "on" else "") if flows else f"{to}."

    def keep(self, full: list[str]) -> dict:
        """What the file holds of it: the full words, and what the reply says after it."""
        import onequestion
        return {"details": details(list(map(onequestion.plainly, full))), "short": {"todo": self.todo, "forms": self.forms, "live": self.live}}

    def put(self, org, verb: str, what: str, names: list, production: list[str], change: bool = False) -> dict:
        """production: who it is made as, said before the yes in an org that is live. In any other, the reply says it."""
        import onequestion
        place = org.words.split(", through ")[0].split(" (")[0]
        lead = f"{onequestion.LEAD[2] if change or verb in ('change', 'name') else MAKE}{self.form} in {place}:"
        says = [*self.says, (1, "No email is sent by this."), *((0, x) for x in production if "(production)" in org.words)]
        return org.cb.question(onequestion.put(says, verb, what, org.words, of=("email", "emails", "template", "email template", "email templates", *(("changes",) if verb in ("make", "change") else ())), names=names, lead=lead, most=6))  # ten lines with the preview above it


LIVE = "Real people get it at once, as this form sends it already."
NO_CONTACT = "As the form is set, nobody gets the confirmation yet: it goes to the contact an answer becomes, and this form makes none. Ask me to set that up."
MAKE_CONTACTS = "The form has to make a contact of each answer, or nobody gets the confirmation. Ask me to set that up."
SWITCHED_OFF = "Nobody gets the {} until you turn on its sending: I say how after this."
TURN_ON = "Turn on the sending of the {} on the form. Say \"details\" for where."
PARTS = {"Subject": "subject", "HtmlValue": "text", "Body": "plain-text copy", "IsActive": "being active"}


def not_as_sent(label: str, wrong: dict) -> str:
    import onequestion
    return f"The email {label} is there, and its {onequestion.listed([PARTS.get(k, 'settings') for k in wrong])} came out different from what I sent."


def details(full: list[str]) -> str:
    return "\n\n".join(x.strip() for x in full if x and x.strip()) + "\n"


def file_of(file) -> pathlib.Path:
    import builtreply
    return builtreply.file_of(file)


def ask_for_all(file) -> str:
    """How the chat shows the full words, before the yes and after it."""
    import chatbuild
    return f"When they ask for the details, or for every one: python3 {shlex.join([str(pathlib.Path(chatbuild.__file__).resolve()), 'details', str(pathlib.Path(file).resolve())])} prints them. Tell them what they ask about, in their words"


def after(state: dict, first: list[str]) -> list[str]:
    """first: what comes before the steps in the words it has already: a line that was left out, a staff notice that does not send yet."""
    import onequestion
    import whichorg
    org, done = str(state.get("org") or "your org").split(", through ")[0], [r for r in state["requests"] if r["kind"] != "read" and r.get("object") == "EmailTemplate"]
    short, name = state.get("short") or {}, lambda r: str(r["body"].get("Name") or r.get("say", "").removeprefix("The email template ").partition(":")[0])
    said = [f"I {how} the email{'' if len(some) == 1 else 's'} {onequestion.listed(some)}." for how, some in (("made", [name(r) for r in done if r["kind"] != "update"]), ("changed", [name(r) for r in done if r["kind"] == "update"])) if some]
    forms = [r for r in state["requests"] if r["kind"] == "update" and r not in done]
    said += [f"The form {onequestion.listed(short.get('forms') or ['']) if short.get('forms') else ''} uses {'it' if len(done) < 2 else 'them'} now.".replace("  ", " ")] if forms else []
    top = [" ".join([f"In {org}{whichorg.after(state)}:", *said]), *first, *filter(None, [plainyes.not_acted_on(state.get("beside"))])]
    todo = [*(short.get("todo") or []), TRY_IT]
    for n in range(min(STEPS, len(todo)), -1, -1):
        left = len(todo) - n
        out = [*top, *([STILL if short.get("live") else HEAD, *(f"- {x}" for x in todo[:n])] if n else []), f"Say \"details\" for {left} more to do, and field names, values and settings." if left else FOR_ALL]
        if len(out) <= LINES and sum(map(onequestion.count, out)) <= WORDS:
            break
    return out
