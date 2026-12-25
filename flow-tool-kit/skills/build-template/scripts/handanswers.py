"""A change's dry run given answers somebody copied into its folder by hand: none is used, and it says how each read's own answer is given (issue 740; moved here from buildtemplate.py, which is at
its size limit). Python 3 standard library only."""
from __future__ import annotations

import json
import pathlib
import shlex


def stop(past: list, plan: pathlib.Path, rows, out=None) -> int:
    """Printed, and kept in `out`. past: the reads whose answers nothing says came back for this change (changeanswers.by_hand)."""
    command = shlex.join([str(pathlib.Path(__file__).resolve().parent / "changeform.py"), str(plan.resolve())])
    said = {"build_mode": "records", "not_taken": past, "next": f"these answers were put in {rows} by hand, and nothing says they came back for this change's reads, so none was used and there is no "
            f"question yet. Give each read's own answer to the command that takes them: python3 {command} --answers - (a line for each: its key, then the file the app saved it in, or the answer itself)"}
    if out:
        pathlib.Path(out).write_text(json.dumps(said, indent=1, ensure_ascii=False))
    print(json.dumps(said, indent=1, ensure_ascii=False))
    return 0
