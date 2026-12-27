"""An Aura page as an Experience Builder page template (a FlexiPage), so the page ships without the site's bundle (issue 834).

An Aura site deploys only as its whole ExperienceBundle, over every page, the theme and the branding. A page template is one
file: it deploys on its own, and the person makes the page from it in Experience Builder. The shape is the package's own site
templates' (Form Template Site Detail, Form Submission Site Detail): a component's regions become one facet-indirection region
of flexipage:tab items, each naming the region that holds its components.

    xml(view, name, label, description, record_object, make_id)

Python 3 standard library only.
"""
import json
from xml.sax.saxutils import escape

DESCRIPTION_LIMIT = 255
QUOTE = {'"': "&quot;"}


def text(value):
    if isinstance(value, bool):
        value = str(value).lower()
    elif isinstance(value, (dict, list)):
        value = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return escape(str(value), QUOTE)


class Writer:
    def __init__(self, name, make_id):
        self.name, self.make_id, self.regions, self.count = name, make_id, [], 0

    def instance(self, component, properties):
        self.count += 1
        lines = ["        <itemInstances>", "            <componentInstance>"]
        for key, value in sorted(properties.items()):
            lines += ["                <componentInstanceProperties>", f"                    <name>{escape(key)}</name>"]
            lines += [] if value in ("", None) else [f"                    <value>{text(value)}</value>"]
            lines.append("                </componentInstanceProperties>")
        return "\n".join([*lines, f"                <componentName>{component}</componentName>",
                          f"                <identifier>{component.split(':')[-1]}_{self.count}</identifier>", "            </componentInstance>", "        </itemInstances>"])

    def component(self, node, path):
        name, properties = node["componentName"], dict(node.get("componentAttributes") or {})
        if node.get("regions"):
            tabs = []
            for index, region in enumerate(node["regions"]):
                body = self.make_id("template", path, index)
                self.region(body, "Facet", region.get("components"), f"{path}/{index}")
                tabs.append(self.instance("flexipage:tab", {"body": body, "title": region["regionName"]}))
            properties["regions"] = "facet-indirection-" + self.make_id("template", path)
            self.regions.append((properties["regions"], "Facet", tabs))
        return self.instance(name, properties)

    def region(self, name, kind, components, path):
        self.regions.append((name, kind, [self.component(node, f"{path}/{n}") for n, node in enumerate(components or [])]))


def xml(view, name, label, description, record_object, make_id):
    """The FlexiPage of an Aura view: a record page of record_object, else a custom page"""
    writer = Writer(name, make_id)
    for region in view["regions"]:
        writer.region(region["regionName"], "Region", region.get("components"), region["regionName"])
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">', f"    <description>{escape(description[:DESCRIPTION_LIMIT])}</description>"]
    for region, kind, items in writer.regions:
        out += ["    <flexiPageRegions>", "        <appendable>enabled</appendable>", *items, f"        <name>{region}</name>", "        <prependable>enabled</prependable>",
                "        <replaceable>enabled</replaceable>", f"        <type>{kind}</type>", "    </flexiPageRegions>"]
    out.append(f"    <masterLabel>{escape(label)}</masterLabel>")
    if record_object:
        out.append(f"    <sobjectType>{escape(record_object)}</sobjectType>")
    return "\n".join([*out, "    <template>", f"        <name>{view['componentName']}</name>", "    </template>", f"    <type>{'CommRecordPage' if record_object else 'CommAppPage'}</type>", "</FlexiPage>", ""])
