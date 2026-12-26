# The rendered check

A build that matches its plan record by record can still draw the wrong choices, no amount buttons, or an error for a visitor. So every real build ends by opening the form the way a visitor does and comparing what draws with `plan.json`. It runs by itself; to run it again:

```bash
python3 scripts/rendered.py _forms/<slug>/plan.json --org <org-alias> [--url <the form's own public address>]
```

It writes `rendered.md` beside the plan (the verdict on its first line) and `build.rendered` in the plan, which the round trip says too.

## What it opens, and how

| What | Opened with | Checked |
|---|---|---|
| The form, signed out: the address given (`--url`, or `--form-url` on the build), else the form page of each active site, else the embed page | sf-guest-audit's `guest_pass.cjs` | Every question with its label and its choices (values and order), the amount buttons, every section title and table column, each page's own words and the footer, every component name (no "Form Name is Not Valid"), and every page, section and field rule answered both ways |
| Each heading, on the same page | The same pass | Whether its words can be read on what is really behind them (a heading on a picture is not measured) |
| The same address, 1440 and 390 px wide | [../../shared/browser/render_check.cjs](../../../shared/browser/render_check.cjs), this plugin's own copy of the render check build-site-pages runs, so it works with Flow Tool Kit alone | Sideways scroll, broken images, empty components |
| `design/review.html`, redrawn from the plan that was built | form-design's `check_render.cjs` | It opens clean. A page older than the build is a failure |

A footer with a merge field in it is not compared.

It never signs in, never submits, and refuses every request that would save. It types fake data only. It runs only in a sandbox or scratch org, with Node and Playwright's Chromium (`npx -y playwright@1.47.2 install chromium`, once).

## The three results

| Result | When | What to do |
|---|---|---|
| **Passed** | Everything opened and matched | Say it in one line |
| **FAILED** | Anything differs, each named | Fix the plan and rebuild; every rebuild redraws the review page and checks again. A question that does not show signed out is often a new field the site's guest user cannot read: ask, assign the permission set (flow-access-fix), and run the check again |
| **Not verified** | No Node or browser, no org, chat, no public page shows the form, a form that is not public, or part of the form out of reach (a Flow or LWC section's inside, a Table's add and edit window, a repeating row that starts closed, a required file upload, a rule on a calculated or prefilled field) | Say what was not seen, and the Preview Form steps for it. What did open and match is said too |

- A form with autosave on is opened and read, and nothing in it is answered. In stages mode each stage opens from the overview, so a rule that reads an answer given in another stage is not verified.
- A refused command, or a browser that will not start, is a result to report, never something to work around.
- In chat there is no browser: the line is "Not verified", with the Preview Form steps.
