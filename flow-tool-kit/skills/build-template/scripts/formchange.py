"""What an update changes on a form that is there (issue 694; Claude Code's own question too, issue 701), for the question the person says yes to.

The list comes from the org's own values against the ones that are sent, field by field, never from what the plan was meant to change:
a label nobody asked to change went out unsaid that way. A section keeps its record by what it holds, never by its place alone, so a
question that moved is said to move and not to be taken off.

    kept_with(rows, sections)       which record each section of a page is written on
    unread(requests, ids, rows)     what still has to be read before the list can be made
    lines(...)                      the list itself
    by_claude_code(...)             the same list for a build by Claude Code, which writes every section again and deletes what the plan no longer has
    before_the_yes(...)             the list as each question shows it
    WAY_BACK                        how the person gets back to the form as it is now
"""
from __future__ import annotations

import hashlib
import html
import json
import re

import chatbuild as cb
import fieldmeaning  # the shared folder is on the path: chatbuild puts it there
import recordcomponents
import reusedcomponent
import rulelogic
import samepage
import settingwords
import shortform
from sforg import BuildError

N = cb.N
FORM, COMPONENT, LINK, TITLE = N + "FormConfigJSON__c", N + "FormQualifiedApiName__c", N + "Form_Component__c", N + "Title__c"
# Flow Tool Kit's own default on every new section. A section that holds its own questions never shows it, and the package's own
# template installer empties it too: left there, the form loads a component nobody sees
DEFAULT_COMPONENT = N + "Primary_Contact_Default"
HEAD, REST = "What changes on the form, from what is in your org now:", "Everything else on the form stays as it is."
NOTHING = "Nothing on the form changes: all this sends is what your org has now."
WAY_BACK = "Your org keeps no earlier layout, so there is no undo: the way back is to build an earlier version of the canvas again."
SAVES = "it stays, and saves to a different field from now on:"
SAVED_BEFORE = ("- Answers already saved stay in the old field on their submissions. This update does not copy them to the new one, so a report, an export or a conversion that reads "
                "the new field does not find them there")
NOT_AS_DRAWN = "A reused component shows its own questions, so these will not be as the design shows them:"
REFERS = ("fieldName__r", "Object__r", "Form_Object__r")  # a name under one of these is the org's own, never one the build made up
NO_NEWS = {"QualifiedApiName", "DeveloperName", "position"}  # a generated name, or a place (the order is said once)
UNSEEN = {"tags"}  # a form's own setting that nobody who fills it in or edits it sees
CHOICES = "picklistOptionOverrides"
FEW = 6  # of a new question's choices, or of a new section's questions said with theirs: more are counted
OWN_WORDS = ("customLabelLong", "customLabel", "Label")
WHEN_MISSING = {"widthLarge": "12"}  # what the package draws when a form does not say it, and a build always says
OWN_BOX = {"signaturePad": "it becomes a box people sign by hand", "imageUpload": "it becomes a box for a picture", "fileUpload": "it becomes a box for files"}
WORDS = {"FormConfigJSON": "questions"}


# ---------------------------------------------------------------- a section's own form
def _form(value) -> dict:
    opened = cb.opened_json(cb.whole_form(value))
    return opened if isinstance(opened, dict) else {}


def own_questions(value) -> bool:
    """Whether a section's form asks its own questions, so the component named beside it shows nowhere."""
    return _form(value).get("formSelectionMode") == "custom"


def _component(value) -> str:
    """The org's component a section's form points at, or "" when the section holds its own questions."""
    form = _form(value)
    return str(next((v for k, v in form.items() if cb.bare_key(k) == "formQualifiedApiName" and v), "")) if form.get("formSelectionMode") != "custom" else ""


def _parts(value) -> tuple[list, dict, list]:
    """(its questions in order, its rules by name, everything that is neither)."""
    found, rest = {}, []
    cb.parts_of(_form(value), found, rest)
    return [x for k, x in found.items() if k[0] == "question"], {k[1]: x for k, x in found.items() if k[0] == "rule"}, rest


def _field(question: dict) -> str:
    return cb.filled_in(question).casefold()


def asks(value) -> set[str]:
    """The fields a section's questions fill in."""
    return {_field(q) for q in _parts(value)[0]} - {""}


def asked_on(value, namespace: str | None = None) -> set[tuple[str, str]]:
    """{(the object, the field)} of a section's questions, each without the org's own prefix: two objects can have a field of one name."""
    obj = plain_object(shortform.section_form(value).get("object"), namespace) if value else ""
    return {(obj, plain_field(v, namespace)) for q in _parts(value)[0] for k, v in q.items() if cb.bare_key(k) == "fieldName" and isinstance(v, str) and v} if value else set()


def plain_field(name, namespace: str | None) -> str:
    """One spelling for a field: a package's prefix is part of its name (its Region__c is not the org's own), the org's own prefix is not."""
    name = str(name).rsplit(".", 1)[-1].replace("*__", N).casefold()
    return name.removeprefix(f"{namespace.casefold()}__") if namespace and namespace != N.strip("_") else name


def plain_object(name, namespace: str | None) -> str:
    """An object as two are compared (fieldmeaning.object_key, the one rule), less the org's own prefix, which is no difference."""
    name, own = str(name or ""), f"{namespace}__".casefold() if namespace else ""
    return fieldmeaning.object_key(name[len(own):] if own and name.casefold().startswith(own) else name)


def _one_object(was, now) -> bool:
    """Whether two sections fill in the same object. One that shows a component does not say which, and then the field's name is all there is."""
    if not was or not now or _component(was) or _component(now):
        return True
    return plain_object(shortform.section_form(was).get("object"), None) == plain_object(shortform.section_form(now).get("object"), None)


def _made_up(node) -> set[str]:
    """The names the build made for a form's parts: another place gives another name, and that is no change."""
    node, out = cb.opened_json(node), set()
    if isinstance(node, dict):
        out |= {v for k, v in node.items() if cb.bare_key(k) in ("QualifiedApiName", "DeveloperName") and isinstance(v, str)}
        return out.union(*(_made_up(v) for k, v in node.items() if not k.endswith(REFERS)))
    return out.union(*map(_made_up, node)) if isinstance(node, list) else out


def _plain(node, made: set):
    """A rule or a setting with no made up name in it, so two that say the same are the same."""
    node = cb.opened_json(node)
    if isinstance(node, dict):
        return {cb.bare_key(k): _plain(v, made) for k, v in node.items() if (not k.endswith("__r") or isinstance(cb.opened_json(v), list))
                and v is not None and not (isinstance(v, str) and v in made)}
    return [_plain(x, made) for x in node] if isinstance(node, list) else node


# ---------------------------------------------------------------- which record a section is written on
def _title(record: dict) -> str:
    return " ".join(str(record.get(TITLE) or record.get(N + "Header_Title__c") or "").split()).casefold()


def _alike(row: dict, section: dict) -> float:
    was, now = asks(row.get(FORM)), asks(section.get(FORM))
    named = _component(row.get(FORM))
    return 2 * len(was & now) / len(was | now or {1}) + (2 if named and named == _component(section.get(FORM)) else 0) + (1 if _title(row) and _title(row) == _title(section) else 0)


def kept_with(rows: list, sections: list) -> tuple[list, list]:
    """([each section's record, or None for a new one], the records no section is written on). A section goes on the record that holds its
    questions, its component or its title; what is left is paired in order, as Salesforce cannot move a section to another page."""
    pairs = sorted(((_alike(r, s), -abs(n - m), -m, -n) for n, r in enumerate(rows) for m, s in enumerate(sections)), reverse=True)
    out, used = [None] * len(sections), set()
    for score, _, m, n in pairs:
        if score and out[-m] is None and -n not in used:
            out[-m] = rows[-n]
            used.add(-n)
    left = [r for n, r in enumerate(rows) if n not in used]
    for m, row in enumerate(out):
        if row is None and left:
            out[m] = left.pop(0)
    return out, left


def after_the_rest(requests: list, ids: dict, left: list, sections: list) -> list:
    """The requests, with each section that stays and that the design no longer has put after the design's own: two sections in one place
    would be reordered by the package. A page's leftovers that are after them already are left alone."""
    held, many, last = cb.held_rows(sections), {}, 0
    for n, r in enumerate(requests):
        if r.get("object") == cb.SECTION and r["kind"] != "read":
            page, last = r["step"].split("/")[0], n + 1
            many[ids.get(page)] = (page, many.get(ids.get(page), (page, 0))[1] + 1)
    more = []
    for x in (x for x in left if x["what"] == "section"):
        row = cb.row_of(held, x["id"])
        page, count = many.get(row.get(N + "Form_Template_Page__c"), (None, 0))
        if not page:
            continue
        place = count + 1
        many[row[N + "Form_Template_Page__c"]] = (page, place)
        if float(row.get(cb.PLACE) or 0) <= count:
            step = f"{page}/stays:{place}"
            ids[step] = x["id"]
            more.append({**cb.write(step, cb.SECTION, {cb.PLACE: place}, f"{x['page']}, {x.get('title') or 'untitled'}: it stays, after the sections of the design.", step),
                         "together": "sections", "fix": True})
    return [*requests[:last], *more, *requests[last:]]


# ---------------------------------------------------------------- what has to be read
def _updates(requests: list, ids: dict) -> list:
    return [r for r in requests if r["kind"] == "update" and r.get("object") in cb.TEXTS and r["step"] in ids and not r.get("fix")]


def unread(requests: list, ids: dict, rows: list) -> dict:
    """{object: (the records, the fields)}: what the updates write and no read holds yet."""
    held, out = cb.held_rows(rows), {}
    for r in _updates(requests, ids):
        row = cb.row_of(held, ids[r["step"]])
        # a text the design leaves out is read where it may be emptied (chatbuild.texts_to_read), and is not sent anywhere else
        lacking = [k for k, v in r["body"].items() if k not in row and not (v is None and k.removeprefix(N) in cb.TEXTS[r["object"]])]
        if lacking:
            at = out.setdefault(r["object"], ([], []))
            at[0].append(ids[r["step"]])
            at[1].extend(k for k in lacking if k not in at[1])
    return out


# ---------------------------------------------------------------- in words
def _called(key: str) -> str:
    bare = cb.bare_key(key)
    return WORDS.get(bare) or cb.named_plainly(key)


def _words(value) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value))).split())


def _sentences(value) -> list[str]:
    lines = re.split(r"(?i)</(?:p|li|div|h[1-6])>|<br\s*/?>|\n", str(value))
    return [s for line in lines for s in re.split(r"(?<=[.!?])\s+", _words(line)) if s]


def _none(value) -> bool:
    return value is None or isinstance(value, str) and not value.strip()


def _said(value) -> str:
    if isinstance(value, str) and cb.RECORD_ID.match(value) and re.search(r"\d", value):
        return "a record of your org"  # never an Id
    return "nothing" if _none(value) else "yes" if value is True else "no" if value is False else f"{value:g}" if isinstance(value, (int, float)) else settingwords.in_words(_words(value))


def from_to(name: str, was, now) -> str:
    """One value's change. A long text says only the sentences that go and the ones that come, each whole."""
    if isinstance(was, bool) or isinstance(now, bool):
        was, now = bool(was), bool(now)
    if isinstance(cb.opened_json(was), (dict, list)) or isinstance(cb.opened_json(now), (dict, list)):
        return f"{name} {'added' if _none(was) else 'taken off' if _none(now) else 'changed' + _settings(was, now)}"
    if max(len(_words(was or "")), len(_words(now or ""))) <= 80 and _words(was or "") != _words(now or ""):
        return f"{name} from {_said(was)} to {_said(now)}"
    before, after = _sentences(was or ""), _sentences(now or "")
    gone, new = [s for s in before if s not in after], [s for s in after if s not in before]
    said = [f"takes out {'; '.join(map(_said, gone))}"] * bool(gone) + [f"adds {'; '.join(map(_said, new))}"] * bool(new)
    return f"{name}: " + (" and ".join(said) if said else "the same words, laid out in another way")


def _settings(was, now) -> str:
    """The settings of a stored list of settings that change, by name: " (primary color from ... to ...)"."""
    was, now = cb.opened_json(was), cb.opened_json(now)
    if not isinstance(was, dict) or not isinstance(now, dict):
        return ""
    simple = lambda v: not isinstance(cb.opened_json(v), (dict, list))  # noqa: E731
    keys = [k for k in [*was, *(k for k in now if k not in was)] if not cb.same(was.get(k), now.get(k))]
    said = [from_to(cb.named_plainly(k), was.get(k), now.get(k)) for k in keys if simple(was.get(k)) and simple(now.get(k))]
    return f" ({', '.join(said)})" if said and len(said) == len(keys) else ""


def _question(question: dict) -> str:
    said = cb.said_of("question", question)
    return f"the question for {cb.filled_in(question)}" if said.startswith("a question with no label") else said


def _choices(value) -> list[str]:
    return [x for x in str(value or "").split(";") if x]


def _new_question(question: dict) -> str:
    """A question the form did not ask before, with what a person has to know of it: whether it has to be answered, and its choices."""
    by = {cb.bare_key(k): v for k, v in question.items()}
    shown = cb.opened_json(by.get("picklistOptionSettings"))
    shown = shown if isinstance(shown, dict) else {}
    offered = [str((shown.get(x) or {}).get("label") or x) for x in _choices(by.get(CHOICES))]  # as a person reads them, never the code one is stored as
    listed = "" if not offered else f", with the choices {', '.join(offered)}" if len(offered) <= FEW else f", with a list of {len(offered)} choices{', Other among them' if 'Other' in offered else ''}"
    return f"{_question(question)} ({'required' if by.get('required') in (True, 'true', 1) else 'optional'}{listed}{', with a rule for when it shows' if by.get('conditionalLogic') else ''})"


def _choices_change(was, now) -> str:
    """What becomes of a question's choices. One whose form names none shows its field's own list, whatever is added to it (issue 713)."""
    before, after = _choices(was), _choices(now)
    if not before:
        return f"its choices are fixed on this form from now on ({', '.join(after)}), so one added to the field later does not show here"
    if not after:
        return "its choices are the field's own list from now on"
    gone, new = [x for x in before if x not in after], [x for x in after if x not in before]
    said = [f"loses the choice{'s' if len(gone) > 1 else ''} {', '.join(gone)}"] * bool(gone) + [f"gets the choice{'s' if len(new) > 1 else ''} {', '.join(new)}"] * bool(new)
    return " and ".join(said) or f"the order of its choices is now {', '.join(after)}"


def _question_changes(was: dict, now: dict, was_rules: dict, now_rules: dict, made: set) -> list[str]:
    old, new = ({cb.bare_key(k): v for k, v in q.items() if k != "value" and not k.endswith("__r")} for q in (was, now))
    words = [next((q[k] for k in OWN_WORDS if q.get(k)), None) for q in (old, new)]
    out = [] if cb.same(*words) else [from_to("its words", *words)] if all(words) else [f"its words are now {_said(words[1])}" if words[1] else "its words are the field's own label from now on"]
    for key in dict.fromkeys([*old, *new]):
        if key in NO_NEWS or key == "fieldName" or key in OWN_WORDS:  # its field is said by the caller, its words above
            continue
        a, b = (q.get(key, WHEN_MISSING.get(key)) for q in (old, new))
        if key == "helpTextDisplay" and any(old.get(x) != new.get(x) for x in ("helpText", "helpTextLong")):  # it comes and goes with the help text itself
            continue
        if key == "conditionalLogic":
            a, b = (_plain(rules.get(str(x)), made) if x else None for x, rules in ((a, was_rules), (b, now_rules)))
            out += [] if a == b else [rulelogic.mended()] if rulelogic.mends(a, b) else [f"when it shows {'has a rule now' if not a else 'has no rule any more' if not b else 'changes'}"]
        elif cb.same_json(a, b) or cb.same(a, b) or {str(a), str(b)} <= made:
            continue
        elif key == "required" and {str(x).casefold() for x in (a, b)} <= {"true", "false", "none"}:
            out.append("it becomes required" if str(b).casefold() == "true" else "it becomes optional")
        elif key == CHOICES:
            out.append(_choices_change(a, b))
        else:
            called, known = settingwords.of_question(key)
            out.append(OWN_BOX.get(b) if isinstance(b, str) and b in OWN_BOX else from_to(called, a, b) if known else f"{called} changes")
    return list(dict.fromkeys(out))


def _labels(value) -> dict:
    """{a question's place in _parts: its words}, None for one the form has none for. The org keeps a question's own Label where the opened form does not."""
    stored, found = cb.as_stored(value), {}
    cb.parts_of(_form(value), found, [])
    said = [cb.said_of("question", x, stored.get(k)) for k, x in found.items() if k[0] == "question"]
    return {n: None if x.startswith("a question with no label") else x for n, x in enumerate(said)}


def _pairs(was_form, now_form) -> list[tuple]:
    """[(a question as it was or None, as it will be or None, its place before)], the new ones in their order, then those that go. The same one is the one with the same field and words,
    then the same words (it saves to another field now), then the same field (its words change)."""
    was, now, old, new = _parts(was_form)[0], _parts(now_form)[0], _labels(was_form), _labels(now_form)
    of, left = {}, list(range(len(was)))
    for alike in (lambda n, m: _field(was[n]) == _field(now[m]) and old[n] == new[m], lambda n, m: old[n] and old[n] == new[m], lambda n, m: _field(was[n]) == _field(now[m])):
        for m in (m for m in range(len(now)) if m not in of):
            n = next((n for n in left if alike(n, m)), None)
            if n is not None:
                of[m] = n
                left.remove(n)
    return [(was[of[m]] if m in of else None, q, of.get(m)) for m, q in enumerate(now)] + [(was[n], None, n) for n in left]


def _saves_to(question: dict) -> str:
    return next((str(v).removeprefix("*__").removeprefix(N) for k, v in question.items() if cb.bare_key(k) == "fieldName"), "")


def _refielded(was_form, now_form) -> dict:
    """{the old field: the question as it was} of each question that stays, with its words, and saves to another field."""
    return {_field(a): a for a, b, _ in _pairs(was_form, now_form) if a and b and _field(a) and _field(b) and _field(a) != _field(b)} if was_form and now_form else {}


def replaced(requests: list, ids: dict, sections: list) -> list[str]:
    """The questions that go while another question of their section takes their field, which questions_dropped, going by the field, does not see."""
    held, out = cb.held_rows(sections), []
    for r in (r for r in requests if r["kind"] == "update" and r.get("object") == cb.SECTION and r["step"] in ids and r["body"].get(FORM)):
        was, still = cb.row_of(held, ids[r["step"]]).get(FORM), asks(r["body"][FORM])
        out += [f"{cb.title(r)}: {_question(a)}" for a, b, _ in (_pairs(was, r["body"][FORM]) if was else []) if not b and _field(a) in still]
    return out


def _within(stays: list, now: list) -> list[str]:
    """A section's questions in another order: the one that moves and where to, when one did, so the person can say it back (issue 723). now: the questions as they will be, `stays` their old places."""
    for at in reversed(range(len(stays))):
        rest = stays[:at] + stays[at + 1:]
        if rest == sorted(rest):
            return [f"{_question(now[at])} moves {'after ' + _question(now[at - 1]) if at else 'to the top of the section'}"]
    return ["the order of its questions"]


def form_changes(was_form, now_form, came: set = frozenset()) -> list[str]:
    """What becomes of a section's questions, each by its label. What is taken off, or moved, is said apart (moved, questions_dropped). came: the fields of
    the questions another section asked until now."""
    was_named, now_named = _component(was_form), _component(now_form)
    if was_named != now_named and now_named:
        return [f"it shows {'another component' if was_named else 'a component'} of your org, in place of {'the one before' if was_named else 'its own questions'}"]
    (was, was_rules, was_rest), (now, now_rules, now_rest) = _parts(was_form), _parts(now_form)
    pairs, made = _pairs(was_form, now_form), _made_up(_form(was_form)) | _made_up(_form(now_form))
    out = ["it asks its own questions, in place of a component of your org"] if was_named != now_named else []
    new = [_new_question(b) for a, b, _ in pairs if not a and _field(b) not in came]
    out += [f"it now asks {'; '.join(new)}"] if new else []
    for a, b in ((a, b) for a, b, _ in pairs if a and b):
        other = _field(a) != _field(b)
        changes = [f"{SAVES} {_saves_to(b)}, in place of {_saves_to(a)}"] * other + _question_changes(a, b, was_rules, now_rules, made)
        out += [f"{_question(b)}: {', '.join(changes)}"] if changes else []
    stays = [n for a, b, n in pairs if a and b]
    if stays != sorted(stays):
        out += _within(stays, [b for a, b, _ in pairs if a and b])
    used = [{str(q.get(k)) for q in side for k in q if cb.bare_key(k) == "conditionalLogic"} for side in (was, now)]
    others = [sorted(str(_plain(r, made)) for name, r in rules.items() if name not in names) for rules, names in ((was_rules, used[0]), (now_rules, used[1]))]
    out += [] if others[0] == others[1] else ["a rule on its form"]
    kinds = [{(str(at), str(v)): cb.named_plainly(str(next((k for k in reversed(at) if isinstance(k, str)), ""))) for at, v in rest if at and str(v) not in made}
             for rest in (was_rest, now_rest)]
    its_own = {_saves_to(b) for a, b, _ in pairs if not a}  # a new question's way to the Form Submission is part of the question, and no setting of its own (issue 779)
    kinds[1] = {(at, v): name for (at, v), name in kinds[1].items() if not ("Submission_Field_Map" in at and v.removeprefix("*__").removeprefix(N) in its_own)}
    settings = sorted({name for a, b in (kinds, kinds[::-1]) for k, name in a.items() if k not in b} - UNSEEN)
    out += [f"the settings of its form ({', '.join(settings)})"] if settings and was_named == now_named else []
    if out or cb.same_field(cb.SECTION, FORM, now_form, was_form):
        return out
    unseen = {name for a, b in (kinds, kinds[::-1]) for k, name in a.items() if k not in b} & UNSEEN
    return [] if unseen or came or _plain(_form(was_form), made) == _plain(_form(now_form), made) else ["something in its form other than a question"]


# ---------------------------------------------------------------- a question that moved
def _title_of(request: dict) -> str:
    return request["body"].get(TITLE) or request["body"].get(N + "Header_Title__c") or "a section with no title"


def _named_now(request: dict, held: dict, ids: dict) -> str:
    """A section by its title once this is done. An update sends only what changes, so a title it does not send is the one in the org."""
    row = cb.row_of(held, ids[request["step"]]) if request["kind"] != "create" and request["step"] in ids else {}
    now = {**row, **request["body"]}
    return now.get(TITLE) or now.get(N + "Header_Title__c") or "a section with no title"


def _to_where(request: dict, field: str, new: list, apart: bool) -> str:
    """Where a question goes, as a person finds it: "the end of About you", and its page when that is another one."""
    fields, title = [_field(q) for q in new], _title_of(request)
    at = fields.index(field) if field in fields else 0
    spot = "" if len(fields) < 2 else "the end of " if at == len(fields) - 1 else "the top of " if not at else f"after {_question(new[at - 1])} in "
    return f"{'' if spot.startswith('after') else 'to '}{spot}{f'page {_page(request)}, ' if apart else ''}{title}"


def _page(request: dict) -> str:
    return request["step"].split("/")[0].removeprefix("page:")


def moved(requests: list, ids: dict, sections: list, left: list = (), reused: dict | None = None) -> tuple[dict, list[str], dict]:
    """({a section's step: the fields its questions keep being asked for elsewhere}, a line for each question that moves, {a section's step: the fields of the
    questions that come to it}). reused: shows, as a section that shows a component has no question of its own to read."""
    held, was, now, other, forms = cb.held_rows(sections), {}, {}, {}, {}

    writes = [r for r in requests if r["kind"] != "read" and r.get("object") == cb.SECTION and not r.get("fix")]
    for r in writes:
        old = cb.row_of(held, ids[r["step"]]).get(FORM) if r["step"] in ids else None
        forms[r["step"]] = (old, r["body"].get(FORM))
        was[r["step"]] = {_field(q): q for q in _parts(old)[0]} if old else {}
        other[r["step"]] = set(_refielded(old, r["body"].get(FORM)))
        now[r["step"]] = asks(r["body"][FORM]) | set((reused or {}).get(r["step"]) or ()) if r["body"].get(FORM) else set() if FORM in r["body"] else set(was[r["step"]])
    keep, lines, came, whole = {}, [], {}, {}
    for r in writes:
        step = r["step"]
        for field in [f for f in was[step] if f and (f in now[step] or f in other[step])]:
            keep.setdefault(step, set()).add(field)
        for field, q in ((f, q) for f, q in was[step].items() if f and f not in now[step] and f not in other[step]):
            to = next((x for x in writes if field in now[x["step"]] and field not in was[x["step"]] and _one_object(forms[step][0], forms[x["step"]][1])), None)
            if to:
                keep.setdefault(step, set()).add(field)
                came.setdefault(to["step"], set()).add(field)
                apart = to["step"].split("/")[0] != step.split("/")[0]
                (_, was_rules, _), (new, now_rules, _) = _parts(forms[step][0]), _parts(forms[to["step"]][1])
                there = next((x for x in new if _field(x) == field), None)
                a, b = ({k: v for k, v in (x or {}).items() if cb.bare_key(k) in ASKED_WITH} for x in (q, there))
                changes = _question_changes(a, b, was_rules, now_rules, _made_up(_form(forms[step][0])) | _made_up(_form(forms[to["step"]][1]))) if there else []
                whole.setdefault((step, to["step"]), []).append((len(lines), bool(changes)))
                lines.append(f"- {_question(q)[0].upper()}{_question(q)[1:]} moves {_to_where(to, field, new, apart)}"
                             + ("" if apart else f", from {cb.row_of(held, ids[step]).get(TITLE) or 'another section'}") + "".join(f"; {x}" for x in changes) + "."
                             + (" Salesforce cannot move a section to another page, so it is written again there." if apart and to["step"] not in ids else ""))
    for (step, to), those in whole.items():
        if step.split("/")[0] != to.split("/")[0] and 1 < len(those) == len([f for f in was[step] if f]) and not any(changed for _, changed in those):  # all of a section: one line, not one a question
            for n, _ in those:
                lines[n] = None
            old = cb.row_of(held, ids[step])
            lines[those[0][0]] = f"- The questions of {old.get(TITLE) or old.get(N + 'Header_Title__c') or 'a section with no title'} move to {_on(requests, held, ids, to)}."
    return keep, [*(x for x in lines if x), *_twice(requests, ids, held, left, was, now, forms, came)], came


def _on(requests: list, held: dict, ids: dict, step: str) -> str:
    """The page a section is written on, by its number and the name it has once this is done."""
    page = next((r for r in requests if r["step"] == step.split("/")[0]), {"body": {}, "kind": "create", "step": ""})
    label = page["body"].get(N + "Page_Label__c") or (cb.row_of(held, ids[page["step"]]).get(N + "Page_Label__c") if page["step"] in ids else None)
    said = cb.page_name(int(_page({"step": step})), label)
    return said[:1].lower() + said[1:]


def _shown_too(requests: list, ids: dict, held: dict, row: dict) -> dict | None:
    """The section that shows the same component as this one, which stays: it holds no question of its own to be known by. One that was there before is the same only by its title, as a form may show a component twice."""
    title = lambda x: x.get(TITLE) or x.get(N + "Header_Title__c")  # noqa: E731
    shows = lambda x: "" if own_questions(x.get(FORM)) else x.get(COMPONENT)  # noqa: E731
    for r in requests:
        if r["kind"] != "read" and r.get("object") == cb.SECTION and not r.get("fix"):
            now = {**(cb.row_of(held, ids[r["step"]]) if r["step"] in ids else {}), **r["body"]}
            if shows(row) and shows(now) == shows(row) and (r["step"] not in ids or title(now) == title(row)):
                return r
    return None


def _twice(requests: list, ids: dict, held: dict, left: list, was: dict, now: dict, forms: dict, came: dict) -> list[str]:
    """Each section that stays while the form asks its questions on another page too: one that moves there, or one an earlier release left behind. It is marked, so nothing else says that it stays."""
    import newquestion
    out, of = [], {ids[r["step"]]: r["step"] for r in requests if r.get("object") == cb.PAGE and r["step"] in ids}
    found: dict = {}
    for x in (x for x in left if x["what"] == "section"):
        row = cb.row_of(held, x["id"])
        its = [(q, next((at for at, f in now.items() if _field(q) in f and _one_object(row.get(FORM), forms[at][1] or forms[at][0])), None)) for q in _parts(row.get(FORM))[0] if _field(q)]
        twice = [(q, at) for q, at in its if at]
        if not twice:
            if to := _shown_too(requests, ids, held, row):
                page = of.get(row.get(N + "Form_Template_Page__c"))
                x["twice"] = True
                came.setdefault(to["step"], set()).add(row[COMPONENT])
                found.setdefault((_on(requests, held, ids, page) if page else f"the page {x['page']}", _on(requests, held, ids, to["step"]), to["step"] not in ids, ()), []).append(x.get("title") or "a section with no title")
            continue
        new = [(q, at) for q, at in twice if _field(q) not in was[at]]
        for q, at in new:
            came.setdefault(at, set()).add(_field(q))
        page = of.get(row.get(N + "Form_Template_Page__c"))
        stays, to = _on(requests, held, ids, page) if page else f"the page {x['page']}", twice[0][1]
        some = tuple(_question(q).removeprefix("the question ") for q, _ in twice) if len(twice) < len(its) else ()
        x["twice"] = True
        found.setdefault((stays, _on(requests, held, ids, to), bool(new), some), []).append(x.get("title") or "a section with no title")
    for (stays, goes, comes, some), titles in found.items():
        out.append(f"- {newquestion.on_two_pages(titles, stays, goes, comes, some)}")
    return out


# ---------------------------------------------------------------- the list
def lines(requests: list, ids: dict, rows: list, said: set = frozenset(), library: dict | None = None, moves: list = (), came: dict | None = None) -> list[str]:
    """Each thing the update changes in the org, from the rows read just before the question. said: what the question says it empties, by its
    place and name. library: {a section's step: "asked" while the question asks about a component for it, "reuse" once the yes took it}:
    its form is on a line of its own, and left out once the question's own yes chose the component. moves, came: moved's own."""
    held, library, cleared, order, back = cb.held_rows(rows), library or {}, [], {}, []
    out, again = _pages(requests, ids, held)
    first = len(out)
    new_there: set = set()  # sections written where another one was
    tops, stay = settingwords.Tops(), 0  # what the pages show at their top, and how many of the form's pages stay
    shifted: list = []  # pages whose sections keep their order and get new numbers
    comes = bool(moves) or any(r.get("object") in (cb.PAGE, cb.SECTION) and (r["kind"] == "create" or r["step"] not in ids) for r in requests if r["kind"] != "read" and not r.get("fix"))
    emptied: list = []  # texts the question names above the list: said here too when they are all that changes (issue 740)
    shown_as = re.compile(r" \(section \d+ of \d+\)$")
    for r in (r for r in requests if r["kind"] != "read" and not r.get("fix")):
        place = shown_as.sub("", cb.title(r))
        if r["kind"] == "create" or r["step"] not in ids:
            if r["object"] == cb.PAGE or r["step"].split("/")[0] not in ids:  # said with its page
                continue
            mine = (came or {}).get(r["step"], set())
            if not mine or mine < asks(r["body"].get(FORM)):  # else all of it was on another page until now: moved says that
                asked = _parts(r["body"].get(FORM))[0]
                new = [(_new_question if len(asked) <= 2 else _question)(q) for q in asked] if library.get(r["step"]) != "reuse" else []  # while a component is offered for it too: a yes makes these
                out.append(f"- {place}: a new section" + (f", asking {'; '.join(new)}" if new else ""))
            continue
        row, changes, own = cb.row_of(held, ids[r["step"]]), [], list(r.get("also") or [])
        if any(k not in row for k in r["body"]):
            raise BuildError(f"The read of what is on {place} now came back without {', '.join(k.removeprefix(N) for k in r['body'] if k not in row)}, so this update cannot say what it "
                             "changes. Nothing was written. Run that read again and save every row it gives.")
        refilled = r["object"] == cb.SECTION and _title(row) and not _alike(row, {**row, **r["body"]})  # what is not sent stays as it is
        if refilled:  # all of it is another section's, so its title, icon and words are not said one by one
            new_there.add(r["step"])
            changes.append(f"a new section, written where \"{row.get(TITLE) or row.get(N + 'Header_Title__c')}\" was")
        values, whole = {}, {**row, **r["body"]}
        stay += r["object"] == cb.PAGE
        for key, value in cb.fill(r["body"], ids).items():
            was = row[key]
            if cb.same_field(r["object"], key, value, was) or r["object"] == cb.PAGE and key in (cb.PLACE, N + "ExternalId__c"):  # its place is said with the others, its key by nobody
                continue
            if _none(value) and f"{cb.title(r)}: its {cb.named_plainly(key)}" in said:
                emptied.append(f"- {place}: its {cb.named_plainly(key)} is emptied")
                continue
            if comes and cb.bare_key(key) in settingwords.SPACING:  # follows from what stands beside it now, and nobody asked for it
                continue
            if r["object"] == cb.PAGE and tops.takes(place, key, was, value, whole):
                continue
            if key == cb.PLACE and r["object"] == cb.SECTION:
                order.setdefault(r["step"].split("/")[0], None)
            elif key == FORM:
                new = form_changes(was, value, (came or {}).get(r["step"], set())) if not _none(value) else [f"it no longer asks {'; '.join(gone)}, and has no questions of its own any more" if (gone := [_question(q) for q in _parts(was)[0]]) else "it has no questions of its own any more"]
                own += [x for x in new if not (refilled and x.startswith("the settings of its form"))]
            elif key == LINK:  # an Id, so never its value; a section that shows another component says so by its form
                own += ["its link to a component of your org"] if cb.same_field(cb.SECTION, FORM, r["body"].get(FORM), row.get(FORM)) else []
            elif rulelogic.mends(was, value, key):
                own.append(rulelogic.mended(key.removeprefix(N)))
            elif key == COMPONENT and r["step"] in library:
                own += ["Flow Tool Kit's default component is cleared from it"] * (was == DEFAULT_COMPONENT and library[r["step"]] != "reuse")
            elif key == COMPONENT and was == DEFAULT_COMPONENT and _none(value):
                cleared.append(place)
            elif key == COMPONENT and value == DEFAULT_COMPONENT and _none(was):
                back.append(place)
            elif key == COMPONENT and FORM in r["body"] and _component(r["body"][FORM]) != _component(row.get(FORM)):
                pass  # its form says it, just above or below
            elif not (refilled and cb.bare_key(key).startswith(("Title", "Header_", "Section_Frame", "Show_Header", "Component_Section_Text"))):
                if said_ := settingwords.say(key, was, value):
                    changes += [said_] * (said_ not in changes)
                else:
                    values.setdefault((repr(was), repr(value)), (was, value, {}))[2][_called(key)] = True
        changes += [from_to(f"its {' and '.join(names)}", was, value) for was, value, names in values.values()]  # a title said in two places is one change
        out += [f"- {place}: {'; '.join(changes + ([] if r['step'] in library else own))}"] if changes or own and r["step"] not in library else []
        out += [f"- {place}, built new: {'; '.join(own)}"] if own and library.get(r["step"]) == "asked" else []
    for page in order:
        its = [x for x in requests if x.get("object") == cb.SECTION and x["kind"] != "read" and not x.get("fix") and x["step"].startswith(page + "/")]
        there = [(float(cb.row_of(held, ids[x["step"]]).get(cb.PLACE) or 0), n) for n, x in enumerate(its) if x["kind"] != "create" and x["step"] in ids and x["step"] not in new_there]
        if there != sorted(there):  # a section that was added only shifts the others: its own line says it (the walk of issue 826)
            out.append(f"- {shown_as.sub('', cb.title(next(x for x in requests if x['step'] == page)))}: the order of its sections is now {', '.join(f'{chr(34)}{x}{chr(34)}' if ',' in x else x for x in (_named_now(y, held, ids) for y in its))}")
        elif all(x["step"] in ids for x in its):
            shifted.append(shown_as.sub("", cb.title(next(x for x in requests if x["step"] == page))))
    out[first:first] = [f"- {x}" for x in tops.lines(stay)]
    out.sort(key=rulelogic.only_mended)
    out += [f"- Cleared, and never shown on the form: the default component ({DEFAULT_COMPONENT.removeprefix(N).replace('_', ' ')}) Flow Tool Kit puts on every new section, on "
            f"{'; '.join(cleared)}"] if cleared else []
    out += [f"- Put back by Flow Tool Kit, and never shown on the form: its default component on {'; '.join(back)}"] if back else []
    out += moves
    out += [SAVED_BEFORE] if any(SAVES in x for x in out) else []
    out = out or emptied or [f"- {x}: its sections are numbered again, in the same order" for x in shifted] or again
    if not out:
        return [NOTHING]
    return [HEAD, *(x if x.endswith((".", '."')) else x + "." for x in out), REST]


def _pages(requests: list, ids: dict, held: dict) -> tuple[list[str], list[str]]:
    """(what becomes of the pages, what is said when they are numbered again and nothing else changes)."""
    import newquestion
    pages, moves = [], False
    for r in (r for r in requests if r.get("object") == cb.PAGE and r["kind"] != "read" and not r.get("fix")):
        new, row = r["kind"] == "create" or r["step"] not in ids, cb.row_of(held, ids.get(r["step"]))
        was, now = (None if new else row.get(cb.PLACE)), r["body"].get(cb.PLACE, row.get(cb.PLACE))
        if now is None or was is None and not new:
            continue
        moves = moves or new or float(was) != float(now)
        its = [_named_now(x, held, ids) for x in requests if x.get("object") == cb.SECTION and x["kind"] != "read" and x["step"].startswith(r["step"] + "/")] if new else []
        asks_ = [q.removeprefix("the question ").strip('"') for x in requests if x.get("object") == cb.SECTION and x["kind"] != "read" and x["step"].startswith(r["step"] + "/") for q in map(_question, _parts(x["body"].get(FORM))[0])] if new else []
        pages.append(({**row, **r["body"]}.get(N + "Page_Label__c"), None if new else int(float(was)), int(float(now)), its, asks_))
    said = newquestion.the_pages(sorted(pages, key=lambda x: x[2])) if moves else []
    return [f"- {x}" for x in said], ["- The pages are numbered again, in the same order"] if moves and not said else []


def shows(by_step: dict, org_fields: dict | None) -> dict:
    """{the step of a section that reuses a component: the fields that component asks}, as the org has them, else as the plan says."""
    return {step: {str(cb.bare_key(f.get("field"))).casefold() for f in (org_fields or {}).get(str(c.get("name")).removesuffix("_v0")) or [*(section.get("fields") or []), *(c.get("adds") or [])]}
            for step, (c, section) in by_step.items() if c.get("decision") == "reuse"}


def section_answers(by_step: dict, asks: list, answered: bool) -> dict:
    """lines' `library`, from {a section's step: (its component, the section)} and the components the question asks about. answered: this run goes on from
    a yes to such a question; a form that took a component on an earlier day is as any other."""
    out = {}
    for step, (c, _) in by_step.items():
        answer = "asked" if any(c is x or c.get("key") == x.get("key") for x in asks) else (c.get("library_match") or {}).get("answer") if answered else None
        out.update({step: "reuse" if answer == "reuse" else "asked"} if answer else {})
    return out


def _leaves(request: dict, ids: dict, held: dict) -> str:
    """The component of the org a section shows now, when this update gives the section questions of its own in its place."""
    if request["kind"] != "update" or request.get("object") != cb.SECTION or request.get("fix") or request["step"] not in ids or not request["body"].get(FORM):
        return ""
    was = _component(cb.row_of(held, ids[request["step"]]).get(FORM)).removesuffix("_v0")
    return was if was and not _component(request["body"][FORM]) else ""


def left_behind(org, requests: list, ids: dict, rows: list) -> dict:
    """{a component a section leaves for questions of its own: its design as the org has it now}, so its questions are compared one by one (issue 713: a
    question that moved was "now asked", and two that did not change were new). One nobody can read is left out, and its section says only that."""
    held = cb.held_rows(rows)
    names = sorted({_leaves(r, ids, held) for r in requests} - {""})
    if not names:
        return {}
    stored = {row[N + "QualifiedApiName__c"]: row[FORM] for row in recordcomponents.component_rows(org, names)
              if (row.get("RecordType") or {}).get("DeveloperName") == recordcomponents.RECORD and row.get(FORM)}
    rest = recordcomponents.metadata_designs(org, [n for n in names if n not in stored])
    return {**rest, **stored}


def own_copies(requests: list, ids: dict, rows: list, designs: dict) -> tuple[list, list]:
    """(the requests, the rows), copies to compare: a section that leaves a component for its own questions has that component's on its row, both in one shape."""
    held, out = cb.held_rows(rows), []
    for r in requests:
        name = _leaves(r, ids, held)
        old, new = designs.get(name), r.get("body", {}).get(FORM)
        if name and old:
            row = cb.row_of(held, ids[r["step"]])
            whole = cb.opened_json(old)
            stored = shortform.expand(whole, drawn=False)
            row[FORM], new = _slim(stored, new, new), _slim(new, stored, new)
            sides = [json.loads(x) for x in (row[FORM], new)]
            for x in sides:  # the component's own name is not on the form, and a metadata component's rules are not in this read, so they are never said to be new
                shape = [pair for y in x["shape"] for pair in y.items() if pair[0] != "Label"]
                x["shape"] = {k: [v for name, v in shape if name == k] for k, _ in shape}  # by its name: a text only one side has moves no other
                x.pop("conditionalLogic") if not isinstance(old, str) else None
            if not isinstance(old, str):
                for q in (q for x in sides for q in x["fields"]):
                    q.pop("conditionalLogic", None), q.pop("displayType", None)
            row[FORM], new = map(json.dumps, sides)
            said = f"your {whole['Label']} component" if whole.get("Label") else f"your {reusedcomponent.label({'name': name})}"
            held[str(ids[r["step"]])] = row
            r = {**r, "body": {**{k: v for k, v in r["body"].items() if k not in (COMPONENT, LINK)}, FORM: new},
                 "also": [f"it gets its own copy of these questions, so a later change to {said} does not reach this form"]}
        out.append(r)
    return out, [{**row, "Id": key} for key, row in held.items()]


def follow_the_field(requests: list, ids: dict, rows: list, designs: dict, offered: dict) -> None:
    """A question that shows its field's own list now goes on showing it, when the plan's list is exactly that one (issue 713): fixed on the form, a choice added
    to the field later would not show. Changed in place. offered: {(the object, the field): its values in the org}, as chat read them."""
    held, follows = cb.held_rows(rows), set()
    updates = [r for r in requests if r["kind"] == "update" and r.get("object") == cb.SECTION and r["step"] in ids and r["body"].get(FORM)]
    for r in updates:
        was = designs.get(_leaves(r, ids, held)) or cb.row_of(held, ids[r["step"]]).get(FORM)
        at = str(shortform.section_form(was).get("object") or cb.SUBMISSION).replace("*__", N) if was else ""
        follows |= {(at, _field(q)) for q in _parts(was)[0] if not any(cb.bare_key(k) == CHOICES and v for k, v in q.items())} if was else set()

    def without(node, obj):
        if isinstance(node, list):
            return [without(x, obj) for x in node]
        if not isinstance(node, dict):
            return node
        key, named = next((k for k in node if cb.bare_key(k) == CHOICES), None), next((v for k, v in node.items() if cb.bare_key(k) == "fieldName"), None)
        if key and isinstance(named, str) and (obj, _field(node)) in follows and offered.get((obj, named.rsplit(".", 1)[-1].replace("*__", N))) == _choices(node[key]):
            node = {k: v for k, v in node.items() if k != key}
        return {k: without(v, obj) for k, v in node.items()}

    for r in updates:
        form = shortform.section_form(r["body"][FORM])
        inner = form.get("formJsonConfig")
        if isinstance(inner, dict):
            left = without(inner, str(form.get("object") or cb.SUBMISSION).replace("*__", N))
            if left != inner:
                r["body"][FORM] = shortform.stored(str(form.get("object") or cb.SUBMISSION).replace("*__", N), left)


def told(requests: list, ids: dict, there: list, stay: list, rows: list, texts: dict, library: dict, reused: dict | None, designs: dict | None = None) -> tuple[list, list, list]:
    """(the requests to send, the list's lines, the questions taken off). there: the form, its pages and its sections as the org has them;
    rows: what else was read of them; texts: what the question says becomes of the texts the design does not have; designs: left_behind's own."""
    seen, now = own_copies(requests, ids, [*there, *rows], designs or {})
    asked_on, moves, came = moved(seen, ids, now, stay, reused)
    said = {x for k in ("emptied", "unsaid_emptied", "unnamed") for x in texts[k]}
    changes = lines(seen, ids, now, said, library, moves, came)
    return samepage.after_the_rest(after_the_rest(requests, ids, stay, there), ids, stay, there), changes, [*cb.questions_dropped(seen, ids, now, asked_on), *replaced(seen, ids, now)]


def before_the_yes(changes: list, differ: list) -> list[str]:
    """An update's own lines in the question, chat's and Claude Code's: what changes, how to get back, and what a reused component shows otherwise."""
    return [*changes, WAY_BACK, *not_as_drawn(differ)]


def not_as_drawn(differ: list) -> list[str]:
    return [NOT_AS_DRAWN, *(f"- {d}." for d in differ)] if differ else []


# ---------------------------------------------------------------- a build by Claude Code
# What Salesforce puts in a section's field that the build leaves out: every section is written again, so a value somebody set by hand there goes back to this
SECTION_DEFAULTS = {N + k: v for k, v in {
    "Bottom_Margin__c": "slds-m-bottom_none", "Case_Record_Type__c": "-- Use Default --", "Contact_Record_Type__c": "-- Use Default --", "Clone_Action_Button_Label__c": "Clone", "Component_Type__c": "Field Set", "Contact_Matching_Rules__c": "Standard_Contact_Match_Rule_v1_1",
    "Conversion_Map_Flow__c": "Default", "Conversion_Rule__c": "Bypass", "Data_Conversion_Tag_s__c": "Default", "Delete_Action_Button_Label__c": "Delete", "Divider_Position__c": "bottom",
    "Divider_Style__c": "line", "Divider_Vertical_Margin__c": "slds-m-vertical_none", "Edit_Action_Button_Label__c": "Edit", "Header_Display__c": "Header", "Header_Divider_Style__c": "line",
    "Header_Text_Variant__c": "default", "Header_Top_Margin__c": "slds-m-top_small", "Lead_Matching_Rules__c": "Standard_Lead_Match_Rule_v1_0", "Max__c": 5, "Message_Variant__c": "default",
    "Min__c": 1, "New_Action_Button_Label__c": "New", "Title__c": "New Page Section", "Top_Margin__c": "slds-m-top_none"}.items()} | {COMPONENT: DEFAULT_COMPONENT}
# Worked out by Salesforce, or the record's own place: never a value the build changes
NOT_SET = {N + k for k in ("ExternalId__c", "FlowApiName_Related__c", "FormTemplateId__c", "Form_Banner_Image_URL__c", "Form_Template_Page__c", "SortPosition__c", "isFieldSet__c",
                           "isFlow__c", "isRepeater__c", "isTable__c")}
ASKED_WITH = {*cb.SETTING, "QualifiedApiName", "placeholder", "placeholderLong"}


def _slim(value, like, design=None) -> str:
    """A form's questions, their rules and its words, in one shape. The org writes a component's design again when it saves it, with Ids and settings of its own, so only
    what the other side (`like`) says too is compared, and of a rule what `design` can say. A field's own Label is not shown where the question has its own words."""
    def leaves(rest):
        out = {}
        for at, v in rest:
            path = tuple(cb.bare_key(k) if isinstance(k, str) else k for k in at)
            if "sections" in path and not any(str(k).endswith("__r") and cb.bare_key(k) != "sections" for k in at) and path[-1] not in {"Id", "value", *NO_NEWS}:
                out[path[path.index("sections"):]] = v
        return out

    def keys(node):
        return set().union(*({cb.bare_key(k)} | keys(v) for k, v in node.items())) if isinstance(node, dict) else set().union(*map(keys, node)) if isinstance(node, list) else set()

    def only(node, wanted):
        if isinstance(node, dict):
            said = {cb.bare_key(k): only(v, wanted) for k, v in node.items() if cb.bare_key(k) in wanted and v not in (None, "", False)}
            return said["QualifiedApiName"] if list(said) == ["QualifiedApiName"] else said  # {"QualifiedApiName": x} and x are one name
        return [only(x, wanted) for x in node] if isinstance(node, list) else node

    (questions, rules, rest), new_rules, new_rest = _parts(value), _parts(design or like)[1], _parts(like)[2]
    wanted, mine, theirs = keys(list(new_rules.values())) - {"Id", "_Id", "Form", "Label", "DeveloperName"}, leaves(rest), leaves(new_rest)
    questions = [{k: v for k, v in q.items() if cb.bare_key(k) != "Label" or not any(cb.bare_key(x) == "customLabel" and q[x] for x in q)} for q in questions]
    words = {p for side in (mine, theirs) for p, v in side.items() if isinstance(v, str) and " " in _words(v) and not str(p[-1]).endswith("Class")}
    paths = sorted({p for p in theirs if p in mine or p in words} | (words & set(mine)), key=str)
    return json.dumps({"fields": [{cb.bare_key(k): str(v).rsplit(".", 1)[-1] if cb.bare_key(k) == "fieldName" else v for k, v in q.items()
                                   if cb.bare_key(k) in ASKED_WITH and not k.endswith("__r")} for q in questions],
                       "conditionalLogic": [{**only(r, wanted), "QualifiedApiName": name} for name, r in rules.items()],
                       "shape": [{str(p[-1]): mine[p]} if p in mine else {} for p in paths]})


def _in_one_shape(requests: list, ids: dict, sections: dict, designs: dict, made: dict) -> None:
    """Each section's form as the person sees it: a component this build writes, or that the section leaves, is opened, so its questions are compared one by one.
    sections: {Id: row}, changed here. designs: the record components the org has; made: those the build writes."""
    for r in requests:
        row, new = sections.get(ids.get(r["step"]), {}), r["body"].get(FORM)
        was_named, now_named = (_component(x).removesuffix("_v0") for x in (row.get(FORM), new))
        design = made.get(now_named)
        if design is None and (was_named == now_named or was_named not in designs):
            continue
        # a component's design is text with no wrapper too, and no section's form: it is opened here, and compared as it is stored
        design, old = cb.opened_json(design), cb.opened_json(designs.get(was_named)) if was_named else row.get(FORM)
        if design is not None:
            new_home = was_named != now_named and bool(row)
            r["body"][FORM] = _slim(design, old if new_home and old else design, design)
            if new_home:
                r["also"] = [f"its questions, and how they are laid out, are now kept in the form component {now_named}"]
        if old:
            row[FORM] = _slim(old, old if design is None else design)
        for key in (COMPONENT, LINK):
            r["body"].pop(key, None)


def by_claude_code(org, template_id: str, planned: dict, texts: dict, library: dict, reused: dict) -> list[str]:
    """The list for a build by Claude Code (issue 701), from the org as it is now. planned: the build's own records, not written yet ({"template", "pages", "sections":
    [(its page's key, the record)], "specs": the components it writes}). texts, library, reused: as told takes them."""
    def rows(obj, fields, where, more=()):
        found = org.query(f"SELECT Id, {', '.join(sorted({*fields, *more} - {'Id'}))} FROM {obj} WHERE {where}")
        return [{**dict.fromkeys(fields), **row} for row in found]

    template, pages, known = planned["template"], planned["pages"], {obj: org.fields(obj) for obj in cb.TEXTS}
    settable = {k for k in known[cb.SECTION] if k.endswith("__c")} - NOT_SET
    there = {cb.TEMPLATE: rows(cb.TEMPLATE, template, f"Id = '{template_id}'"),
             cb.PAGE: rows(cb.PAGE, {k for p in pages for k in p} | {N + "ExternalId__c", N + "Page_Label__c", cb.PLACE}, f"{N}Form_Template__c = '{template_id}'"),
             cb.SECTION: rows(cb.SECTION, settable, f"{N}Form_Template_Page__r.{N}Form_Template__c = '{template_id}'", (N + "Form_Template_Page__c",))}
    of_page = {p[N + "ExternalId__c"]: [s for key, s in planned["sections"] if key == p[N + "ExternalId__c"]] for p in pages}
    requests, ids, left = cb.build_requests(template, [(p, of_page[p[N + "ExternalId__c"]]) for p in pages], known, {"template": template_id},
                                            {"pages": there[cb.PAGE], "sections": there[cb.SECTION]})
    requests = [r for r in requests if r["kind"] != "read"]
    sections, writes = cb.held_rows(there[cb.SECTION]), [r for r in requests if r["object"] == cb.SECTION]
    for r in requests:  # as this build writes it: a form and a page keep what is not sent, a section keeps nothing
        if r["object"] != cb.SECTION:
            page = None if r["step"] == "template" else pages[int(r["step"].split(":")[1]) - 1]
            r["body"] = cb.storable_record(r["object"], {k: v for k, v in (template if page is None else page).items() if k != N + "ExternalId__c"})
        else:
            page, place = (int(x.split(":")[1]) for x in r["step"].split("/"))
            record = cb.storable_record(cb.SECTION, of_page[pages[page - 1][N + "ExternalId__c"]][place - 1])
            r["body"] = {k: record.get(k, SECTION_DEFAULTS.get(k)) for k in settable}
    for page in dict.fromkeys(r["step"].split("/")[0] for r in writes):  # the order of those that stay, whatever comes between them
        kept = [r for r in writes if r["step"].startswith(page + "/") and r["step"] in ids]
        was = sorted(kept, key=lambda r: float(sections[ids[r["step"]]].get(cb.PLACE) or 0))
        for n, r in enumerate(kept, 1):
            sections[ids[r["step"]]][cb.PLACE], r["body"][cb.PLACE] = was.index(r) + 1, n
    made = {s["name"]: s["json"] for s in planned["specs"]}
    named = {_component(row.get(FORM)).removesuffix("_v0") for row in sections.values()} - {""}
    stored = {row[N + "QualifiedApiName__c"]: row.get(FORM) for row in recordcomponents.component_rows(org, named)
              if (row.get("RecordType") or {}).get("DeveloperName") == recordcomponents.RECORD and row.get(FORM)} if named else {}
    gone = []
    for n, x in enumerate((x for x in left if x["what"] == "section"), 1):  # taken off, and a question of it that is asked elsewhere moved there
        step = next((k for k, v in ids.items() if v == sections[x["id"]].get(N + "Form_Template_Page__c")), "page:gone") + f"/gone:{n}"
        ids[step] = x["id"]
        gone.append({"step": step, "kind": "update", "object": cb.SECTION, "body": {FORM: None}, "say": f"{x['page']}, {x.get('title') or 'untitled'}: updated."})
    _in_one_shape([*writes, *gone], ids, sections, stored, made)
    now = [*there[cb.TEMPLATE], *there[cb.PAGE], *sections.values()]
    asked_on, moves, came = moved([*writes, *gone], ids, list(sections.values()), (), reused)
    pages_gone = [x.get("title") or "untitled" for x in left if x["what"] == "page"]
    off = [f"- The page {x} is deleted, with every section on it" for x in pages_gone] + [
        f"- {x['say'].removesuffix(': updated.')}: this section is taken off the form" for x in gone if not x["step"].startswith("page:gone")]
    dropped = cb.questions_dropped([{**r, "body": {**r["body"], FORM: "{}"}} if r in gone else r for r in writes + gone], ids, list(sections.values()), asked_on)
    dropped += replaced(writes, ids, list(sections.values()))
    off += [f"- Taken off the form, as the design no longer has {'it' if len(dropped) == 1 else 'them'}: {'; '.join(dropped)}"] if dropped else []
    return lines(requests, ids, now, {x for k in ("emptied", "unsaid_emptied", "unnamed") for x in texts.get(k) or ()}, library, [*moves, *off], came)


def by_step(plan: dict, components: dict, left_out: set = frozenset()) -> dict:
    """{a section's step: (its component, the section)}, as chatbuild.build_requests names the steps. left_out: the places of sections that are not built."""
    return {f"page:{i}/section:{m}": x for i, page in enumerate(plan.get("pages") or [], 1) for m, x in enumerate(
        [(components.get(s.get("component")) or {}, s) for n, s in enumerate(page.get("sections") or [], 1) if f"p{i}.s{n}" not in left_out], 1)}


def for_claude_code(plan: dict, org, planned: dict | None, texts: dict | None, asks: list) -> list[str]:
    """before_the_yes for a build by Claude Code. planned: what the build would write (buildtemplate.build, to_ask); None for a new form, of which only what a
    reused component shows otherwise is said, as in chat."""
    components = {c["key"]: c for c in plan.get("components") or [] if c.get("key")}
    fields = recordcomponents.metadata_fields(org, [c["name"] for c in components.values() if c.get("decision") == "reuse" and c.get("name")])
    differ = (reused_follow_up(plan, components, fields) or {}).get("not_as_designed") or []
    if planned is None:
        return not_as_drawn(differ)
    steps = by_step(plan, planned["components"])
    return before_the_yes(by_claude_code(org, plan["build"]["template_id"], planned, texts, section_answers(steps, asks, False), shows(steps, fields)), differ)


def reused_follow_up(plan: dict, components: dict, org_fields: dict) -> dict | None:
    """What each reused component really asks, for the reply (issue 674: chat said every section read back as designed, field by field,
    and a reused one is only a name on its section). Read from the org just before the build; what differs from the design is named, and
    a component this read does not hold is said to be not compared."""
    said, names, not_as_designed, not_compared, widths_unread = [], [], [], [], []
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            c = components.get(section.get("component")) or {}
            if c.get("decision") != "reuse" or not c.get("name"):
                continue
            own, real = reusedcomponent.label({**(c.get("catalog_match") or {}), "name": c["name"]}), (org_fields or {}).get(c["name"].removesuffix("_v0"))
            title = section.get("Header_Title__c") or section.get("Title__c") or own
            names.append(own)
            if not real:
                said.append(f"{title} ({own}): its questions, labels and required marks were not compared; check them in the form.")
                not_compared.append(title)
                continue
            labels = {reusedcomponent.bare(f.get("field")): f.get("label") for f in [*(section.get("fields") or []), *(c.get("adds") or [])]}
            asks = reusedcomponent.adds_words({**f, "label": f["label"] if f["label"] and "{{" not in f["label"] else labels.get(reusedcomponent.bare(f["field"]))
                                               or reusedcomponent.label({"name": f["field"]})} for f in real)
            wide, unread = reusedcomponent.widths(section, c, real)
            differs = [*reusedcomponent.differences(section, c, real), *([wide] if wide else [])]
            widths_unread += [title] if unread else []
            not_as_designed += [f"{title}: {d}" for d in differs]
            said.append(f"{title} ({own}) asks {asks}." + (f" Not as designed: {'; '.join(differs)}." if differs else ""))
    return {"follow_up": "what the reused components ask", "names": names, "skill": "form-design", "not_as_designed": not_as_designed, "not_compared": not_compared, "widths_unread": widths_unread,
            "what": "A reused component shows its own questions, labels and required marks, whatever the canvas drew before you chose it. As your org has "
                    "them: " + " ".join(said)} if said else None


# ---------------------------------------------------------------- notes a question gave before
def told_of(lines: list) -> list[str]:
    """Marks of the notes a build's question gave (build.told), so an update that changes nothing of theirs does not give them again."""
    return sorted({hashlib.sha256(x.encode()).hexdigest()[:12] for x in lines})


def news(plan: dict, notes: list, short: list | None = None) -> list:
    """The notes on pictures and emails, or none of them on an update when the form's last question gave each one in the same words. A new form that was never
    finished gets them all, and so does a plan that does not say what was told, unless `short` says it for an update (issue 713)."""
    build = plan.get("build") or {}
    updates = bool(build.get("template_id")) and build.get("chat_unfinished") is not True
    told = build.get("told") if updates else None
    if isinstance(told, list):
        return [] if set(told_of(notes)) <= set(told) else notes
    return short if updates and notes and short is not None else notes
