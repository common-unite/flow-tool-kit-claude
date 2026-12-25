"""The one read each build and change makes of who it is about to write as: which org, sandbox or production, and which user (issues 770 and 761).

SOQL cannot say who runs it, so a read of Organization left the user out, and a second read would have been one more. The same GET takes a GraphQL query (User Interface API, `queryInput`),
which gives both, with the user's name under a name used once, as chatbuild.org_ask asks its own read (issue 748). A connector that does not take it is given that one instead. An org that is busy is
asked once more first. A user that stays unread is no second question: the question the person said yes to says that the yes covers it (before), and the reply says it was not checked (after).
Only a user who was read, and is not the one the question named, is asked about.

Python 3 standard library only."""
from __future__ import annotations

import json

import chatbuild as cb

QUERY = ("query WhichOrg {{ uiapi {{ currentUser {{ Id {name}: Username {{ value }} Name {{ value }} }} "
         "query {{ Organization(first: 1) {{ edges {{ node {{ Id Name {{ value }} IsSandbox {{ value }} NamespacePrefix {{ value }} }} }} }} }} }} }}")
SIGNS_IN, NOT_SAID, UNCHECKED = "The build signs in as ", "Your library does not say which user it was synced as", "I could not check which user the connector is signed in as"
COVERS = "your yes covers it as whoever is signed in"
UNREAD = "unread"  # in state["as_user"]: the user could not be checked, which the yes covers and the reply says
FLAG = "says_who"  # in a file that a yes writes from: its org read says the user too. An email's file does not have it yet


def asks(state: dict) -> bool:
    """Whether this file's read of the org is the one that says the user too."""
    return bool(state.get("from_library") or state.get(FLAG))


def ask(name: str) -> dict:
    return {"path": f"{cb.API}/graphql", "params": {"queryInput": json.dumps({"query": QUERY.format(name=name)})}}


def row(answer, name: str) -> dict | None:
    """The Organization row this answer holds, with "User" beside its fields. None when it is no answer to that very query."""
    _, inside = cb.opened(answer)
    try:
        ui = inside["data"]["uiapi"]
        user, (org,) = ui["currentUser"], [e["node"] for e in ui["query"]["Organization"]["edges"]]
        return {"Id": org["Id"], **{k: org[k]["value"] for k in ("Name", "IsSandbox", "NamespacePrefix")}, "User": {"Id": user["Id"], "Username": user[name]["value"], "Name": user["Name"]["value"]}}
    except (KeyError, TypeError, ValueError):
        return None


def busy(answer) -> bool:
    """Whether the org could not answer just now, which says nothing of the query."""
    return any(s >= 500 for s in cb.opened(answer)[0])


def refused(answer) -> bool:
    """Whether the query was not taken, so the plain read goes instead: an error, whatever came beside it, and no row that can be used (`row`)."""
    statuses, inside = cb.opened(answer)
    return not cb.worked(statuses) or "errorCode" in json.dumps(inside) or isinstance(inside, dict) and bool(inside.get("errors"))


def before(me: dict | None) -> str:
    """The line the person sees before the yes. me: fromlibrary.owner, None where no library says who that would be. One yes covers a user nobody could read: it is said here, never asked about after."""
    if not (me or {}).get("people"):
        return f"{f'{NOT_SAID}, so ' if me else ''}{UNCHECKED}: {COVERS}. One read before anything is written says which org and which user that is, and I tell you."
    return (f"{SIGNS_IN}{me['said']}. After your yes and before anything is written, one read says which org and which user the connector is signed in as: "
            f"in another org I stop, and as another user I ask you first. If it does not say the user, {COVERS}, and I tell you.")


def named(user: dict) -> str:
    return f"{user.get('Name')} ({user.get('Username')})"


def another_user(state: dict, user: dict | None) -> str | None:
    """The question when the connector is signed in as somebody the yes did not name. None when it is that user, when none was named, and when nobody could read it: the yes covers that."""
    import madesofar
    me = (state.get("from_library") or {}).get("me") or {}
    if not user:
        state.pop("signed_in", None)
        state["as_user"] = UNREAD
        return None
    state["signed_in"], org = user, state.get("org") or state["namespace_check"].get("name")
    known = {str(x)[:15] for x in [*(me.get("people") or []), state.get("as_user")] if x and x != UNREAD}
    if not me.get("people") or str(user["Id"])[:15] in known:
        state["as_user"] = user["Id"]
        return None
    state["as_user"] = user["Id"]
    return f"I said this build signs in as {me['said']}, and the connector is signed in to {org} as {named(user)}. {madesofar.said(state)} Shall I build it as {named(user)}?"


def after(state: dict) -> str:
    """Who built it, or changed it, in the reply's first line."""
    user = state.get("signed_in")
    return f", signed in as {named(user)}" if user else f" ({UNCHECKED})" if state.get("as_user") == UNREAD else ""


def told(state: dict) -> str:
    """The same as a line of its own, for a file whose reply has no words from here."""
    user = state.get("signed_in")
    return f"I was signed in as {named(user)}." if user else f"{UNCHECKED}." if state.get("as_user") == UNREAD else ""
