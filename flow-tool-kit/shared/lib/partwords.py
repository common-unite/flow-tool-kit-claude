"""What a form does while a section's flow or custom component is not in the org, said the same way on the canvas, in the design's reply, in the
build's question and after the build (issues 630, 656, 712).

A chat offered to save a flow as a draft, took a yes, and only then the save failed: no connector creates flows. So the words here come first,
in the design: the flow is a file that somebody deploys, what the form does without it, and the way that needs no flow at all.

    import partwords
    partwords.missing(section, name, what, left_out)   # the build question's line
    partwords.design(plan)                             # one line for each flow of the design
Python 3 standard library only.
"""
from __future__ import annotations

PARTS = {"Flow": ("FlowApiName__c", "flow"), "Lightning Web Component": ("lwcComponentName__c", "custom component")}
BY_FILE = ("A chat writes a flow and checks it, and cannot put it in an org: you get it as a file, with the command that deploys it (for Claude Code, or whoever "
           "deploys to your org), or you build it in Flow Builder from that file")


def title(section: dict) -> str:
    return str(section.get("Title__c") or section.get("Header_Title__c") or "untitled")


def called(field: dict) -> str:
    label = str(field.get("label") or str(field.get("field") or "").rpartition("__c")[0].rpartition("__")[2]).strip()
    return label.rstrip(" :*") or label


def asks(section: dict) -> tuple[list[str], list[str]]:
    """(the questions people answer, the ones only shown) of a section."""
    fields = [f for f in section.get("fields") or [] if f.get("field")]
    return [called(f) for f in fields if not f.get("read_only")], [called(f) for f in fields if f.get("read_only")]


def without(section: dict, kind: str) -> str:
    """What the section does until its flow or component is there."""
    typed, shown = asks(section)
    return ((f"Until it is, the form asks its questions directly: {', '.join(typed)}{'' if typed[-1][-1] in '?.!' else '.'}" if typed else "Until it is, the form shows its questions directly.")
            + (f" {', '.join(shown)} {'stays' if len(shown) == 1 else 'stay'} empty: only that {kind.split()[-1]} fills {'it' if len(shown) == 1 else 'them'} in." if shown else ""))


def missing(section: dict, name: str, what: str = "", left_out: bool = False) -> str:
    """The build question's line for one the org does not have, turned on."""
    kind = PARTS[section["Component_Type__c"]][1]
    said, every = (f"({name}{': ' + what if what else ''})" if kind == "flow" else f"({what})" if what else "").strip(), [called(f) for f in section.get("fields") or [] if f.get("field")]
    lead = (f"The {title(section)} section's flow {said} is not in this org, turned on, yet, and this build does not make it. {BY_FILE}. " if kind == "flow" else
            f"The {title(section)} section's custom component{' ' + said if said else ''} is not built in this org yet, and chat cannot build code. ")
    if not left_out:
        return lead + without(section, kind)
    lost = f" Its questions are left out with it, because your org does not have all of their fields: {', '.join(every)}." if every else ""
    return lead + "Until it is, that section is left out of the form, so it never shows as a blank box." + lost


def simplest(section: dict) -> str:
    """The way that needs no flow, offered before the flow: what people can answer themselves, and what a formula can work out from it."""
    typed, shown = asks(section)
    if not typed or not shown:
        return ""
    return (f"The simplest way needs no flow: people answer “{typed[0]}” themselves, and a formula field on Form Submission, made in Setup, gives "
            f"{' and '.join('“' + s + '”' for s in shown)} from it")


def design(plan: dict, how: bool = True) -> list[str]:
    """One line for each section of the design that needs a flow. `how`: with how a flow gets into an org, which its place on the canvas says already."""
    out = []
    for section in (s for page in plan.get("pages") or [] for s in page.get("sections") or []):
        if section.get("Component_Type__c") != "Flow" or not section.get("FlowApiName__c"):
            continue
        simple = simplest(section)
        out.append(f"{title(section)} needs a flow of its own. {simple + '. ' if simple else ''}{BY_FILE + '. ' if how else ''}{without(section, 'flow')}")
    return out
