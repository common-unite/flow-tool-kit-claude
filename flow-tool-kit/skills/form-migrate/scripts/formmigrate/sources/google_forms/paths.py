"""Every path that reaches each section of a Google Form, as one show-and-hide rule per section.

Branching in Google Forms is navigation. A section is reached three ways: a choice jumps to it, the section before it
continues into it, or a section's own end ("After section 2: go to section 4") sends people there. A rule built from
the jumps alone hides the section from everyone who arrives another way, so each section's rule ORs every path.

Each section's reach is a set of answers, any of which leads there: a choice that jumps there, a choice that continues
when the next section is this one, or an optional branching question left blank (which continues). A section with no
branching question passes on whatever leads to it.

The first section is reached by everyone, and so is a section those answers cover whole (every choice of a required
question everyone sees): no rule. A section whose paths cannot be written as "any of these answers" (two branching
questions in one section, a blank answer in a section only some people see, a destination code this reader does not
know) gets no rule and a finding that names every path, never a guess.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field

from ... import conditions as conditions_module
from .parser import SUBMIT

ALWAYS = "always"
UNRULED = "unruled"


@dataclass
class Rule:
    expression: str
    tree: dict


@dataclass
class Paths:
    rules: dict[int, Rule] = dataclass_field(default_factory=dict)
    findings: list[str] = dataclass_field(default_factory=list)
    unruled: list[int] = dataclass_field(default_factory=list)
    branches: bool = False


@dataclass
class _Edge:
    """One way into a section: from a section, by an answer (``atom``), or whenever that section is done (None)."""
    source: int
    atom: tuple | None
    words: str
    certain: bool = True


def read(model, field_id) -> Paths:
    """The rules, findings and unruled sections of ``model``; ``field_id(question)`` names a question's answer."""
    out = Paths()
    asked: dict[str, object] = {}
    edges = _edges(model, field_id, out, asked)
    reach = _reach(edges)
    final = {i: _simplify(value, asked, reach) for i, value in reach.items()}
    for i, section in enumerate(model.sections[1:], start=1):
        value = final[i]
        named = "; ".join(dict.fromkeys(edge.words for edge in edges[i]))
        if not value:
            out.findings.append(f"No path reaches the section \"{section.title}\": no choice goes to it and the section "
                                "before it goes elsewhere. Confirm whether it is still used.")
        elif value == UNRULED:
            out.unruled.append(i)
            out.findings.append(f"The section \"{section.title}\" has no rule, because its paths cannot be written as "
                                f"one. It is reached by: {named}. Confirm on the live form who sees it, and write the "
                                "rule with every path.")
        elif value != ALWAYS:
            out.rules[i] = _rule(value, asked)
            if len(edges[i]) > 1:
                out.findings.append(f"The section \"{section.title}\" is reached by more than one path, and its rule "
                                    f"holds every one: {named}.")
    return out


def _edges(model, field_id, out: Paths, asked: dict) -> dict[int, list[_Edge]]:
    """Every way into each section, in page order; fills ``asked`` with the branching questions by answer id."""
    index_of = {s.item_id: i for i, s in enumerate(model.sections) if s.item_id}
    edges: dict[int, list[_Edge]] = {i: [] for i in range(len(model.sections))}

    def enter(target, edge) -> None:
        if target is not None:
            edges[target].append(edge)

    for i, section in enumerate(model.sections):
        following = model.sections[i + 1] if i + 1 < len(model.sections) else None
        after = following.previous_goes_to if following else None
        end, known = (i + 1 if following else None), True
        if after is not None:
            out.branches = True
            end = index_of.get(str(after))
            if end is None and after != SUBMIT:
                end, known = i + 1, False
                out.findings.append(f"After \"{section.title}\" the form goes to a destination this reader does not know "
                                    f"({after}). Read it on the live form (\"After section ...\").")
        branching = [q for q in model.questions if q.page == i and q.kind in ("multiple_choice", "dropdown")
                     and any(c.go_to is not None for c in q.choices)]
        if not branching:
            words = f"finishing \"{section.title}\"" + (" (its \"go to section\" end)" if after is not None else "")
            enter(end, _Edge(i, None, words, known))
            continue
        out.branches = True
        # With two branching questions in one section the last one answered decides, which no single rule says.
        one = len(branching) == 1
        for question in branching:
            name = field_id(question)
            asked[name] = question
            for choice in question.choices:
                atom, words = ("choice", name, choice.label), f"\"{question.title}\" is \"{choice.label}\""
                if choice.go_to is None:
                    enter(end, _Edge(i, atom, words, one and known))
                elif choice.go_to == SUBMIT:
                    out.findings.append(f"Choosing \"{choice.label}\" on \"{question.title}\" submits the form "
                                        "straight away; the rebuild needs the same early finish.")
                elif str(choice.go_to) in index_of:
                    enter(index_of[str(choice.go_to)], _Edge(i, atom, words, one))
                else:
                    out.findings.append(f"\"{choice.label}\" on \"{question.title}\" jumps to unknown section "
                                        f"{choice.go_to}; read where it goes on the live form.")
                    enter(end, _Edge(i, atom, words + " (where it goes could not be read)", False))
            if not question.required:
                enter(end, _Edge(i, ("blank", name, ""), f"\"{question.title}\" is left blank", one and known))
    return edges


def _reach(edges) -> dict[int, object]:
    """Each section's reach: ALWAYS, UNRULED, or the set of answers that lead there. Grown until nothing changes, so a
    jump back to an earlier section is read too."""
    reach: dict[int, object] = {i: frozenset() for i in edges}
    reach[0] = ALWAYS
    changed = True
    while changed:
        changed = False
        for i, ways in edges.items():
            value = reach[i]
            for edge in ways:
                came = reach[edge.source]
                if came:
                    step = came if edge.atom is None else frozenset([edge.atom])
                    value = _join(value, step if edge.certain else UNRULED)
            if value != reach[i]:
                reach[i], changed = value, True
    return reach


def _join(left, right):
    if ALWAYS in (left, right):
        return ALWAYS
    if UNRULED in (left, right):
        return UNRULED
    return left | right


def _simplify(value, asked, reach):
    """A question whose every answer leads here is the same as reaching the section that asks it."""
    seen = set()
    while isinstance(value, frozenset):
        whole = next((n for n in sorted({a[1] for a in value} - seen) if _every_answer(asked[n], n) <= value), None)
        if whole is None:
            break
        seen.add(whole)
        value = _join(frozenset(a for a in value if a[1] != whole), reach[asked[whole].page])
    if isinstance(value, frozenset) and any(a[0] == "blank" and reach[asked[a[1]].page] != ALWAYS for a in value):
        return UNRULED  # "left blank" only means something to people who saw the question
    return value


def _every_answer(question, name) -> frozenset:
    answers = {("choice", name, c.label) for c in question.choices}
    return frozenset(answers if question.required else answers | {("blank", name, "")})


def _rule(value, asked) -> Rule:
    """One "any of these answers" tree, in page order. A blank answer reads as "none of the choices that go elsewhere"."""
    trees, words = [], []
    order = list(asked)
    for name in sorted({a[1] for a in value}, key=order.index):
        chosen = {a[2] for a in value if a[0] == "choice" and a[1] == name}
        blank = ("blank", name, "") in value
        references = [f"{name}::{c.label}" for c in asked[name].choices if (c.label in chosen) != blank]
        refs = [conditions_module.ref(r) for r in references]
        if blank:
            trees.append(conditions_module.negate(refs[0] if len(refs) == 1 else conditions_module.any_of(refs)))
            words.append("NOT " + (references[0] if len(refs) == 1 else f"({' OR '.join(references)})"))
        else:
            trees += refs
            words += references
    return Rule(" OR ".join(words), trees[0] if len(trees) == 1 else conditions_module.any_of(trees))
