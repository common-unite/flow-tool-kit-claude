# Build Template: the run and the checks after it

The run and the checks after it, in full. SKILL.md keeps the commands, the build's question and the three results; this page holds what a run writes, what a slow org prints, how a drawn plan is redrawn, and each check after the build.

## Run it

```bash
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --dry-run   # see every record first
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias>             # writes nothing: prints the question, exits 4
python3 scripts/buildtemplate.py _forms/<slug>/plan.json --org <org-alias> --asked <id>   # on a plain yes to it
python3 scripts/buildtemplate.py plan.json --dry-run --chat --out build-requests.json   # claude.ai chat: references/chat-build.md
```

**A slow org is never a silent one.** While it runs, the build prints one line per stage on stderr (`build-template: reading the picklist values of ...`). Every call to the org has a time limit: a read with no answer in 120 s is tried once more, a write with none in 300 s is never sent again (it may have been saved), and either way the build stops with words that name the call and what it wrote before it. Say those words as they are; on a write, read the org before building again. `FTK_ORG_CALL_SECONDS` sets another limit for an org known to be slow.

The first run writes `build.template_id`, `build.key`, `build.prefix` and `build.form_ids` back into `plan.json`, so every rebuild updates the same template and keeps every generated name. Later runs update the template and pages in place, delete pages the plan dropped, and recreate every section. A text an earlier run wrote (`build.wrote`), that nobody changed since and the plan no longer has, is emptied, and no other: the printed question names each one, and each that stays and why, as the form is read then, and the build's report says what it did. The dry run's `empties` reads no org: it names each, or says that the plan cannot tell. A run that fails after creating a new template deletes it, with the Pre-fill Template Flow Tool Kit made for it (the report's `prefill_template_id`), so no half-built template is ever left; a rebuild that fails says so, and the fix is to correct the plan and run it again, never to patch the template by hand.

**The build's own question is printed, never written by you.** In Claude Code the command without `--asked` writes nothing, says so on its first line, **exits 4 (asked: not a failure, nothing to fix, retry or work around)** and prints `ask`: the org, the form, its pages, what styles the form saves (none unless asked: it takes the org's Form Style), whose look it has, and on a rebuild what that changes, and what it empties and what stays. Ask it as printed, in its own message, and end the turn; on a plain yes, run the same command with the `--asked` it gave. A plan, an org or a form that changed since is asked again: a text on the form that changed since, or a `build.wrote` changed by hand, is asked again too. The build reads the texts again before it writes, and stops and asks the same way (exit 4) when they are not what the question named; when it had written components by then, its first line names them. Chat's question, from its dry run, says the same.

**A component library match is asked in that one question, by name.** form-design draws each match as a suggestion over a section it leaves new (`library_match`), never swapped in. The question lists each ("Reuse your Home address for Address?"): the person answers them all in the same yes. Run with `--asked <id> --reuse <names>` for the ones the yes names (the component's name or label); every match not named is built new, and a plain yes reuses none. Nothing is reused without that yes, and a plan with no match is asked nothing more.

**A drawn plan is checked and redrawn first.** Beside a `design/review.html`, a real build runs form-design's `draw_plan.py` on the plan: an error in the design check stops the build, and the page is redrawn from what is about to be built. Say the report's `review_page` line in the reply: when the page changed, publish the canvas again and name what changed; when it could not be redrawn, say it is older than the build. **What the canvas showed is what is built:** whatever the plan changes from the plan the canvas was last drawn from (`design/project/plan.json`, kept by form-design), the build question names, in chat and in Claude Code, one line each under "Changed since the canvas you approved" ([scripts/canvasdrift.py](../scripts/canvasdrift.py)). A change the build needs goes in the design and is drawn before the question, never made after the yes to the canvas.

The report lists the build mode, what was created, updated and deleted, the rules counted in the org against the plan, the header, the styles, the **setup** the org still needs, and the **handoffs** to other skills; in records mode also `convert_later`, `left_out`, `complete` with the `missing_questions` (each named in the reply when there are any) and the `follow_ups` for Claude Code.

## After the build: check it

A real build ends with the **rendered check**: it opens the built form headless, signed out, walks every page and rule, and compares what draws with the plan. **Open the reply with the report's `result` line, every time**, beside the round trip's count, and name every problem and everything not verified. Read [references/rendered-check.md](rendered-check.md) before the first build: what it opens, its three results and what each one means. Give the build command a 10 minute timeout.

- **Passed** is the only result called done.
- **Failed** (the command exits 1): the records are written and the form is wrong. Fix what it names and rebuild; the check runs again. Never call that draft built.
- **Not verified** (no browser, no public page, chat, or part of the form out of reach): say so first, then the report's `before_you_share_it` steps ("Check it in Preview Form before you share it: ...").

**Then the component library.** The the org's component library, when it has one, holds what was just created: after a successful create of a component (record or metadata) or a field, run ftk-design-system's `python3 scripts/org_components.py add-built built.json --library <the library's current files> --out <folder>` and publish the changed files it lists to the same artifact (its `references/org-components.md`, What a build creates). No read of the org, and never a refresh: that runs only when the person asks.

A template is not done until the rendered check and all three of these pass.

1. **Round trip.** `python3 scripts/roundtrip.py _forms/<slug>/plan.json --org <org-alias>` reads the built template back and compares it with the plan, field by field: switches, header, pages, sections, frames, rules, and inside each form every field's name, order, widths, required, label, hidden label and consent wording. It must print `0 mismatches`. What a records-mode build left out until deployed (the new fields and every rule that reads one, recorded in the plan's `build.left_out`) is listed on its own, never as a mismatch, and so is a planned picklist value the org lacks for the form's record type (listed as waiting for Setup: the form already lists it, so it shows once added, with no rebuild). It also catches an edit made in Form Builder since the build, which the next rebuild would erase.
2. **Walk every rule both ways.** A passed rendered check has done it. Otherwise, in the template's Preview Form, answer each controlling question both ways and watch its page, section or field appear and disappear. Count them against the plan. In Claude Code with a headless browser, do it there; otherwise ask the person to, and list the rules to walk.
3. **Look at it.** Walk every page in Preview Form at desktop and phone width: the banner with its logo, section headers and frames, widths, button labels and placement. Reset Form Cache in Form Builder first if any metadata changed.

Python 3 standard library only. Run the scripts by their path in this skill folder.
