"""No guest sharing rule on Form Submission, its answers or its stages: one check for every script that writes or deploys one.

A guest rule makes the records it matches readable by anyone on the internet. Those three objects hold people's own
answers, and a Pre-fill Template is a Form Submission record too (issues 654 and 658).

    import guestsharing
    guestsharing.holds_answers("FlowToolKit__Form_Submission__c")            True, with or without the namespace
    guestsharing.check_deploy(path, test_org, lambda soql: rows)              raises Refused; reads a file or a whole folder
    guestsharing.check_test_setup(test_org, [(name, label, path)], query)     the one exception, raises Refused

The one exception is testing a form as a guest: the org answers that it is a scratch org or a sandbox, QA or Test is in
the rule's name and its label, and its file is outside every package folder. Python 3 standard library only.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ANSWER_OBJECTS = ("form_submission__c", "form_submission_answer__c", "form_submission_stage__c")
ANSWERS_REFUSED = ("Guests never get a sharing rule on Form Submission, its answers or its stages, also when someone asks for "
                   "one: anyone on the internet could read what those records hold. A Pre-fill Template is a Form Submission "
                   "too, so its default answers would be public. For the pre-fill warning there are two ways round: a pre-fill "
                   "source the guest may read (values in the form's link, or a prefill flow that reads only records already "
                   "shared with guests), or no pre-fill on the guest form (no Pre-fill Template named, and Skip Prefill "
                   "checked). A guest reopens its own draft only through the system-mode resume copy.")


class Refused(Exception):
    """The rule is not written or deployed: the message says why and what to do instead."""


def holds_answers(obj):
    return "__".join(obj.split("__")[-2:]).lower() in ANSWER_OBJECTS


def _tag(element):
    return element.tag.split("}", 1)[-1] if isinstance(element.tag, str) else ""  # a comment has no name


def _child(element, name):
    return next((child for child in element if _tag(child) == name), None)


def _text(element, name):
    found = _child(element, name)
    return (found.text or "").strip() if found is not None else ""


def _guest_rules(element, names=()):
    """(rule, names) for each guest rule under element; names are its own full name and those of what holds it."""
    names = names + (_text(element, "fullName"),)
    shared = _child(element, "sharedTo")
    if _tag(element).lower().startswith("sharingguestrule") or (shared is not None and _child(shared, "guestUser") is not None):
        yield element, names
        return
    for child in element:
        yield from _guest_rules(child, names)


def _files(path):
    if not os.path.isdir(path):
        return [path] if os.path.exists(path) else []
    return sorted(os.path.join(folder, name) for folder, _, names in os.walk(path) for name in names
                  if name.lower().endswith(".xml") or ".sharing" in name.lower())


def answer_rules(path):
    """(name, label, file) for each guest rule on an answer object in a sharing file, or anywhere in a folder.

    The object is read from the file's name, its folders (a rule in a file of its own) and the rule's or its section's
    full name (<Object> or <Object>.<Rule>, a file that holds several objects' rules)."""
    found = []
    for file in _files(path):
        with open(file, "rb") as f:
            data = f.read()
        if b"guest" not in data.replace(b"\0", b"").lower():
            continue  # no guest rule in it, whatever else it is
        try:
            root = ET.fromstring(data)
        except (ET.ParseError, ValueError, LookupError) as error:
            raise Refused("%s is not valid XML, so its guest rules cannot be checked: %s" % (file, error))
        places = os.path.abspath(file).split(os.sep)
        for rule, names in _guest_rules(root):
            if any(holds_answers(name.split(".")[0]) for name in (*places, *names)):
                found.append((_text(rule, "fullName"), _text(rule, "label"), file))
    return found


def in_a_package(path):
    """True when the file sits in a package folder: any force-app, or a packageDirectories folder of any project above it (a
    project inside another one's package folder never hides the outer package)."""
    path = os.path.realpath(path)
    if "force-app" in path.split(os.sep):
        return True
    folder = os.path.dirname(path)
    while folder != os.path.dirname(folder):
        project = os.path.join(folder, "sfdx-project.json")
        if os.path.exists(project):
            try:
                with open(project, encoding="utf-8") as f:
                    packages = [os.path.realpath(os.path.join(folder, p["path"])) for p in json.load(f)["packageDirectories"]]
            except (OSError, ValueError, KeyError, TypeError):
                return True  # a project file that cannot be read never proves the folder is outside a package
            if any(path.startswith(p.rstrip(os.sep) + os.sep) for p in packages):
                return True
        folder = os.path.dirname(folder)
    return False


def check_test_setup(test_org, rules, query):
    """The one exception to ANSWERS_REFUSED: testing a form as a guest in a scratch org or sandbox. Raises unless all of it holds.

    rules: (name, label, file) each; query(soql) answers rows from test_org."""
    if not test_org:
        raise Refused(ANSWERS_REFUSED)
    for name, label, path in rules:
        if not all(re.search(r"(?i)(?:^|[^a-z])(?:qa|test)(?:[^a-z]|$)", text) for text in (name, label)):
            raise Refused("a test rule says so in its name and its label, for example QA_Guest_Test_Access. " + ANSWERS_REFUSED)
        if in_a_package(path):
            raise Refused("a test rule never sits in a package folder: keep it in a folder outside every one. " + ANSWERS_REFUSED)
    rows = query("SELECT IsSandbox FROM Organization")
    if not rows or rows[0].get("IsSandbox") is not True:
        raise Refused("%s is not a scratch org or a sandbox. %s" % (test_org, ANSWERS_REFUSED))
    print("TEST SETUP for %s only: anyone who opens its site can read these records. Use invented data, never deploy it "
          "anywhere else, and delete it after the test." % test_org, file=sys.stderr)


def check_deploy(path, test_org, query):
    """Raises Refused when the file or folder at path holds a guest rule on an answer object that is not a test setup."""
    rules = answer_rules(path)
    if not rules:
        return
    try:
        check_test_setup(test_org, rules, query)
    except Refused as why:
        raise Refused("%s: %s" % (", ".join("%s in %s" % (name or "a guest rule", file) for name, _, file in rules), why))
