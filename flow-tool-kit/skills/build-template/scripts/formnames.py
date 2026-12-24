"""Name a generated form, and check a name family, the way the Flow Tool Kit Form Builder reads them.

Every part of one form shares the form's tag, so a search of metadata, a deploy tool or the org's Form Components for
the tag finds the form and everything that belongs to it:

    form       <ORG>_<FAMILY><id>_<key>      RCG_VA7k2m_contact        tag = RCG_VA7k2m (one form)

The tag is the form's API name up to the first underscore at or after the fifth character (the Form Builder's
getFormIdTag). Three search levels: RCG_ (the organization), RCG_VA (the family, one template), RCG_VA7k2m (one
form). Names are cut to 40 characters. The form's id here is a base-25 hash of the family and the form's key, kept in
plan.json so a rebuild keeps the same name. Sections, fields, rules and conditions are named by the Python Form
Builder (shared lib formchoices.py and formbuilder.py), from the tag, exactly as the Form Builder names them.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys

_SHARED_LIB = pathlib.Path(__file__).resolve().parents[3] / "shared" / "lib"  # the plugin's one shared folder, beside its skills/
_SHARED_LIB.is_dir() or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % _SHARED_LIB.parent)
sys.path.insert(0, str(_SHARED_LIB))
from formbuilder import FormBuilder  # noqa: E402  the Form Builder's own tag rule

MAX_LENGTH = 40
FORM_ID_LENGTH = 4  # base 25: 390,625 forms per family


def form_tag(form_name: str) -> str:
    return FormBuilder.form_id_tag(form_name)


def check_family(family: str) -> None:
    if form_tag(f"{family}x_y") != f"{family}x":
        raise ValueError(f"family {family!r} must be ORG_FAMILY, with at most four characters before the underscore "
                         "and no second underscore (for example RCG_VA)")


def default_family(org_name: str | None, form_name: str | None) -> str:
    """A family from the organization's and the form's initials: Riverside Community Garden, Volunteer Application -> RCG_VA."""
    def initials(text: str | None, limit: int) -> str:
        words = re.findall(r"[A-Za-z0-9]+", text or "")
        return "".join(w[0] for w in words).upper()[:limit] or "F"
    org = initials(re.sub(r"\(.*?\)", "", org_name or ""), 4)
    form = initials(form_name, 6)
    return _usable(org, form)


def _usable(org: str, rest: str) -> str:
    """ORG_FAMILY, with the organization part lengthened when both are too short for Form Builder to tell apart (F_F)."""
    org = org if org[:1].isalpha() else f"F{org}"[:4]  # a name starts with a letter: 2nd Harvest is F2H, never 2H
    family = f"{org}_{rest}"
    if form_tag(f"{family}x_y") != f"{family}x":
        family = f"{(org + 'FTK')[:4]}_{rest}"
    check_family(family)
    return family


def propose_family(requested: str, org_name: str | None = None) -> str:
    """The nearest usable name family to the one the person asked for, to propose and never to use without their yes:
    B1 for Riverside Community Garden -> RCG_B1; BT_F8_orig -> BT_F8orig; Wildflower_B3 -> RCG_B3."""
    words = [w for w in re.split(r"[^A-Za-z0-9]+", requested or "") if w]
    org = default_family(org_name, "Any form").split("_")[0] if org_name else "FTK"
    if len(words) > 1 and len(words[0]) <= 4:
        org, words = words[0], words[1:]
    elif len(words) > 1:
        words = words[1:]
    return _usable(org, "".join(words) or "F")


def family_stop(requested: str, org_name: str | None = None) -> str:
    """What the build says when it cannot use the name family the person asked for: the proposal, and the one line to ask."""
    proposed = propose_family(requested, org_name)
    return (f"The name family {requested!r} cannot be used: Form Builder reads a family as ORG_FAMILY, at most four characters before "
            f"the underscore and no second underscore. Nothing was renamed. Ask in one line, and end the turn there: \"Form Builder "
            f"can't use {requested} as a name family. The nearest one is {proposed}. Use it?\" Only on the yes, put {proposed} in the "
            "plan's build.prefix and build again.")


def form_name(family: str, key: str, registry: dict) -> str:
    """A form's own name: <ORG>_<FAMILY><id>_<key>, for example RCG_VA7k2m_contact.

    registry is {key: id}, kept in plan["build"]["form_ids"], so a rebuild keeps each form's id and a new form gets an
    id no other form in the family has (a hash alone would collide: about 1.3 expected collisions at 1,000 forms).
    """
    check_family(family)
    if key not in registry:
        taken = set(registry.values())
        salt = 0
        while True:
            candidate = _base25(int(hashlib.sha1(f"{family}:{key}:{salt}".encode()).hexdigest(), 16))[:FORM_ID_LENGTH].rjust(FORM_ID_LENGTH, "0")
            if candidate not in taken:
                break
            salt += 1
        registry[key] = candidate
    slug = re.sub(r"[^A-Za-z0-9]+", "_", key).strip("_")
    return f"{family}{registry[key]}_{slug}"[:MAX_LENGTH].rstrip("_")


def _base25(number: int) -> str:
    digits = "0123456789abcdefghijklmno"
    out = ""
    while number:
        number, rest = divmod(number, 25)
        out = digits[rest] + out
    return out or "0"


def main(argv=None) -> int:
    """formnames.py <family> [--org <organization name>]: whether a name family the person asked for can be used, before
    anything is named with it. Exit 0, or exit 1 with the proposal to ask about."""
    import argparse
    parser = argparse.ArgumentParser(description="Check a name family, or propose the nearest one Form Builder can read")
    parser.add_argument("family")
    parser.add_argument("--org", help="the organization's name, for its initials")
    args = parser.parse_args(argv)
    try:
        check_family(args.family)
    except ValueError:
        print(family_stop(args.family, args.org))
        return 1
    print(f"{args.family} can be used as it is.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
