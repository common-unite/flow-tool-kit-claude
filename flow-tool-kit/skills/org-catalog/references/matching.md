# Matching a section against the catalog

How `catalog.py match` decides that a section of a new design looks like something the org already has, and what it hands form-design. The code is `scripts/ocmatch.py`; its tests are in `tests/`.

**Contents**

- Running a match: reuse, extend or new
- The measure
- What a component is compared on
- What it hands form-design
- Asking
- Recommending a shape

## Running a match: reuse, extend or new

form-design runs this for every section of its plan, before drawing components into the design.

```bash
python3 scripts/catalog.py check ftk-catalog/<customer>/catalog.json --org-id <org Id> [--my-domain <address>]   # exit 0 fresh, 2 stale, 3 another customer or org
python3 scripts/catalog.py match ftk-catalog/<customer>/catalog.json plan.json --out match.json
```

`match` refuses a catalog older than 24 hours (exit 2): take the catalog again. A section matches an existing component when they share at least 80% of the larger set of fields, counted twice: with labels and with labels ignored. It compares each component on its own fields together with the components placed inside it, and, for a component with a Form Template Mapping, on the Form Submission fields its map writes, so a free-edition design on Form Submission fields still finds a Contact form mapped to them. The measure and its edge cases: [The measure](#the-measure), below.

form-design's library check before a first canvas compares in meaning as well (`ocmatch.meaning`, issue 635): a question is held by the same field, or by a field on the same object that asks the same thing, read from its label and API name (Contact1_ and Contact2_ dropped; a generic Text Question by its label only). A Full Name is held by a First Name and a Last Name, and a label asking two things ("Organization and relationship to you") holds either, never both: a field matched in meaning holds one question of the section, so two questions (Home phone, Work phone) never share one answer field. Its score is the smaller of the share of the section's questions held and the share of the component's fields used.

For each section with a candidate, `match` writes a reuse question that names the component, its shape, its fields and where it is used; every section, matched or not, gets a shape recommendation (`shape` in `match.json`). On a design, draw each recommendation and ask the reuse questions together after the draft: they block the build ([../../shared/standards/asking.md](../../../shared/standards/asking.md), What blocks the build). Multiple choice, each answer recorded in the design plan:

> 1. 'Your details' matches your component Household Contact (every field this section needs; used in 2 templates). Use it here?
>    A. Reuse Household Contact as it is (recommended)
>    B. Build this section new
>    Other: ...
>    Additional information (optional): ...
> 2. 'Where you live' matches your component Mailing Address, which lacks Neighborhood. Use it here?
>    A. Extend it: a new version with Neighborhood; the original stays as it is (recommended)
>    B. Reuse it as it is, without Neighborhood
>    C. Build this section new
>    Other: ...
>    Additional information (optional): ...

**The shape is not a question by default.** On a single first form, take the recommended shape for every section and state it in one plan line ("New sections are built just for this form; they can be shared later."). Record it in `shape_asked` with an empty `question` and the recommendation as the `answer`. Ask how sections are shared only on a signal: the person says they need several related forms ("five grant applications"), or they finish one form and start the next. Then ask how the new form connects to the forms already built, multiple choice ([asking.md](../../../shared/standards/asking.md)).

- **Never decide silently.** A match is a question, never a decision. Every `decision` in `match.json` starts empty, and a question with no answer stays unanswered: the next skill stops on that section until the person chooses. Hand the matches on to it (load `flow-tool-kit:form-design` for a form, or `flow-tool-kit:build-form-component` for a component on its own, with the Skill tool; in chat, read its SKILL.md), which asks reuse, extend or new by name.
- **Recommend the shape, with the reason, and take it as the default** ([../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md)). **JSON on the section** is the default for a new section: the easiest, and it cannot conflict with a shared component. **Record** only when reuse is known at design time: the design asks the same questions in more than one place (a section and a Repeater, several sections, several forms in the plan) or the org already has them built in place on other templates; one record component is built right away and every place references it. **Metadata** is not recommended for new work: it comes later through convert-to-metadata once the work is final, or when the person asks. A reused component keeps its shape and an extended one keeps the original's. Reuse found later is consolidated then, never guessed up front.
- **Reuse** puts the existing component in the section as it is, in its own shape. **Extend** makes a new version of the named component with the added fields, and this section uses the new version; the original is never changed, so every template and component that uses it (the question lists them) keeps working as before. **New** builds the section on its own.
- A section with no component match but the same design already built in place on other templates is listed too: build it new here, or make one shared component.
- Never change a design to force a match. Layout and styling are not scored.

## The measure

For two sections, take the fields both have and divide by the size of the larger section. Count it twice:

- **with labels**: a field counts only when object, field and label all agree;
- **by field**: labels ignored, so a field the other section relabelled still counts.

A pair is a match at **80%** on either count (`--threshold` changes it). Both numbers are reported, so the person sees why.

| Design | Existing | By field | With labels | Match? |
|---|---|---|---|---|
| First name, Last name, Email, Phone | the same four, Phone labelled Business Phone | 100% | 75% | Yes |
| Street, City, State, ZIP, Neighborhood (new field) | Street, City, State, ZIP | 80% | 0% (all relabelled) | Yes, extend |
| Three emergency contact fields | four, one of them extra | 75% | 75% | No |

Rules that keep it honest:

- **Fields are compared by object and field**, ignoring the package prefix and its `*__` placeholder, so `Form_Submission__c.Email__c` in a plan equals `FlowToolKit__Form_Submission__c.FlowToolKit__Email__c` in the org. The one exception is a twin pair (your Submitted_By__c beside the packaged FlowToolKit__Submitted_By__c): those stay two different fields.
- **A generic answer slot** on Form Submission (Text Question 1, Yes No Question 3 and the like) holds a different question on every form, so its label stays part of its identity even when labels are ignored.
- **A new field** (a design field with no Salesforce field yet) counts toward the larger section and never matches.
- **A hidden record Id field** is plumbing and is left out of both sides.
- **Layout and styling are never scored.** A design is never changed to force a match.

## What a component is compared on

- **Its own fields plus the components placed inside it**, up to three levels, so a Volunteer Profile that places Mailing Address is compared on both.
- **Its Form Template Mapping**, when it has one: the Form Submission fields the map writes, each with the label of the field that feeds it. This is how a free-edition design (questions on Form Submission fields) finds a Contact form mapped to those same fields. `compared_on` says which view matched.

## What it hands form-design

`match.json`, one entry per design section:

| Key | What |
|---|---|
| `candidates` | Up to three components, best first (with the plan's `intake.objects` named, one on a target object first: the org built it for the records this form writes; then one that covers every design field before one that would need extending; then the higher score). Each has `component`, `label`, `kind`, `packaged`, `object`, `on_target`, `compared_on`, `by_field`, `exact`, `fit`, `fields`, `design_adds`, `existing_only`, `relabelled`, `lookup_field`, `templates`, `inside_components`, `where_used` |
| `fit` | `covers`: the component has every field the section needs (reuse fits). `extend`: the section adds fields (`design_adds`), so reuse would drop them and extend would put them in a new version of the component |
| `similar_sections` | Repeated template sections (built in place, not as components) that match this section |
| `question` | The reuse question, multiple choice ([../../shared/standards/asking.md](../../../shared/standards/asking.md)): names the component, its fields, its shape and where it is used, then lettered options with the recommended one first, Other and Additional information. Empty when nothing matches and nothing repeats |
| `shape` | `{recommended, why, question, answer, note}`: the shape (metadata, record or JSON) for this section if it is extended or built new, and the reason. On a single first form it is the default, not a question: `question` is empty, `answer` is the recommendation and `note` is the one plan line that states it. Ask about sharing only when several related forms are coming |
| `also_in_design` | The titles of the other sections in the same design that ask these questions (the same fields at the threshold, or the same plan `component` key): reuse known at design time |
| `decision` | Always empty. The person decides |

## Asking

Ask the reuse questions together, after the draft ([../../shared/standards/asking.md](../../../shared/standards/asking.md)), each with a recommendation for reuse, extend or new. Record each answer in the design plan, and the shape default in `shape` and `shape_asked`; never default to reuse because the score is high. A reuse question with no answer stays unanswered: form-design draws the recommendation (`asked.recommended`, `answer` empty) and warns, and build-template and build-form-component stop on that section until the person chooses. A block that is not in a form-design plan (a component on its own, a Repeater's row, a Table's row form) is offered reuse, extend or new by build-form-component: hand it over (load `flow-tool-kit:build-form-component` with the Skill tool; in chat, read its SKILL.md), which asks the question by name and records the answer.

- **Reuse**: the section shows the existing component.
- **Extend**: a new version of the named component with `design_adds` added, used by this section. The original is never changed, so everything in `where_used` keeps working as before; the question names those places so the person sees what stays as it is.
- **New**: build the section on its own.

## Recommending a shape

Every section also gets a shape recommendation, from the component shapes standard ([../../shared/standards/component-shapes.md](../../../shared/standards/component-shapes.md)):

| Section | Recommended | Why |
|---|---|---|
| Matches a component it can reuse as is | As for a new section (the rows below) | Reuse keeps the component's own shape, and the question says which; the recommendation is for building new instead |
| Matches a component it would extend | The original's shape | A new version stays in the original's shape: a metadata component's new version stays version controlled, and one deploy still reaches every form that uses it |
| New, and the same design asks the same questions elsewhere (another section or a Repeater with the same fields, or a section the plan points at the same `component` key) | Record | Reuse is known at design time: one record component, built now and referenced by every place, keeps them in step (`also_in_design` lists the other places) |
| New, and the same questions are already built in place on other templates | Record | The org already repeats them, so one record component built now can be referenced by each |
| New, and nothing else asks it | JSON on the section | The default: simplest to build and change, and no shared component can conflict with it. Reuse found later is consolidated then |

Metadata is never recommended for a new section: it comes later through convert-to-metadata once the work is final, or when the person asks for it. The question always offers the other two shapes, and the answer is the person's. Changing an existing component's shape is a separate question.

When a section has no component match but `similar_sections` shows the same design built in place on other templates, ask whether to build it new here or make one shared record component that all of them use. The recommendation is the record component, because the reuse is already known; building it in place as JSON here is still the person's call, and the existing copies can be consolidated later.
