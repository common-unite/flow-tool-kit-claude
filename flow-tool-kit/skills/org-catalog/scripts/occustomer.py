"""Which customer a connected org belongs to, so production and every sandbox of one customer share one component library
and one catalog folder (issue 403). Python 3 standard library only.

The key is the My Domain name, the part of the org's address before "--" or the first dot, which production and every
sandbox share: example-garden.my.salesforce.com, example-garden--uat.sandbox.my.salesforce.com and
example-garden--uat.sandbox.lightning.force.com are all "example-garden" (production, and the sandbox "uat"). The
Organization Id of production is kept beside it once production is read.

Where the My Domain comes from, read only and with no extra permission, in this order:
1. The first read's `my_domain` query (ocqueries.py, beside the Organization read): `SELECT FullPhotoUrl FROM User WHERE
   IsActive = true AND UserType = 'Standard' LIMIT 1`. FullPhotoUrl is a standard User field whose address is on the
   org's file domain (<my-domain>.file.force.com, <my-domain>--<sandbox>.sandbox.file.force.com,
   <my-domain>.scratch.file.force.com), so the same read works in Claude Code and in chat.
2. `--my-domain <address>`: in Claude Code the Instance Url of `sf org display` (only that line); in chat the connector's
   instance URL when it shows one.
3. Last, asked once: the address of any Salesforce page the person has open, pasted (`--my-domain`), or the My Domain
   name they confirm (`--customer`).
Organization has no My Domain field. Once an environment is in the library, its Organization Id finds it again.
"""
from __future__ import annotations

import re

HOST = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?([^/:?#\s]+)", re.I)
NAME = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
# The hosts that carry a My Domain name. login., test. and an instance alone (na123.salesforce.com) carry none
MY_DOMAIN_HOSTS = (".my.salesforce.com", ".lightning.force.com", ".vf.force.com", ".file.force.com", ".my.site.com",
                   ".my.salesforce-sites.com", ".my.salesforce-setup.com", ".visualforce.com", ".documentforce.com")
CONTENT = {"c"}  # example-garden--c.vf.force.com: a content domain of production, not a sandbox named c
ASK = ("Which Salesforce is this? Paste the address of any Salesforce page you have open (it starts with https:// and "
       "holds your org's My Domain), so production and every sandbox share one component library.")


def parse(text) -> dict | None:
    """{"host", "customer", "sandbox"} from a My Domain address or host; None when it carries no My Domain name."""
    m = HOST.match(str(text or "").strip())
    host = m.group(1).lower().rstrip(".") if m else ""
    if not host.endswith(MY_DOMAIN_HOSTS):
        return None
    parts = host.split(".")[0].split("--")
    if not NAME.match(parts[0]):
        return None
    sandbox = next((p for p in parts[1:] if p and p not in CONTENT), None)
    return {"host": login_host(host, parts[0], sandbox), "customer": parts[0], "sandbox": sandbox}


def login_host(host: str, customer: str, sandbox: str | None) -> str:
    """The My Domain login host an address stands for: example-garden--uat.sandbox.file.force.com and
    example-garden--uat.sandbox.lightning.force.com are both example-garden--uat.sandbox.my.salesforce.com."""
    if host.endswith(".my.salesforce.com"):
        return host
    kind = next((k + "." for k in ("sandbox", "scratch", "develop") if f".{k}." in host), "")
    return f"{customer}{'--' + sandbox if sandbox else ''}.{kind}my.salesforce.com"


def from_row(row: dict) -> dict | None:
    """A My Domain address anywhere in the Organization row (a connector that gives absolute record URLs), else None."""
    for value in [((row or {}).get("attributes") or {}).get("url")] + [v for v in (row or {}).values() if isinstance(v, str)]:
        found = parse(value)
        if found:
            return found
    return None


def from_rows(rows) -> dict | None:
    """The My Domain from the first read's `my_domain` rows (a user's FullPhotoUrl), else None."""
    for row in rows or []:
        found = from_row(row) if isinstance(row, dict) else None
        if found:
            return found
    return None


def customer_name(text) -> str | None:
    """A My Domain name the person confirmed (--customer): "example-garden", or any address of it."""
    found = parse(text)
    if found:
        return found["customer"]
    name = str(text or "").strip().lower()
    return name if NAME.match(name) else None


def _flag(row: dict, key: str):
    value = (row or {}).get(key)
    return value if isinstance(value, bool) else {"true": True, "false": False}.get(str(value).lower())


def environment(row: dict, my_domain=None, customer=None, read=None) -> dict:
    """The connected environment: name (Production, or the sandbox name from the My Domain), org_id, my_domain (its login
    host), is_sandbox, and customer (the My Domain name; the confirmed one when no My Domain was found; else None).
    read: the `my_domain` query's rows, used first; then the --my-domain address; then the Organization row."""
    found = from_rows(read) or parse(my_domain) or from_row(row)
    is_sandbox = _flag(row, "IsSandbox")
    if is_sandbox is None and found and found["sandbox"]:
        is_sandbox = True
    name = ((found or {}).get("sandbox") or "Sandbox") if is_sandbox else "Production"
    return {"name": name, "org_id": (row or {}).get("Id"), "my_domain": (found or {}).get("host"), "is_sandbox": is_sandbox,
            "customer": (found or {}).get("customer") or customer_name(customer)}


def _id(value) -> str:
    return str(value or "")[:15]


def known_ids(saved: dict, environments: list) -> set:
    return {_id(e.get("org_id")) for e in environments or [] if e.get("org_id")} | ({_id(saved.get("production_org_id"))} - {""})


def recall(env: dict, saved: dict | None, environments: list) -> dict:
    """An environment the library read before with its address, connected now with none read: its name and My Domain as
    the library knows them, so the sandbox "uat" stays "uat"."""
    if env.get("my_domain"):
        return env
    for e in environments or []:
        if e.get("my_domain") and e.get("org_id") and _id(e["org_id"]) == _id(env.get("org_id")):
            return {**env, "name": e.get("name") or env["name"], "my_domain": e["my_domain"],
                    "customer": env.get("customer") or (saved or {}).get("my_domain_name") or (parse(e["my_domain"]) or {}).get("customer")}
    return env


def match(saved: dict | None, environments: list, env: dict, org_name: str = "", confirmed: bool = False) -> tuple[str, str]:
    """('same' | 'new environment' | 'other' | 'ask', the one line to say). saved: the library's customer (my_domain_name,
    production_org_id); environments: those already read; env: environment(). confirmed: the person named the customer."""
    saved = saved or {}
    mine, theirs = saved.get("my_domain_name"), env.get("customer")
    who = org_name or mine or "this customer"
    where = "production" if env.get("name") == "Production" else f"{env.get('name')} sandbox"
    if env.get("org_id") and _id(env["org_id"]) in known_ids(saved, environments):
        return "same", f"This is {who}'s {where}, already in the library."
    if mine and theirs:
        if mine == theirs:
            return "new environment", f"This is {who}'s {where} (My Domain {mine}); using {who}'s component library."
        return "other", (f"Stopped: this library is for the customer with My Domain {mine}, and the connected org is on {theirs}. "
                         "Each customer has its own library.")
    if not theirs:
        return "ask", ASK
    if not environments and not saved:
        return "new environment", f"This is {who}'s {where} (My Domain {theirs}); its component library starts here."
    if confirmed:
        return "new environment", f"This is {who}'s {where}, as you confirmed (My Domain {theirs}); using {who}'s component library."
    old = ", ".join(f"{e.get('name')} ({e.get('org_id')})" for e in environments or []) or "an org"
    return "ask", (f"This library was read from {old} before libraries were kept per customer, so its My Domain is not known. "
                   f"Is {org_name or 'the connected org'} ({theirs}) the same customer? Yes: run again with --customer {theirs}.")


def stamp(saved: dict | None, env: dict) -> dict:
    """The library's customer after reading env: its My Domain name and, once production is read, the production Id."""
    out = {"my_domain_name": (saved or {}).get("my_domain_name") or env.get("customer"),
           "production_org_id": (saved or {}).get("production_org_id")}
    if env.get("is_sandbox") is False and env.get("org_id"):
        out["production_org_id"] = env["org_id"]
    return out


def folder_key(env: dict) -> str | None:
    """The name of a customer's own folder: its My Domain name, else the Organization Id (no My Domain read)."""
    return env.get("customer") or env.get("org_id")
