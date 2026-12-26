---
name: field-audit
description: Shows every Flow Tool Kit (FTK) place a Form Submission field is used (templates, components, rules, emails, prefill, mappings and flows), and writes a data dictionary with a verdict per custom field. Use for "can I delete or rename this submission field?", before cleaning up fields, or for a data dictionary.
---

# Field Audit

An FTK audit for an admin who asks: **if I delete, relabel or change picklist values on this Form Submission landing field, which Form Templates, page sections, Form Components (metadata, record, JSON), mappings and FTK flows (conversion, prefill and Flow Section) does it affect?**

Flow Tool Kit stores field names as record data and JSON, and names its flows in picklists, so Setup's **Where is this used?** button cannot answer that. This audit reads every one of those places and says, for each field, where Flow Tool Kit uses it.

What it gives back:

1. **Where each field is used in Flow Tool Kit.** Every template, page, section, component, rule, mapping and Flow Tool Kit flow that touches it, in what role, and for a flow, why it is a Flow Tool Kit flow.
2. **A verdict per custom field.** **Active**: Flow Tool Kit references or maps it, with the places listed. **Unreferenced**: none of those places references it.
3. **A data dictionary.** Label, type, description, help text, Salesforce's governance fields, where it is used, what it is mapped to, and what its documentation lacks.

The seven kinds of place it reads, and the fields read in each: [references/reading-the-org.md](references/reading-the-org.md), The places it reads.

**Called by** ftk-start at the end of a build (`collect --template "<the template built>"`, then hand over `data-dictionary.md` as the record of what was built), and directly.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

- **It changes nothing in the org.** Never delete or change a field from this skill: hand the list to the person.
- **It never reads submission data.** The one approved exception is the named prefill templates, by Id, to learn which fields they set ([references/reading-the-org.md](references/reading-the-org.md), No submission data).
- **Unreferenced means Flow Tool Kit does not use it, not that nothing does.** Apex, reports, page layouts, validation rules, list views and other flows are left out on purpose: Salesforce's own **Where is this used?** lists them. Before a change, run both.
- **What was not read is said,** never left out: `coverage.csv` lists it.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Surface | How it reads the org |
|---|---|
| Claude Code (local or on the web) with the Salesforce CLI | `audit.py collect` runs every query itself |
| claude.ai chat with a Salesforce connector that runs SOQL | The connector runs each query; `audit.py` (in code execution) says which queries are next and builds the files from the rows |
| Chat without a connector, or no org connected | Say so in one line: there is nothing to audit without an org |

Run the script by its path in this skill folder: `python3 scripts/audit.py ...`. It reads the org through org-catalog's helpers, so the whole plugin must be installed.

## The run

### 1. Find the org and the scope

In Claude Code use the org the project points at: the alias saved for this org in `flow-tool-kit.json` ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)), otherwise the Salesforce CLI's default org. In chat, look for a Salesforce connector with a query tool.

Then settle the scope from what the person asked, without asking when it is clear:

- **The whole org** (cleanup, "which fields do we use?", a client data dictionary): the default.
- **One template** (the end of a build, "document what we built"): add `--template "<Name or Id>"`. The files then hold only the fields that template uses, each with its org-wide verdict.
- **More objects**: Form Submission is always audited in full. Add `--object Contact` (repeatable) when the person wants every custom field on Contact judged too, not only the ones forms use.
- **Flows**: `all` (default in Claude Code), `named` (only the flows templates and sections name, and their subflows; the default to suggest in chat, where each flow is one connector call) or `none`.

### 2. Read the org

**Claude Code:**

```bash
python3 scripts/audit.py collect --target-org <org-alias> [--template "Volunteer Application"] [--object Contact] [--flows all]
```

On a large org it takes a few minutes; most of it is one query per flow. A column the org refuses is left out and noted in the coverage.

**Chat with a connector:** `next-queries`, `add` and `build`, looped until nothing is left: [references/reading-in-chat.md](references/reading-in-chat.md).

### 3. The files

Both paths write into `field-audit/<org Id>/` (or `--out`); in chat, write them to the outputs folder and offer them as downloads.

| File | One row per | For |
|---|---|---|
| `data-dictionary.md` | field, grouped by object | People: summary, unreferenced fields, every field, coverage |
| `data_dictionary.csv` | field | Sorting and filtering in a spreadsheet; every column below |
| `template_references.csv` | place a template or form uses a field | Tracing one field to every section, rule and mapping |
| `flow_references.csv` | place a Flow Tool Kit flow uses a field | The same, in conversion, prefill and other Flow Tool Kit flows, with why each flow is listed |
| `coverage.csv` | place read, or not read | Knowing what an empty answer means |
| `raw.json` | query (Claude Code) | Rebuilding with `build` without reading the org again |

Columns, roles, verdicts and every place a field can be stored: [references/outputs.md](references/outputs.md). For a picklist change, the Snippet column of `template_references.csv` shows the value each page, section or payment rule compares against.

### 4. Tell the person, in a few lines

Lead with the counts, then what stands out, then what was not scanned, then that **Where is this used?** comes before any delete, then the files. A worked reply: [references/telling-the-person.md](references/telling-the-person.md).

### 5. Before anyone removes a field

Say what Unreferenced means whenever unreferenced fields are found, read `coverage.csv` first, and go through the checks in [references/telling-the-person.md](references/telling-the-person.md), Before anyone removes a field.

### 6. Documentation gaps

For every custom field the org owns, the audit checks the plugin's documentation standard; each gap is in the `Documentation` column, and the rules are in [references/outputs.md](references/outputs.md), Documentation checks. The audit only reports.

When the person wants them fixed, write the missing descriptions and help text in the standard's shape ([../../shared/standards/documentation.md](../../shared/standards/documentation.md)), cite only flows and fields the dictionary shows exist, and change them the way the project changes metadata.
