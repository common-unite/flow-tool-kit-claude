# The run, and the three checks after it

What a run writes, what a slow org prints, how a drawn plan is redrawn, and the checks after the build. The commands are in SKILL.md, step 5.

## A slow org is never a silent one

While it runs, the build prints one line per stage on stderr (`build-template: reading the picklist values of ...`). Every call to the org has a time limit: a read with no answer in 120 s is tried once more, a write with none in 300 s is never sent again (it may have been saved).

Either way the build stops with words that name the call and what it wrote before it. Say those words as they are; on a write, read the org before building again. `FTK_ORG_CALL_SECONDS` sets another limit for an org known to be slow.

## What a run writes and keeps

- **The first run** writes `build.template_id`, `build.key`, `build.prefix` and `build.form_ids` back into `plan.json`, so every rebuild updates the same template and keeps every generated name.
- **Later runs** update the template and pages in place, delete pages the plan dropped, and recreate every section.
- **A text an earlier run wrote** (`build.wrote`), that nobody changed since and the plan no longer has, is emptied, and no other: the printed question names each one, and each that stays and why, as the form is read then, and the build's report says what it did. The dry run's `empties` reads no org: it names each, or says that the plan cannot tell.
- **A run that fails after creating a new template** deletes it, with the Pre-fill Template Flow Tool Kit made for it (the report's `prefill_template_id`), so no half-built template is ever left.
- **A rebuild that fails** says so, and the fix is to correct the plan and run it again, never to patch the template by hand.

## The build's own question

Its `ask` names:

- the org, the form and its pages;
- what styles the form saves (none unless asked: it takes the org's Form Style) and whose look it has;
- which questions save on fields the org already had, and the permission sets that open them;
- on a rebuild what that changes, and what it empties and what stays; and, from the org as it is just before the question, every value that will differ, each question that moves, saves to another field or goes, how to get back to the form as it is now, and what a reused component shows otherwise than the design ([scripts/formchange.py](../scripts/formchange.py), the list chat's question has too).

**It is asked again** when the plan, the org or the form changed since: a text on the form that changed since, or a `build.wrote` changed by hand, is asked again too. The build reads the texts again before it writes, and stops and asks the same way (exit 4) when they are not what the question named; when it had written components by then, its first line names them. Chat's question, from its dry run, says the same.

A note on a picture or on the emails that the form's last question gave in the same words (`build.told`) is not given again.

## A component library match is asked in that one question, by name

form-design draws each match as a suggestion over a section it leaves new (`library_match`), never swapped in. Nothing is reused without that yes, and a plan with no match is asked nothing more.

- **A match of 80% or more is the recommendation, and a plain yes reuses it:** the question names the component, its score, the questions it adds and every optional one it makes required.
- **"Build Address new" in place of a yes:** run the same command again with `--new "Address"` (once for each), and ask the question it prints; with `--asked`, give the same `--new`.
- **A weaker match** is only named ("Reuse your Home address for Address?") and built new. They name it in place of a yes: the same command with `--reuse <names>` (the component's name or label) and no `--asked`, and the question it prints; its yes goes with both.
- **A form that is in the org already** keeps its sections: there every match is only named.

## A drawn plan is checked and redrawn first

Beside a `design/review.html`, a real build runs form-design's `draw_plan.py` on the plan: an error in the design check stops the build, and the page is redrawn from what is about to be built. Say the report's `review_page` line in the reply: when the page changed, publish the canvas again and name what changed; when it could not be redrawn, say it is older than the build.

Whatever the plan changes from the plan the canvas was last drawn from (`design/project/plan.json`, kept by form-design), the build question names on either surface, one line each under "Changed since the canvas you approved" ([scripts/canvasdrift.py](../scripts/canvasdrift.py)).

## The report

It lists the build mode, what was created, updated and deleted, the rules counted in the org against the plan, the header, the styles, the **setup** the org still needs, and the **handoffs** to other skills. In records mode also `convert_later`, `left_out`, `complete` with the `missing_questions` (each named in the reply when there are any) and the `follow_ups` for Claude Code.

## Then the component library

The org's component library, when it has one, holds what was just created: after a successful create of a component (record or metadata) or a field, run this, and publish the changed files it lists to the same artifact (its `references/org-components.md`, What a build creates):

```bash
python3 ../ftk-design-system/scripts/org_components.py add-built built.json --org <the org's Id> --library <the library's current files> --out <folder>
```

No read of the org, and never a refresh: that runs only when the person asks.

## The three checks after it

A template is not done until the rendered check and all three of these pass.

1. **Round trip.** This reads the built template back and compares it with the plan, field by field: switches, header, pages, sections, frames, rules, and inside each form every field's name, order, widths, required, label, hidden label and consent wording. It must print `0 mismatches`:

   ```bash
   python3 scripts/roundtrip.py _forms/<slug>/plan.json --org <org-alias>
   ```

   - What a records-mode build left out until deployed (the new fields and every rule that reads one, recorded in the plan's `build.left_out`) is listed on its own, never as a mismatch.
   - So is a planned picklist value the org lacks for the form's record type: it is listed as waiting for Setup. The form already lists it, so it shows once added, with no rebuild.
   - So is a question a reused component draws wider or narrower than the canvas: the component keeps its own widths, so there is nothing to fix. Say each line it prints in the reply.
   - It also catches an edit made in Form Builder since the build, which the next rebuild would erase.
2. **Walk every rule both ways.** A passed rendered check has done it. Otherwise, in the template's Preview Form, answer each controlling question both ways and watch its page, section or field appear and disappear. Count them against the plan. In Claude Code with a headless browser, do it there; otherwise ask the person to, and list the rules to walk.
3. **Look at it.** Walk every page in Preview Form at desktop and phone width: the banner with its logo, section headers and frames, widths, button labels and placement. Reset Form Cache in Form Builder first if any metadata changed.

Python 3 standard library only. Run the scripts by their path in this skill folder.
