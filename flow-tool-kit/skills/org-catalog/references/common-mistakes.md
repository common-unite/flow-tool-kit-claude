# Common mistakes

Each row restates a rule in org-catalog's SKILL.md. Read it when a run went wrong or the person corrects a step.

| Mistake | Instead |
|---|---|
| Designing from an old catalog file | Run org-catalog first, every time; `match` refuses a catalog older than 24 hours |
| Answering "can we reuse our address block?" from the catalog alone | After the counts, load `flow-tool-kit:ftk-start` and `flow-tool-kit:build-form-component` with the Skill tool; the person sees reuse, extend and new, one recommended |
| Writing a script (inline, a heredoc or a file in `/tmp`) to search, group or count what is in `catalog.json` | `catalog.py find <catalog.json> "<the piece>"`; with no words, the summary. One command, no `cd`, no chain |
| Running a refused read again in another wrapper (another folder or shell, a script saved to a file, a piece of a refused chain that is not the plugin's own command), or reading the org instead | Say what was refused in one line, then only the plugin's own command or Claude's file reader (Read, Glob, Grep), on the plugin's and the project's own files. Anything else waits for a yes that names it ([../../shared/standards/refused-commands.md](../../../shared/standards/refused-commands.md), A refused read) |
| Reusing a component because its name fits | Compare fields; ask reuse, extend or new, naming the component and where it is used |
| Picking metadata, record or JSON for the person | Recommend a shape with its reason, name the alternatives, and ask |
| Saying a Form Template is reused | Templates are whole forms; reuse is of Form Components placed in many templates |
| Extending a component by editing the original | Extend makes a new version with the added fields; the original, and every place it is used, never changes |
| Treating a describe's field list as the truth | FieldDefinition through the Tooling API, or a metadata list |
| Creating Submitted_By__c beside the packaged FlowToolKit__Submitted_By__c | `name-check` first; never name a field after a packaged one |
| Reporting "no components" when no org is connected | Say no org is connected, in one line, and mark the catalog `no org` |
| Counting a "No such column" error as a failure | An older Flow Tool Kit version; drop the column and rerun |
| Reading submissions to see how a form is used | Configuration only; never respondent data |
| Calling "used in" complete when flows, pages or sites were not read | Check `placements.complete`; name the kinds not read, and the run-time forms, in the update question |

## Done when

SKILL.md, Done when

- `catalog.json` and `catalog.md` are saved in the project with the time they were taken, or an empty catalog marked `no org` or `no package`; a fresh one was reused after its change probe instead.
- The first read was an inventory with no field read and no form JSON, paged under the connector's result size; fields were read at the step that maps them, for that form's objects, and JSON only for what was chosen.
- The person has heard the counts, the reusable components, and the problems worth acting on, in a few lines.
- `flow-tool-kit.json` points to the catalog and holds the org's platforms.
- A question about reusing, extending or building a form piece went on to build-form-component (through ftk-start), and the person saw reuse, extend and new as three choices with one recommended.
- When a design was matched: every matching section has its question asked, every extended or new section has its shape recommended with the reason and asked, and no decision was made for the person.
