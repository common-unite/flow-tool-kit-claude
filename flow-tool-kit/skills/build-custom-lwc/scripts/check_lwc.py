#!/usr/bin/env python3
"""Check a custom section component against the Flow Tool Kit section contract and style rules.

Usage:
    python3 check_lwc.py <bundle-folder> [<bundle-folder> ...] [--catalog catalog.json] [--json]

A bundle folder is lwc/<componentName>. Prints one line per finding,
"error|warning <file>:<line>: <message>", and exits 1 when any error is found.
--catalog (org-catalog's catalog.json) also checks every imported object and field,
and the form's tag, against the org's namespace and fields, and prints the section's
full component name.
Python 3 standard library only, so it runs in chat's code sandbox too.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOKENS_FILE = os.path.join(HERE, "style_tokens.json")

INPUTS = ("record", "objectApiName", "review", "disableAll", "relatedRecords", "recordTemplate", "section")
REQUIRED_INPUTS = ("record", "objectApiName")
CONTRACT_EVENTS = ("formfieldchange", "relatedrecordchange")
HAND_BUILT_INPUTS = ("lightning-input", "lightning-input-field", "lightning-combobox", "lightning-textarea",
                     "lightning-radio-group", "lightning-checkbox-group", "lightning-dual-listbox")
ALLOW_INPUTS_MARK = "custom-lwc: allow-inputs"


def load_style_names():
    with open(TOKENS_FILE, encoding="utf-8") as f:
        data = json.load(f)
    return {t["name"] for t in data["tokens"]}, set(data.get("theme_variables", {})), data.get("private_prefix", "--_ftk-")


def line_of(text, index):
    return text.count("\n", 0, index) + 1


def strip_comments(js):
    """Blank out comments but keep every newline, so line numbers still match."""
    def blank(match):
        return re.sub(r"[^\n]", " ", match.group(0))
    return re.sub(r"/\*.*?\*/|//[^\n]*", blank, js, flags=re.S)


def call_body(text, open_paren):
    """The text inside the parentheses that start at open_paren, or the rest of the text."""
    depth = 0
    for i in range(open_paren, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[open_paren + 1:i]
    return text[open_paren + 1:]


def check_js(path, findings):
    raw = open(path, encoding="utf-8").read()
    js = strip_comments(raw)
    name = os.path.basename(path)
    is_main = name == os.path.basename(os.path.dirname(path)) + ".js"

    for match in re.finditer(r"""import\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]""", js):
        module = match.group(1)
        if module.lower().startswith("flowtoolkit/"):
            findings.append(("error", path, line_of(js, match.start()),
                             f"imports {module}: Flow Tool Kit's modules are internal to the package. Use the <FlowToolKit-flow-form> tag in the template and the --ftk- style variables instead"))

    for match in re.finditer(r"new\s+CustomEvent\s*\(\s*['\"]([a-z]+)['\"]", js):
        event = match.group(1)
        body = call_body(js, js.index("(", match.start()))
        line = line_of(js, match.start())
        if event in CONTRACT_EVENTS:
            for flag in ("bubbles", "composed"):
                if not re.search(rf"\b{flag}\s*:\s*true\b", body):
                    findings.append(("error", path, line, f"{event} needs {flag}: true, or it never leaves the component and the form never hears it"))
        if event == "formfieldchange" and re.search(r"\bfieldName\s*:", body) and not re.search(r"\bfieldApiName\b", body):
            findings.append(("error", path, line, "formfieldchange detail must name the field as fieldApiName; a Form Component section ignores fieldName"))
        if event == "relatedrecordchange" and not re.search(r"\baction\b", body):
            findings.append(("warning", path, line, "relatedrecordchange detail needs action ('add', 'update' or 'remove') and record"))
    if re.search(r"new\s+CustomEvent\s*\(\s*([A-Za-z_$][\w$]*)\s*,", js):
        findings.append(("warning", path, 1, "an event name held in a variable cannot be checked; make sure formfieldchange and relatedrecordchange are sent with bubbles and composed"))

    if not is_main:
        return
    declared = set(re.findall(r"@api\s+(?:get\s+|set\s+)?([A-Za-z_$][\w$]*)", js))
    for prop in REQUIRED_INPUTS:
        if prop not in declared:
            findings.append(("error", path, 1, f"declare @api {prop}: the form sets it on every section component"))
    missing = [p for p in INPUTS if p not in REQUIRED_INPUTS and p not in declared]
    if missing:
        findings.append(("warning", path, 1, "declare every input the form can set (" + ", ".join(missing) +
                         "), with defaults, so one component works on both surfaces"))
    if re.search(r"\bvalidate\s*\(\s*\)\s*\{", js) and "validate" not in declared:
        findings.append(("error", path, 1, "validate() must be public (@api validate()) or the form never calls it"))
    for prop in ("record", "relatedRecords", "section"):
        assigned = re.search(rf"this\.{prop}\b\s*(?:\[[^\]]*\]|\.[\w$]+)?\s*=(?!=)", js)
        if assigned:
            findings.append(("error", path, line_of(js, assigned.start()),
                             f"never assign to this.{prop}: the form owns it. Send a change event, or copy it first ({{...this.{prop}}})"))
    mutated = re.search(r"this\.relatedRecords\s*\.\s*(?:push|splice|pop|shift|unshift|sort|reverse)\s*\(", js)
    if mutated:
        findings.append(("error", path, line_of(js, mutated.start()), "never change relatedRecords in place: send relatedrecordchange with add, update or remove"))


def check_html(path, findings):
    html = open(path, encoding="utf-8").read()
    if ALLOW_INPUTS_MARK not in html:
        for tag in HAND_BUILT_INPUTS:
            for match in re.finditer(rf"<{tag}[\s>]", html):
                findings.append(("warning", path, line_of(html, match.start()),
                                 f"<{tag}> draws an input by hand. Render the admin's form with <FlowToolKit-flow-form is-extension> and keep code for behavior; "
                                 f"if the widget truly has no Flow Tool Kit control, add the comment <!-- {ALLOW_INPUTS_MARK} -->"))
    for match in re.finditer(r"<FlowToolKit-flow-form\b([^>]*)>", html, flags=re.I):
        attributes = match.group(1)
        line = line_of(html, match.start())
        if not re.search(r"\bis-extension\b", attributes):
            findings.append(("error", path, line, "<FlowToolKit-flow-form> needs is-extension, or it reports changes to Flow instead of to this component"))
        if "onrecordchange" not in attributes:
            findings.append(("error", path, line, "<FlowToolKit-flow-form> needs onrecordchange, to pass each changed field on as a formfieldchange"))
        if "form-qualified-api-name" not in attributes and "form-j-s-o-n" not in attributes:
            findings.append(("error", path, line, "<FlowToolKit-flow-form> needs form-qualified-api-name and form-j-s-o-n from the section, or it has no form to draw"))
        elif "form-j-s-o-n" not in attributes or "form-qualified-api-name" not in attributes:
            findings.append(("warning", path, line, "pass both form-qualified-api-name and form-j-s-o-n: a section holds its form in either field"))
        if re.search(r"\brecord\s*=\s*\{record\}", attributes):
            findings.append(("warning", path, line, "give <FlowToolKit-flow-form> a copy of record replaced only when a value changes: the admin's section preview rebuilds the record on every broadcast, and passing it straight through loops"))
        for flag in ("review", "disable-all"):
            if not re.search(rf"\b{flag}\s*=", attributes):
                findings.append(("warning", path, line, f"pass {flag} to <FlowToolKit-flow-form>, so the admin's form is read-only when the section is"))


def check_css(path, findings, tokens, theme_vars, private_prefix):
    css = strip_comments(open(path, encoding="utf-8").read())
    for match in re.finditer(r"var\(\s*(--[\w-]+)\s*(,)?", css):
        name, has_fallback = match.group(1), match.group(2)
        line = line_of(css, match.start())
        if name.startswith(private_prefix):
            findings.append(("error", path, line, f"{name} is private to the package and can change in any release; use a Form Style variable"))
            continue
        if name.startswith("--ftk-") and name not in tokens:
            findings.append(("error", path, line, f"{name} is not a Form Style setting; it is internal to the package. See references/style-variables.md"))
            continue
        if (name in tokens or name in theme_vars) and not has_fallback:
            findings.append(("error", path, line, f"var({name}) needs a fallback: the variable exists only where an admin or a theme set it"))


def check_meta(path, findings):
    meta = open(path, encoding="utf-8").read()
    if not re.search(r"<isExposed>\s*true\s*</isExposed>", meta):
        findings.append(("warning", path, 1, "set isExposed to true: Flow Tool Kit loads the component from its own namespace"))
    if not re.search(r"<description>\s*\S", meta):
        findings.append(("warning", path, 1, "add a description: what the component shows, and where an admin places it"))
    if re.search(r"<capability>\s*lightning__dynamicComponent", meta):
        findings.append(("warning", path, 1, "a section component needs no lightning__dynamicComponent capability; Flow Tool Kit's renderer has it"))


PACKAGE = "FlowToolKit"
N = PACKAGE + "__"
PACKAGE_OBJECTS = ("Form_Submission__c", "Form_Template__c", "Form_Template_Page__c", "Form_Template_Page_Section__c",
                   "Form_Component__c", "Form_Submission_Stage__c", "Form_Submission_Answer__c")


def project_adds(folder, obj, field):
    """Whether the project the bundle sits in carries this field's file (objects/ beside lwc/)."""
    objects = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(folder))), "objects")
    return any(os.path.isfile(os.path.join(objects, o, "fields", f + ".field-meta.xml"))
               for o in {obj, obj.removeprefix(N)} for f in {field, field.removeprefix(N)})


def check_names(folder, catalog):
    """The imported objects and fields, and the form's tag, as this org spells them."""
    findings = []
    namespace = (catalog.get("org") or {}).get("namespace")
    own_package = namespace == PACKAGE
    if not catalog.get("org") or namespace is None:
        findings.append(("warning", folder, 1, "the catalog has no org namespace, so your own names were checked as in an org without one. "
                         "Run SELECT NamespacePrefix FROM Organization, or take the catalog again"))
    if catalog.get("status") == "no package":
        findings.append(("error", folder, 1, "Flow Tool Kit is not installed in this org: the form's tag and every packaged field will not resolve"))
    index = {k: v.get("fields") for k, v in (catalog.get("fields_index") or {}).items() if v.get("read") and v.get("fields")}
    unread = set()
    for entry in sorted(os.listdir(folder)):
        path = os.path.join(folder, entry)
        if entry.endswith(".html"):
            html = open(path, encoding="utf-8").read()
            for match in re.finditer(r"<(c-flow-form|FlowToolKit-flow-form)\b", html, flags=re.I):
                tag, line = match.group(1), line_of(html, match.start())
                if tag.lower() == "c-flow-form" and not own_package:
                    findings.append(("error", path, line, "<c-flow-form> is a component of this org's own; the packaged form is <FlowToolKit-flow-form>"))
                if tag.lower() != "c-flow-form" and own_package:
                    findings.append(("warning", path, line, "this org's own namespace is FlowToolKit (the package's development org), so the form's tag is not "
                                     "proven by a deploy here for an org that installs the package, or the other way round: the report has to name that"))
        if not entry.endswith(".js"):
            continue
        js = strip_comments(open(path, encoding="utf-8").read())
        for match in re.finditer(r"['\"]@salesforce/schema/([\w.]+)['\"]", js):
            parts, line = match.group(1).split("."), line_of(js, match.start())
            obj = parts[0]
            if obj in PACKAGE_OBJECTS and not own_package:
                findings.append(("error", path, line, f"{obj} is a packaged object: write {N}{obj}"))
            full = N + obj if obj in PACKAGE_OBJECTS else obj
            if len(parts) != 2:
                continue  # the object alone, or a path through a relationship
            fields, name = index.get(full), parts[1]
            if fields is None:
                unread.add(full)
                continue
            mine = f"{namespace}__{name}" if namespace else name
            if name in fields or mine in fields:
                continue
            if N + name in fields:
                findings.append(("error", path, line, f"{full} has no {name}: the field there is the packaged {N}{name}"))
            elif name.startswith(N) and name[len(N):] in fields:
                findings.append(("error", path, line, f"{full} has no {name}: the field there is this org's own {name[len(N):]}, with no prefix"))
            elif project_adds(folder, full, name):
                if name.startswith(N) and not own_package:
                    findings.append(("error", path, line, f"{name} is a new field of this org's own, so it carries no {N} prefix: {name[len(N):]}"))
            else:
                findings.append(("error", path, line, f"{full} has no {name}, and the project does not add it (objects/{full}/fields)"))
    for obj in sorted(unread):
        findings.append(("warning", folder, 1, f"{obj} fields are not in the catalog, so the imports from it were not checked"))
    return findings


def full_name(folder, catalog):
    """The name a section stores: c:<name> with no namespace, <namespace>:<name> with one."""
    return f"{(catalog.get('org') or {}).get('namespace') or 'c'}:{os.path.basename(os.path.normpath(folder))}"


def check_bundle(folder, tokens, theme_vars, private_prefix):
    findings = []
    folder = os.path.normpath(folder)
    name = os.path.basename(folder)
    if not os.path.isdir(folder):
        return [("error", folder, 1, "not a folder")]
    main_js = os.path.join(folder, name + ".js")
    meta = os.path.join(folder, name + ".js-meta.xml")
    if not os.path.isfile(main_js):
        findings.append(("error", folder, 1, f"missing {name}.js: the folder name and the file names must match"))
    if not os.path.isfile(meta):
        findings.append(("error", folder, 1, f"missing {name}.js-meta.xml"))
    else:
        check_meta(meta, findings)
    for entry in sorted(os.listdir(folder)):
        path = os.path.join(folder, entry)
        if entry.endswith(".js"):
            check_js(path, findings)
        elif entry.endswith(".html"):
            check_html(path, findings)
        elif entry.endswith(".css"):
            check_css(path, findings, tokens, theme_vars, private_prefix)
    tests = os.path.join(folder, "__tests__")
    if not (os.path.isdir(tests) and any(f.endswith(".test.js") for f in os.listdir(tests))):
        findings.append(("warning", folder, 1, "no Jest test in __tests__: test the events, the read-only modes and validate()"))
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bundles", nargs="+", help="lwc/<componentName> folders")
    parser.add_argument("--catalog", help="org-catalog's catalog.json: check names against the org")
    parser.add_argument("--json", action="store_true", help="print the findings as JSON")
    args = parser.parse_args(argv)
    tokens, theme_vars, private_prefix = load_style_names()
    catalog = None
    if args.catalog:
        with open(args.catalog, encoding="utf-8") as f:
            catalog = json.load(f)
    findings = []
    for bundle in args.bundles:
        findings += check_bundle(bundle, tokens, theme_vars, private_prefix)
        if catalog is not None and os.path.isdir(bundle):
            findings += check_names(os.path.normpath(bundle), catalog)
    errors = sum(1 for f in findings if f[0] == "error")
    if args.json:
        print(json.dumps([{"level": l, "file": p, "line": n, "message": m} for l, p, n, m in findings], indent=1))
    else:
        for level, path, line, message in findings:
            print(f"{level} {path}:{line}: {message}")
        print(f"{errors} error(s), {len(findings) - errors} warning(s)")
        for bundle in args.bundles if catalog is not None else []:
            print(f"the section's component name in this org: {full_name(bundle, catalog)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
