#!/usr/bin/env python3
"""Which steps of an org's own flows fail on Stripe app 2.13, and the same flow with only that put right (issue 611).

    flows = [Flow(name, metadata, apex)]       # metadata: a Tooling read of Flow.Metadata
    found = Scan(flows, unread).run()          # {flow name: [{"step", "title", "do": "setting" | "version" | "apex" | "check", "after"}]}
    new = fixed(metadata, changes)             # a copy with those steps changed and nothing else
    where = difference(new, read_back)         # None when the org kept it as sent

On Stripe app 2.x every change sent to Stripe saves a record in Salesforce, and Salesforce refuses another callout while that save is
pending ("You have uncommitted work pending"). A step gets past it with Transaction Control "Let the flow decide" (flowTransactionModel
Automatic): Salesforce then saves what is pending and starts a new transaction before the step, when its Apex is marked callout=true.
Where each rule comes from is in references/why-flows-fail.md. The walk is the accelerator's tested flow check, reading JSON.

Two sets of steps travel along every path, loops, subflows and fault paths included:
waiting   changes whose save is pending, so another callout fails
held      changes made with the save turned off: nothing is pending yet, but the next call that leaves the save on saves these too

Nothing here reaches an org. Python 3 standard library only.
"""
from __future__ import annotations

import copy
import os
import re
import sys

_SHARED_LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "shared", "lib")  # the plugin's one shared folder, beside its skills/
os.path.isdir(_SHARED_LIB) or sys.exit("This skill is part of the Flow Tool Kit plugin and cannot run on its own: the plugin's shared folder is missing (%s). Install the Flow Tool Kit plugin and use the skill from it." % os.path.dirname(_SHARED_LIB))
sys.path.insert(0, _SHARED_LIB)
import flowjson  # noqa: E402

READ, CHANGE = "read", "change"
AUTOMATIC, VERSION = "Automatic", "2022-11-15"  # VERSION: what the Stripe app used before 2.13 when a call named none
DIRECT_CALL = "stripeGC__AgnosticInvocable"
CUSTOMER_ACTIONS = ("FlowToolKit__Stripe_CreateUpdateCustomer_Invocable", "Stripe_CreateUpdateCustomer_Invocable")
KNOWN = ("stripeGC__", "FlowToolKit__")  # packages whose actions are known: of Flow Tool Kit's, only the customer action calls out
STRIPE_ACTION = re.compile(r"stripeGC__v0\d_(\w+)")
ACTION_2022 = "stripeGC__v01_"
# A packaged flow that works with Stripe. An org hides its steps, so a call of one counts as a change
PACKAGED_STRIPE = re.compile(r"(?:FlowToolKit|stripeGC)__\w*(?:Stripe|Invoice)\w*")
UNKNOWN = object()  # an input filled from what only a running flow knows
GLOBAL = {"$GlobalConstant.EmptyString": "", "$GlobalConstant.False": "false", "$GlobalConstant.True": "true"}
NOTHING = frozenset()


def targets(node):
    """Every step a node leads to, whatever the connector is."""
    if isinstance(node, dict):
        for key, inside in node.items():
            if key == "targetReference" and inside:
                yield inside
            else:
                yield from targets(inside)
    elif isinstance(node, list):
        for inside in node:
            yield from targets(inside)


def apex_facts(body: str) -> dict:
    """What an Apex action's own class shows: whether it calls Stripe or anything outside, and whether it is marked callout=true.
    A call made through another class is not seen."""
    # Texts and comments in one pass, left to right: the // of a URL in a text starts no comment, and a quote in a comment starts no text
    code = re.sub(r"'''.*?'''|'(?:\\.|[^'\\])*'|/\*.*?\*/|//[^\n]*", lambda m: "''" if m[0][0] == "'" else " ", body or "", flags=re.S)
    marks = re.search(r"@InvocableMethod\s*\(([^)]*)\)", code, re.I)
    marked = bool(marks and re.search(r"\bcallout\s*=\s*true\b", marks[1], re.I))
    # Holding Stripe's data types (stripeGC.Metadata, new stripeGC.v02_X.Params()) is no call. Running one of its actions is; a cast only reads text.
    run = re.search(r"\bstripeGC\s*\.\s*(?!\w*Cast)\w+\s*\.\s*\w+\s*\(", re.sub(r"\bnew\s+stripeGC\b", " ", code, flags=re.I), re.I)
    stripe = bool(run or marked and re.search(r"\bstripeGC\b", code, re.I))
    return {"marked": marked, "stripe": stripe, "calls_out": stripe or marked or bool(re.search(r"\bHttpRequest\b", code, re.I))}


class Step:
    """One element on the flow's canvas."""

    def __init__(self, kind: str, element: dict, constants: dict, apex: dict):
        self.kind, self.name = kind, element["name"]
        self.title = element.get("label") or self.name
        self.action = element.get("actionName") or "" if kind == "actionCalls" else ""
        self.subflow = element.get("flowName") or "" if kind == "subflows" else ""
        if self.action and element.get("actionType") == "flow":
            self.action, self.subflow = "", self.action
        self.next, self.after_pause = list(targets(element)), []
        if kind == "waits":
            self._wait(element)
        self.can_finish = any(not way for way in self._ways_out(element))
        self.inputs = {p.get("name"): self._text(p.get("value"), constants) for p in element.get("inputParameters") or []}
        own = apex.get(self.action) if element.get("actionType") == "apex" else None
        service = element.get("actionType") == "externalService"  # an HTTP callout made in Flow Builder is one too
        self.call = READ if service else self._call(own)
        self.marked = not own or own["marked"]
        # Calls something other than Stripe, so it saves nothing the Stripe app holds back
        self.elsewhere = service or bool(own and own["calls_out"] and not own["stripe"])
        # Another package's Apex: an org hides its code, so whether it calls out is not known
        self.hidden = not own and element.get("actionType") == "apex" and "__" in self.action and not self.action.startswith(KNOWN)
        self.lets_flow_decide = element.get("flowTransactionModel") == AUTOMATIC
        self.new_transaction = element.get("flowTransactionModel") == "NewTransaction"
        # The customer action's save is off until the flow says this is the last Stripe step
        save = (self.inputs.get("isLastStripeStep") or "false") if self.action in CUSTOMER_ACTIONS else self.inputs.get("performDmlSaveAfterCalls")
        self.can_save, self.can_skip_save = save != "false", save in ("false", UNKNOWN)
        version = self.inputs.get("apiVersion")
        self.no_version = self.action == DIRECT_CALL and version in (None, "")
        self.version_unknown = self.action == DIRECT_CALL and version is UNKNOWN

    @staticmethod
    def _text(value, constants):
        """An input as text: "" when blank, UNKNOWN when a variable or a formula fills it."""
        value = value or {}
        if value.get("elementReference"):
            return constants.get(value["elementReference"], UNKNOWN)
        found = next((v for k, v in value.items() if v is not None and k != "elementReference"), "")
        return str(found).lower() if isinstance(found, bool) else str(found).strip()

    def _call(self, own):
        if self.action in CUSTOMER_ACTIONS:
            return CHANGE
        if self.action == DIRECT_CALL:
            method = self.inputs.get("method")
            return READ if isinstance(method, str) and method.upper() == "GET" else CHANGE
        stripe = STRIPE_ACTION.fullmatch(self.action)
        if stripe:
            verb = stripe[1]
            return None if verb.startswith("Cast") else READ if verb.startswith(("Get", "List")) else CHANGE  # a cast only reads text
        if own and own["calls_out"]:
            return CHANGE if own["stripe"] else READ
        return None

    def _wait(self, element):
        """A flow pauses when an event's conditions are met, and one with none always counts. Otherwise it goes straight on."""
        events = element.get("waitEvents") or []
        always = any(not event.get("conditions") for event in events)
        self.next = list(targets([element.get("faultConnector"), None if always else element.get("defaultConnector")]))
        self.after_pause = list(targets(events))

    def _ways_out(self, element):
        if self.kind == "decisions":
            return [element.get("defaultConnector"), *(rule.get("connector") for rule in element.get("rules") or [])]
        return [element.get("noMoreValuesConnector" if self.kind == "loops" else "connector")]


class Flow:
    def __init__(self, name: str, metadata: dict, apex: dict | None = None):
        self.name, self.label = name, metadata.get("label") or name
        self.overrides = metadata.get("overriddenFlow")
        constants = {**GLOBAL, **{c["name"]: Step._text(c.get("value"), {}) for c in metadata.get("constants") or []}}
        self.steps = {e["name"]: Step(kind, e, constants, apex or {}) for kind, items in metadata.items() if isinstance(items, list)
                      for e in items if isinstance(e, dict) and e.get("name") and e.get("locationX") is not None}
        titles = [s.title for s in self.steps.values()]
        for step in self.steps.values():  # steps of one flow often share a label
            if titles.count(step.title) > 1:
                step.title = f"{step.title} ({step.name})"
        start = metadata.get("start") or {}
        self.first = [x for x in [metadata.get("startElementReference"), *targets(start)] if x]
        saved = str(start.get("triggerType") or "").startswith("RecordBefore") or start.get("triggerType") == "RecordAfterSave"
        self.right_away = self._reached(targets(start.get("connector"))) if saved else set()

    def _reached(self, first) -> set:
        """The steps on the path a saved record starts right away, where Salesforce allows no callout and offers no Transaction Control."""
        found, todo = set(), list(first)
        while todo:
            name = todo.pop()
            if name in self.steps and name not in found:
                found.add(name)
                todo += self.steps[name].next
        return found


class Scan:
    """unread: the names of flows that run and could not be read. What one leaves waiting is not known, so nothing before it is
    blamed for what comes after it, and the report names the flows that run it."""

    def __init__(self, flows, unread=()):
        self.flows = {f.name: f for f in flows}
        self.overrides = {f.overrides: f for f in flows if f.overrides}
        self.unread = set(unread)
        self.ends, self.running, self.blocked, self.unsure = {}, set(), {}, {}

    def run(self) -> dict:
        for flow in self.flows.values():
            self.follow(flow, NOTHING, NOTHING)
            if flow.overrides and PACKAGED_STRIPE.fullmatch(flow.overrides):  # it runs inside packaged flows, whose steps are hidden
                self.follow(flow, frozenset(["the packaged flow that runs it"]), NOTHING)
        found = {}
        for name, flow in sorted(self.flows.items()):
            blocked = self.blocked.get(name, {})
            changes = [{"step": s.name, "title": s.title, "do": "setting" if s.marked else "apex", "after": sorted(blocked[s.name])}
                       for s in flow.steps.values() if s.name in blocked]
            changes += [{"step": s.name, "title": s.title, "do": "version", "after": []} for s in flow.steps.values() if s.no_version]
            unsure = self.unsure.get(name, {})
            changes += [{"step": s.name, "title": s.title, "do": "check", "after": sorted(unsure[s.name])} for s in flow.steps.values() if s.name in unsure]
            if changes:
                found[name] = changes
        return found

    def follow(self, flow, waiting, held):
        """What is still (waiting, held) when the flow ends, given what it began with."""
        key = (flow.name, waiting, held)
        if key in self.ends:
            return self.ends[key]
        if flow.name in self.running:
            return waiting, held  # a flow that runs itself
        self.running.add(flow.name)
        arrives, todo = {}, []

        def arrive(name, state):
            if name not in flow.steps:
                return
            before = arrives.get(name)
            merged = state if before is None else (before[0] | state[0], before[1] | state[1])
            if merged != before:
                arrives[name] = merged
                todo.append(name)

        for name in flow.first:
            arrive(name, (waiting, held))
        end = (NOTHING, NOTHING)
        while todo:
            step = flow.steps[todo.pop()]
            leaves = self.through(flow, step, *arrives[step.name])
            if step.can_finish:
                end = (end[0] | leaves[0], end[1] | leaves[1])
            for name in step.next:
                arrive(name, leaves)
            for name in step.after_pause:
                arrive(name, (NOTHING, NOTHING))
        self.running.discard(flow.name)
        self.ends[key] = end
        return end

    def through(self, flow, step, waiting, held):
        if step.kind in ("screens", "orchestratedStages"):  # moving past one ends the transaction
            return NOTHING, NOTHING
        if step.new_transaction:
            waiting = held = NOTHING
        if step.subflow:
            return self.through_subflow(step, waiting, held)
        if step.hidden and waiting:
            self.unsure.setdefault(flow.name, {}).setdefault(step.name, set()).update(waiting)
        if not step.call:
            return waiting, held  # a record the flow itself saves blocked it before 2.13 too, so it is left out
        if waiting and not (step.lets_flow_decide and step.marked):
            self.blocked.setdefault(flow.name, {}).setdefault(step.name, set()).update(waiting)
        if step.call == CHANGE:
            held = held | {step.title}
        if step.elsewhere:
            return NOTHING, held
        # Nothing waits now: the step began a new transaction, or it will once it is changed
        return held if step.can_save else NOTHING, held if step.can_skip_save else NOTHING

    def through_subflow(self, step, waiting, held):
        called = self.overrides.get(step.subflow) or self.flows.get(step.subflow)  # an active override runs in place of its flow
        if called:
            return self.follow(called, waiting, held)
        if step.subflow in self.unread:
            return NOTHING, NOTHING
        if PACKAGED_STRIPE.fullmatch(step.subflow):
            return waiting | {step.title}, held | {step.title}
        return waiting, held


def fixed(metadata: dict, changes: list) -> dict:
    """A copy of the flow with the setting on, and the version named, on the steps `changes` names. Nothing else is touched."""
    new = copy.deepcopy(metadata)
    steps = {s["name"]: s for s in new.get("actionCalls") or []}
    for change in changes:
        step = steps[change["step"]]
        if change["do"] == "setting":
            step["flowTransactionModel"] = AUTOMATIC
        elif change["do"] == "version":
            step["inputParameters"] = step.get("inputParameters") or []
            named = next((p for p in step["inputParameters"] if p.get("name") == "apiVersion"), None)
            if named is None:
                step["inputParameters"].append(named := {"name": "apiVersion"})
            named["value"] = {"stringValue": VERSION}
    return new


def _values(node, where=()):
    """(the path, the value) of everything the definition holds. A step's inputs go by name: the org keeps them in name order."""
    if isinstance(node, dict):
        for key, inside in node.items():
            yield from _values(inside, (*where, key))
    elif isinstance(node, list):
        for i, inside in enumerate(node):
            yield from _values(inside, (*where, inside["name"] if where[-1] == "inputParameters" and "name" in inside else i))
    else:
        yield where, node


def difference(sent: dict, kept: dict) -> str | None:
    """Where the org's copy differs from what was sent, or None. The status, and names with no value, are left out."""
    one, other = ({path: value for path, value in _values(flowjson.lean(x)) if path != ("status",)} for x in (sent, kept))
    missing = object()
    return next((".".join(map(str, path)) for path in [*one, *other] if one.get(path, missing) != other.get(path, missing)), None)
