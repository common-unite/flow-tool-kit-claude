#!/usr/bin/env python3
"""Put a confirmed brand kit's pictures in the org from Claude Code, asked first: public Asset Files in the Asset Library. In chat,
nothing uploads a picture: the person is told to upload them as Asset Files and assign them on the Form Template's Form Images
tab, and the names they will use are recorded (issue 410). With --org-wide, only
on the person's org-wide answer for this save, also the brand's style values into the org's Form Style defaults (add-only),
which changes every form. The kit itself is the "<Organization> brand" design system in the person's Claude organization (brand_system.py): no kit file is
ever written, updated or deleted in an org.

Claude Code (the Salesforce CLI):
    python3 orgsave.py collect --org <org-alias> --out _brand/<slug>/org-state.json
    python3 orgsave.py plan _brand/<slug> --state _brand/<slug>/org-state.json            # what would happen; changes nothing
    python3 orgsave.py apply _brand/<slug> --org <org-alias> [--state ...]                # what it would write, and one question; with its
        # --draft=<id> and the person's reply in --their-words, only a plain yes writes (theirreply.py); then org-save.json
    (add --org-wide to plan and apply when the person said org-wide)

claude.ai chat (a Salesforce connector, no CLI). Chat never uploads pictures:
    python3 orgsave.py queries                       # the reads to run through the connector, and the state file shape
    python3 orgsave.py chat _brand/<slug> --state org-state.json [--org-wide]
        # the words to say: upload each picture as an Asset File by hand, with its exact name, and assign it on the Form
        # Template's Form Images tab; the files to attach; org-save.json with the names they will use; and, org-wide, the one
        # style write: its question first, and the REST call only on a plain yes (--draft, --their-words). No picture is written from chat.

The rules:
- An image already in the org (same MD5 as an Asset File's checksum) is reused, never loaded twice. A reused file that
  is not public is made public; one outside the Asset Library is filed there.
- A new image is uploaded as a file in the Asset Library with the asset flag on (ContentVersion IsAssetEnabled), then
  its Asset File is renamed, labelled and made public (IsVisibleByExternalUsers). Proven in a scratch org; the Flow Tool
  Kit image picker's own query lists the result.
- Nothing is saved from a kit with a placeholder name or one the person has not confirmed.
- An Asset File's name is saved as the org serves it, with the asset's own prefix when it has one: a packaged asset's, or
  the org's namespace in a namespaced org. An org with no namespace adds none.
- Style values go into the org's Form Style defaults only with --org-wide, and only into blank fields: the same value does nothing, a different value stays and is reported (build-template then puts
  the brand on that template's Style Overrides). The logo goes into Default Logo the same way.
- If the org refuses the setting write or read, nothing is lost: global-styles-import.json is written for Form Builder's
  Global Styles, Import (the org's current values first, because Import replaces every saved org style).
- The names the org serves the pictures by are printed as `images` and written in org-save.json, for flow-tool-kit.json
  (ftk_config.py set-brand-kit --images). They differ in every org, so they never go in the kit.

An older kit file in an org (brand-kit or brand-kit-<slug>, from before the kit was an artifact) is read once, when the person
says yes to bringing it in, and is never changed:
    python3 orgsave.py older-file --org <org-alias> --id <ContentVersion Id> --out _brand/older-kit.json

Python 3 standard library; the CLI commands call `sf`.
"""
import argparse
import base64
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import urllib.parse
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brandkit  # noqa: E402  (puts ../../shared/lib on the path)
import brandimages  # noqa: E402  the words to upload and assign pictures chat never uploads: one copy, build-template says them too
import kitroute  # noqa: E402  how a command is printed
import headings  # noqa: E402  which org answers for its Form Style (issue 740)
import picturecheck  # noqa: E402
import siblings  # noqa: E402
import onequestion  # noqa: E402  the one place that words a question
import theirreply  # noqa: E402  only a plain yes writes in an org

API = "v62.0"
LIBRARY_DEVELOPER_NAME = "sfdc_asset_company_assets"
ROLE_WORDS = brandimages.ROLE_WORDS

QUERIES = {
    "org": "SELECT Id, Name, IsSandbox, NamespacePrefix FROM Organization",
    "library": f"SELECT Id, Name, DeveloperName, RootContentFolderId FROM ContentWorkspace WHERE DeveloperName = '{LIBRARY_DEVELOPER_NAME}' OR Name = 'Asset Library'",
    "assets": "SELECT Id, DeveloperName, MasterLabel, NamespacePrefix, IsVisibleByExternalUsers, ContentDocumentId FROM ContentAsset",
    "checksums": "SELECT ContentDocumentId, Checksum, FileExtension FROM ContentVersion WHERE IsLatest = true AND ContentDocumentId IN (SELECT ContentDocumentId FROM ContentAsset)",
    "libraryDocs": "SELECT ContentDocumentId FROM ContentWorkspaceDoc WHERE ContentWorkspaceId = '<library Id>'",
    "folders": "SELECT Id, Name FROM ContentFolder WHERE ParentContentFolderId = '<root folder Id>' (only when the library has a RootContentFolderId)",
    "subfolders": "SELECT Id, Name, ParentContentFolderId FROM ContentFolder WHERE ParentContentFolderId IN ('<each Id from folders>') "
                  "(only when folders found any)",
}
# The subfolder of the brand's folder each kind of image goes in, so the image picker is easy to browse. A role not listed
# here stays in the brand's folder.
KIND_FOLDERS = {"logo": "logos", "logoAlternate": "logos", "favicon": "logos", "banner": "banners", "tile": "photos"}


def kind_folder(role):
    """The subfolder for an image role (logos, banners, photos), or None to keep it in the brand's folder."""
    return "photos" if role.startswith("photos/") else KIND_FOLDERS.get(role)

STATE_SHAPE = {
    "orgId": "00D000000000001AAA", "orgNamespace": None, "namespace": None,
    "who": "<the whole answer of the `who` read, as it came; when the connector refused that read, the whole answer of the `org` query>",
    "library": {"Id": "058000000000001AAA", "RootContentFolderId": None},
    "assets": [{"Id": "03S000000000001AAA", "DeveloperName": "Riverside_Logo", "NamespacePrefix": None, "IsVisibleByExternalUsers": True,
                "ContentDocumentId": "069000000000001AAA", "Checksum": "<md5>"}],
    "libraryDocs": ["069000000000001AAA"],
    "folders": [{"Id": "07H000000000001AAA", "Name": "Riverside Community Garden"},
                {"Id": "07H000000000002AAA", "Name": "logos", "ParentContentFolderId": "07H000000000001AAA"}],
    "styleFields": None, "styleRow": None,  # the org's Form Style defaults: a protected setting, never read here
}


LOCAL_FILE = re.compile(r"(?:photos/)?[a-z0-9][a-z0-9-]*\.(?:png|jpe?g|svg)")
ORG_WIDE_HELP = "only when the person, asked for this save, said org-wide: it changes every form with no style of its own"


class OrgError(Exception):
    pass


# ---- the Salesforce CLI ------------------------------------------------------------------------------------------------

def sf(args, org):
    result = subprocess.run(["sf", *args, "--target-org", org, "--json"], capture_output=True, text=True)
    try:
        data = json.loads(result.stdout or "{}", strict=False)
    except json.JSONDecodeError:
        raise OrgError((result.stderr or result.stdout)[:300])
    if data.get("status", 0) != 0:
        raise OrgError(data.get("message") or json.dumps(data)[:300])
    return data.get("result")


def query(soql, org):
    return (sf(["data", "query", "--query", soql], org) or {}).get("records") or []


def rest(method, path, org, body=None, workdir=None):
    """One REST call through `sf api request rest`; the parsed response (or None for an empty one)."""
    args = ["sf", "api", "request", "rest", path if path.startswith("/services/") else f"/services/data/{API}{path}", "--method", method, "--target-org", org]
    if body is not None:
        file = pathlib.Path(workdir or ".") / ".orgsave-body.json"
        file.write_text(json.dumps(body), encoding="utf-8")
        args += ["--body", f"@{file}"]
    result = subprocess.run(args, capture_output=True, text=True)
    if body is not None:
        file.unlink(missing_ok=True)
    text = (result.stdout or "").strip()
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0] or [-1])
    parsed = json.loads(text[start:]) if start >= 0 else None
    if result.returncode or (isinstance(parsed, list) and parsed and isinstance(parsed[0], dict) and parsed[0].get("errorCode")):
        raise OrgError(f"{method} {path}: {(json.dumps(parsed) if parsed else result.stderr.strip())[:300]}")
    return parsed


# ---- which org, and as whom ----------------------------------------------------------------------------------------------

def builder(name):
    """A module of build-template: its read of which org it is and who signs in, and its words for them, are the plugin's one copy."""
    try:
        folder = siblings.find(str(HERE.parent), "build-template", subdir="scripts", markers=["whichorg.py", "chatbuild.py"])
    except siblings.NotFound as error:
        raise OrgError(f"nothing is written, because the org cannot be named. {error}")
    if folder not in sys.path:
        sys.path.append(folder)
    return __import__(name)


FIRST = "asked_first"  # the name the first read is asked under; the one after the yes is asked under the question's id


def who_ask(name):
    """The read a connector makes of the org and who is signed in, and the plain one for a connector that refuses it. The answer holds `name`."""
    chat = builder("chatbuild")
    return {"method": "GET", **builder("whichorg").ask(name)}, {"method": "GET", **chat.apart(chat.get(chat.ORG_ONCE.format(name=name)))}


def identity(answer, name):
    """The org an answer is about: {"Id", "Name", "IsSandbox", "User"}. Raises OrgError when it is no answer to the read asked under `name`."""
    chat, row = builder("chatbuild"), builder("whichorg").row(answer, name)
    if not row:
        try:
            rows = chat.answer_rows(answer)
        except chat.BuildError as error:
            again = "" if name == FIRST else f"that is not the answer to the read made after their yes, which comes back with {name} in it. Nothing is written: make that read again, save its whole answer and run the same command. "
            raise OrgError(f"{again}Which org this is could not be read: {error}")
        row = dict(rows[0]) if len(rows) == 1 else {}
        if name in row:
            row = {"Id": row[name], "Name": row.get("org_name"), "IsSandbox": row.get("org_sandbox"), "NamespacePrefix": row.get("org_prefix")}
        elif name != FIRST:
            raise OrgError(f"that is not the answer to the read made after their yes, which comes back with {name} in it")
    sandbox = {"true": True, "false": False}.get(str(row.get("IsSandbox")).lower())
    if not row.get("Id") or not row.get("Name") or sandbox is None:
        raise OrgError("which org this is could not be read: its Id, its name and whether it is production have to come back")
    return {"Id": row["Id"], "Name": " ".join(str(row["Name"]).split()), "IsSandbox": sandbox, "NamespacePrefix": row.get("NamespacePrefix"), "User": row.get("User")}


def org_now(org):
    """Which org this alias reaches now, and who is signed in there."""
    name = f"asked_{uuid.uuid4().hex[:10]}"
    how, _ = who_ask(name)
    try:
        return identity(rest("GET", how["path"] + "?" + urllib.parse.urlencode(how["params"]), org), name)
    except (OrgError, ValueError):  # it does not take the read that says the user too
        rows = query(QUERIES["org"], org)
        return identity(rows, FIRST)


def same_who(one, other):
    """None when both are the same org, of the same name and kind, as the same user. Else what differs, in words."""
    one, other = one or {}, other or {}
    if str(one.get("Id"))[:15] != str(other.get("Id"))[:15] or (one.get("Name"), one.get("IsSandbox")) != (other.get("Name"), other.get("IsSandbox")):
        return f"it was {org_said(one)}, and now it is {org_said(other)}"
    user = lambda who: str((who.get("User") or {}).get("Id") or "")[:15]
    if user(one) != user(other):
        name = lambda who: builder("whichorg").named(who["User"]) if who.get("User") else "a user I could not check"
        return f"it was signed in as {name(one)}, and now as {name(other)}"
    return None


def org_said(who):
    """The org as the person knows it, with what kind it is."""
    return f"{builder('chatbuild').org_words(who, None)}, {who.get('Id')}" if who.get("Name") else "an org nobody read"


def signs_in(who):
    which = builder("whichorg")
    return f"Signed in as {which.named(who['User'])}." if who.get("User") else f"{which.UNCHECKED}, so it is written as whoever that is."


def collect(org):
    """The org state a plan needs, read through the CLI."""
    who = org_now(org)
    organization, org_id = who, who["Id"]
    libraries = query(QUERIES["library"], org)
    library = next((l for l in libraries if l.get("DeveloperName") == LIBRARY_DEVELOPER_NAME), libraries[0] if libraries else None)
    assets = query(QUERIES["assets"], org)
    sums = {r["ContentDocumentId"]: r["Checksum"] for r in query(QUERIES["checksums"], org)} if assets else {}
    for a in assets:
        a["Checksum"] = sums.get(a["ContentDocumentId"])
        a.pop("attributes", None)
    docs = [r["ContentDocumentId"] for r in query(QUERIES["libraryDocs"].replace("<library Id>", library["Id"]), org)] if library else []
    folders = []
    if library and library.get("RootContentFolderId"):
        folders = [{"Id": r["Id"], "Name": r["Name"]} for r in query(QUERIES["folders"].replace("<root folder Id>", library["RootContentFolderId"]), org)]
        if folders:
            ids = "','".join(f["Id"] for f in folders)
            folders += [{"Id": r["Id"], "Name": r["Name"], "ParentContentFolderId": r["ParentContentFolderId"]}
                        for r in query(QUERIES["subfolders"].split(" (only")[0].replace("<each Id from folders>", ids), org)]
    state = {"orgId": org_id, "who": who, "orgNamespace": organization.get("NamespacePrefix"), "library": {k: library.get(k) for k in ("Id", "Name", "RootContentFolderId")} if library else None,
             "assets": assets, "libraryDocs": docs, "folders": folders, "namespace": None, "styleFields": None, "styleRow": None}
    for namespace in ("FlowToolKit__",) if headings.styles_open(state["orgNamespace"]) else ():  # no other org answers for it (issue 740)
        try:
            described = sf(["sobject", "describe", "--sobject", f"{namespace}Form_Style_Defaults__c"], org)
        except OrgError:
            continue
        fields = [f["name"] for f in described.get("fields", []) if f["name"].endswith("__c")]
        state["namespace"], state["styleFields"] = namespace, fields
        try:
            rows = query(f"SELECT Id, {', '.join(fields)} FROM {namespace}Form_Style_Defaults__c WHERE SetupOwnerId = '{org_id}'", org)
            state["styleRow"] = {k: v for k, v in rows[0].items() if k != "attributes"} if rows else {}
        except OrgError as error:
            state["styleReadError"] = str(error)[:200]
        break
    return state


def older_file(org, version_id):
    """The text of one older kit file, read and left as it is."""
    if not re.fullmatch(r"068[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?", version_id):
        raise OrgError(f"{version_id!r} is not a file version's Id (it starts with 068)")
    result = subprocess.run(["sf", "api", "request", "rest", f"/services/data/{API}/sobjects/ContentVersion/{version_id}/VersionData",
                             "--target-org", org], capture_output=True, text=True)
    text = result.stdout or ""
    try:
        data = json.loads(text[text.index("{"):])
    except ValueError:
        raise OrgError((result.stderr or text)[:300])
    if not isinstance(data, dict) or "colors" not in data:
        raise OrgError("that file is not a brand kit")
    return data


# ---- the plan (no org access: tested with invented states) -------------------------------------------------------------

def served_name(asset):
    """The asset's name with its own prefix, when it has one."""
    return f"{asset['NamespacePrefix']}__{asset['DeveloperName']}" if asset.get("NamespacePrefix") else asset["DeveloperName"]


def own_asset(asset, state):
    """The org's own file: no prefix, or the prefix of a namespaced org. Any other prefix is a package's, left as it is."""
    return (asset.get("NamespacePrefix") or None) in (None, state.get("orgNamespace") or None)


def plan(kit, manifest, state, org_wide=False):
    """(ops, names, report). ops are in the order they must run; names are the Asset File names this org serves the pictures by,
    by role. org_wide is the person's answer for this save."""
    ops, names, report = [], {}, {"reused": [], "uploaded": [], "images": {}, "styles": {}, "problems": [], "notes": []}
    report["problems"] += brandkit.validate(kit) or brandkit.save_problems(kit)
    if report["problems"]:
        return ops, names, report
    library = state.get("library")
    if not library:
        report["problems"].append("No Asset Library in this org (ContentWorkspace sfdc_asset_company_assets). It comes with Salesforce "
                                  "CMS and Files; open the Files tab, Libraries, and check it exists before saving.")
        return ops, names, report
    by_sum = {}
    for asset in state.get("assets") or []:
        if asset.get("Checksum"):
            by_sum.setdefault(asset["Checksum"], asset)
    taken = {served_name(a).lower() for a in state.get("assets") or []}
    in_library = set(state.get("libraryDocs") or [])
    foldered = []

    def label(role):
        if role.startswith("photos/"):
            text = ((kit.get("images") or {}).get(role) or {}).get("label") or role.split("/", 1)[1].replace("-", " ")
            return f"{kit['brandName']} photo, {text}"
        return f"{kit['brandName']} {ROLE_WORDS.get(role, role)}"

    for role, entry in sorted((manifest or {}).items()):
        existing = by_sum.get(entry.get("md5"))
        if existing:
            name = served_name(existing)
            report["reused"].append({"role": role, "asset": name})
            if own_asset(existing, state):
                foldered.append({"role": role, "contentDocumentId": existing["ContentDocumentId"]})
            if not existing.get("IsVisibleByExternalUsers") and own_asset(existing, state):
                ops.append({"op": "make_public", "role": role, "assetId": existing["Id"], "asset": name})
            if existing["ContentDocumentId"] not in in_library and own_asset(existing, state):
                ops.append({"op": "file_in_library", "role": role, "contentDocumentId": existing["ContentDocumentId"], "asset": name,
                            "libraryId": library["Id"]})
        else:
            base = entry.get("assetName") or brandkit.image_name(kit, role)
            if "orgNamespace" not in state:
                report["problems"].append("The state has no orgNamespace: read NamespacePrefix from Organization (null when the org has "
                                          "none), so each new image is named as the org serves it.")
                return [], {}, report
            served = lambda developer_name: served_name({"DeveloperName": developer_name, "NamespacePrefix": state["orgNamespace"]})
            own, n = base, 2
            while served(own).lower() in taken:
                own = f"{base[:76]}_{n}"
                n += 1
            name = served(own)
            taken.add(name.lower())
            ops.append({"op": "upload_asset", "role": role, "file": "assets/" + entry["file"], "asset": own, "label": label(role)[:255],
                        "libraryId": library["Id"]})
            report["uploaded"].append({"role": role, "asset": name})
            foldered.append({"role": role, "contentDocumentId": None})
        names[role] = name

    if foldered and library.get("RootContentFolderId"):
        root = library["RootContentFolderId"]
        folders = state.get("folders") or []
        existing_folder = next((f for f in folders if f.get("Name") == kit["brandName"]
                                and f.get("ParentContentFolderId", root) == root), None)
        brand_id = (existing_folder or {}).get("Id")
        kinds = {}
        for f in foldered:
            kinds.setdefault(kind_folder(f["role"]), []).append(f)
        subfolders = []
        for kind in sorted(k for k in kinds if k):
            existing_sub = next((f for f in folders if brand_id and f.get("Name") == kind and f.get("ParentContentFolderId") == brand_id), None)
            subfolders.append({"name": kind, "folderId": (existing_sub or {}).get("Id"), "files": kinds[kind]})
        ops.append({"op": "brand_folder", "name": kit["brandName"], "folderId": brand_id, "parentId": root,
                    "files": kinds.get(None, []), "subfolders": subfolders})
        report["folder"] = kit["brandName"]
        report["subfolders"] = [f"{kit['brandName']}/{sub['name']}" for sub in subfolders]
    elif foldered:
        report["notes"].append("The Asset Library has no folders yet, so the images are not grouped; the image picker lists them all. "
                               "To group them by brand, create any folder in the Asset Library once (Files, Libraries) and save again.")

    style_ops, styles = style_plan(kit, state, names.get("logo"), org_wide)
    ops += style_ops
    report["styles"], report["images"] = styles, names
    return ops, names, report


def style_plan(kit, state, logo=None, org_wide=False):
    """(ops, report) for the add-only write of the brand's style values and logo into the org's Form Style defaults."""
    namespace = state.get("namespace")
    wanted = {}
    if org_wide is True:
        wanted = {brandkit.style_field(t, namespace or ""): v for t, v in brandkit.tokens(kit).items()}
        wanted.update(brandkit.logo_fields(kit, logo, namespace or ""))
    report = {"orgWide": org_wide is True, "added": [], "same": [], "keptOrgValue": [], "notInThisVersion": [], "fallback": None}
    if not wanted:
        report["note"] = "Not org-wide: no other form changes. build-template puts the brand on this form's Form Template."
        return [], report
    known = set(state.get("styleFields") or [])
    if namespace is None or not known or state.get("styleRow") is None:
        report["fallback"] = state.get("styleReadError") or "the Form Style defaults could not be read"
        return [{"op": "global_styles_import", "reason": report["fallback"]}], report
    row = state["styleRow"] or {}
    to_add = {}
    for field, value in wanted.items():
        if field not in known:
            report["notInThisVersion"].append(field)
            continue
        current = str(row.get(field) or "").strip()
        if not current:
            to_add[field] = value
            report["added"].append(field)
        elif current.lower() == str(value).strip().lower():
            report["same"].append(field)
        else:
            report["keptOrgValue"].append({"field": field, "org": current, "brand": value})
    if not to_add:
        return [], report
    if row.get("Id"):
        return [{"op": "style_defaults", "method": "PATCH", "id": row["Id"], "fields": to_add, "setting": f"{namespace}Form_Style_Defaults__c"}], report
    return [{"op": "style_defaults", "method": "POST", "fields": {"SetupOwnerId": state["orgId"], **to_add},
             "setting": f"{namespace}Form_Style_Defaults__c"}], report


def rest_calls(op, folder, inline=False):
    """The REST calls one op makes, for a connector to run in order. <...> marks a value from an earlier call's result."""
    data = lambda path: base64.b64encode((folder / path).read_bytes()).decode() if inline else f"<base64 of {path}>"
    if op["op"] == "upload_asset":
        name = pathlib.Path(op["file"]).name
        return [{"method": "POST", "path": "/sobjects/ContentVersion",
                 "body": {"Title": op["asset"], "PathOnClient": name, "VersionData": data(op["file"]), "FirstPublishLocationId": op["libraryId"],
                          "IsAssetEnabled": True}, "result": "the new ContentVersion Id"},
                {"method": "GET", "path": "/sobjects/ContentVersion/<ContentVersion Id>?fields=ContentDocumentId", "result": "ContentDocumentId"},
                {"method": "GET", "path": "/sobjects/ContentDocument/<ContentDocumentId>?fields=ContentAssetId", "result": "ContentAssetId"},
                {"method": "PATCH", "path": "/sobjects/ContentAsset/<ContentAssetId>",
                 "body": {"DeveloperName": op["asset"], "MasterLabel": op["label"], "IsVisibleByExternalUsers": True}}]
    if op["op"] == "make_public":
        return [{"method": "PATCH", "path": f"/sobjects/ContentAsset/{op['assetId']}", "body": {"IsVisibleByExternalUsers": True}}]
    if op["op"] == "file_in_library":
        return [{"method": "POST", "path": "/sobjects/ContentWorkspaceDoc",
                 "body": {"ContentWorkspaceId": op["libraryId"], "ContentDocumentId": op["contentDocumentId"]}}]
    if op["op"] == "style_defaults":
        path = f"/sobjects/{op['setting']}" + (f"/{op['id']}" if op["method"] == "PATCH" else "")
        return [{"method": op["method"], "path": path, "body": op["fields"]}]
    if op["op"] == "brand_folder":
        brand_id = op.get("folderId") or "<folder Id>"
        calls = [] if op.get("folderId") else [{"method": "POST", "path": "/sobjects/ContentFolder",
                                                 "body": {"Name": op["name"], "ParentContentFolderId": op["parentId"]}, "result": "the folder Id"}]

        def move(files, target):
            for f in files:
                doc = f["contentDocumentId"] or f"<ContentDocumentId of the {f['role']} upload>"
                calls.extend([{"method": "GET", "path": f"/query?q=SELECT+Id+FROM+ContentFolderMember+WHERE+ChildRecordId='{doc}'", "result": "the member Id"},
                              {"method": "PATCH", "path": "/sobjects/ContentFolderMember/<member Id>", "body": {"ParentContentFolderId": target}}])
        move(op["files"], brand_id)
        for sub in op.get("subfolders") or []:
            if not sub.get("folderId"):
                calls.append({"method": "POST", "path": "/sobjects/ContentFolder", "body": {"Name": sub["name"], "ParentContentFolderId": brand_id},
                              "result": f"the {sub['name']} folder Id"})
            move(sub["files"], sub.get("folderId") or f"<{sub['name']} folder Id>")
        return calls
    if op["op"] == "global_styles_import":
        return []
    raise ValueError(f"unknown op {op['op']}")


# ---- apply ----------------------------------------------------------------------------------------------------------------

def current_tokens(state):
    """The org's saved styles as Global Styles JSON (token names), the logo fields left out."""
    namespace, row = state.get("namespace") or "", state.get("styleRow") or {}
    out = {}
    for field, value in row.items():
        if not field.endswith("__c") or value in (None, "") or "Default_Logo" in field:
            continue
        out["--ftk-" + field.removeprefix(namespace).removesuffix("__c").replace("_", "-").lower()] = str(value)
    return out


def write_fallback(folder, kit, state, reason, logo=None):
    exported = current_tokens(state) if state.get("styleRow") is not None else None
    merged, added, kept = brandkit.global_styles_import(kit, exported)
    path = folder / "global-styles-import.json"
    path.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    steps = ("Form Builder, Global Styles tab, Import: paste the file, Preview import, then Save org defaults."
             if exported is not None else
             "The org's current styles could not be read, so this file holds only the brand. In Form Builder, Global Styles, Export "
             "first and save it as exported.json, then run brandkit.py global-styles brand-kit.json --export exported.json --out "
             "global-styles-import.json and paste that file into Import.")
    return {"file": str(path), "reason": reason, "added": added, "keptOrgValue": kept,
            "steps": steps + (f" Set the Default Logo to {logo} in the same tab (Logo, Select Image)." if logo else "")}


def file_in_folder(op, documents, org, workdir, report):
    """Put the brand's images in a library folder named for the brand, each kind in its subfolder (logos, banners, photos).
    Best effort: a failure is reported, nothing else stops."""
    def move(files, folder_id):
        for f in files:
            doc = f["contentDocumentId"] or documents.get(f["role"])
            if not doc:
                continue
            members = rest("GET", f"/query?q=SELECT+Id+FROM+ContentFolderMember+WHERE+ChildRecordId='{doc}'", org) or {}
            for member in members.get("records") or []:
                rest("PATCH", f"/sobjects/ContentFolderMember/{member['Id']}", org, {"ParentContentFolderId": folder_id}, workdir)
    try:
        folder_id = op.get("folderId") or rest("POST", "/sobjects/ContentFolder", org, {"Name": op["name"], "ParentContentFolderId": op["parentId"]}, workdir)["id"]
        move(op["files"], folder_id)
        for sub in op.get("subfolders") or []:
            sub_id = sub.get("folderId") or rest("POST", "/sobjects/ContentFolder", org, {"Name": sub["name"], "ParentContentFolderId": folder_id}, workdir)["id"]
            move(sub["files"], sub_id)
        return f"brand_folder {op['name']}"
    except (OrgError, KeyError, TypeError) as error:
        report["notes"].append(f"The images were saved but not put in the {op['name']} folder ({str(error)[:160]}). The image picker still lists them.")
        return "brand_folder skipped"


def picture_problems(folder, manifest):
    """Why a picture's file cannot go to an org, or be made public there: every one, also those the org has already."""
    problems = []
    for role, entry in sorted((manifest or {}).items()):
        name = entry.get("file") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not LOCAL_FILE.fullmatch(name) or not (folder / "assets" / name).is_file():
            problems.append(f"{role}: its file is not in {folder / 'assets'}. Read it from the kit, or pass it: brand_assets.py --file {role}=<path>")
            continue
        data = (folder / "assets" / name).read_bytes()
        if hashlib.md5(data).hexdigest() != entry.get("md5"):
            problems.append(f"{role}: {name} is not the file that was picked. Run brand_assets.py again")
            continue
        why = picturecheck.problem(data, pathlib.Path(name).suffix)
        if why:
            problems.append(f"{role}: {why}")
    return problems


PICTURE_OPS = ("upload_asset", "make_public", "file_in_library")


def chat_save(kit, manifest, state, org_wide=False):
    """(report, the writes chat sends, the words to say, names). Chat never uploads, makes public or files a picture (issue 410):
    each picture's step goes into the words, brandimages.upload_and_assign's, the same as build-template's chat build, and the
    names the person will use are the ones the build looks for. Org-wide, the style values are the one write; the Default Logo
    is left out while the logo is not a public Asset File yet, and the words say to set it once it is."""
    ops, names, report = plan(kit, manifest, state, org_wide)
    if report["problems"]:
        return report, [], None, names
    do = {"upload_asset": "upload", "make_public": "public", "file_in_library": "library"}
    pictures = [{"role": op["role"], "do": do[op["op"]], "name": op["asset"], "served": names.get(op["role"]) or op["asset"],
                 "file": op["file"].split("/")[-1] if op["op"] == "upload_asset" else None, "label": op.get("label")}
                for op in ops if op["op"] in PICTURE_OPS]
    waiting = any(p["role"] == "logo" and p["do"] != "library" for p in pictures)
    writes = [op for op in ops if op["op"] not in PICTURE_OPS + ("brand_folder",)]
    then = []
    if waiting and org_wide:
        writes = [op for op in writes if op["op"] != "style_defaults" and op["op"] != "global_styles_import"]
        style_ops, report["styles"] = style_plan(kit, state, None, org_wide)
        writes += style_ops
        then.append(f"Then, so every form with no logo of its own shows it, open Form Builder's Global Styles tab and set the Default Logo to "
                    f"`{names['logo']}` (Logo, Select Image).")
    then.append("A form built after that finds each picture by this name and shows it.")
    report["uploaded"], report["chat"] = [], {"toUpload": [p for p in pictures if p["do"] == "upload"], "toFinish": [p for p in pictures if p["do"] != "upload"]}
    words = brandimages.upload_and_assign(f"The {kit['brandName']} brand pictures are not in the org yet.", pictures, None, "\n".join(then))
    return report, writes, words, names


def said_writes(ops, names=None):
    """What these ops write, in words for the person."""
    words = {"upload_asset": "Uploaded as public pictures in the Asset Library, which anyone can open", "make_public": "Pictures the org has, made public: anyone can open them",
             "file_in_library": "Pictures the org has, filed in the Asset Library"}
    lines = [f"  {said}: {', '.join(op['asset'] for op in ops if op['op'] == kind)}" for kind, said in words.items() if any(op["op"] == kind for op in ops)]
    for op in ops:
        if op["op"] == "brand_folder":
            new = "" if op.get("folderId") else "new "
            for where, files in ((op["name"], op["files"]), *((f"{op['name']}/{sub['name']}", sub["files"]) for sub in op.get("subfolders") or [])):
                called = lambda files: ", ".join((names or {}).get(f["role"]) or f["role"] for f in files)
                moved, put = [f for f in files if f.get("contentDocumentId")], [f for f in files if not f.get("contentDocumentId")]
                lines += [f"  Files the org has, moved into the library's {new}folder {where}, out of the folder each is in now: {called(moved)}"] if moved else []
                lines += [f"  The new pictures, in the library's {new}folder {where}: {called(put)}"] if put else []
        if op["op"] == "style_defaults":
            field = lambda name: re.sub(r"^FlowToolKit__|__c$", "", name).replace("_", " ")
            lines.append("  Org-wide, on every form with no style of its own: " + ", ".join(field(k) for k in op["fields"] if k != "SetupOwnerId"))
    return lines


def waits(a, ops, names, manifest, who, command, through="", then=None):
    """None when these writes may go: a plain yes to them, or nothing that changes the org. Else (exit code, the lines to print)."""
    writes = [op for op in ops if op["op"] != "global_styles_import"]  # that one is a file here, which the person imports
    if not writes:
        return None
    where = builder("chatbuild").org_words(who, None)
    now = theirreply.mark({k: who.get(k) for k in ("Id", "Name", "IsSandbox")}, (who.get("User") or {}).get("Id"), writes, names, manifest)
    wait = theirreply.waits(a, onequestion.put([signs_in(who), *said_writes(writes, names)], "write", "this", f"{where}{through}", of=("pictures", "styles", "brand")), command, now)
    return (wait[0], [*wait[1], *then(now)]) if wait and then and any("--draft=" in x for x in wait[1]) else wait


def read_again(file):
    """After the lines of a question in chat: the read of the org its yes waits for."""
    def lines(now):
        how, plain = who_ask(f"asked_{now}")
        return [f"Before you run that, and after their yes, run this read through the connector and save its whole answer as {file}. It says which org the connector reaches then:", "  " + json.dumps(how),
                "Only when the connector refuses that read, this one in its place:", "  " + json.dumps(plain)]
    return lines


def apply(folder, org, state, org_wide=False):
    kit = json.loads((folder / "brand-kit.json").read_text(encoding="utf-8"))
    manifest_path = folder / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    wrong = picture_problems(folder, manifest)
    ops, names, report = plan(kit, {} if wrong else manifest, state, org_wide)
    report["problems"] += wrong
    if report["problems"]:
        return report, 1
    done, documents = [], {}
    for op in ops:
        try:
            if op["op"] == "brand_folder":
                done.append(file_in_folder(op, documents, org, folder, report))
                continue
            if op["op"] == "upload_asset":
                calls = rest_calls(op, folder, inline=True)
                created = rest("POST", calls[0]["path"], org, calls[0]["body"], folder)
                version = rest("GET", f"/sobjects/ContentVersion/{created['id']}?fields=ContentDocumentId", org)
                document = rest("GET", f"/sobjects/ContentDocument/{version['ContentDocumentId']}?fields=ContentAssetId", org)
                rest("PATCH", f"/sobjects/ContentAsset/{document['ContentAssetId']}", org, calls[3]["body"], folder)
                documents[op["role"]] = version["ContentDocumentId"]
            elif op["op"] == "global_styles_import":
                report["styles"]["fallback"] = write_fallback(folder, kit, state, op["reason"], names.get("logo"))
            else:
                for call in rest_calls(op, folder, inline=True):
                    rest(call["method"], call["path"], org, call.get("body"), folder)
            done.append(op["op"] + (f" {op.get('asset')}" if op.get("asset") else ""))
        except OrgError as error:
            if op["op"] == "style_defaults":
                report["styles"]["added"] = []
                report["styles"]["fallback"] = write_fallback(folder, kit, state, str(error), names.get("logo"))
                continue
            report["problems"].append(f"{op['op']} {op.get('asset') or ''}: {error}")
            report["done"] = done
            return report, 1
    report["done"] = done
    return report, 0


def main(argv=None):
    """A refusal ends with exit code 1, whatever refused it."""
    try:
        return command(argv)
    except (OrgError, ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError) as error:
        print(f"refused: {str(error)[:900]}", file=sys.stderr)
        return 1


def command(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("collect")
    p.add_argument("--org", required=True)
    p.add_argument("--out", required=True)
    sub.add_parser("queries")
    p = sub.add_parser("older-file")
    p.add_argument("--org", required=True)
    p.add_argument("--id", required=True, help="the file version's Id, from org-catalog's brand_kit.older_files")
    p.add_argument("--out", required=True)
    p = sub.add_parser("plan")
    p.add_argument("folder")
    p.add_argument("--state", required=True)
    p.add_argument("--org-wide", action="store_true", help=ORG_WIDE_HELP)
    p = sub.add_parser("chat", help="chat: the words to upload and assign the pictures by hand, the names, and org-wide the style write")
    p.add_argument("folder", help="the brand's folder, _brand/<slug>")
    p.add_argument("--state", required=True, help="the answers to `queries`, saved in its stateShape")
    p.add_argument("--org-wide", action="store_true", help=ORG_WIDE_HELP)
    p.add_argument("--now", metavar="FILE", help="the answer to the read printed with the question, made after their yes")
    p.add_argument("--draft", metavar="ID", help="the id printed with the question")
    p.add_argument("--their-words", metavar="REPLY", help="the person's reply to that question, word for word: only a plain yes writes")
    p.add_argument("--their-words-file", metavar="FILE", help="a file that holds the reply, in place of --their-words, when a quote in it would break the command")
    p.add_argument("--confirmed", action="store_true", help=argparse.SUPPRESS)  # no words of the person, so it writes nothing
    p = sub.add_parser("apply")
    p.add_argument("folder")
    p.add_argument("--org", required=True)
    p.add_argument("--org-wide", action="store_true", help=ORG_WIDE_HELP)
    p.add_argument("--state", help="an org-state.json from collect (default: read the org now)")
    p.add_argument("--draft", metavar="ID", help="the id printed with the question")
    p.add_argument("--their-words", metavar="REPLY", help="the person's reply to that question, word for word: only a plain yes writes")
    p.add_argument("--their-words-file", metavar="FILE", help="a file that holds the reply, in place of --their-words, when a quote in it would break the command")
    p.add_argument("--confirmed", action="store_true", help=argparse.SUPPRESS)  # no words of the person, so it writes nothing
    a = parser.parse_args(argv)
    if a.command == "queries":
        print(json.dumps({"who": who_ask(FIRST)[0], "queries": QUERIES, "stateShape": STATE_SHAPE}, indent=1))
        return 0
    if a.command == "older-file":
        try:
            data = older_file(a.org, a.id)
        except OrgError as error:
            print(f"could not read the older file: {error}", file=sys.stderr)
            return 1
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{a.out}: read; the file in the org is left as it is. Next: kit_artifact.py older {a.out}")
        return 0
    if a.command == "collect":
        try:
            state = collect(a.org)
        except OrgError as error:
            print(f"could not read the org: {error}", file=sys.stderr)
            return 1
        pathlib.Path(a.out).write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
        print(f"{a.out}: {len(state['assets'])} asset files, style defaults "
              f"{'readable' if state['styleRow'] is not None else 'not readable'}")
        return 0
    folder = pathlib.Path(a.folder)
    if a.command == "plan":
        kit = json.loads((folder / "brand-kit.json").read_text(encoding="utf-8"))
        manifest_path = folder / "assets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        state = json.loads(pathlib.Path(a.state).read_text(encoding="utf-8"))
        wrong = picture_problems(folder, manifest)
        ops, _, report = plan(kit, {} if wrong else manifest, state, a.org_wide)
        report["problems"] += wrong
        ops = [] if wrong else ops
        out = {"report": report, "ops": [{**op, "calls": rest_calls(op, folder)} for op in ops]}
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return 1 if report["problems"] else 0
    if a.command == "chat":
        kit = json.loads((folder / "brand-kit.json").read_text(encoding="utf-8"))
        manifest_path = folder / "assets" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        state = json.loads(pathlib.Path(a.state).read_text(encoding="utf-8"))
        wrong = picture_problems(folder, manifest)
        report, writes, words, names = chat_save(kit, {} if wrong else manifest, state, a.org_wide)
        report["problems"] += wrong
        if report["problems"]:
            print(json.dumps({"report": report, "ops": []}, indent=1, ensure_ascii=False))
            return 1
        wait = None
        if any(op["op"] != "global_styles_import" for op in writes):
            who, now = identity(state.get("who"), FIRST), pathlib.Path(a.now or folder / "org-now.json")
            if str(who["Id"])[:15] != str(state.get("orgId"))[:15]:
                raise OrgError(f"{a.state} is not of one org: its `who` is {org_said(who)}, and its orgId is {state.get('orgId')}. Run every read of `orgsave.py queries` again, through one connector")
            wait = waits(a, writes, names, manifest, who, kitroute.script("orgsave.py", "chat", folder, "--state", a.state, *(["--org-wide"] if a.org_wide else []), f"--now={now}"), then=read_again(now))
            if wait:
                now.unlink(missing_ok=True)  # an answer from before the yes is none
            else:
                asked = read_again(now)(a.draft)
                if not now.is_file():
                    print("\n".join([f"Nothing is written yet: {now} is not there. They said yes, so run the same command again once it is.", *asked]))
                    return 1
                changed = same_who(who, identity(json.loads(now.read_text(encoding="utf-8-sig")), f"asked_{a.draft}"))
                if changed:
                    raise OrgError(f"nothing is written. Their yes was for another org or user: {changed}. Say so. To go on there, run every read of `orgsave.py queries` again and ask again")
        if wait and wait[0]:  # a reply that is no plain yes, or none
            print("\n".join(wait[1]))
            return wait[0]
        held = [op for op in writes if op["op"] != "global_styles_import"] if wait else []
        writes = [op for op in writes if op not in held]
        files = [str(folder / "assets" / p["file"]) for p in report["chat"]["toUpload"] if p.get("file")]
        (folder / "org-save.json").write_text(json.dumps({**report, "images": names}, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"report": report, "images": names, "ops": [{**op, "calls": rest_calls(op, folder)} for op in writes],
                          "say": words or "Every picture is in the org already, public and in the Asset Library: nothing to upload.",
                          "attach": files, "ask": wait[1] if wait else [], "next": "say `say` as it is, attach the files in `attach` for them to download, "
                          "then do what `ask` says, when it says anything. `ops` holds the writes they said a plain yes to: send them in order. Then record `images` with "
                          "ftk_config.py set-brand-kit --images org-save.json"}, indent=1, ensure_ascii=False))
        return 0
    try:
        state = json.loads(pathlib.Path(a.state).read_text(encoding="utf-8")) if a.state else collect(a.org)
    except OrgError as error:
        print(f"could not read the org: {error}", file=sys.stderr)
        return 1
    kit = json.loads((folder / "brand-kit.json").read_text(encoding="utf-8"))
    manifest_path = folder / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if not picture_problems(folder, manifest):  # apply says those, and writes nothing
        who = org_now(a.org)  # as the alias stands now: a state file may be another org's, or older than a change of the alias
        changed = same_who(state.get("who"), who)
        if changed:
            print(f"Nothing is written. What was read of the org is not of the one {a.org} reaches now: {changed}. Say so, and ask which org they mean. For the one it reaches now, read it again and ask again:\n  "
                  + (kitroute.script("orgsave.py", "collect", "--org", a.org, "--out", a.state) + "\n  " if a.state else "")
                  + kitroute.script("orgsave.py", "apply", folder, "--org", a.org, *(["--state", a.state] if a.state else []), *(["--org-wide"] if a.org_wide else [])))
            return 1
        ops, names, report = plan(kit, manifest, state, a.org_wide)
        wait = None if report["problems"] else waits(a, ops, names, manifest, who, kitroute.script(
            "orgsave.py", "apply", folder, "--org", a.org, *(["--state", a.state] if a.state else []), *(["--org-wide"] if a.org_wide else [])), f", through {a.org}")
        if wait:
            print("\n".join(wait[1]))
            return wait[0]
    report, code = apply(folder, a.org, state, a.org_wide)
    (folder / "org-save.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main())
