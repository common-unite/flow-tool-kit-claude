# FlowToolKit Forms: reference

The detail `README.md` leaves out, so that page stays short. Nothing here changes a rule there.

## How FlowToolKit draws a form

FlowToolKit is built on Salesforce, so the Salesforce Lightning Design System (SLDS) is the base. Three layers decide what you see:

| Layer | What it is | What a design can change |
| --- | --- | --- |
| SLDS | Blueprints, spacing, type, control geometry | Nothing. Heights, radii, focus behavior and error treatment are the platform's. |
| `lightning-*` base components | `lightning-input`, `lightning-combobox`, `lightning-textarea` | Only what a styling hook exposes. |
| FlowToolKit | `flowFormField` and friends pick and arrange base components, and add a few controls SLDS has no blueprint for | The Form Theme and the field configuration. |

## The package source of each component

What each component in the `README.md` table redraws.

| Component | FlowToolKit source |
| --- | --- |
| `TextInput` | `flowFormField` drawing `lightning-input` |
| `TextArea` | `flowFormField` drawing `lightning-textarea` plus its character counter |
| `Picklist` | `lightning-combobox`, `flowFormRadioCheckbox`, `flowFormPathPicklist`, `flowFormVisualPicker` |
| `MultiPicklist` | `flowFormMultiselectCheckbox`, `comboBox`, `lightning-dual-listbox` |
| `Checkbox` | `flowFormCheckbox` |
| `NumberInput` | `flowFormField` number, currency, percent; `flowFormNumberInput` |
| `DateInput` | `lightning-input` date, time, datetime |
| `Section` | `formSectionTheme`, `sectionFrame`, `header` |
| `Column` | the field grid |
| `Divider` | `formSectionDivider` |
| `FormStyle` | a saved Form Style's Basic values (`formStyleConfig`, `formStyleHooks`); the Style Editor itself is builder UI and isn't drawn |
| `Icon` | `lightning-icon` |
| `Lookup` | `flowFormField` reference (`lightning-input-field`), `flowFormLookup`, `lightning-record-picker` |
| `Address` | `flowFormFieldAddress` (`lightning-input-address`) |
| `FormattedInput` | `flowFormField` tel, email, url |
| `RichTextInput` | `flowFormRichTextInput` (`lightning-input-rich-text`) |
| `RichText` | `flowFormRichText` |
| `FieldPrompt` | `flowFormPrompt` |
| `FileUpload` | `formFieldFileUpload`, `formFieldFileUploadDetail` (`lightning-file-upload`) |
| `ImageUpload` | `imgUpload` |
| `SignaturePad` | `signaturePad` |
| `DisplayImage` | `displayImage` |
| `Illustration` | `displayIllustration`, `displayIllustrationArt` |
| `LikertMatrix` | `flowFormLikertMatrix` (Likert Matrix section) |
| `Repeater` | `flowFormRepeat` |
| `RecordCard` | `recordCard`, `recordCardConfig` |
| `ContactUsForm` | a one-page `formTemplate` |
| `VolunteerApplicationForm` | a four-page `formTemplate`, path indicator (predates the 2026-11-17 form-type rules; see its card) |
| `GrantApplicationForm` | a Stages Mode `formTemplate`, overview |
| `Tabset` (with `Tab`) | `flowForm` tabset template |
| `Carousel` (with `Tab`) | `flowForm` carousel template |
| `StageIndicator` | `formStageIndicator` |
| `StagesOverview` | `formTemplateStages`, `formTemplateStageRow` |
| `Buttons` (alias `Navigation`) | `buttonsCustom` on a form template or a Flow screen: navigation and action buttons |
| `ReviewPage`, `ReviewSection`, `ReviewField` | Form Template review screen, `flowFormReview`, `flowFormFieldReview` |
| `FormTemplate` | `formTemplate` |
| `PageHeader` | `formTemplatePageHeader` |
| `ConfirmationPage` | `formTemplate` confirmation branch |
| `LoadingStencil`, `Spinner` | `formLoadingStencil`, `lightning-spinner` |
| `ConfirmModal` | `buttonsCustom` `enableModal` |
| `SurveyQuestion`, `SurveyScope` | `formSurveyQuestion`, `formSurveyScope`, the survey veil |
| `PaymentStep`, `StripePaymentElement` | Stripe Connector `stripePaymentForm`, the `StripePaymentForm` page and Stripe's Payment Element |
| `BrandFooter` | `flowToolKitBrandFooter` |
| `LookupSearchTable` | `flowFormLookup` custom search |
| `SectionGrid` | the form body grid |

## Handing a design to Claude Code

A handoff is ready when it says, for every field:

1. The Salesforce field it collects, or a plain-language name if the field doesn't exist yet.
2. The component and its variant, using the names above (for example `Picklist · separatedbuttons`).
3. Its width in columns at large, medium and small (for example 6 / 12 / 12).
4. Its label, help text and `helpTextDisplay`, whether it's required, and its options in order.
5. The section it sits in, and the section order.

And for every section: its title, subtitle and SLDS icon name, its frame (`clean`, `box`, `shadow`), its header style (`classic`, `classicSpread`, `card`, `outlined`, `hero`), whether it is an accordion, whether its header displays as a divider (and which `Divider_Style__c`), and any heading colors it changes from the form's theme. Divider sections go in the section order like any other.

And once for the form: the Form Style Basic values you set, by their Style Editor labels (for example `Brand #5b2a86 · Corner radius 12px`), plus any Form Theme values you changed (label color, label size, borders, backgrounds, heading colors) when the form is for a client org that keeps its own theme. A template or recipe we ship keeps the default theme and changes nothing here. Anything you couldn't express with these components goes in a "Needs a build change" list instead of being drawn.

A good line looks like this: `Household size · Picklist · separatedbuttons · 12/12/12 · required · options: 1 to 5, 6 to 20, 21 to 50, 51 or more`.

## Accessibility

Field text passes 4.5:1 on its ground: `text` 17.8:1, `label` 9.7:1, `placeholder` 4.7:1, `error` 4.7:1, `brand` 4.7:1 and `on-brand` on `brand` 4.7:1. A few values are kept because Salesforce or the package ships them, and they're flagged here rather than changed:

- `help` (#939393) is 3.1:1 on white, under the 4.5:1 text minimum. Prefer `Hover Bubble` for help that matters.
- The character counter draws `text` at 50% opacity, about 3.4:1.
- `border` (#c9c9c9) is 1.7:1 and `toggle-off` (#aeaeae) is 2.2:1 on white, under the 3:1 guide for control edges. These are SLDS's own values.

A client brand color must reach 4.5:1 against white for the same reasons `brand` does.

## Source

Hand-written from the Flow Tool Kit package source: `formSectionDivider`, `flowFormField`, `flowFormFieldLabel`, `flowFormRadioCheckbox`, `flowFormResponsiveChoice`, `joinedChoiceStyles`, `flowFormPathPicklist`, `flowFormVisualPicker`, `flowFormNumberInput`, `flowFormMultiselectCheckbox`, `comboBox`, `flowFormCheckbox`, `separatedButtonStyles`, `formSectionTheme`, `sectionFrame`, `sectionFrameOptions`, `header`, `formStyles`, `formStyleHooks` and `formStyleTokens`, with SLDS 2.30.7 blueprint values.

Icons are the Salesforce Lightning Design System icons, version 2.30.7, copyright Salesforce, licensed CC BY-ND 4.0 (https://creativecommons.org/licenses/by-nd/4.0/), artwork unchanged. See `assets/Icons/`.

**Not drawn, by decision.** Admin-only screens (survey results, builder selectors), grouped comboboxes, lookup overrides that open another form, currency display options, reCAPTCHA, heading and form background images, the visual-picker section theme, repeater carousel autoplay, the dynamic repeater, filter panels, the record card Edit modal, and style sheets.

**The package draws nothing for these, so they are handoff values only:** autosave status, quiz correct or incorrect marks, the template banner image (`Form_Banner_Image__c`, stored but only read by Apex), `Confirmation_Page_Label__c`, and `Do_Not_Print__c`.

**Still not synced.** Brand logos (each form's logo comes from its brand kit). An SLDS 2 (Cosmos) profile: everything here is the standard SLDS 1 look.
