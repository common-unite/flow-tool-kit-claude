"""The Form Builder's own actions, in Python: the same inputs give exactly the JSON the Flow Tool Kit Form Builder makes.

Each method mirrors one Form Builder action and names the JavaScript it mirrors (component.js#function). Nothing is
fixed, tidied or left out: a quirk of the Form Builder is a quirk here too, because the bar is exact syncing. The
package's truth cases (the repository's tests/form-builder-cases/, copied from the package with
tools/copy_form_builder_cases.py) run every action through this module and compare the whole form, key by key.

    from formbuilder import FormBuilder
    builder = FormBuilder(user_id="005000000000001AAA", object_api_name="Contact", field_options=rows)
    builder.load_form(saved_form)              # or builder.new_form(object_option)
    builder.add_section("input", after=section_name)
    builder.set_section_fields(section_name, ["FirstName", "Email"])
    form = builder.to_json()                  # what the Form Builder hands its save

What the module keeps from the Form Builder:

- Names: setId (`<form tag>_FS`, `_FF<position>`, `_FL`, `_FC<count>` + base-25 clock + counter + the user Id's tail,
  40 characters), setFormId, `_Id` is the custom id after its 18th character. The id counters start where the Form
  Builder's module starts on first load (itr 898546345, milliseconds 1111) and the clock is fixed per builder, so a
  run is repeatable; pass `clock` (milliseconds) to pin it.
- Every key the Form Builder writes, by its original API name, with its explicit defaults and its display keys
  (sectionClass, fieldClass, large, validForReview and the like); the save keeps only the metadata fields.
- config__c is never written: the Form Builder never sends it, and the save writes it afterwards.

Python 3 standard library only.
"""
from __future__ import annotations

import copy
import functools
import json
import re
import time

__all__ = ["FormBuilder", "run_case", "UNDEFINED"]


class _Undefined:
    """JavaScript's undefined: a key set to it is left out of the JSON, as JSON.stringify leaves it out."""

    def __repr__(self):
        return "UNDEFINED"

    def __bool__(self):
        return False

    def __copy__(self):
        return self  # one undefined: a copied form keeps it, so the JSON still leaves the key out

    def __deepcopy__(self, memo):
        return self


UNDEFINED = _Undefined()

FORM_SUBMISSION_OBJECT = "FlowToolKit__Form_Submission__c"
CUSTOM_LOGIC = "FlowToolKit__customLogic__c"
CONDITION_TYPE = "FlowToolKit__conditionType__c"
SECTION_THEME = "FlowToolKit__sectionTheme__c"
HEADER_STYLE = "FlowToolKit__Header_Style__c"
FORMVALIDITY = "formvalidity"

# formBuilderHelper.js: the module's counters on first load
FIRST_ITR = 898546345
FIRST_MILLISECONDS = 1111

# sectionFrameOptions.js
DEFAULT_FRAME = "clean"
DEFAULT_HEADER_STYLE = "classic"
VISUAL_PICKER = "visualPicker"
FRAMES = ["clean", "box", "shadow"]
HEADER_STYLE_FRAMES = {"classic": None, "classicSpread": None, "card": ["box", "shadow"], "outlined": ["box", "shadow"],
                       "hero": None}

# formBannerConfig.js#sampleBanner and recordCardConfig.js#sampleCard (the mediaTop sample, rows left out)
SAMPLE_BANNER = {"layout": "overlay", "height": "small", "tags": "About 5 minutes", "title": "<p>Welcome</p>",
                 "subtitle": "<p>Tell us a little about yourself to get started.</p>"}
SAMPLE_CARD_MEDIA_TOP = {"badge": "Now enrolling", "eyebrow": "Youth programs", "title": "After-School Garden Club",
                         "subtitle": "Weekly mentors for grades 3 to 6",
                         "items": [{"title": "Where", "value": "Bayview Community Garden"},
                                   {"title": "When", "value": "Tuesdays, 3:30 pm"}],
                         "buttons": [{"label": "Sign up", "url": "#", "style": "link"}]}
CARD_COLLECTION_KEYS = ["items", "badges", "buttons"]
PACKAGED_BACKGROUND = re.compile(r"(^|__)Background_")

# flowFormHelper.js#selectorOverridePatterns
SELECTOR_OVERRIDES = [
    {"value": "iconselector", "label": "Icon Selector", "description": "Pick an SLDS icon; stores the icon name (e.g. utility:favorite)", "patterns": ["icon"]},
    {"value": "emailtemplateselector", "label": "Email Template Selector", "description": "Pick an email template; stores the template name", "patterns": ["emailtemplate", "email_template"]},
    {"value": "imageassetselector", "label": "Image Asset Selector", "description": "Pick a public image asset; stores the asset name", "patterns": ["bannerimage", "banner_image", "tileimage", "tile_image", "imageasset", "image_asset", "assetfile", "asset_file"]},
    {"value": "stylesheetselector", "label": "Style Sheet Selector", "description": "Pick a style sheet static resource; stores the resource reference", "patterns": ["stylesheet", "style_sheet"]},
]

# formBuilderFieldSwap.js#REFERENCE_SETTINGS
SWAP_REFERENCE_SETTINGS = {"FlowToolKit__minDateFieldName__c", "FlowToolKit__maxDateFieldName__c",
                           "FlowToolKit__referenceFormComponent__c", "FlowToolKit__columnClassFieldReference__c",
                           "FlowToolKit__columnIconNameFieldReference__c",
                           "FlowToolKit__columnUrlLabelOverrideFieldReference__c", "FlowToolKit__Alternative_Field__c",
                           "FlowToolKit__Alternative_Object__c"}

LIKERT_SHARED_FIELDS = {"FlowToolKit__picklistOptionOverrides__c", "FlowToolKit__picklistOptionLabels__c",
                        "FlowToolKit__picklistOptionScores__c", "FlowToolKit__picklistOptionSettings__c"}

USER_VALIDATIONS = {"User.IsGuest": "IsGuest", "User.LanguageLocaleKey": "LanguageLocaleKey", "User.Profile": "Profile",
                    "User.Role": "Role", "Record.IsNew": "IsNew", "Device.DeviceSize": "DeviceSize",
                    "User.CustomPermission": "CustomPermission"}
NUMBER_DATA_TYPES = {"currency", "double", "int", "integer", "long", "percent"}


# ---- JavaScript semantics the Form Builder relies on --------------------------------------------------------------

def _truthy(value) -> bool:
    """JavaScript truthiness: an empty object or array is true; undefined, null, false, 0, '' and NaN are false."""
    if value is UNDEFINED or value is None or value is False:
        return False
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value == value and value != 0
    if isinstance(value, str):
        return value != ""
    return True


def _get(obj, key):
    """obj?.[key]: undefined when obj is not an object or has no such key."""
    if isinstance(obj, dict):
        return obj.get(key, UNDEFINED)
    return UNDEFINED


def _path(obj, *keys):
    for key in keys:
        obj = _get(obj, key)
    return obj


def _or(*values):
    """a || b || c"""
    for value in values[:-1]:
        if _truthy(value):
            return value
    return values[-1]


def _set(obj: dict, key: str, value) -> None:
    """obj[key] = value; undefined leaves the key out, as the serialized form would."""
    if value is UNDEFINED:
        obj.pop(key, None)
    else:
        obj[key] = value


def _substring(text: str, start: int, end: int | None = None) -> str:
    """String.prototype.substring: negative arguments are 0, and the smaller argument is the start."""
    length = len(text)
    start = min(max(start, 0), length)
    end = length if end is None else min(max(end, 0), length)
    if start > end:
        start, end = end, start
    return text[start:end]


def _base25(number: int) -> str:
    """Number.prototype.toString(25) for a non-negative integer."""
    digits = "0123456789abcdefghijklmno"
    if number == 0:
        return "0"
    out = []
    while number:
        number, rest = divmod(number, 25)
        out.append(digits[rest])
    return "".join(reversed(out))


def _js_number(value):
    """Number(value) for the values a step carries (a number, or a string of one)."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    try:
        text = str(value).strip()
        return int(text) if re.fullmatch(r"[+-]?\d+", text) else float(text)
    except ValueError:
        return float("nan")


def _number_or_nan(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    return float("nan")


def _compare_position(a: dict, b: dict) -> int:
    """flowFormBase.js#comparePosition: a deleted piece sorts 999 places later; NaN compares as equal."""
    left = _number_or_nan(a.get("FlowToolKit__position__c", UNDEFINED))
    right = _number_or_nan(b.get("FlowToolKit__position__c", UNDEFINED))
    if a.get("FlowToolKit__Delete__c") is True:
        left = left + 999
    if b.get("FlowToolKit__Delete__c") is True:
        right = right + 999
    difference = left - right
    if difference != difference or difference == 0:
        return 0
    return -1 if difference < 0 else 1


def _sort_by_position(items: list) -> None:
    items.sort(key=functools.cmp_to_key(_compare_position))


def _reset_position(element: dict, index: int) -> None:
    """flowFormBase.js#resetPosition"""
    if element.get("FlowToolKit__position__c", UNDEFINED) != index + 1:
        element["FlowToolKit__position__c"] = index + 1


def _stringify(value) -> str:
    """JSON.stringify with JavaScript's spacing (none) and characters."""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _strip_undefined(value):
    """The JSON round trip the save receives: undefined keys go, undefined in an array becomes null."""
    if isinstance(value, dict):
        return {key: _strip_undefined(item) for key, item in value.items() if item is not UNDEFINED}
    if isinstance(value, list):
        return [None if item is UNDEFINED else _strip_undefined(item) for item in value]
    return value


def _clone(value):
    """JSON.parse(JSON.stringify(value)): a deep copy with no undefined keys and no shared objects."""
    return json.loads(json.dumps(_strip_undefined(value)))


# ---- the builder -------------------------------------------------------------------------------------------------

class FormBuilder:
    """One Form Builder session: its form, its id counters, its clock and the field options it was given.

    user_id         the running user's Id (@salesforce/user/Id); its tail completes every 40-character name
    object_api_name the form's object (the builder's selected object)
    clock           Date.now() in milliseconds for the whole session; the current time when left out
    field_options   what Utilities.getFormFieldOptions returns for the object (rows with value, type, schemaLabel...)
    object_options  the builder's object options (each a Form Object record with value, Id, FlowToolKit__Object__r)
    flow_definitions the flow definitions the builder offers a Flow Screen section (the first is the default)
    default_question_types the Question Type each Form Submission field takes (getDefaultQuestionTypes)
    table_builder   True for the Table Builder
    image_options   the Asset File options (setImageOptions); a Record Card section may take a packaged background
    """

    def __init__(self, user_id: str = "", object_api_name: str | None = None, clock: int | None = None,
                 field_options: list | None = None, object_options: list | None = None,
                 flow_definitions: list | None = None, default_question_types: dict | None = None,
                 table_builder: bool = False, image_options: list | None = None, random=None):
        self.user_id = user_id or ""
        self.clock = int(time.time() * 1000) if clock is None else int(clock)
        self.table_builder = bool(table_builder)
        self.object_api_name = object_api_name
        self.object_options = copy.deepcopy(object_options or [])
        self.flow_definitions = copy.deepcopy(flow_definitions or [])
        self.default_question_types: dict = {}
        self.demo_component_width = "large"
        self.form: dict | None = None
        self.random = random
        # formBuilderHelper.js module state, as on first load
        self._itr = FIRST_ITR
        self._milliseconds = FIRST_MILLISECONDS
        self._field_options: list = [{"label": "Name", "value": "Name"}]
        self._field_map: dict = {}
        self._address_defaults: dict = {}
        self._image_options: list = []
        if image_options is not None:
            self.set_image_options(image_options)
        if default_question_types is not None:
            self.set_default_question_types(default_question_types)
        if field_options is not None:
            self.set_field_options(field_options)

    # ---- module state (formBuilderHelper.js) ----

    @property
    def selected_object(self):
        """formBuilder.js#selectedObject"""
        if _truthy(self.object_api_name):
            return self.object_api_name
        return (self.object_options[0] if self.object_options else {}).get("value", UNDEFINED)

    def set_field_options(self, rows: list) -> None:
        """formBuilder.js#wiredFormFieldOptions, then formBuilderHelper.js#setFieldOptions"""
        options = [dict(row, group="Fields (Custom)" if _truthy(row.get("IsCustom", UNDEFINED)) else "Fields (Standard)")
                   for row in (rows or [])]
        self.form_field_options = options
        self._field_options = options
        self._field_map = {}
        defaults: dict = {}
        for field in options:
            self._field_map[field.get("value", UNDEFINED)] = field
            if (_truthy(field.get("IsAccessible", UNDEFINED)) and _truthy(field.get("IsCreatable", UNDEFINED))
                    and not _truthy(field.get("IsCalculated", UNDEFINED)) and not _truthy(field.get("IsAutonumber", UNDEFINED))):
                name = str(_or(field.get("value", UNDEFINED), "")).lower()
                kind = field.get("type", UNDEFINED)
                if "street" not in defaults and kind in ("textarea", "string") and "street" in name:
                    defaults["street"] = field
                elif "city" not in defaults and kind == "string" and "city" in name:
                    defaults["city"] = field
                elif "state" not in defaults and kind == "string" and ("state" in name or "province" in name):
                    defaults["state"] = field
                elif "postal" not in defaults and kind == "string" and ("postal" in name or "zip" in name):
                    defaults["postal"] = field
                elif "country" not in defaults and kind == "string" and "country" in name:
                    defaults["country"] = field
        self._address_defaults = defaults

    def set_default_question_types(self, types: dict) -> None:
        """formBuilder.js#wiredDefaultQuestionTypes"""
        self.default_question_types = copy.deepcopy(types) if types else {}

    def set_image_options(self, content_documents: list) -> None:
        """formBuilderHelper.js#setImageOptions"""
        self._image_options = [{"label": "--None--", "value": ""}]
        for wrapper in content_documents or []:
            self._image_options.append(dict(wrapper, group=wrapper.get("imageGroup", UNDEFINED),
                                            value=wrapper.get("value", UNDEFINED)))

    def _hex_itr(self) -> str:
        """formBuilderHelper.js#getHexItr"""
        self._itr += 1
        return _base25(self._itr)

    def _hex_id(self, prefix: str = "") -> str:
        """formBuilderHelper.js#getHexId"""
        self._milliseconds += 1111
        return prefix + _base25(self.clock + self._milliseconds)

    @staticmethod
    def form_id_tag(developer_name) -> str:
        """formBuilderHelper.js#getFormIdTag"""
        if not _truthy(developer_name):
            return ""
        index = developer_name.find("_", 5)
        tag = _substring(developer_name, 0, index) if index >= 0 else ""
        return tag or _substring(developer_name, 0, 10)

    @staticmethod
    def _set_id_fields(obj: dict, custom_id: str, qualified_api_name: str) -> None:
        """formBuilderHelper.js#setIdFields"""
        if _truthy(obj.get("Id", UNDEFINED)):
            del obj["Id"]
        obj["DeveloperName"] = qualified_api_name
        obj["_Id"] = _substring(custom_id, 18)
        obj["QualifiedApiName"] = qualified_api_name
        obj["value"] = qualified_api_name

    def _set_id(self, obj: dict, prefix: str = "") -> None:
        """formBuilderHelper.js#setId"""
        custom_id = self._hex_id(prefix)
        name = custom_id + self._hex_itr()
        diff = 40 - len(name)
        if diff > 0:
            name = name + _substring(self.user_id, diff)
        self._set_id_fields(obj, custom_id, _substring(name, 0, 40))

    def _set_form_id(self, form: dict, developer_name: str) -> None:
        """formBuilderHelper.js#setFormId"""
        custom_id = self._hex_id(_substring(developer_name, 0, 4) + "_")
        name = custom_id + "_" + self._hex_id("") + self._hex_itr()
        name = name.replace("__", "_", 1)
        diff = 40 - len(name)
        if diff > 0:
            name = name + _substring(self.user_id, diff)
        self._set_id_fields(form, custom_id, _substring(name, 0, 40))

    def field_reference(self, field_name: str) -> dict:
        """formBuilderHelper.js#getFieldReference: the describe copy a section field stores as fieldName__r"""
        found = self._field_map.get(field_name)
        describe = _clone(found if found is not None else {"schemaLabel": "Id", "Label": "Id", "type": "Id",
                                                            "IsAccessible": True})
        _set(describe, "Label", describe.get("schemaLabel", UNDEFINED))
        describe["QualifiedApiName"] = field_name
        describe["DataType"] = _or(describe.get("type", UNDEFINED), "")
        return describe

    # ---- the pieces (formBuilderHelper.js) ----

    def _new_form_object(self, form_object: dict) -> dict:
        """formBuilderHelper.js#getNewForm"""
        table = self.table_builder
        object_ref = form_object["FlowToolKit__Object__r"]
        form = {
            "FlowToolKit__Delete__c": False,
            "FlowToolKit__Active__c": True,
            "FlowToolKit__Form_Object__c": form_object.get("Id", UNDEFINED),
            "FlowToolKit__Form_Object__r": {
                "Label": form_object.get("Label", UNDEFINED),
                "QualifiedApiName": form_object.get("QualifiedApiName", UNDEFINED),
                "Id": form_object.get("Id", UNDEFINED),
                "FlowToolKit__Object__r": {"Label": object_ref.get("Label", UNDEFINED),
                                           "QualifiedApiName": object_ref.get("QualifiedApiName", UNDEFINED)},
                "FlowToolKit__Object__c": form_object.get("FlowToolKit__Object__c", UNDEFINED),
            },
            "Label": "New Table" if table else "New Form",
            "FlowToolKit__Theme__c": "",
            "FlowToolKit__Theme__r": {},
            "FlowToolKit__sections__r": [],
            "FlowToolKit__widthLarge__c": "12",
            "FlowToolKit__widthMedium__c": "12",
            "FlowToolKit__widthSmall__c": "12",
            "FlowToolKit__Form_Managers__c": self.user_id,
            "FlowToolKit__type__c": "table" if table else "form",
        }
        self._set_form_id(form, object_ref["DeveloperName"])
        section = self._default_section(form)
        section["sectionVerticalPadding"] = "slds-container_fluid slds-p-horizontal_xx-small"
        if not table:
            section["isInputSection"] = True
        form["FlowToolKit__sections__r"] = [section]
        return form

    def _default_section(self, form: dict, table: bool | None = None) -> dict:
        """formBuilderHelper.js#getDefaultSection"""
        table = self.table_builder if table is None else table
        form_id = _or(form.get("Id", UNDEFINED), form.get("_Id", UNDEFINED))
        title = "New Table Columns" if table else "New Section"
        section = {
            "FlowToolKit__Form__c": form_id,
            "FlowToolKit__Form__r": {"Label": form.get("Label", UNDEFINED),
                                     "QualifiedApiName": form.get("QualifiedApiName", UNDEFINED)},
            "Label": title,
            "FlowToolKit__title__c": title,
            "FlowToolKit__Theme__c": "",
            "FlowToolKit__Theme__r": {},
            "FlowToolKit__Delete__c": False,
            "FlowToolKit__fields__r": [],
            "FlowToolKit__position__c": 1,
            "FlowToolKit__sectionType__c": "tableSection" if table else "inputSection",
            "FlowToolKit__displayType__c": "SHOW",
            "FlowToolKit__showHeader__c": True,
            "FlowToolKit__widthLarge__c": "12",
            "FlowToolKit__widthMedium__c": "12",
            "FlowToolKit__widthSmall__c": "12",
        }
        tag = self.form_id_tag(_or(form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED)))
        self._set_id(section, tag + "_FS")
        return section

    def _address_section(self, form: dict) -> dict:
        """formBuilderHelper.js#getNewAddressSection (always the form shape: it passes no table flag)"""
        section = self._default_section(form, table=False)
        object_name = form["FlowToolKit__Form_Object__r"]["FlowToolKit__Object__r"]["QualifiedApiName"]
        names = {part: _or(_get(self._address_defaults.get(part), "value"), "Id")
                 for part in ("street", "city", "state", "postal", "country")}
        address = "Id"
        if object_name in ("Contract", "Order", "Account"):
            address, names = "BillingAddress", {"street": "BillingStreet", "city": "BillingCity", "state": "BillingState",
                                                "postal": "BillingPostalCode", "country": "BillingCountry"}
        elif object_name == "Contact":
            address, names = "MailingAddress", {"street": "MailingStreet", "city": "MailingCity", "state": "MailingState",
                                                "postal": "MailingPostalCode", "country": "MailingCountry"}
        elif object_name in ("WorkOrder", "Lead"):
            address, names = "Address", {"street": "Street", "city": "City", "state": "State", "postal": "PostalCode",
                                         "country": "Country"}
        parts = [(address, "Address"), (names["street"], "Street"), (names["city"], "City"), (names["state"], "State"),
                 (names["postal"], "PostalCode"), (names["country"], "Country")]
        fields = []
        for position, (field_name, part) in enumerate(parts, start=1):
            field = self._new_field(object_name, field_name, position, section, form)
            field["FlowToolKit__addressFieldType__c"] = part
            fields.append(field)
        section["FlowToolKit__fields__r"] = fields
        return section

    def _new_rule(self, form: dict) -> dict:
        """formBuilderHelper.js#getNewConditionalRule"""
        form_object = form["FlowToolKit__Form_Object__r"]
        rule = {
            "FlowToolKit__Form__c": form.get("QualifiedApiName", UNDEFINED),
            "FlowToolKit__Form__r": {
                "QualifiedApiName": form.get("QualifiedApiName", UNDEFINED),
                "FlowToolKit__Form_Object__c": form_object.get("QualifiedApiName", UNDEFINED),
                "FlowToolKit__Form_Object__r": {
                    "QualifiedApiName": form_object.get("QualifiedApiName", UNDEFINED),
                    "FlowToolKit__Object__c": form_object.get("QualifiedApiName", UNDEFINED),
                    "FlowToolKit__Object__r": {
                        "QualifiedApiName": form_object["FlowToolKit__Object__r"].get("QualifiedApiName", UNDEFINED),
                        "Label": form_object["FlowToolKit__Object__r"].get("Label", UNDEFINED),
                    },
                },
            },
            "Label": "New Conditional Rule",
            "FlowToolKit__Delete__c": False,
            "FlowToolKit__conditionType__c": "AND",
            "FlowToolKit__displayType__c": "SHOW",
            "FlowToolKit__conditions__r": [],
        }
        tag = self.form_id_tag(_or(form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED)))
        self._set_id(rule, tag + "_FL")
        rule["FlowToolKit__conditions__r"].append(self._new_condition(rule, form))
        return rule

    def _new_condition(self, rule: dict, form: dict) -> dict:
        """formBuilderHelper.js#getNewCondition: the first field option, with its type's first operator"""
        first = self._field_options[0]
        total = len(rule["FlowToolKit__conditions__r"]) or 0
        tag = self.form_id_tag(_or(form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED)))
        object_ref = _path(rule, "FlowToolKit__Form__r", "FlowToolKit__Form_Object__r", "FlowToolKit__Object__r")
        if not _truthy(object_ref):
            object_ref = _path(form, "FlowToolKit__Form_Object__r", "FlowToolKit__Object__r")
        if not _truthy(object_ref):
            object_ref = {"QualifiedApiName": form.get("FlowToolKit__ObjectApiName__c", UNDEFINED),
                          "Label": form.get("FlowToolKit__ObjectApiName__c", UNDEFINED)}
        form_api_name = _or(_path(rule, "FlowToolKit__Form__r", "QualifiedApiName"), form.get("QualifiedApiName", UNDEFINED))
        condition = {
            "Label": "New Condition",
            "FlowToolKit__Delete__c": False,
            "FlowToolKit__Object__c": object_ref.get("QualifiedApiName", UNDEFINED),
            "FlowToolKit__Object__r": {"QualifiedApiName": object_ref.get("QualifiedApiName", UNDEFINED),
                                       "Label": object_ref.get("Label", UNDEFINED)},
            "FlowToolKit__Form__c": form_api_name,
            "FlowToolKit__Form__r": {"QualifiedApiName": form_api_name},
            "FlowToolKit__conditionalLogic__c": rule.get("QualifiedApiName", UNDEFINED),
            "FlowToolKit__conditionalLogic__r": {"Id": rule.get("Id", UNDEFINED), "Label": rule.get("Label", UNDEFINED),
                                                 "QualifiedApiName": rule.get("QualifiedApiName", UNDEFINED)},
            "FlowToolKit__fieldName__c": first.get("value", UNDEFINED),
            "FlowToolKit__fieldName__r": {"QualifiedApiName": first.get("value", UNDEFINED),
                                          "DataType": first["type"].lower()},
            "FlowToolKit__operation__c": operator_options(first["type"])[0]["value"],
            "FlowToolKit__value__c": None,
            "FlowToolKit__position__c": 999,
        }
        self._set_id(condition, tag + "_FC" + str(total))
        return condition

    def _new_field(self, object_name, field_name: str, position: int, section: dict, form: dict) -> dict:
        """formBuilderHelper.js#getNewField"""
        tag = self.form_id_tag(_or(form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED)))
        describe = self.field_reference(field_name)
        required = describe.get("required", UNDEFINED)
        if _truthy(required):
            required = describe.get("dataType", UNDEFINED) != "Boolean"
        field = {
            "FlowToolKit__conditionalLogic__c": "",
            "FlowToolKit__Form_Section__c": section.get("QualifiedApiName", UNDEFINED),
            "FlowToolKit__Form_Section__r": {"QualifiedApiName": section.get("QualifiedApiName", UNDEFINED)},
            "FlowToolKit__Delete__c": False,
            "FlowToolKit__Form__c": form.get("Id", UNDEFINED),
            "FlowToolKit__Form__r": {"Label": form.get("Label", UNDEFINED),
                                     "QualifiedApiName": form.get("QualifiedApiName", UNDEFINED),
                                     "Id": form.get("Id", UNDEFINED)},
            "Label": describe.get("schemaLabel", UNDEFINED),
            "FlowToolKit__Object__c": object_name,
            "FlowToolKit__Object__r": {"QualifiedApiName": object_name},
            "FlowToolKit__fieldName__c": _js_concat(object_name, ".", field_name),
            "FlowToolKit__fieldName__r": describe,
            "FlowToolKit__labelVariant__c": "standard",
            "FlowToolKit__position__c": position,
            "FlowToolKit__readOnly__c": False,
            "FlowToolKit__required__c": required,
            "FlowToolKit__widthLarge__c": "12",
            "FlowToolKit__widthMedium__c": "12",
            "FlowToolKit__widthSmall__c": "12",
            "FlowToolKit__displayType__c": "SHOW",
        }
        self._set_id(field, tag + "_FF" + str(position))
        return field

    def _set_default_question_type(self, field: dict, field_name: str) -> None:
        """formBuilder.js#setDefaultQuestionType"""
        if self.selected_object != FORM_SUBMISSION_OBJECT:
            return
        field["FlowToolKit__reportingQuestionType__c"] = _or((self.default_question_types or {}).get(field_name, UNDEFINED), None)

    # ---- display keys (flowFormBase.js) ----

    @staticmethod
    def _set_section_padding_margin(section: dict) -> None:
        """flowFormBase.js#setSectionPaddingMargin"""
        g = lambda key: section.get(key, UNDEFINED)  # noqa: E731
        section["richTextClass"] = ("slds-container_fluid" if _truthy(g("FlowToolKit__viewAsPlainText__c"))
                                    else "slds-container_fluid slds-p-horizontal_x-small")
        section["showRichText"] = (_truthy(g("FlowToolKit__richText__c"))
                                   or (_truthy(g("FlowToolKit__flowApiName__c")) and not _truthy(g("FlowToolKit__displayAsPrompt__c"))))
        margin = "slds-is-relative"
        margin += " " + _js_str(g("FlowToolKit__marginTop__c")) if _truthy(g("FlowToolKit__marginTop__c")) else " slds-m-top_none"
        margin += " " + _js_str(g("FlowToolKit__marginBottom__c")) if _truthy(g("FlowToolKit__marginBottom__c")) else " slds-m-bottom_none"
        no_left = g("FlowToolKit__paddingLeft__c") == "slds-p-left_none" or not _truthy(g("FlowToolKit__paddingLeft__c"))
        no_right = g("FlowToolKit__paddingRight__c") == "slds-p-right_none" or not _truthy(g("FlowToolKit__paddingRight__c"))
        if no_left and no_right and not _truthy(g("isFormComponentSection")):
            margin += " "
        else:
            margin += " " + _js_str(g("FlowToolKit__paddingLeft__c")) if _truthy(g("FlowToolKit__paddingLeft__c")) else " slds-p-left_none"
            margin += " " + _js_str(g("FlowToolKit__paddingRight__c")) if _truthy(g("FlowToolKit__paddingRight__c")) else " slds-p-right_none"
        section["sectionMarginClass"] = margin
        if _truthy(g("sectionWidthClass")):
            section["sectionClass"] = _js_str(g("sectionWidthClass")) + " " + margin
        else:
            section["sectionClass"] = margin
        horizontal = _or(g("FlowToolKit__horizontalPadding__c"), "slds-p-horizontal_none")
        vertical = "slds-container_fluid " + _js_str(horizontal)
        vertical += " " + _js_str(g("FlowToolKit__paddingTop__c")) if _truthy(g("FlowToolKit__paddingTop__c")) else " slds-p-top_none"
        vertical += " " + _js_str(g("FlowToolKit__paddingBottom__c")) if _truthy(g("FlowToolKit__paddingBottom__c")) else " slds-p-bottom_none"
        section["sectionVerticalPadding"] = vertical

    @staticmethod
    def _process_section_fields(section: dict, reset: bool = True) -> None:
        """flowFormBase.js#processSectionFields (the builder is not the preview selector)"""
        fields = section.get("FlowToolKit__fields__r", UNDEFINED)
        if not _truthy(fields):
            return
        _sort_by_position(fields)
        for index, field in enumerate(fields):
            if "FlowToolKit__Delete__c" not in field:
                field["FlowToolKit__Delete__c"] = False
            rule_ref = field.get("FlowToolKit__conditionalLogic__r", UNDEFINED)
            if _truthy(field.get("FlowToolKit__conditionalLogic__c", UNDEFINED)) and (
                    not _truthy(rule_ref) or _get(rule_ref, "FlowToolKit__Delete__c") is True):
                field["FlowToolKit__conditionalLogic__c"] = ""
            if _truthy(field.get("FlowToolKit__conditionalLogic__c", UNDEFINED)) and "hide" not in field:
                field["hide"] = True
            if (_truthy(field.get("_displayDisabled", UNDEFINED)) or _truthy(field.get("FlowToolKit__readOnly__c", UNDEFINED))
                    or _truthy(field.get("FlowToolKit__enableCustomLookup__c", UNDEFINED))):
                if _truthy(field.get("FlowToolKit__readOnly__c", UNDEFINED)) or _truthy(field.get("FlowToolKit__enableCustomLookup__c", UNDEFINED)):
                    field["_displayDisabled"] = True
                else:
                    field.pop("_displayDisabled", None)
            field_ref = field.get("FlowToolKit__fieldName__r", UNDEFINED)
            field_api = _get(field_ref, "QualifiedApiName")
            if (_path(field, "FlowToolKit__Object__r", "QualifiedApiName") == "Contact"
                    and _path(field, "FlowToolKit__Form__r", "FlowToolKit__Form_Object__r", "FlowToolKit__Object__r", "QualifiedApiName") == "Account"
                    and not (isinstance(field_api, str) and field_api.startswith("Person"))):
                field_ref["QualifiedApiName"] = "Person" + _js_str(field_ref.get("QualifiedApiName", UNDEFINED))
            if reset:
                _reset_position(field, index)
            if _truthy(field.get("FlowToolKit__isAccordionAction__c", UNDEFINED)):
                section["_action"] = dict(field)
                section["_hasAction"] = True
                field["hide"] = True

    @staticmethod
    def _sort_sections(sections: list, reset: bool = True) -> None:
        """flowFormBase.js#sortSections"""
        _sort_by_position(sections)
        if reset:
            for index, section in enumerate(sections):
                _reset_position(section, index)

    @staticmethod
    def _sort_conditional_logic(rules: list, reset: bool = True) -> None:
        """flowFormBase.js#sortConditionalLogic"""
        for rule in rules or []:
            if not _truthy(rule.get("FlowToolKit__Delete__c", UNDEFINED)):
                rule["FlowToolKit__Delete__c"] = False
            if not _truthy(rule.get("FlowToolKit__conditions__r", UNDEFINED)):
                rule["FlowToolKit__conditions__r"] = []
            conditions = rule["FlowToolKit__conditions__r"]
            _sort_by_position(conditions)
            for condition in conditions:
                if "FlowToolKit__Delete__c" not in condition:
                    condition["FlowToolKit__Delete__c"] = False
            if reset:
                for index, condition in enumerate(conditions):
                    _reset_position(condition, index)

    def _reset_dynamic_width(self, form: dict, width: str = "large", header_component: bool = False) -> dict:
        """flowFormBase.js#resetDynamicWidth"""
        display_type = form.get("FlowToolKit__type__c", UNDEFINED)
        sizes = {str(n) for n in range(1, 13)}

        def reset_width(obj):
            large = _or(obj.get("FlowToolKit__widthLarge__c", UNDEFINED), "12")
            medium = _or(obj.get("FlowToolKit__widthMedium__c", UNDEFINED), "12")
            small = _or(obj.get("FlowToolKit__widthSmall__c", UNDEFINED), "12")
            if width == "small":
                obj["small"], obj["large"], obj["medium"] = small, small, small
            elif width == "medium":
                obj["small"], obj["large"], obj["medium"] = small, medium, medium
            else:
                obj["large"], obj["medium"], obj["small"] = large, medium, small

        def width_classes(obj):
            classes: list = []

            def add(name):
                if name not in classes:
                    classes.append(name)
            large = _or(obj.get("FlowToolKit__widthLarge__c", UNDEFINED), "12")
            medium = _or(obj.get("FlowToolKit__widthMedium__c", UNDEFINED), "12")
            small = _or(obj.get("FlowToolKit__widthSmall__c", UNDEFINED), "12")

            def size_class(value, size):
                if value in sizes:
                    add(f"slds-{size}-size_{value}-of-12")
            if large == "shrink":
                add("flow-tool-kit-grow-none")
            elif width == "small":
                if small in sizes:
                    add(f"slds-size_{small}-of-12")
            elif width == "medium":
                if small in sizes:
                    add(f"slds-size_{small}-of-12")
                size_class(small, "small")
                size_class(medium, "medium")
                size_class(medium, "large")
            else:
                if small in sizes:
                    add(f"slds-size_{small}-of-12")
                size_class(small, "small")
                size_class(medium, "medium")
                size_class(large, "large")
            return " ".join(classes)

        reset_width(form)
        sections = form.get("FlowToolKit__sections__r", UNDEFINED)
        sections = sections if _truthy(sections) else []
        for section in sections:
            section_class = "slds-carousel__panel carousel-overlay" if display_type == "carousel" else width_classes(section)
            if header_component:
                section["sectionClass"] = "slds-size_1-of-1"
            elif _truthy(section.get("sectionMarginClass", UNDEFINED)):
                section["sectionClass"] = section_class + " " + _js_str(section["sectionMarginClass"])
            else:
                section["sectionClass"] = section_class
            section["sectionWidthClass"] = section_class
            fields = section.get("FlowToolKit__fields__r", UNDEFINED)
            section["validForReview"] = (section.get("FlowToolKit__sectionType__c", UNDEFINED) in ("inputSection", "likertSection")
                                         and isinstance(fields, list) and len(fields) > 0)
            fields = fields if _truthy(fields) else []
            for field in fields:
                field["fieldClass"] = "horizontal-input-field-padding slds-m-bottom_x-small ftk-field-row " + width_classes(field)
            section["FlowToolKit__fields__r"] = fields
        form["FlowToolKit__sections__r"] = sections
        return form

    def _reset_widths(self) -> None:
        """formBuilder.js#resetFormBuilderWidths"""
        self._reset_dynamic_width(self.form, self.demo_component_width)

    # ---- finding pieces ----

    def _sections(self) -> list:
        return self.form["FlowToolKit__sections__r"]

    def section(self, name: str) -> dict | None:
        return next((s for s in self._sections() if s.get("QualifiedApiName", UNDEFINED) == name), None)

    def field(self, section_name: str, field_name: str) -> dict | None:
        section = self.section(section_name) or {}
        return next((f for f in (section.get("FlowToolKit__fields__r") or []) if f.get("QualifiedApiName", UNDEFINED) == field_name), None)

    def rule(self, name: str) -> dict | None:
        return next((r for r in self.form["FlowToolKit__conditionalLogic__r"] if r.get("QualifiedApiName", UNDEFINED) == name), None)

    # ---- form actions (formBuilder.js) ----

    def load_form(self, form: dict) -> dict:
        """formBuilder.js#handleFormMetaDataResult: a saved form as the builder opens it (processFormResults)"""
        self.form = self._reset_dynamic_width(copy.deepcopy(form), self.demo_component_width)
        return self.form

    def new_form(self, object_option: dict | None = None) -> dict:
        """formBuilder.js#handleNewForm: getNewForm for the selected object's option, then the builder's widths"""
        if object_option is None:
            object_option = next((o for o in self.object_options if o.get("value", UNDEFINED) == self.selected_object), None)
        self.form = self._new_form_object(object_option)
        self._reset_widths()
        return self.form

    def clone_form(self, name: str | None = None) -> dict:
        """formBuilder.js#handleCloneForm, formBuilderHelper.js#cloneForm: the open form copied under a new name, every
        rule, condition, section and field named again from the new form tag. `name` is the plugin's purpose name for
        the copy (name_form); left out, the Form Builder's own setFormId names it."""
        form = _clone(self.form)
        if name:
            for key in ("DeveloperName", "QualifiedApiName", "value"):
                form[key] = name
            form.pop("Id", None)
        else:
            developer = _or(_path(form, "FlowToolKit__Form_Object__r", "FlowToolKit__Object__r", "DeveloperName"),
                            form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED), "Form")
            self._set_form_id(form, _substring(developer, 0, 4) + "_")
        tag = self.form_id_tag(_or(form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED)))
        form.pop("FlowToolKit__DemoRecord__c", None)
        logic_map = {}
        form_id = _or(form.get("Id", UNDEFINED), form.get("_Id", UNDEFINED))
        owner = {"Label": form.get("Label", UNDEFINED), "QualifiedApiName": form.get("QualifiedApiName", UNDEFINED)}
        for index, logic in enumerate(form.get("FlowToolKit__conditionalLogic__r") or []):
            old = logic.get("QualifiedApiName", UNDEFINED)
            self._set_id(logic, f"{tag}_FL{index}")
            logic_map[old] = logic["QualifiedApiName"]
            _set(logic, "FlowToolKit__Form__c", form_id)
            logic["FlowToolKit__Form__r"] = dict(owner)
            for number, condition in enumerate(logic.get("FlowToolKit__conditions__r") or []):
                self._set_id(condition, f"{tag}_FC{_js_str(_or(condition.get('FlowToolKit__position__c', UNDEFINED), 0))}{number}")
                _set(condition, "FlowToolKit__Form__c", form_id)
                condition["FlowToolKit__Form__r"] = dict(owner)
                _set(condition, "FlowToolKit__conditionalLogic__c", logic.get("_Id", UNDEFINED))
                condition["FlowToolKit__conditionalLogic__r"] = {"Id": logic.get("_Id", UNDEFINED), "Label": logic.get("Label", UNDEFINED),
                                                                 "QualifiedApiName": logic["QualifiedApiName"]}

        def relink(piece):
            ref = _get(piece.get("FlowToolKit__conditionalLogic__r", UNDEFINED), "QualifiedApiName")
            if _truthy(ref) and ref in logic_map:
                piece["FlowToolKit__conditionalLogic__r"] = {"QualifiedApiName": logic_map[ref]}
            else:
                piece.pop("FlowToolKit__conditionalLogic__r", None)
        for index, section in enumerate(form.get("FlowToolKit__sections__r") or []):
            self._set_id(section, f"{tag}_FS{_js_str(_or(section.get('FlowToolKit__position__c', UNDEFINED), 0))}{index}")
            section["hide"] = False
            _set(section, "FlowToolKit__Form__c", form_id)
            section["FlowToolKit__Form__r"] = dict(owner)
            relink(section)
            for number, field in enumerate(section.get("FlowToolKit__fields__r") or []):
                self._set_id(field, f"{tag}_FF{_js_str(_or(field.get('FlowToolKit__position__c', UNDEFINED), 0))}{number}")
                field["hide"] = False
                _set(field, "FlowToolKit__Form__c", form_id)
                field["FlowToolKit__Form__r"] = dict(owner)
                field["FlowToolKit__Form_Section__c"] = section["QualifiedApiName"]
                field["FlowToolKit__Form_Section__r"] = {"QualifiedApiName": section["QualifiedApiName"]}
                relink(field)
        form["Label"] = _substring("(Clone) " + _js_str(form.get("Label", UNDEFINED)), 0, 40)
        form["FlowToolKit__Description__c"] = ""
        self.form = form
        return form

    def name_form(self, name: str) -> None:
        """Not a Form Builder action: the plugin names a new component for its purpose (the Form Builder makes a name
        from the object). The form takes the name as setIdFields writes it, and the new form's default section is named
        again with the new form tag, as setId names every later piece, so every child starts with the form's tag."""
        form = self.form
        for key in ("DeveloperName", "QualifiedApiName", "value"):
            form[key] = name
        tag = self.form_id_tag(name)
        for section in form.get("FlowToolKit__sections__r") or []:
            self._set_id(section, tag + "_FS")
            _set(section, "FlowToolKit__Form__r", {"Label": form.get("Label", UNDEFINED), "QualifiedApiName": name})

    def add_section(self, section_type: str, after: str | None = None) -> dict | None:
        """formBuilder.js#handleNewSection: Insert New Section of a type, placed at the position of `after`

        Types: input, address, likert, formComponent, image, richText, accordion, carousel, flowScreen, lwcSection,
        divider, illustration, banner, recordCard, clone (a copy of `after`). Any other type is an input section.
        """
        form = self.form
        if not _truthy(form.get("FlowToolKit__sections__r", UNDEFINED)):
            form["FlowToolKit__sections__r"] = []
        sections = form["FlowToolKit__sections__r"]
        parent = next((s for s in sections if s.get("QualifiedApiName", UNDEFINED) == (UNDEFINED if after is None else after)), None)
        if parent is None and section_type == "clone":
            return None
        position = parent.get("FlowToolKit__position__c", UNDEFINED) if parent is not None else 0
        tag = self.form_id_tag(_or(form.get("DeveloperName", UNDEFINED), form.get("QualifiedApiName", UNDEFINED)))
        if section_type == "address":
            section = self._address_section(form)
        elif section_type == "clone":
            section = copy.deepcopy(parent)
            self._set_id(section, tag + "_FS")
            if _truthy(section.get("Id", UNDEFINED)):
                del section["Id"]
            section["_Id"] = section["QualifiedApiName"]
            section["hide"] = False
            number = 1
            for field in section.get("FlowToolKit__fields__r") or []:
                if field.get("FlowToolKit__Delete__c", UNDEFINED) is True:
                    continue
                self._set_id(field, tag + "_FF" + str(number))
                field["_Id"] = field["QualifiedApiName"]
                field["FlowToolKit__Form_Section__r"] = {"QualifiedApiName": section["QualifiedApiName"]}
                field["FlowToolKit__Form_Section__c"] = section["QualifiedApiName"]
                field["hide"] = False
                number += 1
        else:
            section = self._default_section(form, table=False)
        _set(section, "FlowToolKit__position__c", position)

        def titled(suffix):
            section["FlowToolKit__title__c"] = _substring(_js_str(section.get("FlowToolKit__title__c", UNDEFINED)) + suffix, 0, 255)

        if section_type == "clone":
            if section.get("FlowToolKit__sectionType__c", UNDEFINED) not in ("dividerSection", "illustrationSection"):
                titled(" (Clone)")
        elif section_type == "input":
            section["FlowToolKit__sectionType__c"] = "inputSection"
            section["isInputSection"] = True
            titled(" (Input)")
        elif section_type == "address":
            section["FlowToolKit__sectionType__c"] = "addressSection"
            section["isAddressSection"] = True
            section.pop("isInputSection", None)
            titled(" (Address)")
        elif section_type == "likert":
            section["FlowToolKit__sectionType__c"] = "likertSection"
            section["isLikertSection"] = True
            section.pop("isInputSection", None)
            section["FlowToolKit__Likert_Mode__c"] = "Picklist"
            titled(" (Likert)")
        elif section_type == "formComponent":
            section["FlowToolKit__showHeader__c"] = False
            section["FlowToolKit__sectionType__c"] = "formComponent"
            section["isFormComponentSection"] = True
            section["FlowToolKit__hideHeaders__c"] = False
            titled(" (Component)")
        elif section_type == "image":
            section["FlowToolKit__sectionType__c"] = "imageSection"
            section["isImageSection"] = True
            titled(" (Image)")
            section["FlowToolKit__paddingLeft__c"] = "slds-p-left_xx-small"
            section["FlowToolKit__paddingRight__c"] = "slds-p-right_xx-small"
            section["FlowToolKit__marginTop__c"] = "slds-m-top_x-small"
            section["FlowToolKit__marginBottom__c"] = "slds-m-bottom_x-small"
        elif section_type == "richText":
            section["FlowToolKit__sectionType__c"] = "richTextSection"
            section["isRichTextSection"] = True
            titled(" (Rich Text)")
        elif section_type == "accordion":
            section["FlowToolKit__sectionType__c"] = "accordionSection"
            titled(" (Accordion)")
        elif section_type == "carousel":
            section["FlowToolKit__sectionType__c"] = "carouselSection"
            titled(" (Carousel)")
        elif section_type == "flowScreen":
            section["FlowToolKit__flowApiName__c"] = self._new_flow_section_definition()
            section["isFlowSection"] = True
            section["FlowToolKit__sectionType__c"] = "flowScreen"
            titled(" (Flow)")
        elif section_type == "lwcSection":
            section["FlowToolKit__sectionType__c"] = "lwcSection"
            section["isLwcSection"] = True
            titled(" (LWC)")
        elif section_type == "divider":
            section["isDividerSection"] = True
            section["FlowToolKit__sectionType__c"] = "dividerSection"
            section["FlowToolKit__title__c"] = "Divider"
            section["FlowToolKit__showHeader__c"] = False
            section["FlowToolKit__paddingTop__c"] = "slds-p-top_xxx-small"
            section["FlowToolKit__marginTop__c"] = "slds-m-top_small"
            section["FlowToolKit__marginBottom__c"] = "slds-m-bottom_xx-small"
        elif section_type == "illustration":
            section["isDividerSection"] = True
            section["isIllustrationSection"] = True
            section["FlowToolKit__sectionType__c"] = "illustrationSection"
            section["FlowToolKit__Illustration_Type__c"] = "Base"
            section["FlowToolKit__Illustration_Size__c"] = "small"
            section["FlowToolKit__title__c"] = ""
            section["FlowToolKit__showHeader__c"] = False
            section["FlowToolKit__marginTop__c"] = "slds-m-top_small"
            section["FlowToolKit__marginBottom__c"] = "slds-m-bottom_small"
        elif section_type == "banner":
            section["FlowToolKit__sectionType__c"] = "bannerSection"
            section["isBannerSection"] = True
            section["FlowToolKit__Banner__c"] = _stringify(SAMPLE_BANNER)
            titled(" (Banner)")
            section["FlowToolKit__showHeader__c"] = False
        elif section_type == "recordCard":
            section["FlowToolKit__sectionType__c"] = "recordCardSection"
            section["isRecordCardSection"] = True
            section["FlowToolKit__Record_Card__c"] = _stringify(self._sample_card())
            titled(" (Record Card)")
            section["FlowToolKit__showHeader__c"] = False
        else:
            section["FlowToolKit__sectionType__c"] = "inputSection"
            section["isInputSection"] = True
        self._set_section_padding_margin(section)
        section["Label"] = _substring(_js_str(section.get("FlowToolKit__title__c", UNDEFINED)), 0, 40)
        sections.append(section)
        self._sort_sections(sections, True)
        self._reset_widths()
        return section

    def _new_flow_section_definition(self) -> str:
        """formBuilder.js#newFlowSectionDefinitionValue"""
        if self.flow_definitions:
            first = self.flow_definitions[0]
            prepend = f"{first['NamespacePrefix']}__" if _truthy(first.get("NamespacePrefix", UNDEFINED)) else ""
            return f"{prepend}{_js_str(first.get('ApiName', UNDEFINED))}"
        return ""

    def _sample_card(self) -> dict:
        """recordCardConfig.js#sampleCard(undefined, {rows: false, imageOptions}): mediaTop, which a photo leads"""
        sample = dict(SAMPLE_CARD_MEDIA_TOP)
        sample.pop("items", None)
        for name in CARD_COLLECTION_KEYS:
            if _truthy(sample.get(name, UNDEFINED)):
                sample[name] = _stringify(sample[name])
        backgrounds = [o.get("value") for o in self._image_options if PACKAGED_BACKGROUND.search(str(_or(o.get("value", UNDEFINED), "")))]
        background = ""
        if backgrounds:
            import random as _random
            draw = (self.random or _random.random)()
            background = backgrounds[min(len(backgrounds) - 1, int(draw * len(backgrounds)))]
        if background:
            sample["imageAsset"] = background
        sample["cardType"] = "mediaTop"
        return sample

    def set_section_fields(self, section_name: str, ordered_fields: list) -> None:
        """formBuilder.js#handleSectionFieldsChange: the section's fields, in this order, by field API name

        A field the section has is kept (a deleted one comes back); a new one is made with getNewField at
        orderedFields.length + its index + 1, then every listed field is numbered the same way; a field left out is
        marked deleted. The Form Builder's own add, remove and reorder all arrive here.
        """
        object_name = self.selected_object
        ordered = list(ordered_fields or [])
        listed = set(ordered)
        section = self.section(section_name) or {}
        fields = section.get("FlowToolKit__fields__r", UNDEFINED)
        fields = fields if _truthy(fields) else []
        for field in fields:
            if field.get("FlowToolKit__Delete__c", UNDEFINED) is not True and field["FlowToolKit__fieldName__r"].get("QualifiedApiName", UNDEFINED) not in listed:
                field["FlowToolKit__Delete__c"] = True
        number = len(ordered) or 0
        for field_name in ordered:
            number += 1
            found = next((f for f in fields if f.get("FlowToolKit__Delete__c", UNDEFINED) is not True
                          and f["FlowToolKit__fieldName__r"].get("QualifiedApiName", UNDEFINED) == field_name), None)
            if found is None:
                found = next((f for f in fields if f["FlowToolKit__fieldName__r"].get("QualifiedApiName", UNDEFINED) == field_name), None)
            if found is None:
                found = self._new_field(object_name, field_name, number, section, self.form)
                self._set_default_question_type(found, field_name)
                if section.get("FlowToolKit__sectionType__c", UNDEFINED) == "likertSection":
                    template = next((f for f in fields if f.get("FlowToolKit__Delete__c", UNDEFINED) is not True), None)
                    if template is not None:
                        for key in ("FlowToolKit__picklistOptionOverrides__c", "FlowToolKit__picklistOptionLabels__c",
                                    "FlowToolKit__picklistOptionScores__c", "FlowToolKit__picklistOptionSettings__c"):
                            _set(found, key, template.get(key, UNDEFINED))
                fields.append(found)
            if found.get("FlowToolKit__position__c", UNDEFINED) != number:
                found["FlowToolKit__position__c"] = number
            if found.get("FlowToolKit__Delete__c", UNDEFINED) is not False:
                found["FlowToolKit__Delete__c"] = False
        if not _truthy(section.get("FlowToolKit__fields__r", UNDEFINED)):
            section["FlowToolKit__fields__r"] = fields
        self._process_section_fields(section)
        self._reset_widths()

    def add_fields(self, section_name: str, field_names: list) -> None:
        """Add fields at the end of a section: its live fields in order, then these (handleSectionFieldsChange)"""
        self.set_section_fields(section_name, ordered_field_names(self.section(section_name)) + list(field_names))

    def move_field(self, section_name: str, field_name: str, move: int) -> None:
        """formBuilderSectionTree.js#handleFieldMove: move a field by its record name, -1 up or 1 down"""
        section = self.section(section_name)
        api_name = _get(_get(self.field(section_name, field_name) or {}, "FlowToolKit__fieldName__r"), "QualifiedApiName")
        ordered = move_field_name(ordered_field_names(section), api_name, move)
        if ordered is not None:
            self.set_section_fields(section_name, ordered)

    def remove_field(self, section_name: str, field_name: str) -> None:
        """formBuilderSectionTree.js#handleFieldRemove: remove a field by its record name"""
        section = self.section(section_name)
        api_name = _get(_get(self.field(section_name, field_name) or {}, "FlowToolKit__fieldName__r"), "QualifiedApiName")
        self.set_section_fields(section_name, [name for name in ordered_field_names(section) if name != api_name])

    def move_section(self, section_name: str, move: int) -> None:
        """formBuilderSectionTree.js#handleSectionMove, then formBuilder.js#handleSectionMove"""
        section = self.section(section_name)
        if section is None:
            return
        move = _js_number(move)
        pos = section.get("FlowToolKit__position__c", UNDEFINED)
        new_pos = 1 if (move + pos) < 1 else move + pos
        for item in [s for s in self._sections() if s.get("QualifiedApiName", UNDEFINED) == section_name
                     or s.get("FlowToolKit__position__c", UNDEFINED) == new_pos]:
            if item.get("FlowToolKit__position__c", UNDEFINED) == new_pos:
                item["FlowToolKit__position__c"] = pos
            elif item.get("QualifiedApiName", UNDEFINED) == section_name:
                item["FlowToolKit__position__c"] = new_pos
        self._sort_sections(self._sections(), True)
        # a tabset or carousel form is set to 'form' and back after 10 ms: the same type in the end

    def set_section_parameter(self, section_name: str, field_name: str, value) -> None:
        """formBuilder.js#applySectionParameter (every section editor change arrives here)"""
        section = self.section(section_name)
        if section is not None:
            _set(section, field_name, value)
            self._set_section_padding_margin(section)
            if "width" in field_name:
                self._reset_widths()

    def set_section_frame(self, section_name: str, frame: str) -> None:
        """formBuilderSection.js#handleFrameChange: the Section Frame, and the header style a frame cannot show"""
        self._apply_frame(section_name, frame)

    def toggle_visual_picker(self, section_name: str) -> None:
        """formBuilderSection.js#handleVisualPickerToggle"""
        theme = _or((self.section(section_name) or {}).get(SECTION_THEME, UNDEFINED), DEFAULT_FRAME)
        self._apply_frame(section_name, DEFAULT_FRAME if theme == VISUAL_PICKER else VISUAL_PICKER)

    def _apply_frame(self, section_name: str, section_class: str) -> None:
        """formBuilderSection.js#applyFrame"""
        current = _or((self.section(section_name) or {}).get(HEADER_STYLE, UNDEFINED), DEFAULT_HEADER_STYLE)
        self.set_section_parameter(section_name, SECTION_THEME, section_class)
        following = header_style_after_frame_change(section_class, current)
        if following != current:
            self.set_section_parameter(section_name, HEADER_STYLE, following)

    def set_field_parameter(self, section_name: str, field_name: str, parameter: str, value) -> None:
        """formBuilder.js#applyFieldParameter (field_name is the section field's record name, QualifiedApiName)"""
        section = self.section(section_name)
        field = next((f for f in (section.get("FlowToolKit__fields__r") or []) if f.get("QualifiedApiName", UNDEFINED) == field_name), None)
        if field is not None:
            _set(field, parameter, value)
        if field is not None and section.get("FlowToolKit__sectionType__c", UNDEFINED) == "likertSection" and parameter in LIKERT_SHARED_FIELDS:
            for item in section.get("FlowToolKit__fields__r") or []:
                _set(item, parameter, value)
        if parameter in ("FlowToolKit__readOnly__c", "FlowToolKit__enableCustomLookup__c"):
            if "FlowToolKit__readOnly__c" not in field:
                field["FlowToolKit__readOnly__c"] = False
            if "FlowToolKit__enableCustomLookup__c" not in field:
                field["FlowToolKit__enableCustomLookup__c"] = False
            if field["FlowToolKit__readOnly__c"] is True or field["FlowToolKit__enableCustomLookup__c"] is True:
                field["_displayDisabled"] = True
            elif _truthy(field.get("_displayDisabled", UNDEFINED)):
                del field["_displayDisabled"]
        if self.table_builder:
            return
        if "width" in parameter:
            self._reset_widths()

    def edit_field(self, section_name: str, field_name: str, parameter: str, value) -> None:
        """formBuilderSectionField.js#handleFieldParameterChange: an editor input, where a blank value is null"""
        self.set_field_parameter(section_name, field_name, parameter, value if _truthy(value) else None)

    def toggle_field(self, section_name: str, field_name: str, parameter: str, checked) -> None:
        """formBuilderSectionField.js#handleToggleChange: a toggle sends its checked state as it is"""
        self.set_field_parameter(section_name, field_name, parameter, checked)

    def swap_field(self, section_name: str, field_name: str, new_field: str, settings_to_reset: list | None = None) -> None:
        """formBuilder.js#handleFieldSwap, formBuilderFieldSwap.js#applyFieldSwap: Change Field, in place"""
        section = self.section(section_name) or {}
        fields = section.get("FlowToolKit__fields__r") or []
        field = next((f for f in fields if f.get("QualifiedApiName", UNDEFINED) == field_name), None)
        taken = any(f is not field and f.get("FlowToolKit__Delete__c", UNDEFINED) is not True
                    and _get(f.get("FlowToolKit__fieldName__r", UNDEFINED), "QualifiedApiName") == new_field for f in fields)
        if field is None or taken:
            return
        object_name = self.selected_object
        reference = self.field_reference(new_field)
        _set(field, "Label", reference.get("Label", UNDEFINED))
        field["FlowToolKit__Object__c"] = object_name
        field["FlowToolKit__Object__r"] = {"QualifiedApiName": object_name}
        field["FlowToolKit__fieldName__c"] = f"{_js_str(object_name)}.{new_field}"
        field["FlowToolKit__fieldName__r"] = reference
        if _truthy(reference.get("required", UNDEFINED)) and reference["DataType"].lower() != "boolean":
            field["FlowToolKit__required__c"] = True
        for setting in settings_to_reset or []:
            field[setting] = None
            if setting in SWAP_REFERENCE_SETTINGS:
                field[re.sub(r"__c$", "__r", setting)] = None
        if _truthy(field.get(FORMVALIDITY, UNDEFINED)):
            del field[FORMVALIDITY]
        self._set_default_question_type(field, new_field)
        self._process_section_fields(section)
        self._reset_widths()

    def assign_field_rule(self, section_name: str, field_name: str, rule_name) -> None:
        """formBuilder.js#handleFieldLogicChange: a field's Conditional Rule ('' or an unknown name clears it)"""
        section = self.section(section_name)
        field = next((f for f in (section.get("FlowToolKit__fields__r") or []) if f.get("QualifiedApiName", UNDEFINED) == field_name), None)
        self._set_conditional_logic(field, rule_name)

    def assign_section_rule(self, section_name: str, rule_name) -> None:
        """formBuilder.js#handleSectionLogicChange"""
        self._set_conditional_logic(self.section(section_name), rule_name)

    def _set_conditional_logic(self, obj: dict, name) -> None:
        """formBuilder.js#setConditionalLogic: the rule itself is put on the piece, as the builder holds it"""
        logic = next((r for r in self.form["FlowToolKit__conditionalLogic__r"]
                      if r.get("QualifiedApiName", UNDEFINED) == name or r.get("Id", UNDEFINED) == name), None)
        if logic is None:
            obj["FlowToolKit__conditionalLogic__c"] = None
            for key in ("FlowToolKit__conditionalLogic__r", "hide", "required", "readOnly"):
                obj.pop(key, None)
        else:
            obj["FlowToolKit__conditionalLogic__c"] = _or(logic.get("Id", UNDEFINED), logic.get("QualifiedApiName", UNDEFINED))
            obj["FlowToolKit__conditionalLogic__r"] = logic

    # ---- rules and conditions ----

    def conditions(self) -> list:
        """formBuilder.js#conditions: what the Conditions tab reads; it sorts each rule's conditions and numbers them"""
        if not _truthy(self.form.get("FlowToolKit__conditionalLogic__r", UNDEFINED)):
            self.form["FlowToolKit__conditionalLogic__r"] = []
        self._sort_conditional_logic(self.form["FlowToolKit__conditionalLogic__r"])
        return self.form["FlowToolKit__conditionalLogic__r"]

    def add_rule(self) -> dict:
        """formBuilder.js#handleNewConditionRule: a rule with one condition (the first field option, its first operator)"""
        rule = self._new_rule(self.form)
        self.form["FlowToolKit__conditionalLogic__r"].append(rule)
        return rule

    def add_condition(self, rule_name: str) -> dict:
        """formBuilder.js#handleNewCondition"""
        rule = self.rule(rule_name)
        condition = self._new_condition(rule, self.form)
        if not _truthy(rule.get("FlowToolKit__conditions__r", UNDEFINED)):
            rule["FlowToolKit__conditions__r"] = []
        rule["FlowToolKit__conditions__r"].append(condition)
        return condition

    def set_rule_parameter(self, rule_name: str, parameter: str, value) -> None:
        """formBuilder.js#handleConditionalRuleParameterChange: a blank value removes the key"""
        rule = self.rule(rule_name)
        if rule is None:
            return
        if _truthy(value):
            rule[parameter] = value
        elif _truthy(rule.get(parameter, UNDEFINED)):
            del rule[parameter]

    def set_rule_condition_type(self, rule_name: str, value: str) -> None:
        """formBuilderConditionalLogic.js: the rule editor opens (its renderedCallback checks the custom logic), then
        handleConditionTypeChange; CUSTOM first writes the default logic AND(<positions>)"""
        rule = self.rule(rule_name)
        self._check_custom_logic(rule, _get(rule, CUSTOM_LOGIC))
        if value == "CUSTOM":
            positions = ",".join(_js_str(c.get("FlowToolKit__position__c", UNDEFINED)) for c in rule["FlowToolKit__conditions__r"])
            self.set_rule_parameter(rule_name, CUSTOM_LOGIC, f"AND({positions})")
        self.set_rule_parameter(rule_name, CONDITION_TYPE, value)
        self._check_custom_logic(rule, _get(rule, CUSTOM_LOGIC))

    def set_rule_custom_logic(self, rule_name: str, logic: str) -> None:
        """formBuilderConditionalLogic.js#handleCustomLogicChange"""
        rule = self.rule(rule_name)
        self._check_custom_logic(rule, logic)

    def _check_custom_logic(self, rule: dict, logic) -> None:
        """formBuilderConditionalLogic.js#convertCustomLogic"""
        name = rule.get("QualifiedApiName", UNDEFINED)
        if rule.get(CONDITION_TYPE, UNDEFINED) != "CUSTOM":
            self.set_rule_parameter(name, CUSTOM_LOGIC, None)
            if _truthy(rule.get(FORMVALIDITY, UNDEFINED)):
                del rule[FORMVALIDITY]
            return
        logic = "" if logic is UNDEFINED or logic is None else logic
        positions = {c.get("FlowToolKit__position__c", UNDEFINED) for c in (rule.get("FlowToolKit__conditions__r") or [])
                     if c.get("FlowToolKit__Delete__c", UNDEFINED) is not True}
        label = _js_str(rule.get("Label", UNDEFINED))
        error = custom_logic_error(logic, positions)
        if error is None:
            self.set_rule_parameter(name, CUSTOM_LOGIC, logic.replace(" ", "").upper())
            if _truthy(rule.get(FORMVALIDITY, UNDEFINED)):
                self.set_rule_parameter(name, FORMVALIDITY, None)
            return
        self.set_rule_parameter(name, FORMVALIDITY, f"Custom Logic Error: ({label}) {error}")

    def set_condition_field(self, rule_name: str, condition_name: str, field_value: str) -> None:
        """formBuilderConditionalLogicCondition.js#handleFieldNameChange, then formBuilder.js#handleConditionFieldNameChange:
        the condition's field (a field option's value, or a User.* / Record.IsNew / Device.DeviceSize choice); its value is
        cleared and its operator reset"""
        condition = self._condition(rule_name, condition_name)
        if condition is None:
            return
        validation = USER_VALIDATIONS.get(field_value)
        if validation is not None:
            reference = {"QualifiedApiName": "Id", "DataType": "Id", "Label": "Id"}
            operation = "TRUE" if field_value in ("User.IsGuest", "User.CustomPermission", "Record.IsNew") else "=="
            condition["FlowToolKit__UserValidation__c"] = validation
            stored_name = "Id"
        else:
            option = next(o for o in self._field_options if o.get("value", UNDEFINED) == field_value)
            reference = {"QualifiedApiName": option["value"], "DataType": option["type"].lower(), "Label": option["value"]}
            operation = operator_options(reference["DataType"])[0]["value"]
            condition.pop("FlowToolKit__UserValidation__c", None)
            stored_name = option["value"]
        condition["FlowToolKit__fieldName__r"] = reference
        condition["FlowToolKit__fieldName__c"] = stored_name
        condition["FlowToolKit__value__c"] = None
        condition["FlowToolKit__operation__c"] = operation or None

    def set_condition_operator(self, rule_name: str, condition_name: str, value) -> None:
        """formBuilder.js#handleConditionOperatorChange"""
        condition = self._condition(rule_name, condition_name)
        if condition is not None:
            condition["FlowToolKit__operation__c"] = value

    def set_condition_value(self, rule_name: str, condition_name: str, value) -> None:
        """formBuilder.js#handleConditionValueChange"""
        condition = self._condition(rule_name, condition_name)
        if condition is not None:
            condition["FlowToolKit__value__c"] = value

    def _condition(self, rule_name: str, condition_name: str) -> dict | None:
        """formBuilder.js#retrieveConditionFromLogic"""
        rule = self.rule(rule_name) or {}
        return next((c for c in rule.get("FlowToolKit__conditions__r") or [] if c.get("QualifiedApiName", UNDEFINED) == condition_name), None)

    # ---- the form's own settings (formBuilder.js) ----

    def set_form_label(self, value) -> None:
        """formBuilder.js#applyPendingFormLabel: the Form Component Name"""
        self.form["Label"] = _substring(_js_str(_or(value, "Unnamed Form")), 0, 40)

    def set_form_description(self, value) -> None:
        """formBuilder.js#applyPendingFormDescription"""
        self.form["FlowToolKit__Description__c"] = _substring(_js_str(_or(value, "")), 0, 255)

    def set_filing(self, folder, tags) -> None:
        """formBuilder.js#handleFilingChange: the component's folder and tags"""
        self.form["FlowToolKit__Folder__c"] = folder
        self.form["FlowToolKit__Tags__c"] = tags

    def set_category_tag(self, value) -> None:
        """formBuilder.js#handleCategoryTagChange"""
        self.form["FlowToolKit__CategoryTag__c"] = value

    # ---- the field editor's display types (formBuilderSectionField.js) ----

    def field_display_options(self, section_name: str, field_name: str, object_info: dict) -> dict:
        """What the field editor offers a field: its dataType, which display-type lists show, and each list"""
        return field_display_options(self.field(section_name, field_name), object_info)

    # ---- out ----

    def to_json(self) -> dict:
        """The form as the save receives it (JSON.parse(JSON.stringify(form)))"""
        return _clone(self.form)


# ---- functions shared by the builder and its editors --------------------------------------------------------------

def _js_str(value) -> str:
    """String concatenation of a value, as JavaScript writes it."""
    if value is UNDEFINED:
        return "undefined"
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _js_concat(*parts) -> str:
    return "".join(_js_str(part) for part in parts)


def operator_options(data_type: str) -> list:
    """formBuilderHelper.js#getOperatorOptions: the condition operators for a data type, the first being the default"""
    def op(label, value, field=False, text=False, disable=False, user=False, includes=False):
        out = {"label": label, "value": value}
        if user:
            out["showUserInput"] = True
        out["showFieldInput"] = field
        if includes:
            out["showTextInput"] = False
            out["showIncludesPicklist"] = True
        else:
            out["showTextInput"] = text
        out["disableInput"] = disable
        return out
    user_equals = op("Equals to", "==", user=True)
    user_not_equals = op("Not Equals to", "!=", user=True)
    assigned, not_assigned = op("Assigned", "TRUE", user=True), op("Not Assigned", "FALSE", user=True)
    equals, not_equals = op("Equals to", "==", field=True), op("Not Equals to", "!=", field=True)
    changed = op("IsChanged()", "CHANGED", disable=True)
    greater, less = op("Greater Than", ">", field=True), op("Less Than", "<", field=True)
    greater_equal = op("Greater Than or Equal to", ">=", field=True)
    less_equal = op("Less Than or Equal to", "<=", field=True)
    blank, not_blank = op("Is Blank", "BLANK", disable=True), op("Is Not Blank", "NOTBLANK", disable=True)
    contains = op("Contains", "CONTAINS", text=True)
    not_contains = op("Does not Contain", "DOESNOTCONTAIN", text=True)
    includes = op("Includes", "INCLUDES", includes=True)
    is_true, is_false = op("Is True", "TRUE", disable=True), op("Is False", "FALSE", disable=True)
    true, false = op("True", "TRUE", disable=True), op("False", "FALSE", disable=True)
    kind = data_type.upper()
    if kind in ("LANGUAGELOCALEKEY", "PROFILE", "DEVICESIZE", "ROLE"):
        return [user_equals, user_not_equals]
    if kind in ("PICKLIST", "REFERENCE"):
        return [blank, not_blank, equals, not_equals, changed]
    if kind == "TEXTAREA":
        return [blank, not_blank, changed]
    if kind in ("STRING", "PHONE", "EMAIL", "URL"):
        return [blank, not_blank, equals, not_equals, contains, not_contains, changed]
    if kind == "MULTIPICKLIST":
        return [blank, not_blank, equals, not_equals, contains, not_contains, includes, changed]
    if kind in ("CURRENCY", "DOUBLE", "INTEGER", "PERCENT", "TIME", "DATE", "DATETIME"):
        return [blank, not_blank, equals, not_equals, greater, less, greater_equal, less_equal, changed]
    if kind == "CUSTOMPERMISSION":
        return [assigned, not_assigned]
    if kind in ("ISGUEST", "ISNEW"):
        return [true, false]
    if kind == "BOOLEAN":
        return [is_true, is_false]
    return [blank, not_blank]


def header_style_after_frame_change(section_class: str, current_header_style) -> str:
    """sectionFrameOptions.js#headerStyleAfterFrameChange"""
    current = _or(current_header_style, DEFAULT_HEADER_STYLE)
    if current not in HEADER_STYLE_FRAMES:
        return current
    frames = HEADER_STYLE_FRAMES[current]
    return current if frames is None or section_class in frames else DEFAULT_HEADER_STYLE


def ordered_field_names(section) -> list:
    """formBuilderHelper.js#getOrderedFieldNames: the live fields' API names, by position"""
    live = [f for f in ((section or {}).get("FlowToolKit__fields__r") or []) if f.get("FlowToolKit__Delete__c", UNDEFINED) is not True]
    live = sorted(live, key=lambda f: _or(f.get("FlowToolKit__position__c", UNDEFINED), 0))
    return [_get(f.get("FlowToolKit__fieldName__r", UNDEFINED), "QualifiedApiName") for f in live]


def move_field_name(ordered: list, api_name, move):
    """formBuilderHelper.js#moveFieldName: a new order with the field moved by move, or None"""
    reordered = list(ordered)
    start = reordered.index(api_name) if api_name in reordered else -1
    to = start + _js_number(move)
    if start < 0 or to < 0 or to >= len(reordered):
        return None
    item = reordered.pop(start)
    reordered.insert(int(to), item)
    return reordered


def custom_logic_error(logic: str, positions: set):
    """formBuilderConditionalLogic.js#convertCustomLogic's check: None when valid, else the editor's message"""
    text = logic.replace(" ", "")
    if text and text[-1] not in "\n\r  ":
        text = text[:-1] + "]}"
    text = re.sub(r"and\(", '{"AND":[', text, flags=re.I)
    text = re.sub(r"not\(", '{"NOT":[', text, flags=re.I)
    text = re.sub(r"or\(", '{"OR":[', text, flags=re.I)
    text = text.replace("))", "]}]}").replace(")", "]}")

    def no_constants(name):
        raise ValueError(name)
    try:
        parsed = json.loads(text, parse_constant=no_constants)
    except (ValueError, RecursionError):
        return "Invalid Format"
    found: list = []

    def check(obj):
        """validateProperties: a `break` leaves only this level, so an outer level goes on and the last message wins"""
        items = obj.items() if isinstance(obj, dict) else enumerate(obj) if isinstance(obj, list) else []
        for key, value in items:
            if value is None:
                continue  # typeof null is 'object': nothing inside to check
            if isinstance(value, bool):
                found.append(f"{key}: {_js_str(value)} is invalid")
                return
            if isinstance(value, (int, float)) and float(value).is_integer():
                if int(value) in positions:
                    continue
                found.append(f"({_js_str(value)}) is not a valid condition")
                return
            if isinstance(value, list):
                if value:
                    check(value)
                else:
                    found.append(f"{key}() is empty")
                    return
            elif isinstance(value, dict):
                check(value)
            else:
                found.append(f"{key}: {_js_str(value)} is invalid")
                return
    check(parsed)
    return found[-1] if found else None


def field_display_options(field: dict, object_info: dict) -> dict:
    """formBuilderSectionField.js: dataType, the show* getters and the *DisplayOptions getters for one field"""
    api_name = _get(field.get("FlowToolKit__fieldName__r", UNDEFINED), "QualifiedApiName")
    info = _get(_get(object_info, "fields"), api_name) if isinstance(api_name, str) else UNDEFINED
    info = info if isinstance(info, dict) else {}
    data_type = str(_or(info.get("dataType", UNDEFINED), "")).lower() if _truthy(info.get("dataType", UNDEFINED)) else ""
    html = info.get("htmlFormatted", UNDEFINED) if _truthy(info.get("htmlFormatted", UNDEFINED)) else False
    calculated = info.get("calculated", UNDEFINED) is True
    name = (api_name if isinstance(api_name, str) else "").lower()
    selector = None
    if info.get("updateable", UNDEFINED) is not False and not (data_type == "string" and (_or(info.get("length", UNDEFINED), 0)) < 40) and name:
        selector = next((entry for entry in SELECTOR_OVERRIDES if any(p in name for p in entry["patterns"])), None)
    is_record_type = api_name == "RecordTypeId"
    length = info.get("length", UNDEFINED)
    show = {
        "picklist": data_type in ("picklist", "multipicklist") or is_record_type,
        "boolean": data_type == "boolean" and not calculated,
        "string": data_type == "string" and "formqualifiedapiname" not in name and not calculated,
        "number": data_type in NUMBER_DATA_TYPES and not calculated,
        "longText": (data_type == "textarea" and not _truthy(html) and isinstance(length, (int, float)) and length > 255
                     and api_name != "Description" and "nullable_fields__c" not in name),
        "richText": data_type == "textarea" and _truthy(html),
        "reference": data_type == "reference" and not is_record_type,
    }
    if data_type == "picklist" or is_record_type:
        picklist = [
            {"label": "Default", "value": "standard", "description": "Display as a standard dropdown picklist"},
        ] + ([{"label": "Advanced Picklist", "value": "searchablecombobox",
               "description": "A searchable list with optional icons and groups: the person types to filter it. Best for long lists such as countries."}]
             if data_type == "picklist" else []) + [
            {"label": "Radio Picklist", "value": "radio", "description": "Display as radio options"},
            {"label": "Radio Buttons", "value": "radiobuttons", "description": "Display as grouped button options"},
            {"label": "Radio Buttons (Separated)", "value": "separatedbuttons", "description": "Display as individual buttons with a gap between each, wrapping onto further rows"},
            {"label": "Icon Buttons", "value": "iconbuttons", "description": "Display as icon buttons"},
            {"label": "Path", "value": "pathbuttons", "description": "Display as a linear path"},
            {"label": "Survey Buttons", "value": "surveybuttons", "description": "Display as vertical full-width option cards"},
            {"label": "Visual Picker", "value": "visualpicker", "description": "Display as selectable cards showing an icon or image per option"},
        ] + (
            [{"label": selector["label"], "value": selector["value"], "description": selector["description"]}] if selector else [])
    elif data_type == "multipicklist":
        picklist = [
            {"label": "Default", "value": "standard"},
            {"label": "Multiselect Checkbox", "value": "multiselectcheckbox"},
            {"label": "Multiselect Checkbox (w/ Select All)", "value": "selectallmultiselectcheckbox"},
            {"label": "Multiselect Badge(s)", "value": "multiselectbadge"},
            {"label": "Radio Buttons (Separated)", "value": "separatedbuttons", "description": "Display as individual buttons with a gap between each, wrapping onto further rows"},
            {"label": "Combobox", "value": "combobox"},
            {"label": "Visual Picker", "value": "visualpicker", "description": "Display as selectable cards showing an icon or image per option"},
        ]
    else:
        picklist = []
    string = [
        {"label": "Default", "value": "standard", "description": "Display as a standard single-line text input"},
        {"label": "Text Area", "value": "textarea", "description": "Display as a multi-line text area with configurable minimum and maximum height"},
    ] + ([{"label": selector["label"], "value": selector["value"], "description": selector["description"]}] if selector else [])
    reference = [
        {"label": "Default", "value": "standard", "description": "Display as a standard Lookup Field"},
        {"label": "Form Component", "value": "component", "description": "Replace lookup field with inline parent component when Id is assigned"},
    ]
    targets = info.get("referenceToInfos", UNDEFINED)
    target = _get(targets[0], "apiName") if isinstance(targets, list) and targets else UNDEFINED
    if target == "FlowToolKit__Form_Template__c":
        reference.append({"label": "Start New Form", "value": "startNewForm", "description": "Replace the lookup with a new form, using this record as the source so its configured template, theme and prefill apply"})
    if target == FORM_SUBMISSION_OBJECT:
        reference.append({"label": "View/Edit Form Submission", "value": "viewEditSubmission", "description": "Replace the lookup with the selected submission, opened for viewing or editing"})
    if len(targets if isinstance(targets, list) else []) == 1:
        reference.append({"label": "Record Picker", "value": "recordpicker", "description": "Search with filters, extra display fields and extra search fields"})
    return {
        "dataType": data_type,
        "show": show,
        "options": {
            "picklist": picklist,
            "boolean": [
                {"label": "Default", "value": "default", "description": "Display as a Toggle Button"},
                {"label": "Checkbox", "value": "checkbox", "description": "Display as a Standard Checkbox"},
                {"label": "Picklist", "value": "picklist", "description": "Display as a Picklist"},
                {"label": "Radio", "value": "radio", "description": "Display as a Radio Picklist"},
                {"label": "Radio Buttons", "value": "radiobuttons", "description": "Display as a Radio Picklist"},
                {"label": "Attestation", "value": "attestation", "description": "Card-wrapped checkbox with rich text that turns success-green when enabled"},
            ],
            "string": string,
            "number": [
                {"label": "Default", "value": "standard", "description": "Display as a standard number input"},
                {"label": "Stepper", "value": "stepper", "description": "Minus and plus buttons flank the formatted input"},
                {"label": "Slider", "value": "slider", "description": "Draggable range with a formatted readout; uses the field's Min/Max (0 to 100 when unset)"},
                {"label": "Preset Amounts", "value": "presetamounts", "description": "Quick-pick amount chips defined below, with an optional custom-value input"},
            ],
            "longText": [
                {"label": "Default", "value": "default", "description": "Display as a standard Long Text input"},
                {"label": "File Upload", "value": "fileUpload", "description": "Display as a file upload interface"},
            ],
            "richText": [
                {"label": "Default", "value": "standard", "description": "Display as a standard Rich Text input"},
                {"label": "Signature Pad", "value": "signaturePad", "description": "Display as a Signature Pad"},
                {"label": "Image Upload", "value": "imageUpload", "description": "Display as a Image Upload Component"},
            ],
            "reference": reference,
        },
    }


# ---- the package's truth cases --------------------------------------------------------------------------------------

def run_case(case: dict) -> dict:
    """Run one of the package's truth cases (scripts/builder-cases/cases/<id>.json) and return what it expects:
    {"form": ...} or {"displayOptions": ...}. The steps name the Form Builder handler each one mirrors."""
    inputs = case["inputs"]
    builder = FormBuilder(user_id=inputs["userId"], object_api_name=inputs.get("objectApiName"), clock=inputs["clock"],
                          object_options=inputs.get("objectOptions"), flow_definitions=inputs.get("flowDefinitions"),
                          table_builder=inputs.get("tableBuilder", False))
    if inputs.get("defaultQuestionTypes"):
        builder.set_default_question_types(inputs["defaultQuestionTypes"])
    if inputs.get("fieldOptions"):
        builder.set_field_options(inputs["fieldOptions"])
    if inputs.get("form"):
        builder.load_form(inputs["form"])
    result = None
    for step in case["steps"]:
        result = _run_step(builder, step, inputs, result)
        if step.get("tab") == "conditions":
            builder.conditions()
    if result is not None:
        return {"displayOptions": _clone(result)}
    return {"form": builder.to_json()}


def _run_step(builder: FormBuilder, step: dict, inputs: dict, result):
    call = step["call"]
    detail = step.get("detail") or {}
    if call == "formBuilder.handleNewForm":
        builder.new_form()
    elif call == "formBuilder.handleNewSection":
        builder.add_section(detail.get("type"), detail.get("QualifiedApiName"))
    elif call == "formBuilder.handleSectionFieldsChange":
        builder.set_section_fields(detail.get("QualifiedApiName"), detail.get("orderedFields") or [])
    elif call == "formBuilder.handleNewConditionRule":
        builder.add_rule()
    elif call == "formBuilder.handleNewCondition":
        builder.add_condition(detail["QualifiedApiName"])
    elif call == "formBuilder.handleConditionalRuleParameterChange":
        builder.set_rule_parameter(detail["QualifiedApiName"], detail["fieldName"], detail.get("value"))
    elif call == "formBuilder.handleFieldLogicChange":
        builder.assign_field_rule(detail["sectionQualifiedDeveloperName"], detail["QualifiedApiName"], detail.get("value"))
    elif call == "formBuilder.handleFieldSwap":
        builder.swap_field(detail["sectionQualifiedDeveloperName"], detail["QualifiedApiName"], detail["fieldName"],
                           detail.get("settingsToReset") or [])
    elif call == "formBuilder.handleFieldParameterChange":
        builder.set_field_parameter(detail["sectionQualifiedDeveloperName"], detail["QualifiedApiName"], detail["fieldName"],
                                    detail.get("value"))
    elif call == "formBuilder.handleSectionParameterChange":
        builder.set_section_parameter(detail["QualifiedApiName"], detail["fieldName"], detail.get("value"))
    elif call == "formBuilderSectionField.handleFieldParameterChange":
        builder.edit_field(step["section"], step["field"], step["fieldName"], step.get("value"))
    elif call == "formBuilderSectionField.handleToggleChange":
        builder.toggle_field(step["section"], step["field"], step["fieldName"], step.get("checked", UNDEFINED))
    elif call == "formBuilderSectionField.displayOptions":
        return {name: builder.field_display_options(step["section"], name, inputs.get("objectInfo")) for name in step["fields"]}
    elif call == "formBuilderSection.handleFrameChange":
        builder.set_section_frame(step["section"], step.get("value"))
    elif call == "formBuilderSection.handleVisualPickerToggle":
        builder.toggle_visual_picker(step["section"])
    elif call == "formBuilderSection.dispatchSectionParameterChange":
        builder.set_section_parameter(step["section"], step["fieldName"], step.get("value"))
    elif call == "formBuilderConditionalLogic.handleConditionTypeChange":
        builder.set_rule_condition_type(step["rule"], step.get("value"))
    elif call == "formBuilderSectionTree.handleFieldMove":
        data = step["dataset"]
        builder.move_field(data["section"], data["name"], data["move"])
    elif call == "formBuilderSectionTree.handleFieldRemove":
        data = step["dataset"]
        builder.remove_field(data["section"], data["name"])
    elif call == "formBuilderSectionTree.handleSectionMove":
        data = step["dataset"]
        builder.move_section(data["name"], data["move"])
    else:
        raise ValueError(f"no Python action mirrors {call}")
    return result
