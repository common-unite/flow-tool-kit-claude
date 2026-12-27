"""A component's Visibility rule: what the package takes, and what it shows for one record and one visitor (issue 834).

* ``problem(rule)``: why the live page would not follow the rule as written, or None. An operator the package does not know is
  always false there, custom logic it cannot parse is always true, and a field reached through a lookup is never read.
* ``shows(rule, record, visitor)``: whether the component shows. The canvas draws each state of a record with it.
* ``rules(page)``: every rule of a page, with where it is.

The rules are conditionalLogicEvaluator's and recordVisibility's (Flow Tool Kit 5.11). Python 3 standard library only.
"""
import datetime
import json
import re

MODES, TYPES = ("showWhen", "hideWhen"), ("AND", "OR", "CUSTOM")
NO_VALUE = ("BLANK", "NOTBLANK", "TRUE", "FALSE")
COMPARE = {"==": lambda a, b: a == b, "!=": lambda a, b: a != b, ">": lambda a, b: a > b, "<": lambda a, b: a < b,
           ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
OPERATORS = (*COMPARE, *NO_VALUE, "CONTAINS", "DOESNOTCONTAIN", "INCLUDES")  # CHANGED needs an edit in progress, which no page has
# What a rule reads besides the page's record. A visitor's profile and role both read as Guest
CONTEXT = ("User.IsGuest", "User.Profile", "User.Role", "User.LanguageLocaleKey", "Device.DeviceSize", "Record.IsNew")
RELATIVE = re.compile(r"(TODAY|NOW)\(\s*([+-]?\d+)?(h)?\s*\)", re.I)
LOGIC_EXAMPLE = "AND(1,OR(2,3))"
REGIONS = ("sections", "header", "footerContent")


def split_logic(text):
    """The arguments of AND(...), OR(...) or NOT(...), split at its own commas"""
    parts, depth, current = [], 0, ""
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    return [*parts, current]


def logic(text, results=None):
    """The condition numbers custom logic uses, or with results (by number) what it comes to. ValueError when the package cannot parse it"""
    text = re.sub(r"\s", "", str(text or "")).upper()
    if text.isdigit():
        return [int(text)] if results is None else results.get(int(text), True)
    call = re.fullmatch(r"(AND|OR|NOT)\((.+)\)", text)
    if not call:
        raise ValueError(text)
    parts = [logic(part, results) for part in split_logic(call.group(2))]
    if call.group(1) == "NOT" and len(parts) != 1:
        raise ValueError(text)
    if results is None:
        return [n for part in parts for n in part]
    return not parts[0] if call.group(1) == "NOT" else (all if call.group(1) == "AND" else any)(parts)


def problem(rule):
    """Why the live page would not follow this rule, or None"""
    if not isinstance(rule, dict):
        return "is not a Visibility rule object"
    if rule.get("ruleMode") not in MODES:
        return f"has ruleMode {rule.get('ruleMode')!r}: use one of {', '.join(MODES)}"
    if rule.get("conditionType") not in TYPES:
        return f"has conditionType {rule.get('conditionType')!r}: use one of {', '.join(TYPES)}"
    conditions = rule.get("conditions")
    if not isinstance(conditions, list) or not conditions or not all(isinstance(c, dict) and c.get("fieldApiName") and c.get("operator") for c in conditions):
        return "needs conditions, each with fieldApiName, operator and value (a rule with none shows the component always: leave visibility out)"
    for c in conditions:
        name, operator = str(c["fieldApiName"]), c["operator"]
        if operator not in OPERATORS:
            return f"compares {name} with {operator!r}, which is never true on the live page: use one of {', '.join(OPERATORS)}"
        if "." in name and name not in CONTEXT:
            return (f"reads {name} through a lookup, which the live page never does: the condition is always false. Put the value in a "
                    "formula field on the page's own object and name that field")
        if operator not in NO_VALUE and c.get("value") in (None, ""):
            return f"compares {name} with no value: give one, or use BLANK or NOTBLANK"
    if rule["conditionType"] == "CUSTOM":
        try:
            used = set(logic(rule.get("customLogic")))
        except ValueError:
            return f"has customLogic {rule.get('customLogic')!r}, which the live page cannot read: write it as {LOGIC_EXAMPLE}"
        if used != set(range(1, len(conditions) + 1)) or [c.get("position") for c in conditions] != list(range(1, len(conditions) + 1)):
            return f"has customLogic {rule['customLogic']!r}: number the conditions with position 1 to {len(conditions)} and use each number"
    return None


def _moment(value):
    """A date or date and time as a UTC datetime, TODAY() and NOW() with their offset worked out; None when it is not one"""
    text = str(value or "").strip()
    relative = RELATIVE.fullmatch(text)
    now = datetime.datetime.now(datetime.timezone.utc)
    if relative:
        base = now if relative.group(1).upper() == "NOW" else now.replace(hour=0, minute=0, second=0, microsecond=0)
        return base + datetime.timedelta(**{"hours" if relative.group(3) else "days": int(relative.group(2) or 0)})
    if not re.match(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        found = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return found if found.tzinfo else found.replace(tzinfo=datetime.timezone.utc)


def _number(value):
    try:
        return float(value if value not in (None, "") else 0)
    except (TypeError, ValueError):
        return float("nan")


def _holds(condition, record):
    name, operator, wanted = condition["fieldApiName"], condition["operator"], condition.get("value")
    if name not in record:
        return False
    value = record[name]
    text = "" if value is None else str(value).lower() if isinstance(value, bool) else str(value)
    if operator in COMPARE:
        left, right = _moment(value), _moment(wanted)
        if right and (left or operator not in ("==", "!=")):
            return bool(left) and COMPARE[operator](left, right)
        if operator in ("==", "!="):
            return COMPARE[operator](text.lower(), str(wanted if wanted is not None else "").lower())
        return COMPARE[operator](_number(value), _number(wanted))
    picked, wanted = text.split(";"), str(wanted if wanted is not None else "")
    return {"BLANK": text == "", "NOTBLANK": text != "", "TRUE": text == "true", "FALSE": text in ("false", ""), "INCLUDES": wanted in picked,
            "CONTAINS": any(wanted.lower() in one.lower() for one in picked), "DOESNOTCONTAIN": bool(text) and wanted not in text}.get(operator, False)


def shows(rule, record, visitor=True):
    """Whether the component shows for this record and a visitor (or, with visitor False, a signed-in member)"""
    conditions = (rule or {}).get("conditions") or []
    if not conditions:
        return True
    record = {"User.Profile": "Guest" if visitor else "", "User.Role": "Guest" if visitor else "", "Record.IsNew": False, "Device.DeviceSize": "large",
              **(record or {}), "User.IsGuest": visitor}
    results = [_holds(c, record) for c in conditions]
    kind = rule.get("conditionType")
    met = any(results) if kind == "OR" else logic(rule.get("customLogic"), dict(enumerate(results, 1))) if kind == "CUSTOM" else all(results)
    return met != (rule.get("ruleMode") == "hideWhen")


def of(item):
    """The item's own Visibility rule, or None: a block keeps it in props, a component in its properties, any other item beside its settings.
    A block's rule with no conditions only names its object"""
    rule = item.get("visibility")
    if item.get("kind") == "block":
        rule = (item.get("props") or {}).get("visibility")
    elif item.get("kind") == "component":
        properties = (item.get("attributes") or {}).get("properties")
        try:
            properties = json.loads(properties) if isinstance(properties, str) else properties
        except ValueError:
            properties = None
        rule = (properties or {}).get("visibility") if isinstance(properties, dict) else None
    if isinstance(rule, dict) and not rule.get("conditions") and set(rule) <= {"objectApiName", "ruleMode", "conditionType", "customLogic", "conditions"} and rule.get("objectApiName"):
        return None
    return rule


def items(section):
    """Every item of a section, tab contents included"""
    stack = [item for column in section.get("columns") or [] for item in column.get("items") or []]
    while stack:
        item = stack.pop(0)
        yield item
        for tab in item.get("tabs") or []:
            stack += tab.get("items") or []


def section_name(section, number, region="sections"):
    return (section.get("_design") or {}).get("id") or (f"section {number}" if region == "sections" else f"{region} {number}")


def rules(page):
    """(where, item, rule) for every rule of the page, its header and its footer"""
    for region in REGIONS:
        sections = page.get(region)
        for number, section in enumerate(sections if isinstance(sections, list) else [], 1):
            for item in items(section):
                rule = of(item)
                if rule is not None:
                    yield section_name(section, number, region), item, rule
