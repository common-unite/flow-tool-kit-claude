"""What a plan's rules, template switches and page headers are written as in Salesforce: one copy for the skill that
draws a form (form-design) and the skill that builds it (build-template), so a drawing cannot show another form.

    record_rule   a page, section or payment rule, the JSON of Conditional_Logic__c and Payment_Conditions__c
    field_rule    a field's rule inside a component's JSON (conditionalLogic__r)
    template_settings   the form-type switches the build adds for the template keys a plan leaves out
    page_header   a page's own header fields

Field names pass through `name`, so the build can resolve them in the org and the drawing can leave them as the plan
writes them. Python 3 standard library only.
"""
from __future__ import annotations

STAR = "*__"
NO_VALUE = ("TRUE", "FALSE", "BLANK", "NOTBLANK")  # operators the package evaluates with no value


def _as_is(name: str) -> str:
    return name


def rule_type(condition: dict) -> str:
    return (condition.get("type") or "AND").upper()


def rows(condition: dict, name=_as_is) -> list[dict]:
    """A rule's conditions in order: {"field", "operator", "value"}; the operator is == when the plan gives none."""
    return [{"field": name(c["field"]), "operator": c.get("operator", "=="), "value": c.get("value")} for c in condition.get("conditions") or []]


def record_rule(condition: dict, object_name: str, name=_as_is) -> dict:
    """A page, section or payment rule, in the shape the package evaluates."""
    return {"objectApiName": object_name,
            "ruleMode": "hideWhen" if condition.get("mode") == "hideWhen" else "showWhen",
            "conditionType": rule_type(condition),
            **({"customLogic": condition["custom"]} if condition.get("custom") else {}),
            "conditions": [{"fieldApiName": c["field"], "operator": c["operator"], "value": c["value"], "position": i + 1}
                           for i, c in enumerate(rows(condition, name))]}


def field_rule(condition: dict, qualified_name: str, name=_as_is) -> dict:
    """A field rule inside a component's JSON: the field points at it with conditionalLogic__c and displayType SHOW, so it
    only ever shows the field, whatever the plan's mode."""
    entry = {"QualifiedApiName": qualified_name, "Label": condition["label"], f"{STAR}conditionType__c": rule_type(condition),
             f"{STAR}conditions__r": [{"QualifiedApiName": f"{qualified_name}_C{i + 1}", f"{STAR}position__c": i + 1,
                                       f"{STAR}fieldName__c": c["field"], f"{STAR}operation__c": c["operator"],
                                       **({f"{STAR}value__c": str(c["value"])} if c["operator"] not in NO_VALUE else {})}
                                      for i, c in enumerate(rows(condition, name))]}
    if condition.get("custom"):
        entry[f"{STAR}customLogic__c"] = condition["custom"]
    return entry


def counted_long(plan: dict) -> bool:
    pages = plan.get("pages") or []
    minutes = sum(float(p.get("Estimated_Time__c") or 0) for p in pages)
    return len(pages) >= 3 and (str(plan.get("form_kind") or "").lower() in ("application", "grant") or minutes >= 10)


def review_subtitle(plan: dict) -> str:
    """The line under the review page's title when the plan writes none: never the package's own ("Please review the
    information below."), which nobody saw on the design. It names the form's own submit button."""
    return f"Check your answers below, then choose {(plan.get('template') or {}).get('Submit_Button_Label__c') or 'Submit'}."


def template_settings(plan: dict) -> tuple[dict, list[str]]:
    """The form-type rules' template switches, for keys the plan does not set (form-design normally writes them all).

    Long (form_type "long"): stages mode, Save Progress, the review screen, and the answers PDF when a confirmation email
    is sent. The Save Progress email serves ordinary pages only: a stages template never sends it, and the stages
    'Email me a resume link' button has its own email, so it is never turned on in stages mode."""
    template = plan.get("template") or {}
    long_form = (plan.get("form_type") or "").lower() == "long" or (not plan.get("form_type") and counted_long(plan))
    stages = template.get("Stages_Mode__c", long_form)
    save = template.get("Allow_Save_Progress__c", long_form)
    out = {"Stages_Mode__c": stages, "Allow_Save_Progress__c": save, "Enable_Review_Screen__c": long_form,
           "Send_Save_Progress_Email__c": bool(save) and not stages,
           "Attach_PDF_Confirmation__c": long_form and bool((plan.get("emails") or {}).get("confirmation"))}
    notes = []
    if stages and template.get("Send_Save_Progress_Email__c"):
        notes.append("Send_Save_Progress_Email__c was on in stages mode, where the package never sends it; it is built off. "
                     "The stages 'Email me a resume link' button sends Email_Template_Name_Resume_Form__c instead.")
    settings = {k: v for k, v in out.items() if k not in template}
    if template.get("Review_Page_Subtitle__c") is None:
        settings["Review_Page_Subtitle__c"] = review_subtitle(plan)
    if stages:
        settings["Send_Save_Progress_Email__c"] = False
    return settings, notes


def page_header(page: dict) -> dict:
    """A page's own header, as Form Template Page fields; {} when it has none."""
    head = page.get("header") or {}
    if not head:
        return {}
    return {k: v for k, v in {"Header_Title__c": head.get("title"), "Header_Subtitle__c": head.get("subtitle"),
                              "Header_Icon_Name__c": head.get("icon"), "Header_Style__c": head.get("style"),
                              "Show_Header__c": True if head.get("title") else None}.items() if v is not None}
