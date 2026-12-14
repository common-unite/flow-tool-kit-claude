# Build Template: common mistakes

Read this before reporting a build done. Each row is a mistake seen on a real build and what to do instead.

| Mistake | Instead |
|---|---|
| Editing the draft in Form Builder during a review | Change `plan.json` and rebuild, or the next rebuild erases the edit (the round trip finds it) |
| Typing a page title or "Page 2 of 4" into a page for a request like "switch out the header" or "add a page title and numbering here" | It is the Stacked page header with merge fields: form-design's `planrules.header_edits` changes the plan, the canvas is drawn again, then rebuild |
| Building before the plan's new fields exist, or leaving their questions out of a draft | Ask once with `newfields.py --list`; on the yes `newfields.py`, deploy, then build. A draft without them only by the person's choice in Claude Code, named as not complete; in chat, every field has a home before the template is created |
| Patching a half-built template by hand | Fix the plan and rerun; in Claude Code a failed new template is deleted for you. In chat nothing is deleted: say what exists and what is missing, and go on only after a new yes |
| In chat, a request of your own, another order, a whole form in one call, or a second try after a refusal | `chatbuild.py next`, as printed, one request at a time (new fields: all together, in one message; a level's records: one collection call); a refusal is a stop |
| In chat, writing down a record's answer nobody read, or "built" in your own words | Run the read and save its answer; `chatbuild.py words` says what may be said. The scripts cannot see the connector, so an answer nobody read, its Id and SystemModstamp made up, would pass: writing one tells the person a comparison happened that did not, so never write one, and the person can see the form for themselves in Preview Form, whatever the comparison says. |
| Choosing the shape, or building every component one way | Build the shape the plan records; a shape never asked stops the build |
| Copying a reused component into a new record or JSON | Reference it: its API name, or `<Name>_v0` with its Id; only new or extended pieces are created |
| Deploying metadata other than the new fields, or stopping, in records mode | Build the record component, record `built_shape`, and name the deploy as a follow-up for Claude Code |
| Calling a Form Template reused | A template is one whole form; reuse is of the components placed in it |
| Extending a component by editing the original | `extend` builds a new version; changing the original is `update`, its own answered question naming every template it reaches |
| A form on Contact or Account with no Form Template Mapping, on either edition | Map every field in the plan's `form_template_mapping` |
| Turning on the Save Progress email in stages mode | Stages sends the resume button's email; the build keeps Save Progress email off |
| Making a theme for a brand, or overwriting the org's styles | Add-only Form Style defaults, the rest on the template's Style Overrides |
| A header component or logo field made for one org | The packaged Banner settings and the template's own Logo, Logo Override and Default Logo |
| Saying "built" from the report alone | The `result` line first, the round trip at 0 mismatches, every page looked at; while the check is not passed, the Preview Form steps too |
| Writing a field file or permission set by hand, or with a script of your own | `newfields.py`, for every field, in every skill |
| Asking again for the permission set or its assignment after a yes to the new-field list | One ask: the list names the fields, the permission set and who gets it |
| Creating a test submission, or sending an email, to prove a build | Never as part of a build: only build-email-templates proves an email, when the person asked for one, and it asks first |
| Using another name family than the one the person asked for | Propose the nearest usable one in one line, and wait for the yes |
| Sharing a section during the build because two forms have it | Build the shapes the plan names; after the build, offer consolidate-sections once (optional) |
