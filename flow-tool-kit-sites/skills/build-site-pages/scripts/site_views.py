"""Experience Builder page JSON for both site types, used by design_to_site.py.

Aura nodes (componentName, componentAttributes, regions) are built first; lwr_section converts one to the LWR shape
(definition, attributes, children). The LWR component names were confirmed by deploys to an LWR site.
Python 3 standard library only.
"""
import json
import uuid

import siteprops  # shared/lib, put on the path by design_to_site.py

# Aura standard component -> LWR definition. Only attributes seen in real LWR bundles are carried; Search and Language Selector keep their Builder defaults
STANDARD = {
    "forceCommunity:richTextInline": ("community_builder:richTextEditor", lambda a: {"imageInfos": "", "richTextValue": a.get("richTextValue", "")}),
    # An LWR site stores its HTML Editor with an empty imageInfos beside the markup, so it is written the same way
    "forceCommunity:htmlBlock": ("community_builder:htmlEditor", lambda a: {"imageInfos": "", "richTextValue": a.get("richTextValue", "")}),
    "forceCommunity:searchBox": ("dxp_search:searchInput", lambda a: {}),
    "forceCommunity:languagePicker": ("dxp_base:languageSelector", lambda a: {}),
}
# dxp_layout:tabs as Builder drops it (attributes from a Builder-saved LWR bundle); tabsetConfig is added per tabset
TABS_DEFAULTS = {
    "activeTabBorderHighlightWeight": "2px", "activeTabTextEmphasis": "{\"bold\":true}",
    "activeTabTextStyle": "{\"textStyle\":\"paragraph1\",\"headingTag\":\"p\"}", "borderColor": "", "borderRadius": "0px",
    "borderWeight": "0px", "enableOverflowMenu": False, "imageFit": "cover", "imagePosition": "center center",
    "overflowIconColor": "rgb(116,116,116)", "overflowIconStyle": "down-arrow", "overflowMenuLabel": "More", "tabAlignment": "left",
    "tabBorderColor": "", "tabBorderRadius": "0px", "tabBorderWeight": "0px", "tabHoverBorderHighlightWeight": "1px",
    "tabLayout": "horizontal", "tabPadding": "12px", "tabTextStyle": "{\"textStyle\":\"paragraph1\",\"headingTag\":\"p\"}", "width": "100%"}
# Aura's Tab Layout, as Builder saves it (tabsetConfig only, regions named by tabKey). forceCommunity:tabset is the retired
# Tabs component Builder flags as deprecated: it is never written, only still read when converting an older page to LWR
AURA_TABS, RETIRED_AURA_TABS = "forceCommunity:tabLayout", "forceCommunity:tabset"
# Content inside a tab is inset so it does not touch the tab edges. Neither dxp_layout:tabs nor the Aura Tab Layout has a
# content padding setting, so each component pads itself through its own saved settings, on Aura and LWR alike (Q64):
# the keys its property editor writes into its properties JSON string (pad_tab_item). Only on LWR, a component with no
# padding setting of its own (Form Template, Form Header, rich text, HTML Editor, search) gets Builder's Style panel
# padding instead (dxpStyle.padding, keys and units as a Builder-saved LWR bundle stores them); an Aura view has no
# per-component style, so there such a component keeps its own spacing
TAB_CONTENT_PADDING = {"bottom": "0.5rem", "left": "0.75rem", "right": "0.75rem", "top": "0.5rem"}
# Form (Dynamic Repeater), Form (Dynamic Component) and Form (Dynamic Flow): SLDS sizes, the editors' default none.
# The last two take them only when they draw as a component (displayType unset or "component"), not as a button or modal
SELF_PADDING_COMPONENTS = ("formDynamicRepeater", "lightningRecordFormDynamicDisplay", "customFlowDynamicDisplay")
TAB_ITEM_PADDING = {"horizontalPadding": "small", "verticalPadding": "x-small"}
# Form (Design Block) already pads itself (small, 40px, on most block types) except a Record Card (sectionType recordCard,
# shell record-card), which defaults to none because it fills its column: xxx-small is 8px top and bottom, xx-small
# 16px left and right (the scale has no 12px step; without a side inset the card touches the tab edges on Aura)
RECORD_CARD_TAB_PADDING = {"paddingTop": "xxx-small", "paddingBottom": "xxx-small",
                           "paddingLeft": "xx-small", "paddingRight": "xx-small"}
# The Aura CustomFlow component (Aura only) holds its padding as a full SLDS class in its own attribute
AURA_FLOW_TAB_PADDING = "slds-p-horizontal_small"
# Section settings only LWR has: carried on the Aura node as a private hint, written by lwr_section, dropped on Aura
LWR_SECTION_HINTS = ("sectionVerticalAlign", "maxContentWidth", "sectionColumnGutterWidth")
SEARCH_DEFAULTS = {"enableAutocomplete": True, "maxNumberOfResults": 6, "showContinueAction": False, "showTopics": False,
                   "crossObjectTypeaheadApiNames": [{"isPublic": True, "name": "KnowledgeArticleVersion"}]}


def id_maker(namespace):
    """Stable ids: the same names always give the same id, so a rerun with the same inputs writes the same files."""
    space = uuid.uuid5(uuid.NAMESPACE_URL, namespace)
    return lambda *parts: str(uuid.uuid5(space, "/".join(str(part) for part in parts)))


AURA_RECORD, LWR_RECORD = "{!recordId}", "{!Route.recordId}"
# Experience Builder expands {!...} even inside a String property, so a binding kept for the component to resolve is stored
# with its braces JSON-escaped, the way the repeater's property editor writes it (formDynamicRepeaterModel serializeConfig)
ESCAPED_RECORD = "\\u007b!recordId\\u007d"


def keep_binding(name, attributes):
    """A repeater's filter value {!recordId} is resolved by the component itself; a design block's text is left as written"""
    if name == "FlowToolKit:siteDesignBlock" or not isinstance(attributes.get("properties"), str):
        return attributes
    return {**attributes, "properties": attributes["properties"].replace(AURA_RECORD, ESCAPED_RECORD)}


def aura_component(name, attributes, component_id, regions=None):
    attributes = keep_binding(name, attributes)
    node = {"componentAttributes": attributes, "componentName": name, "id": component_id, "renderPriority": "NEUTRAL", "renditionMap": {}, "type": "component"}
    if regions is not None:
        node["regions"] = regions
    return node


def aura_section(section_id, attributes, columns, make_id):
    """columns: [(width, [aura nodes])]. Region names are the column number, as Builder writes them."""
    config_columns, regions = [], []
    for index, (width, components) in enumerate(columns, start=1):
        column_id = make_id(section_id, "column", index)
        config_columns.append({"UUID": column_id, "columnKey": str(index), "columnName": f"Column {index}", "columnWidth": str(width), "seedComponents": []})
        regions.append({"components": components, "id": column_id, "regionLabel": f"Column {index}", "regionName": str(index), "renditionMap": {}, "type": "region"})
    merged = dict(siteprops.AURA_SECTION_DEFAULTS, **{key: value for key, value in attributes.items() if key in siteprops.AURA_SECTION_DEFAULTS})
    merged["sectionConfig"] = {"UUID": section_id, "columns": config_columns}
    node = aura_component("forceCommunity:section", merged, section_id, regions)
    node["_lwr"] = {key: value for key, value in attributes.items() if key in LWR_SECTION_HINTS}
    return node


def pad_tab_item(node):
    """One Aura component node placed in a tab, padded through its own settings. Returns (node, pads_itself): a copy when a
    key was added, the node as it was otherwise. A key the design already set is never changed. pads_itself is False for a
    component with no padding setting (or one drawn as a button or modal), which LWR pads with dxpStyle instead."""
    attributes = node.get("componentAttributes") or {}
    name = (node.get("componentName") or "").split(":")[-1]
    if name == "CustomFlow":
        if attributes.get("horizontalPadding"):
            return node, True
        return dict(node, componentAttributes=dict(attributes, horizontalPadding=AURA_FLOW_TAB_PADDING)), True
    if name not in SELF_PADDING_COMPONENTS and name != "siteDesignBlock":
        return node, False
    try:
        properties = json.loads(attributes.get("properties") or "{}")
    except (TypeError, ValueError):
        return node, False
    if not isinstance(properties, dict):
        return node, False
    if name == "siteDesignBlock":
        wanted = RECORD_CARD_TAB_PADDING if properties.get("sectionType") == "recordCard" else {}
    elif name != "formDynamicRepeater" and properties.get("displayType") not in (None, "", "component"):
        return node, False
    else:
        wanted = TAB_ITEM_PADDING
    missing = {key: value for key, value in wanted.items() if not properties.get(key)}
    if not missing:
        return node, True
    properties.update(missing)
    return dict(node, componentAttributes=keep_binding(node["componentName"], dict(attributes, properties=json.dumps(properties, ensure_ascii=False)))), True


def aura_tab_layout(tabset_id, tabs, active, make_id):
    """An Aura Tab Layout (forceCommunity:tabLayout). tabs: [(tabName, tabKey, [aura nodes])]; each node is padded by pad_tab_item"""
    config, regions = [], []
    for name, key, components in tabs:
        tab_id = make_id(tabset_id, "tab", key)
        components = [pad_tab_item(component)[0] for component in components]
        config.append({"UUID": tab_id, "allowGuestUser": True, "locked": False, "seedComponents": [], "tabKey": key, "tabName": name})
        regions.append({"components": components, "id": tab_id, "regionLabel": name, "regionName": key, "renditionMap": {}, "type": "region"})
    return aura_component(AURA_TABS, {"tabsetConfig": {"UUID": tabset_id, "activeTab": active or (tabs[0][1] if tabs else None), "useOverflowMenu": False, "tabs": config}}, tabset_id, regions)


def lwr_component(node, make_id, route_record=False):
    """route_record: the page is an object's record page, so a component bound to the page record reads {!Route.recordId}
    (LWR's binding) instead of Aura's {!recordId}."""
    name = node["componentName"]
    source = node.get("componentAttributes") or {}
    if name in (AURA_TABS, RETIRED_AURA_TABS):
        return lwr_tabs(node, make_id, route_record)
    if name in STANDARD:
        name, convert = STANDARD[name]
        attributes = convert(source)
    else:
        attributes = dict(source)
    if route_record and attributes.get("recordId") == AURA_RECORD:
        attributes["recordId"] = LWR_RECORD
    attributes["dxpStyle"] = {}
    return {"attributes": attributes, "definition": name, "id": make_id(node.get("id")), "type": "component"}


def lwr_tabs(node, make_id, route_record=False):
    config = node["componentAttributes"]["tabsetConfig"]
    regions = {region.get("regionName"): region for region in node.get("regions") or []}
    tabs, children = [], []
    for tab in config["tabs"]:
        tab_id = make_id(tab["UUID"])
        tabs.append({"UUID": tab_id, "tabName": tab["tabName"], "tabKey": tab["tabKey"], "locked": False, "allowGuestUser": True})
        region = regions.get(tab["tabKey"]) or {}
        inside = []
        # A retired Tabs from an older page has not been through aura_tab_layout, so each item is padded here too; a
        # component padded by its own keys gets no Style panel padding, so it is never padded twice
        for item in region.get("components") or []:
            item, pads_itself = pad_tab_item(item)
            component = lwr_component(item, make_id, route_record)
            if not pads_itself and not component["attributes"].get("dxpStyle"):
                component["attributes"]["dxpStyle"] = {"padding": dict(TAB_CONTENT_PADDING)}
            inside.append(component)
        children.append({"children": inside,
                         "id": tab_id, "name": tab["tabKey"], "title": tab["tabKey"], "type": "region"})
    attributes = dict(TABS_DEFAULTS, dxpStyle={}, tabsetConfig=json.dumps(
        {"UUID": make_id(config["UUID"]), "activeTab": config.get("activeTab"), "useOverflowMenu": None, "tabs": tabs}))
    return {"attributes": attributes, "children": children, "definition": "dxp_layout:tabs", "id": make_id(node.get("id")), "type": "component"}


def lwr_section(node, make_id, route_record=False):
    """An Aura forceCommunity:section as community_layout:section: same column widths, each component converted. Aura's background, height and width settings do not exist on LWR."""
    config = node["componentAttributes"]["sectionConfig"]
    regions = {region.get("regionName"): region for region in node.get("regions") or []}
    hints = node.get("_lwr") or {}
    lwr_columns, children = [], []
    for position, column in enumerate(config["columns"], 1):
        key = f"col{position}"
        lwr_columns.append({"UUID": make_id(column["UUID"]), "columnName": f"Column {position}", "columnKey": key, "columnWidth": column["columnWidth"], "seedComponents": None})
        region = regions.get(column["columnKey"]) or {}
        children.append({"children": [lwr_component(item, make_id, route_record) for item in region.get("components") or []],
                         "id": make_id(column["UUID"], "region"), "name": key, "title": f"Column {position}", "type": "region"})
    return {
        "attributes": {
            "backgroundImageConfig": "", "backgroundImageOverlay": "rgba(0,0,0,0)", "componentSpacerSize": "",
            "dxpStyle": {}, "layoutDirectionDesktop": "row", "layoutDirectionMobile": "column",
            "layoutDirectionTablet": "column", "maxContentWidth": hints.get("maxContentWidth", ""), "sectionColumnGutterWidth": hints.get("sectionColumnGutterWidth", ""),
            "sectionConfig": json.dumps({"UUID": make_id(config["UUID"]), "columns": lwr_columns}),
            "sectionMinHeight": "", "sectionVerticalAlign": hints.get("sectionVerticalAlign", "flex-start")},
        "children": children, "definition": "community_layout:section", "id": make_id(node.get("id")), "type": "component"}


def strip_private(node):
    """Drops the _lwr hints before an Aura node is written."""
    if isinstance(node, dict):
        return {key: strip_private(value) for key, value in node.items() if key != "_lwr"}
    if isinstance(node, list):
        return [strip_private(item) for item in node]
    return node
