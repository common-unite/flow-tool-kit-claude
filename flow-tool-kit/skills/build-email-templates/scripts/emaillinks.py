"""Whether what a link says and where it leads are the same address, and where it leads once its words are another one (issue 762: a phone number was changed in the words, and the link still called
the old one).

    agree(words, href)            "exact", "within" (the words are the first part of a longer address), "no", or None where the words are no address
    led(href, words, new words)   where it leads once it says the new words, its ?subject= and the like kept; None where that cannot be told
    relabelled(words, href, new)  what it says once it leads to the new address; None where that cannot be told
    same(a, b)                    whether two are one address: with its scheme, its www, a / at the end and what follows a ? or without

Nothing here reads an org or a file. Python 3 standard library only.
"""
from __future__ import annotations

import re

from emailwords import ADDRESS, PHONE

A_CALL = re.compile(r"(?:tel|sms|callto|whatsapp):|https?://(?:wa\.me|api\.whatsapp\.com)/", re.I)


def digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def kind(href: str) -> str | None:
    href = str(href).strip()
    return "mail" if href.lower().startswith("mailto:") else "phone" if A_CALL.match(href) else "web" if re.match(r"https?://|www\.", href, re.I) else None


def tokens(text: str) -> list[tuple[str, str]]:
    """[(what it is, the address)] in some words."""
    out, rest = [], str(text)
    for m in ADDRESS.finditer(rest):
        out.append((m.start(), "mail" if "@" in m[0] and "://" not in m[0] else "web", m[0]))
    rest = ADDRESS.sub(lambda m: "x" * len(m[0]), rest)
    out += [(m.start(), "phone", m[0]) for m in PHONE.finditer(rest) if len(digits(m[0])) >= 7]
    return [(what, x) for _, what, x in sorted(out)]


def web(address: str) -> str:
    """A web address as it is compared."""
    host, slash, path = re.sub(r"^https?://", "", re.split(r"[?#]", address.strip())[0], flags=re.I).partition("/")
    return (re.sub(r"^www\.", "", host.casefold()) + slash + path).rstrip("/")


def called(href: str) -> tuple[int, int]:
    """Where the number stands in the address of a call."""
    start = A_CALL.match(href).end()
    found = re.compile(r"(?:send/?\?phone=)?").match(href, start)
    m = re.compile(r"[^;,?&]*").match(href, found.end())
    return m.span()


def mails(href: str) -> list[str]:
    return [x.strip().casefold() for x in re.split(r"[,;]", href.partition(":")[2].partition("?")[0]) if x.strip()]


def same(a: str, b: str) -> bool:
    a, b = str(a).strip(), str(b).strip()
    if "@" in a and "@" in b and "://" not in a + b:
        return mails("mailto:" + re.sub(r"^mailto:", "", a, flags=re.I)) == mails("mailto:" + re.sub(r"^mailto:", "", b, flags=re.I))
    if A_CALL.match(a) or A_CALL.match(b):
        x, y = (digits(t[slice(*called(t))] if A_CALL.match(t) else t) for t in (a, b))
        return len(x) >= 7 and x == y
    return web(a) == web(b) and ("?" not in a or "?" not in b or a.partition("?")[2] == b.partition("?")[2])


def agree(words: str, href: str) -> str | None:
    what = kind(href)
    if what is None:
        return None
    every = tokens(words)
    own = [x for k, x in every if k == what]
    if not own:
        return "no" if every else None
    states = set()
    for x in own:
        if what == "mail":
            states.add("exact" if x.casefold() in mails(href) else "no")
        elif what == "phone":
            number = digits(href[slice(*called(href))])
            states.add("exact" if number and (number.endswith(digits(x)) or digits(x).endswith(number)) else "no")
        else:
            a, b = web(x), web(href)
            states.add("exact" if a == b else "within" if b.startswith(a + "/") else "no")
    return "no" if "no" in states else "within" if "within" in states else "exact"


def led(href: str, words: str, new: str) -> str | None:
    if agree(words, href) != "exact":
        return None
    what = kind(href)
    was, now = ([x for k, x in tokens(t) if k == what] for t in (words, new))
    if len(was) != 1 or len(now) != 1 or len(tokens(new)) != 1:
        return None
    was, now = was[0], now[0]
    if what == "mail":
        return re.sub(re.escape(was), lambda m: now, href, count=1, flags=re.I)
    if what == "phone":
        a, z = called(href)
        held, old, put = href[a:z], digits(was), digits(now)
        front = digits(held)[:-len(old)] if len(digits(held)) > len(old) else ""
        if now.strip().startswith("+") or front and len(put) == len(old) + len(front) and put.startswith(front):
            full = put
        elif len(put) == len(old):
            full = front + put
        elif len(old) == 11 and old[0] == "1" and len(put) == 10:  # +1 was written, and is not now
            full = "1" + put
        else:
            return None
        if len(full) == len(digits(held)):  # in the way it is written there
            left = iter(full)
            return href[:a] + re.sub(r"\d", lambda m: next(left), held) + href[z:]
        return href[:a] + ("+" if held.strip().startswith("+") or now.strip().startswith("+") else "") + full + href[z:]
    if web(was) == web(now):
        return href
    scheme, rest = re.match(r"(https?://)?(.*)", href, re.I | re.S).groups()
    put = now if re.match(r"https?://", now, re.I) else (scheme or "https://") + ("www." if rest.lower().startswith("www.") and web(was).split("/")[0] == web(now).split("/")[0] and not now.lower().startswith("www.") else "") + now
    after = re.search(r"[?#].*", href, re.S)
    end = "/" if re.split(r"[?#]", href)[0].endswith("/") and not put.endswith("/") and "?" not in put else ""
    return put + end + (after[0] if after and "?" not in put else "")


def relabelled(words: str, href: str, new: str) -> str | None:
    state, what = agree(words, href), kind(href)
    own = [x for k, x in tokens(words) if k == what]
    if state not in ("exact", "within") or len(own) != 1 or kind(new) != what:
        return None
    was = own[0]
    if what == "mail":
        now = new.partition(":")[2].partition("?")[0]
    elif what == "phone":
        number = digits(new[slice(*called(new))])
        front = len(digits(href[slice(*called(href))])) - len(digits(was))
        number = number[front:] if front > 0 and len(number) == front + len(digits(was)) else number
        if len(number) != len(digits(was)):
            now = new[slice(*called(new))]
        else:
            left = iter(number)
            now = re.sub(r"\d", lambda m: next(left), was)
    else:
        now = re.split(r"[?#]", new)[0].rstrip("/")
        now = now if re.match(r"https?://", was, re.I) else re.sub(r"^https?://", "", now, flags=re.I)
        now = now if was.lower().startswith(("www.", "http")) else re.sub(r"^www\.", "", now, flags=re.I)
        now = now.split("/")[0] if state == "within" and "/" not in was else now
    return words.replace(was, now, 1)
