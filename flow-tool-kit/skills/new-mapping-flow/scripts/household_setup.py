#!/usr/bin/env python3
"""The conversion setup a form needs for its people, by org type (shared standard org-types-and-households.md).

Called by mapping_plan.py; also run through `mapping_plan.py --apply-conversion`, which writes the result into plan.json
so build-template sets it. Standard library only, so it runs in claude.ai chat's code sandbox as well as Claude Code.

    conversion_setup(plan, catalog, spec) -> {org_type, extension, kind, status, template, sections, recommendation, ...}

Never guesses the org type: it reads catalog["conversion"] (org-catalog). No catalog, or an unknown type, is a question.
Sales Cloud and custom orgs get Account conversion plus Add to Account and no householding, no household name question.
"""
from __future__ import annotations

PRODUCT_URL = "https://install.common-unite.com/products/flow-tool-kit"  # partner-clean: allow R1
PLAN_SLUG = {"npsp": "npsp", "nonprofit_cloud": "npc"}
EXT_KEY = {"npsp": "npsp", "nonprofit_cloud": "npc"}
ARROW = "\U0001f449"
N = "FlowToolKit__"

# Regular Salesforce names a new Account only from Company; a household there is named after Contact 1 in a clone of the
# packaged Account mapping flow, which form-design never replaces with a question
ACCOUNT_FLOW = "Form_Submission_Convert_Process_Account_Overridable"
HOUSEHOLD_NAME = {"flow": ACCOUNT_FLOW, "field": "Name", "from": N + "Contact1_Last_Name__c", "suffix": " Household",
                  "when": "Company is blank"}

NPSP_MATCH = "NPSP_Contact_Personal_Email_Match"
NPC_MATCH = "Standard_PersonAccount_Match_Rule_v1_0"


def plan_url(org_type: str, version: str | None = None) -> str:
    """The install plan's direct link. The NPSP plan is not listed on the product's front page, so a partner needs this link.
    With no version label, the product page (the plan is named in the recommendation)."""
    slug = PLAN_SLUG.get(org_type)
    return f"{PRODUCT_URL}/{version}/{slug}" if slug and version else PRODUCT_URL


def fetch_latest_label(timeout: int = 5) -> str | None:
    """The product's most recent version label from the install site, or None offline (chat sandboxes often have no network)."""
    import json
    import urllib.request
    try:
        with urllib.request.urlopen("https://install.common-unite.com/api/products/?slug=flow-tool-kit", timeout=timeout) as r:  # noqa: S310  partner-clean: allow R1
            data = json.load(r)
        data = data if isinstance(data, list) else data.get("results", [])
        return ((data[0] or {}).get("most_recent_version") or {}).get("label")
    except Exception:  # offline, blocked or a changed API: the caller falls back to the product page
        return None


def bare(name: str | None) -> str:
    return (name or "").replace(N, "")


# ---------------------------------------------------------------- reading the plan
def member_sections(plan: dict) -> list[dict]:
    """Sections that repeat people: a Repeater or Table section whose component is on Contact, or a section that already
    carries a Contact conversion rule with a repeater design."""
    components = {c.get("key"): c for c in plan.get("components") or [] if c.get("key")}
    found = []
    for pi, page in enumerate(plan.get("pages") or []):
        for si, section in enumerate(page.get("sections") or []):
            repeats = section.get("component_type") in ("Repeater", "Table") or section.get("repeater_design")
            obj = bare((components.get(section.get("component")) or {}).get("object"))
            design = section.get("repeater_design") or {}
            if repeats and section.get("row_is") != "record" and (obj in ("Contact", "") or bare(design.get("object")) == "Contact"):
                found.append({"page": pi, "section": si, "key": section.get("component"), "section_ref": section})
    return found


def _field_names(plan: dict, members: list[dict]) -> list[str]:
    names = []
    for m in members:
        sec = m["section_ref"]
        names += [str(f.get("field") or "") for f in sec.get("fields") or []]
        design = (sec.get("repeater_design") or {}).get("repeater") or {}
        names += [str(c.get("field") or "") for c in design.get("columns") or []]
    return names


def _names_account(plan: dict, spec: dict) -> bool:
    """Whether the form can name a new Account: a Company answer (the packaged field) or an Account Name answer."""
    if (spec.get("conversion") or {}).get("account_name"):
        return True
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for field in section.get("fields") or []:
                name = bare(field.get("field"))
                if name == "Company__c" or (bare(field.get("object")) == "Account" and name == "Name"):
                    return True
    return False


def _account_answers(plan: dict) -> bool:
    for page in plan.get("pages") or []:
        for section in page.get("sections") or []:
            for field in section.get("fields") or []:
                if bare(field.get("object")) == "Account" or bare(field.get("field")).startswith(("Company", "Website")):
                    return True
    return any(bare(c.get("object")) == "Account" for c in plan.get("components") or [])


def read_intent(plan: dict, spec: dict) -> dict:
    """What the form is for, from the plan and this skill's spec: a household, an organization, or just people."""
    intake = plan.get("intake") or {}
    answers = spec.get("conversion") or {}
    members = member_sections(plan)
    account_answers = bool(answers.get("account_answers")) or _account_answers(plan)
    kind = answers.get("account")
    if kind not in ("household", "organization", "none"):
        if intake.get("household") or (members and not (intake.get("organization") or answers.get("organization"))):
            kind = "household"
        elif intake.get("organization") or answers.get("organization"):
            kind = "organization"
        else:
            kind = "none"
    second = bool(members) or bool(answers.get("second_person"))
    relationships = bool(answers.get("relationships")) or any("relationship" in n.lower() for n in _field_names(plan, members))
    return {"kind": kind, "no_account": answers.get("account") == "none", "members": members, "second_person": second, "account_answers": account_answers,
            "relationships": relationships, "employer_too": bool(intake.get("organization") and (intake.get("household") or members))}


# ---------------------------------------------------------------- the values, per case
def _pair(n: int, add: bool = True, extras: tuple = ()) -> list[str]:
    base = [f"Contact{n}"] + ([f"Contact{n} {ARROW} Add to Account"] if add else [])
    return base + [f"Contact{n} {ARROW} {e}" for e in extras]


def npsp_values(intent: dict) -> tuple[dict, str]:
    kind = intent["kind"]
    rules: list[str] = []
    template = {"Conversion_Type__c": "Contact(s)", "Contact_Matching_Rules__c": NPSP_MATCH}
    if kind == "household":
        template["Account_Record_Type__c"] = "HH_Account"
        if intent["account_answers"]:
            rules.append("Account")
        rules += _pair(1) + (_pair(2) if intent["second_person"] else [])
    elif kind == "organization":
        template["Account_Record_Type__c"] = "Organization"
        rules += ["Account"] + _pair(1) + (_pair(2) if intent["second_person"] else [])
    else:
        rules += _pair(1, add=False) + (_pair(2, add=False) if intent["second_person"] else [])
    template["Conversion_Rules__c"] = ";".join(rules)
    return template, "Contact2"


def npc_values(intent: dict) -> tuple[dict, str]:
    kind = intent["kind"]
    template = {"Conversion_Type__c": "Contact(s)", "Contact_Record_Type__c": "PersonAccount", "Contact_Matching_Rules__c": NPC_MATCH}
    rules: list[str] = []
    group = ("Is Primary Group", "Included In Group")
    if kind == "household":
        template["Account_Record_Type__c"] = "Household"
        rules += ["Account", "Account is Household"] + _pair(1, extras=group)
        if intent["second_person"]:
            rules += _pair(2, extras=group)
        if intent["relationships"] and intent["second_person"]:
            rules.append("Create Relationships")
    elif kind == "organization":
        template["Account_Record_Type__c"] = "Organization"
        rules += ["Account"] + _pair(1) + (_pair(2) if intent["second_person"] else [])
    else:
        rules += _pair(1, add=False) + (_pair(2, add=False) if intent["second_person"] else [])
    template["Conversion_Rules__c"] = ";".join(rules)
    return template, "Contact2"


def sales_values(intent: dict) -> tuple[dict, str]:
    """Regular Salesforce: Account conversion plus Contact 1 Add to Account (and Contact 2 for more people), which only puts
    the Contact on that Account. Never a household: the client's own definition of one is not known and not guessed. Only an
    explicit spec answer (conversion.account = none) drops the Account."""
    if intent["no_account"]:
        rules = _pair(1, add=False) + (_pair(2, add=False) if intent["second_person"] else [])
        return {"Conversion_Type__c": "Contact(s)", "Conversion_Rules__c": ";".join(rules)}, "Contact2"
    rules = ["Account"] + _pair(1) + (_pair(2) if intent["second_person"] else [])
    return {"Conversion_Type__c": "Account", "Conversion_Rules__c": ";".join(rules)}, "Contact2"


# ---------------------------------------------------------------- the setup
def conversion_setup(plan: dict, catalog: dict, spec: dict, *, version: str | None = None) -> dict:
    out = {"org_type": None, "extension": {"state": "not-applicable"}, "kind": None, "status": None, "template": {}, "sections": [],
           "recommendation": None, "plan_url": None, "problems": [], "questions": [], "warnings": [], "notes": []}
    conv = (catalog or {}).get("conversion") or {}
    org_type = conv.get("org_type")
    out["org_type"] = org_type
    if not org_type or org_type == "unknown":
        out["status"] = "org-type-unknown"
        out["questions"].append("Which kind of org will the form run in: NPSP, Nonprofit Cloud, or Sales Cloud (neither)? The catalog does not say "
                                "(run org-catalog first, or the object read failed). Conversion is not planned until this is known: adding a "
                                "Contact to an Account means something different in each (../../shared/standards/org-types-and-households.md).")
        return out
    intent = read_intent(plan, spec)
    out["kind"] = intent["kind"]
    members = intent["members"]

    def sections(rule: str, add: bool) -> list[dict]:
        # A section already planned on the main person's rule, or asking the main person's fields, is refused and left as it is
        found = []
        for m in members:
            section = m["section_ref"]
            name = section.get("Title__c") or section.get("Header_Title__c") or m["key"]
            kept, asks = str(section.get("Conversion_Rule__c") or ""), sorted({bare(f) for f in _field_names({}, [m]) if bare(f).startswith("Contact1_")})
            if kept.startswith("Contact1") or asks:
                why = f"converts on {kept}" if kept.startswith("Contact1") else f"asks {', '.join(asks)}"
                out["problems"].append(f"section {name!r} is rows of people and {why}, the main person's. Rows of people convert on Contact 2 in "
                                       "every org type. Nothing was changed: put its questions on the Contact 2 fields, set a Contact2 rule in its "
                                       "spec, and run build-repeater's or build-table's section command again. Records its rows already became "
                                       "stay as they are.")
                continue
            found.append({"page": m["page"], "section": m["section"], "key": m["key"],
                          "keys": {"Conversion_Rule__c": rule, "Add_to_Account__c": add}})
        return found

    if org_type == "sales_cloud":
        template, rule = sales_values(intent)
        out["template"] = template
        out["sections"] = sections(rule, not intent["no_account"])
        out["status"] = "ready"
        out["extension"] = {"state": "not-applicable"}
        out["notes"].append("Regular Salesforce: Account conversion plus Add to Account, which only puts the Contact on that Account. No householding "
                            "and no household name are set up: whatever a household means in this org is the client's own definition, which the "
                            "skills do not know and do not try to build.")
        if not intent["no_account"] and not _names_account(plan, spec):
            if intent["kind"] == "household":
                # A household is named after its people, never by a question the source does not ask (a question added for the
                # conversion's sake is an invented question on a form that should look like the original)
                out["account_name"] = dict(HOUSEHOLD_NAME)
                out["notes"].append("The household Account is named from Contact 1's last name, never from a question the form does not ask: "
                                    f"clone {ACCOUNT_FLOW} (Conversion Map Flow (Account)) and map Account Name to "
                                    "{!Setup.formSubmission.FlowToolKit__Contact1_Last_Name__c} & ' Household' when Company is blank, then select "
                                    "the clone on the template. Add no Household name question.")
            else:
                out["warnings"].append("The Account rule names a new Account from the Company answer, and this form has no Company (or Account "
                                       "name) question, so the Account would have no name. Add the question, or set conversion.account to none in "
                                       "mapping-spec.json to convert the people with no Account.")
        return out

    if conv.get("read") is False:
        # org-catalog's first read leaves the extensions' packages, flows and defaults to the field read
        out["status"] = "not-read"
        out["problems"].append("Whether the Flow Tool Kit extension is installed and wired in is not read yet: run org-catalog's field read "
                               "(org-catalog SKILL.md, The field read), then this again. Nothing about the extension is assumed.")
        return out
    ext = (conv.get("extensions") or {}).get(EXT_KEY[org_type]) or {}
    label = "NPSP" if org_type == "npsp" else "Nonprofit Cloud"
    out["plan_url"] = plan_url(org_type, version)
    declined = "declined" in ((spec.get("conversion") or {}).get("extension"), (plan.get("intake") or {}).get("conversion_extension"))
    if declined:
        out["extension"] = {"state": "declined"}
    elif ext.get("installed") and ext.get("wired"):
        out["extension"] = {"state": "wired", "version": ext.get("version")}
    elif ext.get("installed"):
        out["extension"] = {"state": "installed-not-wired", "version": ext.get("version")}
    else:
        out["extension"] = {"state": "missing"}

    state = out["extension"]["state"]
    if state == "missing":
        out["status"] = "extension-needed"
        out["recommendation"] = (
            f"This org runs {label}. Householding there is not what the base Flow Tool Kit does, so I strongly recommend installing the "
            f"Flow Tool Kit {label} extension first. It carries the conversion flows and controllers that build and name households, and "
            "its install plan updates your form templates with them, adds the picklist values the templates need and points the conversion "
            f"defaults at them. Install it here: {out['plan_url']}"
            + ("" if version else " (the plan is named 'Install Flow Tool Kit for " + ("NPSP" if org_type == "npsp" else "Nonprofit Cloud") + "')")
            + ". You can skip it and build your own conversion, and I will help, but that is a larger piece of work and the extension is the "
            "recommended path.")
        out["questions"].append(f"Install the {label} extension first (recommended), or build your own conversion? Nothing is set for the "
                                "template's people until you choose; a declined extension is recorded once in mapping-spec.json "
                                '("conversion": {"extension": "declined"}).')
        return out
    if state == "declined":
        out["status"] = "own-build"
        out["notes"].append(
            f"Extension declined, {label}: the skills build the Form Template, its pages and sections, and set no people conversion. "
            f"Householding in {label} has a known meaning that the Flow Tool Kit extension handles; without it, or your own build, "
            "it will not work, and the conversion is yours to build. We highly recommend the extension, and cannot help with the conversion "
            "process without it.")
        return out

    values, rule = (npsp_values if org_type == "npsp" else npc_values)(intent)
    out["template"] = values
    out["sections"] = sections(rule, intent["kind"] in ("household", "organization"))
    out["status"] = "ready" if state == "wired" else "needs-wiring"
    if state == "installed-not-wired":
        out["warnings"].append(f"The {label} extension is installed but not wired in: the Form Template Conversion Mapping Default named Controller still "
                               "names the base flow, so every template runs the base conversion and no household is built. Run the install plan's "
                               "'Apply Conversion Mapping Defaults' step again, or edit the existing FlowToolKit__ records (Controller, Primary_Contact, "
                               "Alternate_Contact" + (", Account" if org_type == "nonprofit_cloud" else "") + "); never create a new record.")
    if not conv.get("defaults_read"):
        out["warnings"].append("The conversion defaults were not read, so whether the extension is wired in is unknown. Check the Controller default.")
    if intent["employer_too"] and intent["kind"] == "household":
        out["warnings"].append("The form asks for a household and an employer, but one template builds one Account (the household). The employer stays "
                               "an answer on the submission, and the plan states that.")
    if org_type == "npsp":
        out["notes"].append("NPSP builds and names the household from Contact 1 (never written by the form); an organization is linked by an "
                            "affiliation, never by AccountId. Account Model must be Household Account.")
    else:
        out["notes"].append("The extension builds the household (an Account, a Party Relationship Group and one relation per member) and names it "
                            "from the company name, else '<last name> Household'. People are Person Accounts.")
    out["notes"].append("Every Conversion Map Flow field stays on Default: the extension takes over through the conversion defaults, not a picklist value.")
    return out


# ---------------------------------------------------------------- writing it into the plan
def apply_to_plan(plan: dict, setup: dict) -> list[str]:
    """Write the template and section values into plan.json (build-template reads them). Returns what changed, one line each."""
    changes = []
    template = plan.setdefault("template", {})
    for key, value in (setup.get("template") or {}).items():
        if template.get(key) != value:
            changes.append(f"template.{key}: {template.get(key)!r} -> {value!r}")
            template[key] = value
    for item in setup.get("sections") or []:
        section = plan["pages"][item["page"]]["sections"][item["section"]]
        for key, value in item["keys"].items():
            if section.get(key) != value:
                changes.append(f"section {item.get('key') or item['section']}.{key}: {section.get(key)!r} -> {value!r}")
                section[key] = value
    return changes
