# After the first canvas: the rest of ftk-start's run

Read after a form's first canvas is drawn ("All sections drawn"), for a request that is not a first canvas, and in Claude Code before the design starts. In chat nothing here is needed before the first canvas: the fast path is [first-canvas.md](first-canvas.md).

**Contents**

- Show the plan
- Draft first, then only what blocks the build
- Confirm, don't ask
- Setup answers
- Brand kit
- The component library after the first canvas
- Org type and the conversion extension
- A guest or portal audience
- Design systems
- Building practices
- What chat builds
- What each surface does
- Done when

## Show the plan

State a short plan in plain words: one line per step, its result and where it runs (chat or Claude Code), from the routing table ([routing.md](routing.md)). It comes after the reply's printed first line and invites corrections; on a clear request the first step starts in the same reply. The only answers to wait for before the plan are step 2's (the look of a source form, or an open request's use) and a fillable PDF's read in the same message. An example: [building-practices.md](building-practices.md), The plan.

**Run the skills in order,** each loaded before its step starts (routing.md, The rest of this plugin). After each step, show what it produced in a few lines and carry on; stop for an answer only where the build is blocked, or where a change in the org needs its yes. Nothing reaches the org until the person has seen the design.

## Draft first, then only what blocks the build

In chat: [first-canvas.md](first-canvas.md).

In Claude Code: `flow-tool-kit:form-migrate`, then `flow-tool-kit:form-design`. Whatever a complete Form Template needs that the source, the brief, the org and the project config did not give is taken as form-design's recommendation, without asking, and written to the plan's `intake` as a default taken. Two things are never assumed: the look of a source form (`intake.source_fidelity`) and the confirmation of a fillable PDF's read.

Then show the draft and list every one of those as an assumption the person can correct in a line. **Ask only what blocks the build**, after the draft and only when it is real for this form: the list, with what refuses each one, is What blocks the build in [../../shared/standards/asking.md](../../../shared/standards/asking.md). New fields are the build's own yes, and a placeholder in an email is asked when the emails are built.

- No round of questions about the gaps before the draft, none after it. The brand kit included; only what stops the source or the org from being read is asked earlier.
- Nothing blocks: end on the draft, its assumptions and the next step in one line. The build itself is still its own yes (Changes in the org).

## Confirm, don't ask

Show what you extracted or planned for correction and go on: what the source, the org or the brief shows is stated, and house standards are applied. The edition, the audiences, which records the answers create, who signs and a choice between two valid designs are assumptions. A question that is asked is multiple choice, in the shape the asking standard gives. Examples: [building-practices.md](building-practices.md).

## Setup answers

Settle these only when the project config has no answer for this org, and never as a round of their own. Take each default (the brand kit has none), name the defaults in one line of the plan as assumptions the person can correct, and go on. None of them blocks a draft or the template's build. One that a later step cannot take as a default (the audience, when guest or portal access is set up) is asked when that step runs. How to reach the org is not among them: a login never comes through the conversation, even when the request names an org.

1. **Edition.** "Which Flow Tool Kit edition is this org on? A. Paid: forms on Contact, Account and your objects, mapped with Form Builder (recommended if you are not sure) B. Free: forms on Form Submission", then Other and Additional information. If they do not know, use **paid** and mark it `assumed` in the config.
2. **Audiences.** "Who fills in forms in this org? Pick all that apply. A. The public, on a site B. Signed-in site users C. Your staff, inside Salesforce", the likeliest first, marked recommended.

Save the answers to `flow-tool-kit.json` right away: `scripts/ftk_config.py` reads and writes it (`missing`, `set-org`, `set-design-system`, `validate`). What they drive:

| Answer | Drives |
|---|---|
| Edition | The mapping preference in form-migrate, form-design, build-form-component, build-template and new-mapping-flow. **Paid:** forms on the target object, mapped with Form Template Mapping. **Free:** forms on Form Submission fields, mapped in the conversion flow's Transform. Full standard: [../../shared/standards/mapping-preference.md](../../../shared/standards/mapping-preference.md) |
| Audiences | Guest: flow-access-fix for the guest user (and its system-mode copies for Save Progress, Stages and resume), sf-guest-audit, and the guest form rules (A guest or portal audience, below). Portal: flow-access-fix for the portal profile or permission set. Internal: no site steps |
| Brand kit | Use: form-design reads it from its artifact and styles from it. Update, new or a custom design: **brand-kit** as its own step after the first canvas, restyled once the kit is published. No, the person's answer: no brand-kit run; form-design takes the source document's colors, logo and fonts when it has them, else the default style |

## Brand kit

The "<Organization> brand" design system in the signed-in Claude account, never in the org, made once per organization and reused ([brand-kit.md](../../../shared/standards/brand-kit.md)).

- **They asked for their brand, or named the organization, and exactly one kit of theirs is in the account:** it is on the first draw, said in the assumptions.
- **Any other found kit is a question, never "I'll use it unless you say otherwise":** the first canvas's one ask, never in the first reply: "Use your <Organization> brand kit as is, or a custom design for this form?"; another's, whether to use it.
- **More than one fits: ask which**, before the first canvas when they asked for "our brand", never guess, and never look in the Salesforce org instead.
- **None found:** the first canvas has the plain look, and **brand-kit never runs inside a build**: its reply makes the printed offer once (a website in the request or its source is its starting point).
- One not listed or not opening may be in another Claude organization: take its link or file.

## The component library after the first canvas

**A form build never queries the org before its first canvas** (components, fields, templates). In chat, the "<Org> component library" artifact is no org query, so the first canvas's page loads it before the draw. In Claude Code, `flow-tool-kit:org-catalog` runs here, after the first canvas.

- **It is one org's:** look for it only once the org is known (named in the request or the project config, or the one connector that is on). With no org known, say nothing about a library: the offer waits for the org.
- **None for a known org:** once "All sections drawn", say one time, "This org has no component library yet. Want me to generate one from your org, so these forms reuse your existing form components and fields?" The org is read only after a yes.
- **The offer is never lost.** The first canvas's one ask went to the brand kit: the library offer is the next reply's, alone. On a yes, the pull, the spec's `library:` line, the redraw, and each match named in the build question, a strong one reused by default; on "Not now", `--no-library`, and the build question says every section is built new.
- **Never a build before it:** with a connector, a design no library (`intake.library`) or catalog (`intake.catalog`) met is not built; build-template's chat dry run stops before any read with this offer (`reuse_not_checked`).
- **A same-name template:** the library's when it lists templates, else build-template's check at the yes to build.
- **Org-only requests** ("what components do we have?") may read the org (load `flow-tool-kit:org-catalog` with the Skill tool; in chat, read its SKILL.md; one that already ran in this conversation is used) and offer the library too (load `flow-tool-kit:ftk-design-system` with the Skill tool; its page, ftk-design-system's `references/org-components.md`, The offer). Never before step 2's one question (the look of a source form included), and never for an advice question.
- **Before the first org read, settle the connector:** one is named in a plan line; with more than one, ask which, by name, and record it with the org Id (`ftk_config.py set-org <org-id> --connector "<name>"`). Record the org's Id and name in the project config once it is named; a first canvas never waits for it.
- **No org connected** (chat with no Salesforce connector): say that reuse against the org was not checked, keep going, and mark every Salesforce target in the design `verify`.

## Org type and the conversion extension

Settled before conversion is planned, never before a first canvas. Read `conversion` in the catalog ([../../shared/standards/org-types-and-households.md](../../../shared/standards/org-types-and-households.md)): the org type (NPSP, Nonprofit Cloud, Sales Cloud) and, for the first two, whether the Flow Tool Kit extension is installed and wired in (read with the fields). Adding a Contact to an Account means something different in each, so no conversion is planned until the type is known.

- **Unknown, with an org connected** and a form that saves people: ask which one after the draft: it blocks the conversion.
- **No org connected:** assume regular Salesforce, say so, and check when one is.
- **Extension missing:** it is strongly recommended, with the install plan's link, and asked after the draft (A. Install it first, recommended, B. Build my own conversion).
- **Installed but not wired in:** say so, with the fix.
- **Declined:** no people conversion is set, said once and never asked again.

What each answer means for the plan is the same standard's (sections 1 to 4).

## A guest or portal audience

Read [guest-and-portal.md](guest-and-portal.md) before the build is planned, never before a first canvas, and carry its points into that plan: conditional payment and the read access it needs, links that fill in fields, and publishing an LWR site after every package upgrade or component change.

## Design systems

form-design draws with **FlowToolKit Forms**, this plugin's one design system. A canvas writes the kit's own files into itself, so drawing never installs, updates or looks for a design system.

Only when the person wants to use a design system themselves, load `flow-tool-kit:ftk-design-system` with the Skill tool (in chat, read its SKILL.md) and follow [design-systems.md](design-systems.md): `scripts/ds_install.py decide` finds their copy by link or by title and type, and a copy that exists is updated in place, same link, never a second one. Never point at a design system on someone else's account.

## Building practices

Look before building (every section is marked reuse, extend or new, and the person chooses; never reuse silently), sections local first, draw before building, and describe everything you create ([../../shared/standards/documentation.md](../../../shared/standards/documentation.md)). Details, and the hand-off of a `flow-section` or `custom-lwc` section: [building-practices.md](building-practices.md), read when the design has such a section.

## What chat builds

Before a reply says what chat can build (a build, an answer, a hand-off), read What chat builds in [../../shared/standards/org-connector.md](../../../shared/standards/org-connector.md) and say the case that fits, nothing wider. Chat comes first: never send the person to Claude Code for something chat can do. A route that is not on yet is said plainly ("Not from chat yet: adding that choice."), with how it gets done. What chat does not do at all is named, with `plan.json` and the project config file, which build in Claude Code without edits.

## What each surface does

The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../../shared/standards/which-surface.md), Which surface this is).

| Surface | What works |
|---|---|
| claude.ai chat (code execution on) | Everything up to the design on its canvas: the org's component library (with a Salesforce connector), design system install from the plugin's own files, reading a saved source or a brief, brand kit, `plan.json` and the review canvas. Then the build, through the connector, in any org after a yes that names it (What chat builds) |
| Claude Code (local or on the web) with the Salesforce CLI | All of the above, plus what only a deploy does: metadata form components, Form Labels, custom LWCs, Apex, site pages, and the headless checks |

## Done when

- Step 2's one question (with a fillable PDF's read stated, or Claude in Chrome for a form link in chat) came first and once, a found kit's as the first canvas's one ask when it is not on the first draw, with no org read and no drawing before it; an advice question was answered before anything was asked.
- The plan was shown for correction, and every step in it ran or was handed over with the reason ("needs Claude Code").
- The draft came first, every gap was taken as its recommendation and listed as an assumption, and nothing was asked but what blocks the build.
- The project config holds this org's edition, audiences and brand kit choice, and this account's design system links.
- In chat: the form is built or its yes is asked, and the person has the canvas link and what chat does not do yet, each with how it gets done. Files only when they ask.
