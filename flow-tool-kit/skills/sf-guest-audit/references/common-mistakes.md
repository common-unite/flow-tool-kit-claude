# Guest Exposure Audit: common mistakes

Read this before reporting an audit. Each row is a mistake seen on a real audit and what to do instead.

| Mistake | Instead |
|---|---|
| Judging a form by what it shows | List what the browser received: a hidden field is one console command away |
| Recommending "query fewer fields" first | The FLS Record(s) Sanitizer first: then the guest's permission sets decide, the normal way |
| Treating the sanitizer as a fix for a lookup by a link value | It strips fields, not records. Use a single-use token or a sign-in |
| Submitting a form to see what happens | Stop at the last page. Submit only with a yes, on a sandbox, with fake data |
| Editing a prefill link to test someone else's record | Never. The flow review finds that pattern from the metadata |
| Pasting captured values into the report | Field names and value kinds only. Captures stay in the project folder |
| Reading records to "see what is exposed" in the setup audit | Counts only. The object, the rule's criteria and the count say enough |
| Treating the package's guest rules or the guest save copy as findings | They are the expected setup ([references/safe-guest-setup.md](safe-guest-setup.md)) |
| Removing guest access before the form has been tested without it | Narrow, test as a guest, then remove |
| `--site` with part of a name | The exact name or the path; on a list of sites, ask which |
| Reporting findings from a run that says incomplete | Run it again first: a failed query is not a clean result |
| HIGH because a field is called Disability Status | Was it a real record's own value? `exposure.md` says; a default or empty value is LOW |
| "0 findings, so it is safe" | The checks are patterns. A pass with no prefill link never sees a prefilled record; the flow review needs every guest flow |
| Pointing the pass or the probe at a site you are not authorized to test | Only your client's site, named, with their authorization; a sandbox first |

## Done when

SKILL.md, Done when, in full

- The interview answers are recorded in the plan, with authorization confirmed.
- Every named form and prefill link has a row in `exposure.md`, or a note why it could not run (sign-in, bot protection, no browser).
- With metadata: `flow-review.md` covers every guest flow, and `findings.md` exists for the org.
- `guest-report.md` gives each form or flow its severity and exact fix, the sanitizer first where a flow sends whole records, and every HIGH and MEDIUM was put to the person, consequence first.
- Anything not run or not read is said, not guessed. After fixes, a second pass shows the findings gone.
