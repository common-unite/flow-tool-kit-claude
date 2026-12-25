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
HOW = "Before you send the reply below, once: {command} - <<'REPLY' ... your whole reply ... REPLY. It prints READY, or each line that is left out: only a reply it calls READY is sent, with the plugin's version as its second line; a shorter one of your own leaves out what the person has to know."
LINK = "Your canvas: "
COUNTED = re.compile(r"^(\d+)\. ")


def lines(reply: list) -> list[str]:
    """The lines nobody may leave out of a printed reply: all of it, from its opening and the version to the canvas link. Not a place the chat fills in
    itself, in brackets, nor the words over the counted list."""
    from . import closing
    end = reply.index("END OF THE REPLY") if "END OF THE REPLY" in reply else len(reply)
    head = closing.SAID.split("{n}")[0]
    return [COUNTED.sub("", x) for x in reply[1:end] if x.strip() and not x.startswith(("(", head))]


def keep(out: pathlib.Path, reply: list) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / FILE).write_text(json.dumps({"lines": lines(reply)}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def sent(out: pathlib.Path) -> None:
    """The reply was called READY, so the person has it: what a first reply asks once is not asked by the next. Beside the canvas's files, which a redraw can clear."""
    ((out.parent if out.name == "design" else out) / SENT).write_text("{}\n", encoding="utf-8")


def was_sent(folder: pathlib.Path) -> bool:
    """Whether a reply about this form was sent in this chat; its canvas can be one it shares with other forms."""
    return any((at / SENT).is_file() for at in (folder, folder.parent))


def _plain(text) -> str:
    """The words and numbers alone: a list mark, bold, a link's address, a quote's shape or a line break is no difference."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", html.unescape(str(text)))
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def missing(out: pathlib.Path, said: str) -> list[str]:
    """Each kept line the draft does not say, as printed."""
    kept = json.loads((out / FILE).read_text(encoding="utf-8")).get("lines") or []
    text = f" {_plain(said)} "
    return [x for x in kept if not (_linked(x, said) if x.startswith(LINK) else f" {_plain(x)} " in text)]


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
    found = [_to(x) or _to(rows[n + 1] if n + 1 < len(rows) else "") for n, x in enumerate(rows) if re.match(r"[\W_]*your canvas\b", x, re.I)]
    url, real = line.removeprefix(LINK).strip(), re.compile(r"https://claude\.ai/(?:[\w-]+/)+[\w-]{12,}(?:[?#]\S*)?")
    return bool(found) and all(len(to) == 1 and (to[0] == _address(url) if url.startswith("http") else real.fullmatch(to[0])) for to in found)
