"""The installed Flow Tool Kit version, read one way for every skill (issue 577).

* ``package(raw)``: the Flow Tool Kit row of org-catalog's ``packages`` read (namespace, name, version), as catalog.json
  keeps it under ``package``;
* ``from_catalog(catalog)``: that version from a catalog.json already written;
* ``read(org)``: run the same ``packages`` query (ocqueries.CONVERSION) with the CLI and return the version.

CLI: ``python3 ftkversion.py --target-org <alias>`` prints the version, or "not installed".
ocutil, ocqueries and ocrunner sit beside this file (org-catalog: in its scripts/ folder, on the path first).
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

NAMESPACE = "FlowToolKit"
BASE_PACKAGE = "Flow Tool Kit: Form and Table Builder"  # the extensions share the namespace; as builderrequest.BASE_PACKAGE
PARTS = ("MajorVersion", "MinorVersion", "PatchVersion", "BuildNumber")


def package(raw):
    """The base package's row, whatever extensions are beside it; with no row of that name, the highest version"""
    from ocutil import records, val
    found = []
    for row in records(raw, "packages"):
        if (val(row, "SubscriberPackage.NamespacePrefix") or "") == NAMESPACE:
            name = val(row, "SubscriberPackage.Name")
            parts = [p for p in (val(row, f"SubscriberPackageVersion.{k}") for k in PARTS) if p is not None]
            found.append((name == BASE_PACKAGE, [int(p) for p in parts], name, ".".join(str(int(p)) for p in parts) or None))
    if not found:
        return {"namespace": NAMESPACE, "name": None, "version": None}
    _, _, name, version = max(found, key=lambda f: f[:2])
    return {"namespace": NAMESPACE, "name": name, "version": version}


def from_catalog(catalog):
    return ((catalog or {}).get("package") or {}).get("version")


def read(org):
    """(version or None, error or None) from the org, by org-catalog's own packages query"""
    from ocqueries import CONVERSION
    from ocrunner import run_query
    entry = run_query(next(q for q in CONVERSION if q["key"] == "packages"), org)
    if entry.get("error"):
        return None, str(entry["error"])
    return package({"queries": {"packages": entry}})["version"], None


def main(argv=None):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    ap = argparse.ArgumentParser(description="The org's installed Flow Tool Kit version")
    ap.add_argument("--target-org", required=True)
    args = ap.parse_args(argv)
    version, error = read(args.target_org)
    if error:
        print(f"Flow Tool Kit version not read: {error}", file=sys.stderr)
        return 1
    print(version or "not installed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
