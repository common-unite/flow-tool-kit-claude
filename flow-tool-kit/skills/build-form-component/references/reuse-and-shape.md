# Reuse, extend or new, and the shape

Read when a block may already exist in the org, when its shape is chosen, and after a component or a field was created.

## What the org already has

- **With the org's component library** (ftk-design-system, `references/org-components.md`): its `org-components.json` gives the reuse (`org_components.py find`) and its `fields.json` the fields. Say how long since its last refresh.
- **No library:** offer it once (in a form build, after the last section is drawn: ftk-start's `references/after-first-canvas.md`), and read the org only after a yes.
- **A catalog already taken** is read as before: org-catalog's `catalog.json` (`ftk-catalog/<customer>/catalog.json`). When org-catalog's `check` reports it stale (older than 24 hours) or for another org, run org-catalog again first.
- **The catalog's first read reads no field.** Before the field checks, run org-catalog's field read for the component's objects (`--fields <objects>`; org-catalog's `references/the-reads.md`, The field read). It also reads the package version the composition check needs.
- **No org connected:** say so in one line ("No org is connected, so what it already has was not checked.") and go on in the same reply. Every component is then new, its shape is still recommended with the reason, and nothing is written to an org.

## The reuse question

For each block you are about to build, look for a component on the same object with most of the same fields, or the same purpose. `org_components.py closest` prints the three nearest, never only "none of the 20 asks these"; org-catalog's `match` command does it against a plan or a list of sections. A packaged component counts, and so does one nothing uses yet.

Ask it naming the component, its fields and where it is used, multiple choice, with Other and Additional information ([../../../shared/standards/asking.md](../../../shared/standards/asking.md), The shape of a question). Ask the matches together, in the current round, each with your recommendation. When `plan.json` already records the answers (`catalog_match` with `asked`, `shape` with `shape_asked`), follow them and do not ask again.

| Option | What it does | Recommend it when |
|---|---|---|
| **Reuse** | The section uses the component as it is | It covers every question |
| **Extend** | A **new version** under its own name: the component copied as it is, plus the added fields. The original is never changed, so everything that uses it keeps working. Packaged components too | It lacks some of the questions |
| **New** | A component built for this need | The block is for another object or purpose |

**Update the shared component is a different action,** never offered as the default and never assumed from "extend": the original itself changes, in place, and so does every template and form that uses it. Offer it only when the change belongs to everyone who uses the component, in its own question that lists every template and component it would reach (the catalog's "used in" lists):

> Update the shared Household Contact in place? It would change Volunteer Sign-up, Garden Plot Application and the Family Profile component. A. No, extend it instead (recommended) B. Yes, update it everywhere

No answer means no update. A packaged component can never be updated. Importing again with the same API name is this update, not an extend: it changes the component in place, with the same Id.

**In a question with no design yet,** say also when a match is used nowhere yet.

## The shape

Reuse and update keep the component's own shape. Extend and new take the recommended shape as the default, stated in one plan line with its reason; it is asked only when several related forms are coming. The full choice: [../../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md).

| The block | Say |
|---|---|
| Used on several forms, or asked for as one reusable block | "Shape: a **record component**, because you want it on every form: it is built once, and one change reaches all of them. Metadata can come later, once it is final; JSON would be a separate copy on each form." |
| Extends a component | "Shape: the same as Household Contact (a **metadata component**), because a new version keeps the original's shape." |
| Used on one section, nothing else asks it | "Shape: **JSON on the section**, because nothing else uses it: the simplest to change, and no shared component can change it. It can be shared later." |

A JSON file brought in with **Form Components, Import Form Component** makes a record component: call it one. JSON the shape is questions fixed to one section.

## After a create

When the org has a component library, what was just created (a record or metadata component, or a field) is saved in it with the build, no question, and said in one line:

```bash
python3 ../ftk-design-system/scripts/org_components.py add-built built.json --org <the org's Id> --library <its current files> --out <folder>
```

It is ftk-design-system's script. Publish what it lists to the same artifact; a metadata deploy writes `<Name>.built.json` itself (its `references/org-components.md`, 5). This is no refresh: the library is refreshed only when the person asks.
