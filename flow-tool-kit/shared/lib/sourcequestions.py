"""Which of a source form's fields are questions a person filling it in meets. One reading for the read's count and the design's (issue 748: two copies counted a label of
nothing but spaces two ways). Python 3 standard library only.
"""
from __future__ import annotations


def people_see(field: dict) -> bool:
    """Shown, not hidden, and with a label that says something."""
    return bool(field.get("present_in_rendered_form", True)) and field.get("input_type") != "hidden" and bool(str(field.get("label") or "").strip())


def of(document: dict | None) -> list:
    return [f for f in (document or {}).get("fields") or [] if people_see(f)]
