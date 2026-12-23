"""A flow file (<Name>.flow-meta.xml) as the JSON the org keeps and takes for it: the Flow's Metadata in the Tooling API, which
is also what the save from chat sends (new-mapping-flow's references/flow-save-api.md).

    import flowjson
    name, metadata = flowjson.read("Form_Section_Shift_Picker.flow-meta.xml")
    metadata = flowjson.metadata(xml_text)
    text = flowjson.xml(metadata)      # and back: the file of what the org gave

Which names hold a list, an object, a number or a yes or no is written down below (KINDS): read from a Tooling read of every flow in
a test org on API 68.0, from the Metadata API's own types, and, for names no flow there had a value for, from what the save's own
check answered when sent the wrong kind (2026-12-06). The org takes a number or a yes or no sent as text, but never one object where
it keeps a list: a name not listed is a list only when the file repeats it. A list sent as one object is refused before anything is
saved, with the name in the refusal: add it to LISTS. Python 3 standard library only.
"""
from __future__ import annotations

import pathlib
import re
import xml.etree.ElementTree as ET

NS = "{http://soap.sforce.com/2006/04/metadata}"
NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"

LISTS = frozenset((
    "actionCallPaths", "actionCalls", "actions", "apexPluginCalls", "assignmentItems", "assignments", "attributes", "capabilityTypes",
    "choiceReferences", "choices", "collectionElements", "collectionFilterCriteria", "collectionProcessors", "conditions", "connectors",
    "constants", "customErrors", "customProperties", "dataLookups", "dataTypeMappings", "decisions", "dynamicChoiceSets", "ends",
    "environments", "exitRules", "experiments", "fields", "filters", "formulas", "groups", "handlers", "inputAssignments", "inputParameters",
    "inputs", "loops", "mapItems", "orchestratedStages", "outputAssignments", "outputConfigParams", "outputParameters",
    "processMetadataValues", "queriedFields", "recordCreates", "recordDeletes", "recordLookups", "recordRollbacks", "recordUpdates",
    "relatedRecords", "ruleActions", "rules", "scheduledPaths", "screens", "sortOptions", "stages", "steps", "styleSettings", "subflows",
    "textTemplates", "transformValueActions", "transformValues", "transforms", "triggers", "variables", "waitEvents", "waits"))
OBJECTS = frozenset((
    "connector", "defaultConnector", "defaultValue", "fanOutAction", "faultConnector", "isDisabled", "isReadOnly", "listAction",
    "nextValueConnector", "noMoreValuesConnector", "rightValue", "schedule", "stageReference", "start", "styleProperties", "timeoutConnector",
    "transform", "userInput", "validationRule", "value", "verticalAlignment", "visibilityRule", "width"))
NUMBERS = frozenset((
    "apiVersion", "contactPointDedupeWindowDays", "dayOfMonthToRun", "frequencyNumber", "limit", "locationX", "locationY", "maxBatchSize",
    "numberValue", "offset", "offsetNumber", "scale", "stageOrder", "triggerOrder"))
BOOLEANS = frozenset((
    "allowBack", "allowFinish", "allowPause", "areMetricsLoggedToDataCloud", "assignNullValuesIfNoRecordsFound", "booleanValue",
    "doesPutEmptyStringAndNullFirst", "doesRequireRecordChangedToMeetCriteria", "doesUpsert", "doesUpsertAllOrNone", "getFirstRecordOnly",
    "isActive", "isAdditionalPermissionRequiredToRun", "isAsync", "isAsyncLoadingScreen", "isCollection", "isContactPointDedupeEnabled",
    "isGoTo", "isGroupedConditions", "isInput", "isOutput", "isOverridable", "isRequired", "isReverseValueMapping", "isTemplate",
    "isViewedAsPlainText", "isVisible", "isWaitUntilCompleted", "publishSegment", "sendMsgToOneContactPtPerIndv", "showFooter", "showHeader",
    "storeOutputAutomatically"))
SUFFIX = re.compile(r"\.flow(?:-meta\.xml)?$")


# The API version each name of a flow's definition came with, after 58.0: what a Tooling read of two flows' Metadata gives on 58.0 to 68.0, compared
# (2026-12-23), so a name neither had can be missing. A project on an earlier version refuses a file that holds the name at all ("Property 'areMetricsLoggedToDataCloud' not
# valid in version 62.0", issue 703), and the version is the project's sourceApiVersion: --api-version does not change it.
SINCE = {name: version for version, names in {
    59: ("customErrors", "entryType", "form"),
    60: ("capabilityTypes", "conditionType", "flowRunAsUser", "publishSegment", "triggers"),
    61: ("aggregationOperator", "experiments", "transformValueReference", "operationMultMatchingRecords", "operationOneMatchingRecord", "operationZeroMatchingRecords"),
    62: ("doesUpsert", "doesUpsertAllOrNone", "upsertExternalIdField", "upsertStandardIdField", "dataGraph", "eventName", "eventType",
         "sourceTemplateApiName", "sourceTemplateProviderType"),
    63: ("areMetricsLoggedToDataCloud", "customProperties", "complexValue", "complexValueType", "triggeringDataGraph", "triggeringDataModelObjectPath"),
    64: ("timeValue", "activation"),
    65: ("dataSpace", "groups", "group", "collectionElements", "inputConfiguratorMode", "fanOutAction", "versionString"),
    66: ("collectionFilterCriteria", "isReverseValueMapping", "valueMapName", "activationTemplate", "individualObjectRelatedField", "isAsync", "prioritizedContactPointsList",
         "sendMsgToOneContactPtPerIndv"),
    67: ("accessType", "activationDef", "listAction", "maxBatchSize"),
    68: ("dataLookups", "ends", "contactPointDedupeWindowDays", "isContactPointDedupeEnabled", "platformDataType", "reentryMode", "relatedRecordObject",
         "relatedRecordPrimaryField", "relatedRecordReferenceField")}.items() for name in names}
FIRST = ("description", "name", "label", "locationX", "locationY")  # the order a retrieve writes an element's own names in; the rest by the alphabet
_XML = str.maketrans({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"})


def lean(node):
    """The definition as a file needs it: a Tooling read gives every name of the newest version, most of them empty. A no goes only where the name
    is newer than 58.0: an older one can mean something ("isOutput" false, a condition's false)."""
    if isinstance(node, dict):
        kept = {k: lean(v) for k, v in node.items()}
        return {k: v for k, v in kept.items() if v is not None and v != [] and v != {} and not (v is False and k in SINCE)}
    return [lean(v) for v in node] if isinstance(node, list) else node


def needs(node) -> int | None:
    """The API version a project has to be on to deploy this definition, or None when any will do."""
    if isinstance(node, dict):
        return max((v for k, inside in node.items() for v in (SINCE.get(k), needs(inside)) if v), default=None)
    return max((v for v in map(needs, node) if v), default=None) if isinstance(node, list) else None


def _lines(tag: str, value, depth: int) -> list[str]:
    pad = "    " * depth
    if isinstance(value, list):
        return [line for item in value for line in _lines(tag, item, depth)]
    if isinstance(value, dict):
        order = [k for k in FIRST if k in value] + sorted(k for k in value if k not in FIRST)
        return [f"{pad}<{tag}>", *(line for k in order for line in _lines(k, value[k], depth + 1)), f"{pad}</{tag}>"]
    text = ("true" if value else "false") if isinstance(value, bool) else f"{float(value):.1f}" if tag == "apiVersion" else str(value).translate(_XML)
    return [f"{pad}<{tag}>{text}</{tag}>"]


def xml(definition: dict) -> str:
    """The flow file of a definition the org gave (lean), as a retrieve writes it."""
    held = lean(definition)
    inside = [line for k in sorted(held) for line in _lines(k, held[k], 1)]
    return "\n".join(['<?xml version="1.0" encoding="UTF-8"?>', '<Flow xmlns="http://soap.sforce.com/2006/04/metadata">', *inside, "</Flow>", ""])


class NotAFlow(ValueError):
    """A file that is not one flow's definition."""


def scalar(tag: str, text: str):
    if tag in BOOLEANS and text in ("true", "false"):
        return text == "true"
    if tag in NUMBERS and re.fullmatch(r"-?\d+(?:\.\d+)?", text):
        return float(text) if "." in text else int(text)
    return text


def node(element: ET.Element):
    tag = element.tag.removeprefix(NS)
    children = list(element)
    if not children:
        return {} if tag in OBJECTS else scalar(tag, element.text or "")
    out: dict = {}
    for child in children:
        key = child.tag.removeprefix(NS)
        if child.get(NIL) == "true":
            continue
        value = node(child)
        if key in LISTS:
            out.setdefault(key, []).append(value)
        elif key in out:  # a name the file repeats is a list, whatever the table says
            out[key] = (out[key] if isinstance(out[key], list) and key not in OBJECTS else [out[key]]) + [value]
        else:
            out[key] = value
    return out


def metadata(xml_text: str) -> dict:
    """The flow file's Metadata as JSON."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as error:
        raise NotAFlow(f"the file is not well-formed XML ({error})") from None
    if root.tag.removeprefix(NS) != "Flow":
        raise NotAFlow(f"the file holds a {root.tag.removeprefix(NS)}, not a Flow")
    found = node(root)
    if not isinstance(found, dict) or not found.get("processType"):
        raise NotAFlow("the file has no processType, so it is not a whole flow")
    return found


def api_name(path) -> str:
    """The flow's API name, from its file name, as Salesforce names a flow file."""
    name = SUFFIX.sub("", pathlib.Path(path).name)
    if not re.fullmatch(r"(?:[A-Za-z][A-Za-z0-9]*__)?[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*", name) or name == pathlib.Path(path).name:
        raise NotAFlow(f"{pathlib.Path(path).name} is not named as a flow file is: <API_Name>.flow-meta.xml")
    return name


def read(path) -> tuple[str, dict]:
    """(the API name, the Metadata) of one flow file."""
    return api_name(path), metadata(pathlib.Path(path).read_text(encoding="utf-8"))
