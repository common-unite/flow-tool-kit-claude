"""Parse a rendered FormAssembly form into a structure model.

The public form URL is the form-side spec: page and section tree with layout
hints, input types, validation, dependent picklists, images, and - the reason
this input matters most - the complete conditional-visibility ruleset, which
wForms emits declaratively as ``data-condition`` attributes.

Stdlib ``html.parser`` with an element stack; no third-party HTML library.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field
from html.parser import HTMLParser

from . import conditions
from ... import fieldformat

# Elements that can carry form data.
_INPUT_TAGS = {"input", "select", "textarea"}

# HTML void elements never appear on the open-element stack.
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

# Inline scripts shorter than this are FormAssembly's own bootstrap wiring
# rather than client customization worth reporting as residue.
_MIN_CUSTOM_SCRIPT_LENGTH = 200

# Section wrappers carry a "section" class; the remaining classes are layout
# variants (group, column, inline) that the rebuild should preserve.
_SECTION_LAYOUTS = {"group", "column", "inline"}

# Validation hints ride along as CSS classes, e.g. "validate-integer".
_VALIDATION_CLASS_RE = re.compile(r"\bvalidate-([\w-]+)\b")

# Scripts served from FormAssembly's own libraries are infrastructure, not
# client customization - anything else is residue a human must rebuild.
_VENDOR_SCRIPT_HOSTS = ("tfaforms.com", "authorize.net", "google", "gstatic")

# Input types that never become staging fields - the gateway owns them.
_PAYMENT_FIELD_HINTS = (
    "card number",
    "name on card",
    "security code",
    "cvv",
    "expiration",
)


# A custom validation's regular expression rides in the class too, after validate-custom ("validate-custom /^\d{5}$/ required");
# it may hold spaces, so it is read from the whole attribute, never from the split class names.
_CUSTOM_FORMAT_RE = re.compile(r"\bvalidate-custom\s+(/.*?/[a-z]*)(?=\s+(?:readonly|calc-[\w-]+|validate-[\w-]+|required)\b|\s*$)", re.S)
# What one choice counts as in the form's calculations, on its own input ("calc-level calcval-12.00")
_CHOICE_VALUE_RE = re.compile(r"\bcalcval-(\S+)")
# A section, question or block FormAssembly hides from everyone filling in the form
_HIDDEN_CLASS = "wf-acl-hidden"
_FORMULA_CLASS_RE = re.compile(r"formula=(.*?)(?=\s+(?:readonly|calc-[\w-]+|validate-[\w-]+|required)\b|\s*$)")


@dataclass
class FormSection:
    """A section, section group, or other container in the form tree."""

    element_id: str
    tag: str
    layout: list[str] = dataclass_field(default_factory=list)
    parent_id: str | None = None
    condition: str | None = None
    condition_tree: dict | None = None
    repeat: bool = False
    repeat_label: str | None = None
    # A single question that repeats on its own ("Add another transcript"): FormAssembly
    # marks the question's oneField wrapper, not a section, with ``repeat``.
    repeats_field: str | None = None
    # The words the respondent sees as the section's title: its own <legend>. None for a layout group, which has none.
    label: str | None = None
    # A page of a multi-page form: the "pageSection" inside each wfPage.
    page: bool = False
    # Hidden from everyone filling in the form, by its own class or the section it sits in.
    hidden: bool = False


@dataclass
class FormInput:
    """One input, select, or textarea on the form."""

    element_id: str
    tag: str
    input_type: str | None = None
    required: bool = False
    validation: list[str] = dataclass_field(default_factory=list)
    default_value: str | None = None
    section_id: str | None = None
    condition: str | None = None
    condition_tree: dict | None = None
    filter_control: str | None = None
    filter_dependent: str | None = None
    css_classes: list[str] = dataclass_field(default_factory=list)
    calculation: str | None = None
    variable: str | None = None
    format: dict | None = None  # fieldformat's {pattern, message, source}: the field's custom validation
    read_only: bool = False  # shown with a value nobody types over (issue 656)
    hidden: bool = False
    choice_value: str | None = None  # an option's own value in the calculations ("12.00")


@dataclass
class ConditionalRule:
    """One ``data-condition`` and the element it governs.

    Conditions attach at three levels - whole section, choice-group wrapper, and
    individual input - and the level must be preserved. Collapsing a section
    rule onto its children changes behavior when the section is later edited.
    """

    element_id: str
    tag: str
    governs: str
    expression: str
    tree: dict | None
    css_classes: list[str] = dataclass_field(default_factory=list)


@dataclass
class FormModel:
    """Everything the rendered form yields."""

    sections: dict[str, FormSection] = dataclass_field(default_factory=dict)
    inputs: dict[str, FormInput] = dataclass_field(default_factory=dict)
    conditions: list[ConditionalRule] = dataclass_field(default_factory=list)
    images: list[str] = dataclass_field(default_factory=list)
    custom_scripts: list[str] = dataclass_field(default_factory=list)
    findings: list[str] = dataclass_field(default_factory=list)
    # Each htmlSection text block a person sees, in page order: {"id", "section", "text"}, and "links" when it has any,
    # each {"text", "url", "at"}: "at" is where its words start in the text, for two links with the same words (issue 670)
    text_blocks: list[dict] = dataclass_field(default_factory=list)
    # {field or option id: [{"text", "url", "at"}]}: the links inside a question's own words (issue 656)
    label_links: dict[str, list[dict]] = dataclass_field(default_factory=dict)
    # The words of a code block beside the form (a payment seal's link): seen, and no part of a question or a section
    outside_text: list[str] = dataclass_field(default_factory=list)
    # The page offers FormAssembly's save and resume ("Save my progress and resume later"): the rebuilt form keeps it.
    save_and_resume: bool = False
    # Each matrix (a table of statements, one radio row each, under one row of answer columns), in page order:
    # {"id", "section", "columns": [the column headings], "rows": [each row's field id]} (issue 562)
    matrices: list[dict] = dataclass_field(default_factory=list)

    def conditional_rules(self) -> list[ConditionalRule]:
        """Every parsed condition, whatever element carried it."""
        return self.conditions

    def dependent_picklists(self) -> list[dict]:
        """Controlling/dependent picklist pairs declared on the form."""
        pairs = []
        for entry in self.inputs.values():
            if entry.filter_control or entry.filter_dependent:
                pairs.append(
                    {
                        "element_id": entry.element_id,
                        "controlled_by": entry.filter_control,
                        "controls": entry.filter_dependent,
                    }
                )
        return pairs

    def payment_inputs(self) -> list[str]:
        """Inputs that look like card collection - excluded from staging."""
        return [
            entry.element_id
            for entry in self.inputs.values()
            if entry.input_type == "password"
            or any(hint in " ".join(entry.css_classes).lower() for hint in _PAYMENT_FIELD_HINTS)
        ]


class _FormParser(HTMLParser):
    """Walks the document, tracking an element stack for section nesting."""

    def __init__(self, model: FormModel):
        super().__init__(convert_charrefs=True)
        self.model = model
        # Every open non-void element, as (tag, section_id or None). Tracking
        # all elements - not just sections - is what keeps a nested <div> from
        # popping its enclosing section when it closes.
        self.element_stack: list[tuple[str, str | None]] = []
        self.script_attrs: dict | None = None
        self.script_buffer: list[str] = []
        # The open htmlSection text block and the stack depth it opened at.
        self.text_block: dict | None = None
        self.text_depth = 0
        self.text_buffer: list[str] = []
        # The section whose <legend> is being read, and the words read so far.
        self.legend_for: str | None = None
        self.legend_buffer: list[str] = []
        self.legend_tag = "legend"
        # The stack depth of the outermost hidden element, the label being read, the open link, and the code block beside the form
        self.hidden_at: int | None = None
        self.label_for: str | None = None
        self.label_buffer: list[str] = []
        self.link: dict | None = None
        self.code_at: int | None = None
        self.code_buffer: list[str] = []
        # The open tables, innermost last: each a matrix candidate, and the column heading being read (issue 562)
        self.tables: list[dict] = []
        self.heading: list[str] | None = None

    @property
    def section_stack(self) -> list[str]:
        """Ids of the currently open sections, outermost first."""
        return [
            section_id for _, section_id in self.element_stack if section_id is not None
        ]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: (value or "") for key, value in attrs}

        if tag == "script":
            self.script_attrs = attributes
            self.script_buffer = []
            self.element_stack.append((tag, None))
            return

        if tag == "a" and re.match(r"https?://|mailto:", attributes.get("href", "").strip(), re.I):
            before = "".join(self.text_buffer if self.text_block is not None else self.label_buffer)
            self.link = {"text": "", "url": attributes["href"].strip(), "before": before}
        if tag == "label":
            self.label_buffer = []
            self.label_for = attributes.get("for") or attributes.get("data-tfa-check-label-for") or attributes.get("id", "").removesuffix("-L") or None

        if tag == "img":
            source = attributes.get("src", "").strip()
            if source:
                self.model.images.append(source)
            return

        classes = attributes.get("class", "").split()
        element_id = attributes.get("id", "").strip()

        # Record conditions from any element, not just sections and inputs.
        # Choice groups wrap their options in a <table> or <span> and carry the
        # condition there, so branching on element kind first loses those rules.
        if "data-condition" in attributes:
            self._record_condition(tag, element_id, classes, attributes)

        if tag not in _VOID_TAGS and self.hidden_at is None and _HIDDEN_CLASS in classes:
            self.hidden_at = len(self.element_stack)
        if tag == "div" and "codesection" in classes and self.code_at is None:
            self.code_at, self.code_buffer = len(self.element_stack), []

        # A question that repeats on its own carries "repeat" on its oneField wrapper
        # (id tfa_N-D, data-repeatlabel): a one-question Repeater, kept as its own section.
        is_section = bool(element_id) and ("section" in classes or ("repeat" in classes and "oneField" in classes))
        if self.text_block is not None and tag in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self.text_buffer.append(" ")  # a block boundary inside a text block is a word boundary
        if tag == "div" and "htmlSection" in classes and element_id and self.text_block is None:
            self.text_block = {"id": element_id, "section": self.section_stack[-1] if self.section_stack else None}
            self.text_depth = len(self.element_stack)
            self.text_buffer = []
        if tag == "legend" and self.section_stack and self.model.sections[self.section_stack[-1]].label is None:
            self.legend_for, self.legend_buffer, self.legend_tag = self.section_stack[-1], [], tag
        if re.fullmatch(r"h[1-6]", tag) and element_id.endswith("-T") and self.section_stack \
                and element_id[:-2] == self.section_stack[-1] and self.model.sections[element_id[:-2]].label is None:
            # A page's own title is a heading, never a legend ("<h4 id="tfa_12-T">"): it was read nowhere (issue 656)
            self.legend_for, self.legend_buffer, self.legend_tag = element_id[:-2], [], tag
        self._matrix_start(tag, element_id, classes, attributes)
        if is_section:
            self._start_section(tag, element_id, classes, attributes)
        elif tag in _INPUT_TAGS and element_id:
            self._record_input(tag, element_id, classes, attributes)
        elif "choices" in classes and element_id:
            # A checkbox or radio group carries the *field* id on its wrapper
            # (a <table> or <span>); the individual <input>s inside carry the
            # option ids. Without this the field looks absent from the form.
            self._record_input(
                tag, element_id, classes, attributes, input_type="choice-group"
            )

        if tag not in _VOID_TAGS:
            self.element_stack.append((tag, element_id if is_section else None))

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._finish_script()
        if tag == "th" and self.heading is not None and self.tables:
            self.tables[-1]["columns"].append(" ".join("".join(self.heading).split()))
            self.heading = None
        if tag == "table" and self.tables:
            self._matrix_end()
        if tag == "a" and self.link is not None:
            self._finish_link()
        if tag == "label":
            self.label_for = None
        if tag == self.legend_tag and self.legend_for:
            words = " ".join("".join(self.legend_buffer).split())
            if words:
                self.model.sections[self.legend_for].label = words
            self.legend_for = None

        # Unwind to the matching open tag. Malformed markup that never closes an
        # element would otherwise strand the stack and mis-parent every section
        # that follows.
        for depth in range(len(self.element_stack) - 1, -1, -1):
            if self.element_stack[depth][0] == tag:
                del self.element_stack[depth:]
                break
        if self.text_block is not None and len(self.element_stack) <= self.text_depth:
            self._finish_text_block()
        if self.code_at is not None and len(self.element_stack) <= self.code_at:
            words = " ".join("".join(self.code_buffer).split())
            if words:
                self.model.outside_text.append(words)
            self.code_at = None
        if self.hidden_at is not None and len(self.element_stack) <= self.hidden_at:
            self.hidden_at = None

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: (value or "") for key, value in attrs}
        if tag == "img":
            source = attributes.get("src", "").strip()
            if source:
                self.model.images.append(source)
            return
        classes = attributes.get("class", "").split()
        element_id = attributes.get("id", "").strip()
        if "data-condition" in attributes:
            self._record_condition(tag, element_id, classes, attributes)
        self._matrix_start(tag, element_id, classes, attributes)
        if tag in _INPUT_TAGS and element_id:
            self._record_input(tag, element_id, classes, attributes)

    def handle_data(self, data: str) -> None:
        if self.script_attrs is not None:
            self.script_buffer.append(data)
            return
        if self.legend_for:
            self.legend_buffer.append(data)
        if self.heading is not None:
            self.heading.append(data)
        if self.link is not None:
            self.link["text"] += data
        if self.label_for:
            self.label_buffer.append(data)
        if self.code_at is not None and self.hidden_at is None and not any(t in ("style", "noscript") for t, _ in self.element_stack):
            self.code_buffer.append(data)
        if self.text_block is not None:
            self.text_buffer.append(data)

    def _finish_link(self) -> None:
        """A link inside a text block or a question's words, kept with its address: its words alone read as plain text."""
        raw, self.link = self.link, None
        link = {"text": " ".join(raw["text"].split()), "url": raw["url"]}
        if not link["text"]:
            return
        lead = raw["text"][:len(raw["text"]) - len(raw["text"].lstrip())]
        link["at"] = len(" ".join(f"{raw['before']}{lead}x".split())) - 1  # in the words as they are kept, one space between
        if self.text_block is not None:
            self.text_block.setdefault("links", []).append(link)
        elif self.label_for:
            self.model.label_links.setdefault(self.label_for, []).append(link)

    def _finish_text_block(self) -> None:
        text = " ".join("".join(self.text_buffer).split())
        if text and self.hidden_at is None:
            self.model.text_blocks.append({**self.text_block, "text": text})
        self.text_block = None
        self.text_buffer = []

    def _matrix_start(self, tag: str, element_id: str, classes: list[str], attributes: dict) -> None:
        """A FormAssembly matrix: a table whose header row names the answer columns and whose oneField rows are each one
        statement, a radio group carrying the statement's field id on its <tr>. Read by markup, not by the matrixLayout
        class, which the Chrome read leaves out. Each row is recorded as a choice question (it used to read as absent from
        the page); a table with rows is kept in ``matrices``."""
        if tag == "table":
            self.tables.append({"id": "", "section": self.section_stack[-1] if self.section_stack else None,
                                "columns": [], "rows": [], "answers": {}})
        elif not self.tables:
            return
        elif tag == "tr" and "oneField" in classes and element_id:
            table = self.tables[-1]
            table["rows"].append(element_id)
            self._record_input(tag, element_id, classes, attributes, input_type="choice-group")
        elif tag == "tr" and element_id.endswith("-MTRX"):
            self.tables[-1]["id"] = element_id
        elif tag == "th" and not self.tables[-1]["rows"] and attributes.get("scope") != "row":
            self.heading = []
        elif tag == "input" and attributes.get("data-tfa-parent-id") in self.tables[-1]["rows"]:
            table, row = self.tables[-1], attributes["data-tfa-parent-id"]
            table["answers"].setdefault(row, set()).add(attributes.get("type", ""))
            if attributes.get("aria-required") == "true":
                self.model.inputs[row].required = True

    def _matrix_end(self) -> None:
        """A table closes: a row with no radio or check box of its own is no matrix row (left as the page has it), and a
        table with rows is a matrix, its radio rows a Likert scale when every row has the same columns."""
        table = self.tables.pop()
        for row in [r for r in table["rows"] if not table["answers"].get(r, set()) & {"radio", "checkbox"}]:
            table["rows"].remove(row)
            self.model.inputs.pop(row, None)
        if table["rows"]:
            kinds = set().union(*(table["answers"][r] for r in table["rows"]))
            self.model.matrices.append({"id": table["id"] or f"{table['rows'][0]}-MTRX", "section": table["section"],
                                        "columns": [c for c in table["columns"] if c], "rows": table["rows"],
                                        "multiple": "checkbox" in kinds})

    def _start_section(
        self, tag: str, element_id: str, classes: list[str], attributes: dict
    ) -> None:
        expression = attributes.get("data-condition", "").strip()
        section = FormSection(
            element_id=element_id,
            tag=tag,
            layout=[name for name in classes if name in _SECTION_LAYOUTS],
            parent_id=self.section_stack[-1] if self.section_stack else None,
            condition=expression or None,
            condition_tree=self._parse_condition(expression, element_id),
            repeat="repeat" in classes,
            repeat_label=attributes.get("data-repeatlabel", "").strip() or None if "repeat" in classes else None,
            repeats_field=element_id[:-2] if "oneField" in classes and element_id.endswith("-D") else None,
            page="pageSection" in classes,
            hidden=self.hidden_at is not None,
        )
        self.model.sections[element_id] = section

    def _record_input(
        self,
        tag: str,
        element_id: str,
        classes: list[str],
        attributes: dict,
        input_type: str | None = None,
    ) -> None:
        expression = attributes.get("data-condition", "").strip()
        validation = _VALIDATION_CLASS_RE.findall(" ".join(classes))
        # FormAssembly stores a calculated field's formula and variable name in its class attribute.
        formula = _FORMULA_CLASS_RE.search(attributes.get("class", ""))
        custom = _CUSTOM_FORMAT_RE.search(attributes.get("class", ""))
        variable = next((name[5:] for name in classes if name.startswith("calc-")), None)
        self.model.inputs[element_id] = FormInput(
            element_id=element_id,
            tag=tag,
            # A select or textarea has no type attribute; its tag is its type.
            input_type=input_type or attributes.get("type") or (tag if tag in ("select", "textarea") else None),
            # A radio or checkbox group says required only in its wrapper's class ("choices horizontal required") and
            # on each option's input, never as an attribute of the group (issue 469: "I am a:", "Graduated?" lost it)
            required="required" in attributes
            or attributes.get("aria-required") == "true"
            or (input_type == "choice-group" and "required" in classes),
            validation=validation,
            default_value=attributes.get("data-default-value") or None,
            section_id=self.section_stack[-1] if self.section_stack else None,
            condition=expression or None,
            condition_tree=self._parse_condition(expression, element_id),
            filter_control=attributes.get("data-filter-control") or None,
            filter_dependent=attributes.get("data-filter-dependent") or None,
            css_classes=classes,
            calculation=formula.group(1).strip() if formula else None,
            variable=variable,
            format=fieldformat.from_regex(custom.group(1)) if custom else None,
            read_only="readonly" in attributes or "readonly" in classes,
            hidden=self.hidden_at is not None,
            choice_value=value.group(1) if (value := _CHOICE_VALUE_RE.search(attributes.get("class", ""))) else None,
        )

    def _record_condition(
        self, tag: str, element_id: str, classes: list[str], attributes: dict
    ) -> None:
        expression = attributes.get("data-condition", "").strip()
        # Save my progress shows its own block on its own checkbox: the Save Progress feature, never a rule (issue 517)
        if not expression or "saveAndResume" in classes or "tfa_saveForLater" in expression:
            return
        if not element_id:
            self.model.findings.append(
                f"Condition on <{tag}> with no id, cannot be attributed: {expression}"
            )
            return

        if "section" in classes:
            governs = "section"
        elif tag in _INPUT_TAGS or "choices" in classes:
            governs = "field"
        else:
            governs = "element"

        self.model.conditions.append(
            ConditionalRule(
                element_id=element_id,
                tag=tag,
                governs=governs,
                expression=expression,
                tree=self._parse_condition(expression, element_id),
                css_classes=classes,
            )
        )

    def _parse_condition(self, expression: str, element_id: str) -> dict | None:
        if not expression:
            return None
        try:
            return conditions.parse(expression)
        except conditions.ConditionSyntaxError as error:
            self.model.findings.append(
                f"Could not parse condition on {element_id}: {error}"
            )
            return None

    def _finish_script(self) -> None:
        if self.script_attrs is None:
            return
        source = self.script_attrs.get("src", "")
        body = "".join(self.script_buffer).strip()
        self.script_attrs = None
        self.script_buffer = []

        # An external src is a library, not client customization.
        if source:
            if not any(host in source for host in _VENDOR_SCRIPT_HOSTS):
                self.model.findings.append(f"Third-party script referenced: {source}")
            return

        # Inline blocks are candidate residue. FormAssembly's own bootstrap is
        # short and only wires up its libraries, so ignore trivial blocks.
        if len(body) >= _MIN_CUSTOM_SCRIPT_LENGTH:
            self.model.custom_scripts.append(body)


# FormAssembly's save and resume, as its public page carries it: a "saveAndResume" block holding the "Save my progress
# and resume later" link (tfa_saveForLaterLink) and the link to resume a saved response (/forms/resume/<id>).
_SAVE_AND_RESUME_RE = re.compile(r"""class=["']saveAndResume|tfa_saveForLater|/forms/resume/""", re.I)


def parse(html_text: str) -> FormModel:
    """Parse rendered form HTML into a :class:`FormModel`."""
    model = FormModel()
    parser = _FormParser(model)
    parser.feed(html_text)
    parser.close()

    if _SAVE_AND_RESUME_RE.search(html_text):
        model.save_and_resume = True
        model.findings.append(
            "The form offers save and resume (Save my progress and resume later): the rebuilt form keeps it, as "
            "Save Progress with its resume link."
        )

    if model.custom_scripts:
        from ... import ladder  # the one sentence about scripts (issue 477: "each needs a rebuild decision", then "none does")
        model.findings.append(ladder.scripts_said(model.custom_scripts))
    return model


def parse_file(path: str) -> FormModel:
    """Parse a rendered form from disk."""
    with open(path, encoding="utf-8", errors="replace") as handle:
        return parse(handle.read())
