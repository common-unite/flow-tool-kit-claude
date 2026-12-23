"""What a form's submissions create, said the same way on the canvas and in the build question (chat test F1/C2: the canvas
reply said "submitting creates a Contact", and the build question after its yes said the Conversion Type stays Bypass; issue 636).

build-template sets no conversion: its values depend on the org type and the extension (new-mapping-flow's
household_setup.py). So while the plan's Conversion_Type__c is unset or Bypass, the records the design aims at are made
by a later step, and both the canvas facts (form-design planrules.facts) and the build question (build-template
conversion_lines) say so in these words.

Python 3 standard library only.
"""
from __future__ import annotations

N = "FlowToolKit__"


def targets(plan: dict) -> list[str]:
    """The records the design says the answers reach, other than the Form Submission: the intake's objects, then each
    component's mapped object, once each ("Contact", "Account")."""
    names = [str(o) for o in (plan.get("intake") or {}).get("objects") or []]
    names += [str(c.get("object") or "") for c in plan.get("components") or [] if (c.get("form_template_mapping") or {}).get("fields")]
    names = [n.removeprefix(N).removesuffix("__c") for n in names]
    return [n for n in dict.fromkeys(names) if n and n != "Form_Submission"]


def set_by_plan(plan: dict) -> bool:
    """True when the plan itself sets a conversion (a Conversion Type other than Bypass): then the form makes its records."""
    said = (plan.get("template") or {}).get("Conversion_Type__c")
    return bool(said) and str(said) != "Bypass"


def records(names: list[str]) -> str:
    return f"the {', '.join(names)} record{'s' if len(names) > 1 else ''}"


def not_built(plan: dict) -> str:
    """The one sentence for a new form whose plan sets no conversion, or "" when there is nothing to say."""
    names = [] if set_by_plan(plan) else targets(plan)
    if not names:
        return ""
    return (f"Not in this build: creating or updating {records(names)} from each submission. The answers save on the Form Submission, "
            "and its Conversion Type stays Bypass until the conversion is set up, the next step after this build.")
