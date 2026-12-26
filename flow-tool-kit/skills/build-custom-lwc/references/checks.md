# Build Custom LWC: the checks and what they read

Three checks run while a component is built. SKILL.md names the step each belongs to; this page holds the command and how to read its answer.

## The meaning check

Before you build, step 4. Every field the component reads or writes goes through the meaning check, on the plan (`--plan plan.json`) or one question at a time, for each field the org does not have under that exact name ([../../shared/standards/extending-the-org.md](../../../shared/standards/extending-the-org.md), section 1):

```bash
python3 ../../shared/lib/fieldmeaning.py <catalog.json> --object Form_Submission__c --label "Ticket total" --type currency
```

It answers with the standard, packaged or org field that already means the same. Say the field chosen and why; a new field is planned only when none fits, with the reason each candidate was ruled out ("Total Amount: one price, and this form has three"). The package's own permission sets already cover its fields, so only a new field gets a new grant.

## What the check reads

Build it, step 7:

```bash
python3 scripts/check_lwc.py force-app/main/default/lwc/<name>
```

It checks the contract and the styles: event flags, `fieldApiName`, public inputs and `validate()`, writes to inputs, package imports, the inner form's attributes, every `--ftk-` name against the package's list and every fallback. Zero errors before you deploy. Run it on section components only, not on the LWR support component.

## Names against the org

Build it, step 7, with a catalog:

```bash
python3 scripts/check_lwc.py force-app/main/default/lwc/<name> --catalog <catalog.json>
```

It reads the org's namespace and fields. In an org with no namespace, a packaged object, field or the `<FlowToolKit-flow-form>` tag carries `FlowToolKit__` (or its tag prefix) and your own fields stay bare; in a namespaced org your own fields carry that namespace, and in an org whose namespace is FlowToolKit itself they carry `FlowToolKit__`.

An import naming a field the org has only under the other spelling, or does not have and the project does not add, is an error. The section's full component name is printed (`c:<name>` or `<namespace>:<name>`). No catalog: say the names were not checked against the org.
