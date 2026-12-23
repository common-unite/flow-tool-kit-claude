# plan.json: components and emails

The rest of [plan-format.md](plan-format.md), on a page of its own so each prints whole in one command.

## Components

| Key | Rule |
|---|---|
| `decision` | `reuse` (an existing component, `name`), `extend` (a new version of `name` under its own `new_name`, plus `add_fields`; the original is untouched), `update` (changes `name` in place for everyone using it; see below), `shared-new` (a new shared component, built first), `form-only` (questions only this form asks: JSON on its section, or a one-off component when `shape` says `record` or `metadata`), `flow-section` and `custom-lwc` (with `build`), `shared-record` (written only by build-template's review pass) |
| `shape` | How the component's questions are stored (the component shapes standard, `component-shapes.md`): `metadata` (a custom metadata component), `record` (a Form Component record) or `json` (questions on this section only). The person's choice: `json` only with `form-only`; `shared-new` and `extend` are `metadata` or `record`; `reuse` and `update` keep the existing component's shape (the catalog's `shape`); `shared-record` is `record`; `flow-section` and `custom-lwc` have none. A plan written before shapes has none: readers then build `form-only` as `json` and `shared-new`, `extend` and `shared-record` as `record`, and say so |
| `shape_asked` | `{recommended, why, question, answer}`: the recommendation with its reason, and the answer. On a single first form the shape is not asked: `question` is empty and `answer` is the recommendation, stated in one plan line. Asked only on a signal of several related forms. Required whenever `shape` is set on `form-only`, `shared-new` or `extend`; `answer` equals `shape` |
| `catalog_match` | `{name, why}` whenever the org catalog has a matching component |
| `library_match` | form-design's run only: the component library's component that holds this section's questions in meaning (the same field, or one on the same object asking the same thing: a Full Name held by First and Last Name), `{name, label, why, score, overlap, question, answer}`; `score` is the smaller of the share of the section's questions held and the share of the component's fields used, suggested whenever every question is held, one at 0.8 or more first: a component that only asks more is asked about too, with its score, never left out. A suggestion: the section stays new and the canvas names it; build-template's one build question asks `question` ("Reuse your <Component> for <section>?", then what it changes: how it words a question, what it makes required or leaves optional, and what it also asks). One component may be suggested for several sections. `answer` is `reuse` only when the yes named it, else `new` |
| `library_closest` | form-design's run only, on a section with no `library_match`: the best candidate it looked at, `{name, label, score, overlap, why_not}` ("4 of 4 questions, 4 of its 6 fields"; why it said no), also written into `reason` as "closest: ..., not used because ...". It never holds every question of a section it could be used for: such a one is a `library_match` |
| `asked` | `{question, recommended, answer}`: the reuse question, the recommendation drawn and the person's answer. Required with `catalog_match`. `answer` is empty until the person answers: the draft draws `recommended` (equal to the decision) and build-template refuses to build it. The answer matches the decision: reuse, extend, update (or "update the shared component"), or new for `shared-new` and `form-only` |
| `usage` | For `update`: `{"status": "complete", "consumers": [every template and component that uses it]}`. The update question names every consumer |
| `shared_change_reason`, `changes` | For `update`: why the shared component changes, and the change itself (its diff) |
| `packaged` | `true` for a packaged component (also read from `catalog_match.packaged` or `editable: false`). A packaged component is never updated, only extended |
| `object` | The object the component is built on |
| `form_template_mapping` | Paid orgs, a component on another object: `{"apply_to": "<all records, or a Form Submission lookup such as FlowToolKit__Account__c>", "fields": {"<field>": "<Form Submission field>"}}` |
| `build` | `build-flow-section` or `build-custom-lwc` for those decisions |
| `design_file` | For `extend`: the component's export from Form Builder (Export), saved beside the plan, when the org's copy cannot be read (chat with no org connector). build-template builds the extended copy from it |
| `what_it_does` | For a Flow Section or custom LWC: one sentence the canvas shows |

## Emails

```json
"emails": {
 "letterhead": {"org": "Riverside Community Garden", "tagline": "...", "address": "...", "email": "volunteer@example.org", "site": "https://www.example.org", "site_label": "example.org"},
 "sample_merge": {"FlowToolKit__Contact1_First_Name__c": "Jordan"},
 "confirmation": {"name": "Volunteer_Application_Confirmation", "subject": "We received your application, {{FlowToolKit__Contact1_First_Name__c}}",
                  "heading": "Thank you for applying", "body": ["...", "..."], "button": {"label": "See the volunteer calendar", "url": "https://www.example.org/volunteer"}},
 "resume": {"name": "Volunteer_Application_Resume", "subject": "...", "heading": "...", "body": ["..."],
            "button": {"label": "Continue your application", "url": "{{FlowToolKit__Internal_Resume_Link__c}}"}}
}
```

`saved` has the same shape as `resume` and is used on an ordinary form with Save Progress on. Merge fields are `{{Field__c}}` on the Form Submission; the template gets Lightning merges and the canvas the sample values. No relationship merges (`Form_Template__r.Name`).
