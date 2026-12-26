"""Who can fill in a form's own fields: read from the org, and said in the build's question and its reply (issue 693). Python 3 standard library only."""
from __future__ import annotations

import newfields
from orgfacts import VIEW_SETUP
from sforg import BuildError, quoted


def open_to(plan: dict, namespace: str | None, reader) -> dict | None:
    """{"sets": [(label, API name, how many of this form's own fields it opens to fill in)], "all": whether this connection's account can see
    every set}, or None when it could not be read: who can fill the form in is said in the reply, and is never a reason not to build it.
    Salesforce lets only an account with View Setup and Configuration read FieldPermissions, and an account can always read what it has itself
    (UserPermissionAccess): without it, no set is never taken for none there is. Counted by set: two sets can have one label."""
    found, fields_by = {}, newfields.own_by_object(plan, namespace)
    if not fields_by:
        return {"sets": [], "all": False}
    asked = [VIEW_SETUP]
    try:
        mine = reader.query(VIEW_SETUP)
    except BuildError:
        mine = []
    for obj, fields in sorted(fields_by.items()):
        try:
            asked.append("SELECT ParentId, Parent.Label, Parent.Name, COUNT(Id) n FROM FieldPermissions WHERE "
                         f"SobjectType = '{obj}' AND Parent.IsOwnedByProfile = false AND PermissionsEdit = true AND Field IN ({quoted(fields)}) "
                         "GROUP BY ParentId, Parent.Label, Parent.Name")
            rows = reader.query(asked[-1])
        except BuildError:
            return None
        for r in rows:
            if not all(r.get(k) for k in ("ParentId", "Label", "Name")) or not str(r.get("n")).isdigit():
                return None
            label, name, n = found.get(r["ParentId"], (r["Label"], r["Name"], 0))
            found[r["ParentId"]] = (label, name, n + int(r["n"]))
    for need in getattr(reader, "needs", []):  # Claude Code's own read has none
        if need.get("soql") in asked:
            need["if_refused"] = "Save the answer as it came and go on: the reply then says who can fill these fields in was not checked. A refusal of this read stops nothing."
    return {"sets": list(found.values()), "all": len(mine) == 1 and mine[0].get("PermissionsViewSetup") is True}


def access_lines(plan: dict, namespace: str | None, opened: dict | None) -> list[str]:
    """The build question's own words on access (issue 693: six reused fields needed a permission set, and only the closing reply said so): the
    fields the org already had, the sets that open them, and that this build opens none of them. With new fields the question has this beside their set
    (newfields.left_out)."""
    own = newfields.asked_fields(plan, namespace)
    if not own or newfields.new_fields(plan):
        return []
    one = len(own) == 1
    return [f"This form asks {'a field' if one else f'{len(own)} fields'} your org already had: "
            + "; ".join(f"{label} ({name.split('.', 1)[1]}, on {name.split('.', 1)[0]})" for name, label in sorted(own.items()))
            + f". Whoever fills in the form needs a permission set with Read and Edit on {'it' if one else 'them'}. {who_opens(opened)}"
            f"This build opens {'it' if one else 'none of them'}{' for nobody' if one else ''}: a field your org already had is never opened from here, so that is done in Setup."]


def who_opens(opened: dict | None) -> str:
    if opened is None:
        said = "Who can fill them in was not checked: the org did not answer that read. "
    elif not opened["sets"]:
        said = ("No permission set in the org lets anyone fill them in. " if opened["all"] else
                "None that this connection can see lets anyone fill them in: the account it signs in with has no View Setup and Configuration, or that could not be read, so "
                "there may be one. ")
    else:
        labels = [label for label, _, _ in opened["sets"]]
        each = [f"{label}{f', API name {name}' if labels.count(label) > 1 else ''} ({n} of them)" for label, name, n in sorted(opened["sets"], key=lambda x: (-x[2], x[0], x[1]))]
        said = (f"Permission sets that open them to fill in: {', '.join(each)}. " if opened["all"] else
                f"Permission sets this connection can see that open them to fill in: {', '.join(each)}. There may be others. ")
    return said


def access_follow_up(plan: dict, namespace: str | None, opened: dict | None) -> dict | None:
    """What the reply says about who can fill in this form's own fields: from the org, or that it was not checked. None without any."""
    own = newfields.asked_fields(plan, namespace)
    if not own:
        return None
    many, said = f"{len(own)} field{'s' if len(own) != 1 else ''} of your org's own {'are' if len(own) != 1 else 'is'} on this form. ", who_opens(opened)
    return {"follow_up": "access to this form's own fields", "names": sorted(set(own.values())), "skill": "build-template (scripts/newfields.py --chat assign)",
            "what": f"{many}{said}Who has none of those does not see these questions; which profiles open them was not checked. Before anyone else opens the form, see who needs "
                    "it: newfields.py --chat assign asks about giving the form's own set, and a set that opens more is given in Setup."}


def for_the_builder(plan: dict, namespace: str | None, opened: dict | None, make: dict | None) -> dict:
    """What the file keeps for the reply after the build: the questions the person who built the form may not see on it, and the sets that open them (issue 821)."""
    covers = (make or {}).get("covers") or {}
    new = [r["label"] for r in make["rows"]] if make else []
    own = newfields.had_before(plan, namespace) if newfields.new_fields(plan) else newfields.asked_fields(plan, namespace)
    if not new and not own:
        return {}
    sets = sorted((opened or {}).get("sets") or [], key=lambda x: (-x[2], x[0], x[1]))
    return {"unseen": {"new": new, "own": sorted(set(own.values())), "fields": len(own), "set": (covers.get("set") or {}).get("label"), "people": covers.get("people"), "best": list(sets[0][::2]) if sets else None}}


def first(state: dict) -> str | None:
    """What the reply after the build starts with, for the person who built it: they open the form next, and a question they have no access to is not on it, with nothing there to say so. One
    permission set, by name. A field this build made is known to be hidden from whoever was not given its set; who can see one the org had before is not read, so that one is said as it is."""
    held, me = state.get("unseen"), str((state.get("signed_in") or {}).get("Id") or "")[:15]
    if not held:
        return None
    given = held["people"] is None or isinstance(held["people"], str) or me in {str(x)[:15] for x in held["people"]}
    new, own = [] if given else _names(held["new"]), _names(held["own"])
    if not new and not own:
        return None
    it, best = "it" if held["fields"] == 1 else "them", held["best"]
    starts = " ".join([*([f"You will not see {new} on the form yet, because nobody gave you access to {'it' if len(held['new']) == 1 else 'them'}."] if new else []),
                       *([f"You {'also ' if new else ''}may not see {own}{'' if new else ' on the form'}: only people whose permission sets open {it} do."] if own else [])])
    if new:
        more = f" If {own} {'is' if it == 'it' else 'are'} hidden after that, add Read and Edit on {it} to that same set." if own else ""
        return f"{starts} In Setup, give yourself one permission set: {held['set']}.{more}"
    if best:
        more = "" if best[1] >= held["fields"] else f" It opens {best[1]} of these {held['fields']} questions: add Read and Edit on whatever is still hidden to that same set."
        return f"{starts} If so, give yourself one permission set in Setup: {best[0]}.{more}"
    if held["set"]:
        return f"{starts} If so, add Read and Edit on {it} in Setup to one permission set: {held['set']}, which you have."
    return f"{starts} If so, add Read and Edit on {it} in Setup to a permission set you have: I found none that opens {it}."


def _names(labels: list) -> str:
    labels = [" ".join(str(x).split()).rstrip(" :*") for x in labels]
    return labels[0] if len(labels) == 1 else f"{', '.join(labels[:-1])} and {labels[-1]}" if labels else ""
