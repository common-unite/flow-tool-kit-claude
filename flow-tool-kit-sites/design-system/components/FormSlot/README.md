# FormSlot

Where a form or another FlowToolKit component sits in a column, drawn as the real form.

**The Forms design system owns how forms look.** Design the form there: __FTK_FORMS_DESIGN_SYSTEM_URL__. Its bundle ships inside this one, taken from the same repository at build time, and Form Slot draws the form with it under the Forms system's own tokens. When the Forms system changes, this system is rebuilt and republished; the bundle records the Forms bundle's hash so a stale copy shows.

**Maps to:** the component placed in the column on the site: a Form Template (`formTemplate`), a Flow with FlowToolKit screens, a Record Card form, or another FlowToolKit component. A form shown as a button or a pop-up is Form (Dynamic Flow) (`customFlowDynamicDisplay`) running the Form Template; a `Flow` slot is Form (Dynamic Flow) running the screen flow in `flowApiName`, inline, as a button or as a pop-up.

| Prop | Notes |
| --- | --- |
| `form` | The form's name as the client knows it: Contact Us, Volunteer Application. |
| `kind` | `Form Template`, `Flow`, `Record Card form` or `FlowToolKit component`. |
| `component` | The Forms design system card that draws it, such as `FormTemplate`, `FormTemplatePages` or `FormTemplateReview`. |
| `description` | One line on what the form asks. |
| `formProps` | Props for a site form, such as `{ title }` for Contact Us. |
| `componentProps` | With `component`, draws that Forms component (`FTK[component]`) with these props, for any other form. |
| `formStyle` | A saved Form Style's values, as the Forms `FormStyle` takes them, for the client's look. |
| `frame` | `true` draws the labelled frame instead of the form. |
| `height` | The frame's height in pixels, when the frame is drawn. |
| `href` | A different link, such as a client's own form design. |
| `displayType` | How the form shows on the page: `component` (the default), `button` or `modal`. Below. |
| `buttonLabel` | The button's words, for `button`: what the visitor does ("Ask a question"). |
| `modalSize` | The pop-up's width, for `button` and `modal`: `small`, `medium`, `large` (the package's default) or `full`. |
| `flowApiName` | A `Flow` slot's screen flow, by API name with its namespace prefix. The flow gets the page's record as `recordId`. |
| `buttonAlignment` | Form (Dynamic Flow), `button`: where the button sits, `left`, `center` or `end` (Right, the default). |
| `hideModalHeader` | Form (Dynamic Flow), `button` and `modal`: `true` drops the pop-up's header. Default `false`. |
| `minHeight` | Form (Dynamic Flow), a `Flow` slot shown inline: the flow's least height, such as `480px`. |
| `horizontalPadding`, `verticalPadding`, `topMargin`, `bottomMargin` | Form (Dynamic Flow): `none` (default) to `xx-large`, the same sizes as the Repeater's. |
| `fontSize`, `labelSize`, `headingSize`, `backgroundColor`, `borderRadius` | Form (Dynamic Flow): the flow's text, label and heading sizes, background and corners, as text (`16px`, `#FFFFFF`). |
| `relatedFieldName` | Form (Template), inline: a Form Template or Form Submission lookup on the page's record (`Form_Template__c`, or `Account.Form_Template__c` through a parent). On a record page it loads that record's own template or submission, in place of `formTemplate`. |
| `disableAll` | Form (Template), inline: Read Only, every answer shown and none editable. |
| `visibility` | Either component: a Visibility rule that shows or hides the slot (references/page-json.md in design-to-blocks). The canvas draws it either way. |

## Three ways a form shows on a page

The package's Form (Dynamic Flow) takes the same three values in its `displayType` setting (Builder: Display Type), with `buttonLabel` (Label) and `modalSize` (Modal Size).

| `displayType` | What the visitor sees | When it fits | How the canvas draws it |
| --- | --- | --- | --- |
| `component` (inline) | The form in its column, ready to fill in | A page whose purpose is the form: an application, a registration, a donation, a sign-up | The form itself (or its labelled frame) in the column |
| `button` | A brand button with `buttonLabel`, aligned to the end of the column; a click opens the form in a modal of `modalSize` | A secondary action on a page about something else: Ask a question, Contact us, Report a problem, Request info | The button in place with its label, and a small "Opens a form" note under it naming the form and the pop-up size (the note is not on the site) |
| `modal` (pop-up on load) | The form opens over the page by itself once the page loads; nothing shows in the column | Only a must-see notice or a gate before the page: an acknowledgement, a consent, an eligibility check. Use it sparingly, never for a routine form | A dashed "Pop-up on load" marker where it sits, and its own artboard with the page drawn under the open modal (`Page` `popup`) |

A Form Template shown inline is Form (Template), which has no button, pop-up, padding or style settings; one named on such a slot is listed by the build and left out. A `Flow` slot or a button or pop-up is Form (Dynamic Flow), which has no `relatedFieldName` or `disableAll`.

Choose from the form's purpose, not its length. A button needs a label that says what the visitor does, never "Submit" or the package's own "Run Flow". When the purpose is unclear, draw it inline and ask.

## Site forms drawn by name
- **Contact Us** (`ContactUsForm`): a one-page Form Template, usually in the 8 of an 8/4 Section beside a Callout with how to reach the team.
- **Volunteer Application** (`VolunteerApplicationForm`): a four-page Form Template on its first page, full width or in an 8.
- **Grant Application** (`GrantApplicationForm`): a Stages Mode Form Template on its overview, on an application's record page.

Any other form draws the labelled frame, unless `component` and `componentProps` name a Forms component to draw it with.

## SLDS
`slds-file-selector__dropzone` (the dashed frame), `slds-grid_vertical`, `slds-badge`, `slds-text-heading_medium`, the Forms system's brand button (`ftk-fbtn-brand`) and its `c-modal` sheet (the pop-up), and the form's SLDS icon.

## On LWR

A form draws the same on both site types. An LWR site that shows a FlowToolKit form needs **FlowToolKit LWR Support** in its Theme Footer, then a Publish: the LWR publisher bundles nothing that is only loaded on demand, and Flow Tool Kit loads its forms and modals by name.
