"""The original-look test: one copy for every skill that designs or builds from a source form.

With a source form (any platform but a brief), the first reply asks "Do you want the form to look like your original, or
optimised for Flow Tool Kit?" and keeps the answer in `intake.source_fidelity`: `original` or `optimised`.

- form-design runs its strict original-look checks on an answered `original`: a subtitle or page description the source
  does not have is invented copy.
- build-template skips its copy check (two-sentence page descriptions, a subtitle on every titled section) on the same
  test, so a match-the-original plan builds with the source's own wording. Optimised plans keep the copy check.

Python 3 standard library only.
"""
from __future__ import annotations


def has_source_form(plan: dict) -> bool:
    """True when the partner gave a source form (any platform but a brief)."""
    source = plan.get("source") or {}
    return bool(source) and (source.get("platform") or "").lower() != "brief"


def fidelity(plan: dict) -> str:
    """How the first draft treats the source form: `original` (the answer when the person says look like the original),
    `optimised` (optimised for Flow Tool Kit), or "" while nobody has answered. The look is never a default taken."""
    return str((plan.get("intake") or {}).get("source_fidelity") or "").strip().lower()


def is_original(plan: dict) -> bool:
    """A source form the partner said should look like the original (intake.source_fidelity original, answered). The strict
    original-look checks run on the partner's answer; form-design refuses to draw a plan without one, so ask first."""
    answer = str((plan.get("intake") or {}).get("source_fidelity") or "").strip().lower()
    return has_source_form(plan) and answer == "original"
