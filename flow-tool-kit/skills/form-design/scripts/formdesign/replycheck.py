"""The reply as the draw printed it, held against the reply about to be sent (issue 734).

A draw printed two weak matches and a rule warning, and the reply named neither. The lines a person needs before they answer are kept when the
reply is printed, and `missing` names each one a draft leaves out or changes. Python 3 standard library only.
"""
from __future__ import annotations

import html
import json
import pathlib
import re

FILE, SENT = "reply.json", "reply-sent.json"
HOW = "This is the reply, and there is no other. Before you send it: {command} - <<'REPLY' ... your whole reply ... REPLY prints READY, or your reply whole with each line it left out put in: give it that one the same way, and send it once it is READY. The next --edits stops until it was."
WITH_THE_BUILD = "A build of this form was asked for already, so this change and the build's question go in one reply. Make the calls printed here, send nothing of the reply below, and then run: {again}\nIt prints the one reply to send: what changed, and the question under it."
AT_THE_END = "The reply to send is the last thing printed here. When this output is cut off before it, {command} prints it whole."
LINK = "Your canvas: "
COUNTED = re.compile(r"^(\d+)\. ")


def how(out: pathlib.Path, command: str) -> str:
    """What becomes of the reply a draw prints. A build that was asked for and has no answer yet is build-template's to say (its owedreply.stands)."""
    again = _read((out.parent if out.name == "design" else out) / "build-asked.json").get("again")
    return WITH_THE_BUILD.format(again=again) if again else HOW.format(command=command)


def lines(reply: list) -> list[str]:
    """The lines nobody may leave out of a printed reply: all of it, from its opening to its last line. Not a place the chat fills in itself, in brackets."""
    end = reply.index("END OF THE REPLY") if "END OF THE REPLY" in reply else len(reply)
    return [COUNTED.sub("", x) for x in reply[1:end] if x.strip() and not x.startswith("(")]


def keep(out: pathlib.Path, reply: list, whole: list | None = None, unsettled: bool = False, nothing: bool = False) -> None:
    """The printed reply as it is, its own lines, and every line that stands with it (`whole`, a change's reply says the new ones alone). `unsettled`: a Round line asks for one
    more draw before any reply is sent. `nothing`: a change's reply over no change and with no new line, which nobody is owed."""
    out.mkdir(parents=True, exist_ok=True)
    (out / FILE).write_text(json.dumps({"lines": lines(reply), "stands": lines(whole or reply), "printed": reply, **({"unsettled": True} if unsettled else {}), **({"nothing": True} if nothing else {})}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _mark(out: pathlib.Path) -> pathlib.Path:
    """Beside the canvas's files, which a redraw can clear."""
    return (out.parent if out.name == "design" else out) / SENT


def _read(path: pathlib.Path) -> dict:
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def ready(out: pathlib.Path) -> None:
    """A reply was READY. The one thing that says a reply was sent (issue 776): no draw, no publish and no reply that was NOT READY does. What stood with it is what a
    change's reply need not say again; a build's reply holds no first one."""
    kept, held = _read(out / FILE), _read(_mark(out))
    _mark(out).write_text(json.dumps({**held, "ready": True, **({"stood": kept["stands"], "sent": kept["lines"]} if "stands" in kept else {})}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def owed(out: pathlib.Path) -> list[str]:
    """The last reply that was printed about this design, whole, while it was not READY; [] when it was, or a Round line still asks for a draw before it (issue 785: a draft was
    refused, a short one went out as it was, and nothing the chat ran after it said so)."""
    kept = _read(out / FILE)
    from . import closing
    held, said = _read(_mark(out)), kept.get("lines") or []
    # A draw that only brought a picture prints the whole reply again, over the same design: with nothing true of it that the reply they read did not say or count, nobody is owed it
    again = said if str((kept.get("printed") or [""])[0]).startswith((closing.CHANGE, closing.SAME)) else (kept.get("stands") or said)[1:]
    was_read = held.get("sent") == said or bool(again) and set(again) <= set(held.get("stood") or [])
    return [] if not kept.get("printed") or kept.get("unsettled") or kept.get("nothing") or was_read else kept["printed"]


def news(reply: list, before: set) -> list[str]:
    """The lines of a change's reply that say something: not its opening, the version, the link, nor a line they had."""
    return [x for x in lines(reply)[1:] if x not in before and not x.startswith((LINK, "Flow Tool Kit"))]


def printed(out: pathlib.Path) -> list[str]:
    """The reply to send, whole, as the draw printed it."""
    kept = _read(out / FILE)
    return kept.get("printed") or ["THE REPLY, said as printed:", *(kept.get("lines") or []), "END OF THE REPLY"]


def stood(out: pathlib.Path) -> set[str] | None:
    """Every line that stood when a design's reply was last READY; None while none was, so its first reply is still owed."""
    held = _read(_mark(out)).get("stood")
    return None if held is None else set(held)


def from_elsewhere(out: pathlib.Path, canvas_url: str | None) -> None:
    """Written down before the first draw here of a canvas that was drawn in another chat, or was read from its link: its person has seen it."""
    if (canvas_url and not (out / "project" / "canvas.json").exists() or "read_at" in _read(out / "publish-state.json")) and not _read(_mark(out)).get("elsewhere"):
        _mark(out).parent.mkdir(parents=True, exist_ok=True)
        _mark(out).write_text(json.dumps({**_read(_mark(out)), "elsewhere": True}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def new_design(out: pathlib.Path) -> None:
    """A design nobody has seen is drawn here: no reply about it was READY."""
    held = {k: v for k, v in _read(_mark(out)).items() if k not in ("stood", "elsewhere", "sent")}
    if _mark(out).is_file():
        _mark(out).write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def first_sent(out: pathlib.Path) -> bool:
    """Whether the person has read this design's offers: its first reply was READY, or it came here as a canvas they had."""
    return stood(out) is not None or bool(_read(_mark(out)).get("elsewhere"))


def _plain(text) -> str:
    """The words and numbers alone: a list mark, bold, a link's address, a quote's shape or a line break is no difference."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", html.unescape(str(text)))
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def missing(out: pathlib.Path, said: str) -> list[str]:
    """Each kept line the draft does not say, as printed."""
    kept = json.loads((out / FILE).read_text(encoding="utf-8")).get("lines") or []
    text = f" {_plain(said)} "
    return [x for x in kept if not (_linked(x, said) if x.startswith(LINK) else f" {_plain(x)} " in text)]


NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
SHAPES = re.compile(r"^(?:The build creates the form template\b|Your original asks \d|The library I used is|Your org's library)|\bversion \d+\.\d+|\d px\b")  # the lines of ours that count something


def _masked(text) -> tuple[list[str], list[str]]:
    """(the words with every number out and no word's plural, the numbers): what a line is, whatever it counts. "a page" is one page."""
    text = re.sub(r"\ban? (?=(?:minute|hour|day|week|month)\b)", "1 ", re.sub(r"(?<=\d),(?=\d{3})", "", COUNTED.sub("", str(text).lstrip("-*\u2022 \t"))))
    words = _plain(text).split()
    number = lambda w: w if w.isdigit() else str(NUMBERS.index(w)) if w in NUMBERS else ""  # noqa: E731
    return ["#" if number(w) else {"are": "is", "were": "was"}.get(w, w.removesuffix("s")) for w in words], [number(w) for w in words if number(w)]


def agrees(out: pathlib.Path, said: str) -> tuple[str, list[str]]:
    """(the draft with each of our own counting lines right again, those it had with another number): beside the printed line with the right one, a person read two different
    numbers (issue 776). Only a line of our own shape, from its first word on, is ever touched: what else the draft says, numbers and all, is the writer's and stays as it is."""
    kept = _read(out / FILE)
    ours = [(x, *_masked(x)) for x in dict.fromkeys([*(kept.get("lines") or []), *(kept.get("stands") or [])]) if SHAPES.search(COUNTED.sub("", x))]
    rows, wrong, there = said.splitlines(), [], {_plain(COUNTED.sub("", x.lstrip("-*\u2022 \t"))) for x in said.splitlines()}
    for n, row in enumerate(rows):
        words, numbers = _masked(row)
        of = [(sum(a == b for a, b in zip(numbers, its)), x) for x, shape, its in ours if numbers and shape[:len(words)] == words and "#" in words]
        if not of or any(same == len(numbers) for same, _ in of):
            continue
        right = max(of, key=lambda x: x[0])[1]
        wrong.append(row.strip())
        lead = re.match(rf"[-*\u2022 \t]*(?:{COUNTED.pattern.lstrip('^')})?", row).group()  # its bullet or its number in the list is not part of the count
        rows[n] = None if _plain(right) in there else lead + COUNTED.sub("", right)
        there.add(_plain(right))
    return "\n".join(x for x in rows if x is not None) if wrong else said, wrong


def one_question(out: pathlib.Path, said: str) -> tuple[str, list[str]]:
    """(the draft without the questions the writer put beside the one the printed reply asks, those questions): one answer settles one of them (issue 806). A reply that prints no question keeps its writer's."""
    kept = _read(out / FILE).get("lines") or []
    text = f" {_plain(' '.join(kept))} "
    rows = said.splitlines()
    own = lambda x: re.search(r"\?(?=[\s*_)]|$)", re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', "", x))  # noqa: E731  never one that is only quoted
    asks = [x for x in rows if own(x) and f" {_plain(x)} " not in text] if any(x.rstrip().endswith("?") for x in kept) else []
    return ("\n".join(x for x in rows if x not in asks), [x.strip() for x in asks]) if asks else (said, [])


REAL = re.compile(r"https://claude\.ai/(?:[\w-]+/)+[\w-]{12,}(?:[?#][^\s)>\]]*)?")


def _is_link(row: str) -> bool:
    """The one line that only gives the canvas's address, or a place for it: "Your canvas looks right to me" is the writer's own."""
    bare = lambda kept: _plain(re.sub(r"https?://\S+|<[^>]*>", " ", re.sub(r"\[([^\]]*)\]\([^)]*\)", kept, row)))  # noqa: E731
    return any(re.fullmatch(r"your canvas(?: (?:is|here|at|now|link|ready))*", bare(kept)) for kept in (r" \1 ", " "))  # a link says what its writer likes


def whole(out: pathlib.Path, said: str) -> list[str]:
    """The draft with each line it leaves out put in, in the printed order (issue 776: a short draft was refused with 37 lines to copy, and was sent as it was), and every
    line of its own as it was written, in its order. The canvas link goes under the opening, the rest after the draft's own words: the canvas's
    own address where the draft or the draw has one, no line at all where neither does."""
    kept, left = json.loads((out / FILE).read_text(encoding="utf-8")).get("lines") or [], missing(out, said)
    rows = said.strip("\n").splitlines()
    link = [x for x in kept if x.startswith(LINK)][-1:]
    if link and link[0] in left:  # none, or one that goes elsewhere
        rows = [x for x in rows if not _is_link(x)]
        own = {_address(x): x.rstrip(".,;:!") for x in REAL.findall(said)}
        link = link if link[0].removeprefix(LINK).startswith("http") else [f"{LINK}{x}" for x in own.values()] if len(own) == 1 else []
    else:
        link = []  # it is there, where the draft has it
    rest = [x for x in kept[1:] if x in left and not x.startswith(LINK)]
    opening = [kept[0]] if kept and kept[0] in left else rows[:1]
    rows = rows if kept and kept[0] in left else rows[1:]
    return [*opening, *link, *rows, *rest]


def _to(text: str) -> list[str]:
    """Where the links in this text go: a marked-up one by its destination alone, whatever its words say, then the bare addresses beside them."""
    marked = r"\[[^\]]*\]\(\s*<?([^\s)>]*)[^)]*\)"
    return [_address(x) for x in [*re.findall(marked, text), *re.findall(r"https?://[^\s<>\"'*`\])]+", re.sub(marked, " ", text))]]


def _address(url: str) -> str:
    """An address as two are compared, whole: its scheme and host in small letters, with no closing stop or slash."""
    scheme, _, rest = html.unescape(url).strip().rstrip(".,;:!").partition("://")
    host, slash, path = rest.partition("/")
    return f"{scheme.lower()}://{host.lower()}{slash}{path}".rstrip("/")


def _linked(line: str, said: str) -> bool:
    """Whether the draft's canvas line goes to the canvas, and nowhere else: to the printed address, or, where the draw knew none yet, to a real one."""
    rows = [x for x in said.splitlines() if x.strip()]
    found = [_to(x) or _to(rows[n + 1] if n + 1 < len(rows) else "") for n, x in enumerate(rows) if _is_link(x)]
    url, real = line.removeprefix(LINK).strip(), REAL
    return bool(found) and all(len(to) == 1 and (to[0] == _address(url) if url.startswith("http") else real.fullmatch(to[0])) for to in found)
