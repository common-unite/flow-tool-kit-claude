"""The reply's one closing ask (issue 452). A first canvas used to end on two: the brand kit's offer and the
build step, or a fillable PDF's "is that right?" beside the look question. A draw gathers everything it could ask, in
order of what the person must decide first, and prints one as the reply's ask; each of the others is one statement the
person can take up, never a second question.

Python 3 standard library only.
"""
from __future__ import annotations

ONE = "The reply's one ask, at its end, as it is (ask nothing else in this reply; the next step is a statement, never a second question)"
STATED = "Not asked in this reply, which has its one ask: say it as one statement, as it is"


def lines(asks: list, indent: str = "    ") -> list[str]:
    """`asks`: (how the ask is introduced, the ask's own words, the same thing as a statement), most pressing first.
    The first is asked; the rest are stated."""
    out = []
    for n, (how, ask, statement) in enumerate(a for a in asks if a and a[1]):
        if n == 0:
            out.append(f"{indent}{ONE}. {how}\n{indent}" + ask.replace("\n", "\n" + indent))
        elif statement:
            out.append(f"{indent}{STATED}: {statement}")
    if not out:
        out.append(f"{indent}This reply asks nothing: it ends on the canvas link and the next step as one statement.")
    return out
