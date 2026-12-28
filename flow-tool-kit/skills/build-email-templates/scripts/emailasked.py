"""What a person asked for, from the options of chatemail.py: kept from one command to the next, and put into what each email is asked to say. Python 3 standard library only."""
from __future__ import annotations

import json
import re
import shlex
import time

import emailedit  # noqa: E402
import emaillook  # noqa: E402
import emailways  # noqa: E402
from emailblanks import no_blank  # noqa: E402
import ownfile  # noqa: E402
import emailbuild as eb  # noqa: E402
import emailplan as ep  # noqa: E402
from emailbase import ADDRESS, AN_EMAIL, A_CONTACT, A_NUMBER, A_PHONE, AskThem, CALL, COMMAND, NUMBER, ON_FORM, ToFix, WORDS, again, command_file, in_quotes, words


REMEMBERED = ("plans", "catalog", "brand", "config", "instance_url", "connector", "emails", "form", "design", "canvas", "choices", "choices_as", "show", "between", "person", "staff_to", "use_resume", "contact",
              "fill", "skills", "words", "no_list_field", "source_dir", "build_dir", "form_id", "not_a_notice", "subject", "heading", "body", "add", "keep_answer", "let_go", "change_words", "redraw", "also", "order", *emailways.ALL)
ADDED_TO, IN_PLACE = ("choices", "show", "person", "fill", "not_a_notice", "add", "keep_answer", "let_go", "change_words", *emailways.ALL), ("subject", "heading", "body")
ASKED_FOR = ("choices", "choices_as", "show", "between", "subject", "heading", "body", "add", "words", "contact", "fill", "keep_answer", "let_go", "change_words", "redraw", "use_resume", "also", "order", *emailways.ALL)  # what is in the org once it is done


def recall(args) -> None:
    """`all` with no --emails and no plan goes on with the last one for this --out: what it was given, and what is given now besides (issue 732: every run was the whole command typed
    again, and an option was looked for in --help). An answer, a fill or a line is added; anything else takes the place of what was there."""
    at = None if args.emails or args.plans else command_file(args)
    kept = json.loads(at.read_text(encoding="utf-8")) if at and at.exists() else {COMMAND: {}}
    had = kept[COMMAND]
    if not args.rows:  # it was answered with that draft
        had = {k: v for k, v in had.items() if k != "also"}
    args.drafted = [] if kept.get("done") else kept.get("drafted") or []
    if kept.get("done"):  # all of that is in the org: what is asked for now is this alone (issue 762)
        blank = ("add", "body") if args.fill or args.contact else ()  # what goes in a line that was left out: the line is in the words they gave then
        had = {k: v for k, v in had.items() if k not in ASKED_FOR or k in blank}
        said = {ep.for_email(x)[0] for k in ("choices", "show", "subject", "heading", "body", "add", "change_words", *emailways.ALL) for x in getattr(args, k) or []}
        if said and None not in said and not args.staff_to and not args.contact and not args.fill and had.get("emails"):
            had["emails"] = ",".join(u for u in had["emails"].split(",") if u.strip() in said) or had["emails"]
    for k, other in (("keep_answer", "let_go"), ("let_go", "keep_answer")):  # what they say now of an answer takes the place of what they said before
        had[k] = [x for x in had.get(k) or [] if x not in (getattr(args, other) or [])]
    had = in_place_of(had, args)
    for k in (k for k in REMEMBERED if k in had):
        now = getattr(args, k)
        if k in ADDED_TO:
            setattr(args, k, list(dict.fromkeys([*(had[k] or []), *(now or [])])) or None)
        elif k in IN_PLACE:
            new = {ep.for_email(x)[0] for x in now or []}
            setattr(args, k, [*(x for x in had[k] or [] if now is None or None not in new and ep.for_email(x)[0] not in new), *(now or [])] or None)
        elif not now:
            setattr(args, k, had[k])


CHANGES = ("change_words", *emailways.ALL)  # what is done to the words of an email, each to the ones it names
SAME_KIND = {k: ("bold", "plain") for k in ("bold", "plain")} | {k: ("picture", "no_picture") for k in ("picture", "no_picture")}


def target(k: str, text: str) -> tuple[str | None, str]:
    """(the one email it is for, the words it is done to), as two asks are compared: with no quotes, no stop at the end, in capitals or not."""
    use, what = ep.for_email(text)
    words = what.partition("=>")[0]
    return use, re.sub(r"[\s.!?,;:]+$", "", emailedit.alike(" ".join(words.split())).strip("\"' ")).casefold()


def same_target(a: tuple, b: tuple) -> bool:
    return a[1] == b[1] and (a[0] == b[0] or None in (a[0], b[0]))


def taken_out(k: str, text: str) -> bool:
    return k == "change_words" and not text.partition("=>")[2].strip().strip("\u201c\u201d\"")


def in_order(had: dict) -> list[list[str]]:
    """[[which option, its text]] of every change, in the order they were asked for."""
    out = [x for x in had.get("order") or [] if x[1] in (had.get(x[0]) or [])]
    return [*out, *([k, text] for k in CHANGES for text in had.get(k) or [] if [k, text] not in out)]


def in_place_of(had: dict, args) -> dict:
    """Every change that was asked for, in the order it was, with the new ones: `args.order`, and each option's own list. What is put in is one more each time, at the same place too, and is taken out by
    its own words (--change "<them>=>"); a state of some words (a link, bold, a place) is the last one that was said, and so are new words for the same ones (issue 773: "make it a link", then "no, to
    this page", was a stop; and a second list item took the place of the first)."""
    every = in_order(had)
    before = list(every)  # each is asked for in the order it came, and what is put in stands right by the words it names, so the newest is the nearest to them, with a yes in between or not (issue 784)
    for k, text in in_order({k: getattr(args, k, None) or [] for k in CHANGES} | {"order": getattr(args, "order", None)}):
        mine = target(k, text)
        if k in ("after", "below") or "=>" not in text and k == "change_words":
            if [k, text] not in every:
                every.insert(as_typed(every, before, k, mine), [k, text])
            continue
        if k == "change_words" and (put := in_a_new_line(every, text, mine)) is not None:
            every = put
            continue
        alike_ones = [x for x in every if x[0] in SAME_KIND.get(k, (k,)) and k not in ("after", "below") and same_target(target(*x), mine)]
        if k == "change_words" and alike_ones:  # in the place of the one before it; what was asked for on those words since is on these
            at = every.index(alike_ones[0])
            gave = ep.for_email(alike_ones[0][1])[1].partition("=>")[2].strip().strip("\u201c\u201d\"")
            new = ep.for_email(text)[1].partition("=>")[2].strip().strip("\u201c\u201d\"")
            later = [x for x in every[at + 1:] if x not in alike_ones]
            if gave and new:
                later = [[of, x if of in ("change_words", "picture", "no_picture") else renamed(of, x, mine[0], gave, new)] for of, x in later]
            every = [*(x for x in every[:at] if x not in alike_ones), [k, text], *later]
        else:
            every = [*(x for x in every if x not in alike_ones), [k, text]]
        if taken_out(k, text):  # they go, and what was to be done to them with them
            every = [x for x in every if x[0] in ("change_words", "after", "below", "picture", "no_picture") or not same_target(target(*x), mine)]
        elif k != "change_words":
            every = [x for x in every if not (taken_out(*x) and same_target(target(*x), mine))]
    args.order = every
    for k in CHANGES:
        setattr(args, k, list(dict.fromkeys(text for of, text in every if of == k)) or None)
    return {k: v for k, v in had.items() if k not in (*CHANGES, "order") and (v or not isinstance(v, list))}


def as_typed(every: list[list[str]], before: list[list[str]], k: str, mine: tuple) -> int:
    """Where in the order something new is put in: at its end, but before the others of this same command, so that two of them at one place come out in the order they were typed. One that names words of
    another one goes after that one, and nothing goes before a change or a move, which its words may rest on."""
    at = len(every)
    for n in range(len(every) - 1, -1, -1):
        of, text = every[n]
        if every[n] in before or of in ("change_words", "move") or k not in ("after", "below"):
            break
        if of in ("after", "below") and mine[1] and mine[1] in re.sub(r"\s+", " ", emailedit.alike(ep.for_email(text)[1].partition("=>")[2])).casefold():
            break
        at = n if of == k else at
    return at


def in_a_new_line(every: list[list[str]], text: str, mine: tuple) -> list[list[str]] | None:
    """A change to a whole sentence or a line that they asked for just now, and that is in the draft alone: it is asked for in the new words, or no more, and what was to be done to its words with it."""
    new = ep.for_email(text)[1].partition("=>")[2].strip()
    for n, (k, x) in enumerate(every):
        if k not in ("after", "below"):
            continue
        use, what = ep.for_email(x)
        anchor, _, rest = what.partition("=>")
        if same_target((use, target(k, rest)[1]), mine):
            has = lambda words, one: bool(one[1]) and one[1] in words
            gone = [y for y in every[n + 1:] if has(mine[1], target(*y)) and not has(target(k, new)[1], target(*y))]
            return [*every[:n], *([[k, f"{use}:" * bool(use) + f"{anchor}=>{new}"]] if new else []), *(y for y in every[n + 1:] if y not in gone)]
    return None


def renamed(k: str, text: str, use: str | None, old: str, new: str) -> str:
    """An ask on words that have a new wording, on that one."""
    of, what = ep.for_email(text)
    if None not in (of, use) and of != use:
        return text
    words, arrow, rest = what.partition("=>")
    if k == "link" and not rest.strip():
        return text  # the words are the address
    put = emailedit.in_words(words, old, new) if words.strip() else None
    under = emailedit.in_words(rest, old, new) if k == "move" and rest.strip() else None
    if put is None and under is None or emailedit.in_words(words, new, new) is not None and put is None:
        return text
    return (f"{of}:" if of else "") + (put if put is not None else words) + arrow + (under if under is not None else rest)


SAME_ASK = 10 * 60  # seconds in which another command is still the same ask, where nothing was sent


def remember(args) -> None:
    """And from when on an answer is of this ask: what a change rests on is read for each new one (chatemail.of_now). After a yes that is now; before one, what came a few minutes ago is of it."""
    at, now = command_file(args), time.time()
    kept = json.loads(at.read_text(encoding="utf-8")) if at.exists() and ownfile.ours(at) else {}
    since = kept.get("asked_at") or 0
    since = now if kept.get("done") else max(since, now - SAME_ASK) if not (args.rows or getattr(args, "row", None)) else since
    args.asked_at, args.made = since, kept.get("made") or []
    args.put_in = kept.get("put_in") or []
    if kept.get("done"):
        args.put_in = list(dict.fromkeys([*args.put_in, *(ep.for_email(x)[1].partition("=>")[2].strip() for x in (kept.get(COMMAND) or {}).get("after") or [])]))
    args.left = {k: v for k, v in kept.items() if k != "left"} if kept.get("done") else kept.get("left")  # as the last yes left it: what a no to this ask goes back to (declined)
    args.good = {} if kept.get("done") else kept.get("good") or {}  # the changes that came to a question: what a refused one is put back to
    ownfile.put(at, {"done": False, "good": args.good, "asked_at": since, "made": args.made, "put_in": args.put_in, "drafted": getattr(args, "drafted", None) or [], "left": args.left, COMMAND: {k: v for k in REMEMBERED if (v := getattr(args, "choices_said" if k == "choices_as" else k))}})


def declined(at) -> None:
    """After a no: what is asked for next is asked for on its own. The command is as the last yes left it; where nothing was written yet, which emails and which form, and nothing of the draft."""
    if at.exists() and ownfile.ours(at):
        kept = json.loads(at.read_text(encoding="utf-8"))
        if not kept.get("done"):
            ownfile.put(at, kept.get("left") or {"done": False, "made": kept.get("made") or [], COMMAND: {k: v for k, v in kept[COMMAND].items() if k not in ASKED_FOR}})


def drafted_now(args, uses: list[str]) -> None:
    """The emails of this question that are drawn, and no change to one the org has: what they ask for next is in that draft, whatever the form names."""
    at = command_file(args)
    if at.exists():
        kept = json.loads(at.read_text(encoding="utf-8"))
        ownfile.put(at, {**kept, "drafted": uses, "good": {k: v for k in (*CHANGES, "order") if (v := kept[COMMAND].get(k))}})


def put_back(args) -> None:
    """After a stop that names no one ask: the changes are the ones that came to a question before, and nothing of this command is tried again with the next one."""
    at = command_file(args)
    if at.exists():
        kept = json.loads(at.read_text(encoding="utf-8"))
        ownfile.put(at, {**kept, COMMAND: {**{k: v for k, v in kept[COMMAND].items() if k not in (*CHANGES, "order")}, **(getattr(args, "good", None) or {})}})


def refused(args, k: str, fits) -> None:
    """One ask that cannot be done is not tried again; the others of its command are, and what stood in its place before it does again."""
    at = command_file(args)
    if at.exists():
        kept = json.loads(at.read_text(encoding="utf-8"))
        held, good = kept[COMMAND].get(k) or [], (getattr(args, "good", None) or {}).get(k) or []
        gone = [x for x in held if fits(x)]
        left = [x for x in held if x not in gone]
        left += [x for x in good if x not in held and any(same_target(target(k, x), target(k, y)) for y in gone)]
        kept[COMMAND][k] = left
        ownfile.put(at, kept)


def said_so_far(args) -> list[str]:
    """Every change asked for in this ask that could not be shown to be all there is, as it is typed; none of it is tried again by itself."""
    out = []
    for k in ("change_words", *emailways.ALL):
        out += [f"--{'change' if k == 'change_words' else k.replace('_', '-')} {shlex.quote(x)}" for x in getattr(args, k, None) or []]
    put_back(args)
    return out


def drop_asked(args, texts) -> None:
    """An answer that is no question of the form is not asked for again: the one that takes its place is added."""
    at = command_file(args)
    if texts and at.exists():
        kept = json.loads(at.read_text(encoding="utf-8"))
        had = kept[COMMAND]
        ownfile.put(at, {**kept, COMMAND: {k: v for k, held in had.items() if (v := [x for x in held if x not in texts] if k in ("show", "choices") else held)}})


EVERY = "all"  # --show staff:all: every answer of every section
OTHER = ": tell me if someone else should get it."
NOBODY = "Nobody is named to get the staff notice yet, so its email alone is made here. Still open: who gets it. Its flow's file comes once that is known, and until then no staff notice goes out."


def staff_list(args) -> bool:
    """Whether they listed what the staff notice shows, with --show or --choices, for it alone or for both emails: then it shows that, and no contact answers besides (issue 732)."""
    asked = [words.strip().lower() for email, words in map(ep.for_email, [*(args.show or []), *(args.choices or [])]) if email in (None, "", "staff")]
    return bool(asked) and EVERY not in asked


def staff_every(args) -> bool:
    """Whether they asked for every answer in the staff notice."""
    return any(words.strip().lower() == EVERY and email in (None, "", "staff") for email, words in map(ep.for_email, [*(args.show or []), *(args.choices or [])]))


def by_field(args, k: str, text: str, new: str) -> None:
    """An answer in new words is written by its field: "{{First name}}" would go out as those very letters (issue 773)."""
    if wrong := next((m[0] for m in re.finditer(r"\{\{+([^{}]*)\}\}+", new) if not re.fullmatch(r"\s*[A-Za-z][\w.]*\s*", m[1])), None):
        refused(args, k, lambda x: x == text)
        raise ToFix(f"an answer is written by the name of its field, {{{{Contact1_First_Name__c}}}} for one, not {wrong!r}. The fields are in the form's design, or in what this chat read of the form")


def words_given(args, uses: list[str], every: list[str] | None = None) -> dict:
    """{email: its words as they gave them}: --subject, --heading, --body and --add, over those of --words. One with no email before it is for the confirmation and the staff notice, or for the
    emails there are where they are neither. `every`: the emails of all the plans of this build, where these are one plan's."""
    of_these = [x for x in every or uses if x not in ep.SHARED] or every or uses
    out = {u: dict(e) for u, e in ((eb.read_json(args.words, "words") if args.words else None) or {}).items() if u in uses and isinstance(e, dict)}
    for option in ("subject", "heading", "body", "add"):
        said: dict = {}
        for text in getattr(args, option, None) or []:
            use, what = ep.for_email(text)
            if use and use not in uses:
                if every:
                    continue  # another plan of this build has it
                raise ValueError(f"--{option} {text!r} is for the {use} email, and --emails does not name it: {', '.join(uses)}")
            by_field(args, option, text, what)
            for u in [use] if use else [x for x in uses if x in of_these]:
                said.setdefault(u, []).extend(emaillook.in_paragraphs(what) if option in ("body", "add") and not what.lstrip().startswith("<") else [what.strip()])
        for u, what in said.items():
            out.setdefault(u, {})[option if option != "body" else "opening" if u == "staff" else "paragraphs"] = what[-1] if option in ("subject", "heading") else what
    return out


def changes_said(args) -> list[tuple[str | None, str, str]]:
    """[(the one email it is for, the words now, the new words)] from --change "confirmation:two weeks=>three weeks"; nothing after the arrow takes them out."""
    return [one_change(args, text) for text in getattr(args, "change_words", None) or []]


def one_change(args, text: str) -> tuple[str | None, str, str]:
    use, what = ep.for_email(text)
    old, arrow, new = what.partition("=>")
    if not arrow or not old.strip():
        raise ToFix(f"--change takes the words the email has now, an arrow and the new words, not {text!r}", '--change "<the words now>=><the new words>"')
    by_field(args, "change_words", text, new)
    if tag := re.search(r"<(a|b|strong)\b", new, re.I):  # live: a link was tried so, and the script was read to find another way (issue 773)
        how = "link" if tag[1].lower() == "a" else "bold"
        drop_changes(args, old)
        raise ToFix(f"--change takes words alone. To make words {'a link' if how == 'link' else 'bold'} there is --{how}", emailways.OPTIONS[how][0])
    return use, old.strip().strip("\u201c\u201d\""), new.strip().strip("\u201c\u201d\"")


def one_way(args, k: str, text: str) -> tuple[str | None, object]:
    """(the one email it is for, what is asked), of one of the options of emailways.py: [words, where they lead], words, or the brand kit's picture."""
    of, what = ep.for_email(text)
    old, arrow, new = (x.strip().strip("\u201c\u201d\"") if x != "=>" else x for x in what.partition("=>"))
    if not old or k in ("after", "below") and not new or k in ("bold", "plain", "no_picture") and arrow:
        refused(args, k, lambda x: x == text)
        raise ToFix(f"--{k.replace('_', '-')} takes {emailways.OPTIONS[k][0].partition(' ')[2]}, not {text!r}", emailways.OPTIONS[k][0])
    if k in ("after", "below"):
        by_field(args, k, text, new)
    if k == "picture" and old.casefold() not in ("logo", "banner"):
        refused(args, "picture", lambda x: x == text)
        raise ToFix(f"--picture takes logo or banner, the brand kit's, not {old.casefold()!r}. Any other picture goes into the brand kit first", emailways.OPTIONS["picture"][0])
    return of, {"role": old.casefold(), "below": new} if k == "picture" else [old, new] if k in emailways.TWO else old


def steps_said(args, use: str) -> list[list]:
    """[[what is done, what to]] in one email, in the order it was asked for (emailedit.steps_of)."""
    out = []
    for k, text in in_order({k: getattr(args, k, None) for k in (*CHANGES, "order")}):
        if k == "change_words":
            of, old, new = one_change(args, text)
            out += [["change", [old, new]]] if of in (None, use) else []
        else:
            of, one = one_way(args, k, text)
            out += [[k, one]] if of in (None, use) else []
    return out


def asks_of(args, use: str, words: dict, questions: list[dict]) -> dict:
    """What was asked for in one email the org has, and nothing else: the rest of it stays as it is (emailedit.py, issue 762)."""
    return {**{k: words[k] for k in ("subject", "heading") if words.get(k)}, "steps": steps_said(args, use),
            "paragraphs": words.get("paragraphs") or words.get("opening") or ([words["body"]] if isinstance(words.get("body"), str) else words.get("body") or []), "opening": use == "staff",
            "add": words.get("add") or [], "show": [q["field"] for q in questions if not q.get("in") or use in q["in"]], "only": use == "staff" and staff_list(args),
            "texts": [*([args.contact] if args.contact else []), *fills(args).values()], "again": bool(args.choices_said), "contact": args.contact if use != "staff" else None,
            "put_in": getattr(args, "put_in", None) or [], "use": use, "keep": {k: "" if is_address(k) else f"{in_words_of(args, k)} {{{{{k}}}}}" for k in told_of(args.keep_answer, use)}, "let": told_of(args.let_go, use)}


def told_of(option, use: str) -> list[str]:
    """What they said to keep, or to let go, of one email: an answer's field, or where a link or a picture leads."""
    return [what.strip() for of, what in map(ep.for_email, option or []) if of in (None, use)]


def is_address(text: str) -> bool:
    return not re.fullmatch(r"\w+", text)


def in_words_of(args, field: str) -> str:
    if ep.bare(field) == "Name":
        return "The number of the submission:"
    return ep.asked_in_words({"label": "", **(getattr(args, "asked_names", None) or {}).get(ep.bare(field), {}), "field": field})


def stay_or_go(args, open_ones: list[tuple[str, str, str, str]]) -> AskThem:
    """The one question about what new words leave out: [(the email, what it is, the field or the address, its words)]."""
    asks, one = [], len(open_ones) == 1
    if where := [x for x in open_ones if x[1] == emailedit.WHERE]:  # a link's words are an address, and it leads to another one
        said = "; ".join(f"in the {ON_FORM.get(use, 'staff notice')}, the link on \"{words}\" leads to {key}" for use, _, key, words in where)
        elsewhere = [f"--change {shlex.quote(use + ':' + key + '=>')}" + '"<where it leads>"' for use, _, key, _ in where]
        as_it_is = [f"--keep-answer {shlex.quote(use + ':' + key)}" for use, _, key, _ in where]
        return AskThem(f"One thing first: with the new words, {said}. Where should {'it' if len(where) == 1 else 'each'} lead?",
                       f"ask it, and end the turn. To another address: {again(args, *elsewhere)}. It stays as it is: {again(args, *as_it_is)}")
    for use in dict.fromkeys(u for u, *_ in open_ones):
        said = [in_words_of(args, key).rstrip(":") + (f" {words}" if words else "") if what == emailedit.ANSWER else f"a {what} to {key}" + (f" (\"{words}\")" if words else "") if what == "link" else f"\"{words}\"" if what == emailedit.WORDS else f"a picture, {words or key}"
                for u, what, key, words in open_ones if u == use]
        asks.append(f"the {ON_FORM.get(use, 'staff notice')} shows {' and '.join(said)} now, and the new words do not")
    keep, drop = ([f"--{how} {shlex.quote(f'{use}:{key}')}" for use, _, key, _ in open_ones] for how in ("keep-answer", "let-go"))
    return AskThem(f"One thing first: {'; '.join(asks)}. Should I keep {'it, as a line of its own' if one else 'them, each as a line of its own'}, or leave {'it' if one else 'them'} out?",
                   f"ask it, and end the turn. They want to keep {'it' if one else 'them'}: {again(args, *keep)}. They want {'it' if one else 'them'} out: {again(args, *drop)}."
                   + ("" if one else " Some of each: one option for each of them, in one command.") + " Other words that have it in them: the same command with the new --body, --heading or --subject")


def changed_words(args, plan: dict, uses: list[str], edits: set) -> dict:
    """The plan with each --change in the words of an email that is not in the org yet. One that no email of this run has is said, with what they do say."""
    emails, late = dict(plan["emails"]), {}
    for u in uses:
        steps = steps_said(args, u) if u in emails and u not in edits else []
        if any(k != "change" for k, _ in steps):
            first = next(n for n, (k, _) in enumerate(steps) if k != "change")
            beside = [x[0] for k, x in steps if k in ("after", "below")] + [x[1] for k, x in steps if k == "move"]
            late[u] = [x for n, (k, x) in enumerate(steps) if k == "change" and (n > first or not x[1] and any(y and (x[0].casefold() in y.casefold() or y.casefold() in x[0].casefold()) for y in beside))]
            emails[u] = {**emails[u], "ways": {"steps": [x for x in steps if x[0] != "change" or x[1] in late[u]]}}  # put in the email once it is drawn (emailbuild.build)
    for only, old, new in changes_said(args):
        found = bool(edits & ({only} if only else set(uses)))  # looked for in the org's own email when it is changed
        mine = [u for u in uses if u in emails and u not in edits and only in (None, u)]
        if any([old, new] in late.get(u, []) for u in mine):
            found, mine = True, [u for u in mine if [old, new] not in late.get(u, [])]
        every = [str(x) for u in mine for x in (emails[u].get("subject") or "", emails[u].get("heading") or "", *(emails[u].get("body") or []))]
        loose = not any(emailedit.in_words(x, old, new) is not None for x in every) and sum(emailedit.in_words(x, old, new, True) is not None for x in every) == 1  # in other letters, in one place alone
        for u in mine:
            e = dict(emails[u])
            for k in ("subject", "heading"):
                if (put := emailedit.in_words(str(e.get(k) or ""), old, new, loose)) is not None:
                    e[k], found = put, True
            body = [emailedit.in_words(str(x), old, new, loose) for x in e.get("body") or []]
            found = found or any(x is not None for x in body)
            e["body"] = [y for x, y in zip(e.get("body") or [], [b if b is not None else x for x, b in zip(e.get("body") or [], body)]) if str(y).strip()]
            emails[u] = e
        if not found:
            if only in (None, "confirmation") and "confirmation" in mine and re.match(r"(?:We received|Thank you for) your ", old, re.I):  # a sentence of our own, put in once a blank left the email with too little (without_blanks)
                args.__dict__.setdefault("not_there_yet", []).append([False, old, new])
                continue
            in_none(args, emails, uses, only, old)
    return {**plan, "emails": emails}


def in_none(args, emails: dict, uses: list, only, old: str) -> None:
    drop_changes(args, old)
    raise ToFix(f"\"{old}\" is in none of these emails. They say: " + " / ".join(eb.plain(str(x)) for u in uses if isinstance(emails.get(u), dict) and u in eb.USES and only in (None, u) for x in (emails[u].get("subject"), emails[u].get("heading"), *(emails[u].get("body") or []))),
                '--change "<the words as they are there>=><the new words>"')


def drop_way(args, k: str, old: str) -> None:
    """The same of one of the other ways to change an email."""
    refused(args, k, lambda x: old.casefold() in x.casefold())


def drop_changes(args, old: str | None = None) -> None:
    """A change of words nothing has is not tried again with the one that takes its place."""
    refused(args, "change_words", lambda x: old is None or old in x)


def fills(args) -> dict:
    """{a blank as the words have it: what goes there} from --fill "[start date]=June 3"."""
    out = {}
    for text in getattr(args, "fill", None) or []:
        blank, _, words = str(text).partition("=")
        if not words.strip() or not eb.PLACEHOLDER.fullmatch(blank.strip()):
            raise ValueError(f"--fill takes the blank as it is written and the words for it, such as \"[start date]=June 3\", not {text!r}")
        out[blank.strip().casefold()] = words.strip()
    return out


LEFT = "**Left out:**"  # how the reply marks a line that is not in an email, so nobody misses it


def left_line(blank: str, kind: str, line: str, use: str) -> str:
    """What the reply says once the email is there without a line of theirs: the line, and the one sentence that adds it."""
    where, name = f"the {ON_FORM.get(use, 'staff notice')}", blank.strip("[]")
    if not blank:
        return f"{LEFT} {where} says nobody to write to with questions. To add it, say: \"Questions go to\", and the address."
    return f"{LEFT} \"{line}\" is not in {where}. To add it, say: \"The {name} is\", and {'what it is' if kind == WORDS else 'the ' + kind}."


def without_blanks(args, plan: dict) -> dict:
    """The plan with no blank ([program contact]) left in its emails: filled with what they said (--contact, --fill), or with the address the form itself gives;
    else the sentence is left out and the one question asks for it (args.blanks). Never a stop of its own: the build ran three times for one address (issue 732)."""
    emails, given = dict(plan.get("emails") or {}), fills(args)
    form = str((plan.get("template") or {}).get("Name") or "")
    ours, waits = [f"We received your {ep.as_read(form, plan)}.", f"Thank you for your {ep.as_read(form, plan)}."], args.__dict__.pop("not_there_yet", [])
    contact = args.contact or ep.write_to(plan, {})
    asks, fill_with, open_ones, left_lines = (args.__dict__.setdefault(k, []) for k in ("blanks", "fill_with", "open_ones", "left_lines"))

    def put(text: str) -> str:
        def words(m):
            number = A_PHONE.search(m[0]) and not AN_EMAIL.search(m[0]) or CALL.search(eb.plain(text[:m.start()]) or "")
            fits = bool(contact) and A_CONTACT.search(m[0]) and (bool(A_NUMBER.fullmatch(contact.strip())) if number else not (AN_EMAIL.search(m[0]) and "@" not in contact))
            if m[0].casefold() in given:
                return given[m[0].casefold()]  # exactly as they typed it
            its = contact if fits else None
            if its and not args.contact:
                asks.append(f"Where the words have {m[0]}, the email says {its}, the address the form itself gives.")
            return ep.mid_sentence(its, eb.plain(text[:m.start()])) if its else m[0]
        return eb.PLACEHOLDER.sub(words, text)

    def cut(text: str) -> str:
        """The paragraph without each sentence that still has a blank, nor the short question that only led to it ("Questions?")."""
        if not (left := eb.PLACEHOLDER.findall(eb.plain(text))):
            return text
        if (out := no_blank(text)) == text:
            return text  # it cannot be taken out for certain: the build stops and says what to ask
        for blank in dict.fromkeys(left):
            to_write = A_CONTACT.search(blank) and not (A_PHONE.search(blank) and not AN_EMAIL.search(blank))
            fill_with.append('--contact "<what they say>"' if to_write else f"--fill {in_quotes(blank + '=<what they say>')}")
            kind = NUMBER if A_PHONE.search(blank) and not AN_EMAIL.search(blank) else ADDRESS if A_CONTACT.search(blank) else WORDS
            asks.append(f"The words leave out {'a phone number' if kind == NUMBER else 'who to write to'} ({blank}), so that sentence is not in the email yet." if kind != WORDS else
                        f"The words have a blank, {blank}, so that sentence is not in the email yet.")
            open_ones.append({"blank": blank, "kind": kind, "contact": bool(to_write), "asked": asks[-1]})
            left_lines.append(left_line(blank, kind, eb.plain(text), use))
        return out
    for use in [u for u in emails if u in eb.USES and isinstance(emails[u], dict)]:
        e, so_far = dict(emails[use]), [len(x) for x in (asks, fill_with, open_ones, left_lines)]
        first = {"subject": ours[0].rstrip(".") if use == "confirmation" else f"New {form}" if use == "staff" else form,
                 "heading": "Thank you" if use == "confirmation" else f"New {form}" if use == "staff" else form}
        for k in first:
            e[k] = cut(put(str(e[k]))) or first[k] if e.get(k) else e.get(k)
        if e.get("body"):
            was = [e["body"]] if isinstance(e["body"], str) else e["body"]
            e["body"] = [x for x in (cut(put(str(x))) for x in was) if x.strip()]
            if use == "confirmation" and e["body"] != was:  # an email of one paragraph is no confirmation: what is certain goes before what is left
                for line in ours:
                    for x in waits:
                        if (new := emailedit.in_words(line, *x[1:], True)) is not None:
                            line, x[0] = new, True
                    if line and eb.paragraphs(e["body"]) < 2:
                        e["body"].insert(0, line)
        if isinstance(e.get("button"), dict):
            button = {k: put(str(v)) for k, v in e["button"].items()}
            e["button"] = button
            if any(cut(v) != v for v in button.values()):
                del e["button"]
        if use == "confirmation" and not args.contact and not eb.CONTACT.search(eb.plain(" ".join([str(e.get("heading") or ""), *map(str, e.get("body") or [])]))) \
                and not (emails.get("letterhead") or {}).get("email"):
            e["contact_later"] = True
            if not any("who to write to" in x for x in asks):
                asks.append("The confirmation says nobody to write to with questions.")
                open_ones.append({"blank": "", "kind": ADDRESS, "contact": True, "asked": asks[-1]})
                left_lines.append(left_line("", ADDRESS, "", use))
                fill_with.append('--contact "<what they say>"')
        if isinstance(e.get("asks"), dict):  # the org's own email: a blank of the design's words is none of it, and one in what they ask for now is
            for held, n in zip((asks, fill_with, open_ones, left_lines), so_far):
                del held[n:]
            e["asks"] = {**e["asks"], **{k: [x for x in (cut(put(str(x))) for x in e["asks"].get(k) or []) if x.strip()] for k in ("paragraphs", "add")}}
        emails[use] = {k: v for k, v in e.items() if v is not None}
    for _, old, _ in (x for x in waits if not x[0]):
        in_none(args, emails, list(emails), None, old)
    if ep.address_in(args.contact) and "confirmation" in emails and not (emails.get("letterhead") or {}).get("email"):
        emails["letterhead"] = {**(emails.get("letterhead") or {}), "email": ep.address_in(args.contact)}
    args.blanks, args.fill_with = list(dict.fromkeys(asks)), list(dict.fromkeys(fill_with))
    args.open_ones = [x for n, x in enumerate(open_ones) if x not in open_ones[:n]]
    return {**plan, "emails": emails}


def addressed(args) -> None:
    """--contact and --staff-to with one whole address each, or a word on what was given: never a piece of it that would do (issue 732: a notice went to be sent to another person's mailbox)."""
    if why := ep.addresses.one_in(args.contact)[1]:
        raise ToFix(f"--contact {args.contact!r}: {why}. Ask them for the one address people write to", '--contact "<who to write to, with that one address>"')
    if bad := [x for x in args.staff_to or [] if not ep.addresses.valid(x)]:
        raise ToFix(f"--staff-to {' and '.join(map(repr, bad))}: one whole address by itself each time, with no name around it. Where it is not certain which, ask them", '--staff-to "<one address>"')
