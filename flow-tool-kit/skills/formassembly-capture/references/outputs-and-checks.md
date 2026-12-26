# FormAssembly account capture: what each step writes, why, and what verify.py enforces

The files the run writes, why the capture is shaped this way, and the checks `verify.py` enforces. SKILL.md holds the run and its rules.

## What each step writes

| File | From | Holds |
|---|---|---|
| `inventory.csv` | collect.py | Every form: responses, last modified, last response when known, status and its basis, connectors |
| `archive/<id>/form.html`, `aliases.html` | collect.py | The form markup (API definition, public page or export) and the alias page when exported |
| `archive/<id>/connectors.json`, `connector-<type>-<id>.html` | collect.py, unpack.py | The connector list, and each Salesforce connector's read-only page when captured |
| `archive/<id>/api-*.json`, `settings.json` | collect.py (form-migrate's reader) | The API responses, and the settings the definition carries (the after-submit redirect, notifications) |
| `kept.txt` | build.py | The forms built in the last build |
| `archive/<id>/logic.md` | build.py | Settings, prefill lookups (match rule, outcomes, repeating section filled), calculations with variables shown as fields, repeating sections, every Salesforce step with match rule and field sources, show/hide rules. Field ids replaced by labels; fields that share a label carry their section |
| `archive/<id>/mapping.csv` | build.py | Every prefill and submit mapping, one row each |
| `archive/<id>/ir.json` | build.py | form-migrate's form description (with calculations and repeat flags) plus prefill lookups, extra submit connectors and settings |
| `account-map.md` / `.json` | account_map.py | Form-to-form hand-offs with the parameters passed, the URL parameters each prefill expects, which forms read, create and update each object, shared component candidates |
| `flow-plan.md` / `.json` | flow_plan.py | The account's conversion rules in controller order (packaged, new, related rows, side records, payment), the forms using each, match rules, record types, order conflicts and steps to drop; the controller choice; each form's rules; shared prefill flows by entry record with each form's extra lookups |
| `archive/<id>/summary.md` | step 8 | Purpose, plain rules and the rebuild checks, checked |
| `pages/` | render_pages.py | Account overview and one analysis page per kept form |

## Why it is shaped this way

| Constraint | Consequence |
|---|---|
| The API's connector definition is one stored string whose contents are not documented | Connector mappings come from the read-only view page; the API list only tells which connectors exist |
| A connector page loads each object's mappings only when it is opened | The browser step opens every object before saving; an exported page saved with objects collapsed fails verify |
| Prefill setup pages print the secure-parameter secret key | Every capture blanks it; verify fails if one remains |
| A plain fetch of a connector page looks complete and is not | verify fails a connector under 2 KB or with objects left collapsed |
| FormAssembly's error page is a normal 200 response | The browser step counts a page as failed only when its title says so |
| The token must never reach a file | It is read from the plugin setting or the environment per request; verify scans every captured file for it |
| Responses are respondents' personal data | None is read by default. With `--response-check`, one row per used form, of which only the submission date is kept, in memory |

## Checks verify.py enforces

A form page with no fields; show/hide rule counts that changed on disk; a Salesforce connector with no page (GAP, or FAIL with `--require-connectors`), with objects still collapsed, under 2 KB while enabled, or with a capture error; any secret key; the access token in any file. These are the ways a capture loses data without an error.

## The statuses

A form's status uses a 12-month window ending on `--today` (default: the day of the run), so the same capture always gives the same list.

| Status | Meaning |
|---|---|
| active | At least one response in the window: from `forms.csv` in an export, or through the API with `--response-check` |
| inactive | Responses, none in the window |
| never used | No responses at all (from the response counts, which carry no answers) |
| check | Has responses, and when it was last used is not known. Through the API this is the default for every used form |

## Why no answers are read

A response in an organization's FormAssembly account is its respondents' personal data. The API gives each form's response counts without answers, but no last-response date; the only dated call, the response export, returns whole responses, and FormAssembly documents no count-only or date-only version of it. So by default `collect.py api` reads counts only: a form with no responses is "never used" and every other form is "check".

## How many flows a rebuild takes

FormAssembly runs one prefill and one submit connector per form; Flow Tool Kit shares conversion flows per object and prefill flows per entry record. The flow plan is where that translation happens: twenty-odd submit connectors with almost as many different object sequences typically become a few dozen shared rules, several of them packaged, and the prefill connectors collapse to a handful of prefill flows.

The packaged rules take their answers through Form Template Mapping on a paid org and through the flow's Transform on a free one ([../../shared/standards/mapping-preference.md](../../../shared/standards/mapping-preference.md)).
