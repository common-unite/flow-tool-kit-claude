"""A flow file (<Name>.flow-meta.xml) as the JSON the org keeps and takes for it: the Flow's Metadata in the Tooling API, which
is also what the save from chat sends (new-mapping-flow's references/flow-save-api.md).

    import flowjson
    name, metadata = flowjson.read("Form_Section_Shift_Picker.flow-meta.xml")
    metadata = flowjson.metadata(xml_text)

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
