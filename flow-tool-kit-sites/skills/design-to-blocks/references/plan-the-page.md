# Plan the page before drawing it

SKILL.md, step 2. A page's type, its visitors and its record states decide its blocks. Found out while drawing, or after the build, each one means drawing the page again. So `start_site.py` takes them first and writes nothing while one is open.

## The four facts

Take each from the request, the org or the project; ask only what is left, in step 1's one message, with your recommendation filled in.

| Fact | Values | What it decides |
|---|---|---|
| Page type | `one page`, or `record` (one page for each record) | A page that opens from a card is a record page. **LWR has one page for each object and no page variations**, so every record of that object uses it |
| Who sees it | `visitor` (not signed in), `member` (signed in), `both` | What the guest must be able to read; a members-only page gets Requires Login in the build |
| Site type | `lwr`, `aura`, `not-sure` (as LWR) | How it is drawn |
| Record states | `states Open/Full/Closed/Past`, or `one state` | One artboard for each state, and the Visibility rules that make it |

```bash
python3 -I scripts/start_site.py --slug <slug> --title "<Organization>" --site-type lwr --page home="Home" --page fund="Fund page:/fund/:recordId:<Object_API_Name>" \
    --plan home="one page, visitor" --plan fund="record, both, states Open/Closed" \
    --section home="copy: what we fund: block" --section home="records: the open funds: repeater" \
    --section fund="records: the fund's promise: block" --section fund="input: apply, while it is open: form"
```

## Each section: what it does, then the feature

Say first what the section does for the reader, then pick the feature that does it.

| It | Feature | Take it when | It cannot |
|---|---|---|---|
| shows **records** | `repeater` | several records, each a card | filter on the signed-in person or through a lookup; hide the heading above it when it is empty |
| | `record card`, `block` | this page's own record, its fields as `{{Field}}` | read a rule through a lookup; drop a Facts row whose value is blank |
| takes **input** | `form` | a Form Template: an application, a registration | exist before its template does |
| | `flow` | a screen flow the org has | |
| | `component`, or a card or block whose button opens a form | a short form that saves one record | open for a visitor from any block but a Record Card on LWR |
| shows **copy** | `block`; `html` last | words and pictures that are the same for every record | jump to a place on the page |
| any of them, with live behavior no block has | `component` | a chart, a calculator, a search over a list, a list by the signed-in person that a formula cannot give | be drawn as it will look: say it needs its own build (`flow-tool-kit:build-custom-lwc`) |

**Workarounds that need a field in the org** (part of the plan, since someone has to make the field):

- a rule or a filter on a parent's value: a formula field on the page's own object;
- the signed-in person's records: a checkbox formula, filtered with `isTrue`. Owner and other lookups that can point to more than one object show nothing on a card: a text formula;
- a Facts row that is sometimes blank, or a date in words: a text formula that always says something;
- a heading or number over a list that may be empty: a count field on the page's record, and a rule on it.

Filter on a standard field where one does the job: every org has it.

## The states of a record

Write each state's values in `_design.states[].record` and the rule on each block that differs ([page-json.md](page-json.md), Visibility). The page's own artboard keeps every block; each state's artboard shows only what its record shows.

- **A button that depends on the state is two blocks, each with its rule:** Apply while open, "Applications closed on ..." when not. Put both in one section, so no empty section is left.
- **The past and the empty state are states too:** what a visitor reads when nothing is open.
- **A record with no photo:** `{{Photo__c}}` with a fallback block under the opposite rule (`BLANK`).

## Words and settings that go wrong later

- Copy is written for the person reading it. A visitor's page never says "your application"; a page for both says it in a block with a `User.IsGuest` rule.
- A form a visitor saves needs a confirmation message, and create access for the guest: say so with the plan.
- A form a button opens (`recordForm`) is a Form Component: it must be in the org the page goes to.
- What sits in the header or footer has one set of settings for every page.
