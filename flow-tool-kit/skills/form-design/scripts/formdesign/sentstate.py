"""What the canvas already holds, so a redraw publishes only the files that changed: the one copy is ../../shared/lib/sentstate.py
(shared with design-to-blocks); this name keeps form-design's imports."""
import pathlib
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[4] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
from sentstate import CANVAS, PENDING, STATE, batch, call_lines, confirm, digest, left_over, sent, unchanged, write_pending  # noqa: E402,F401
