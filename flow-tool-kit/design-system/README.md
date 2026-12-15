# FlowToolKit Forms

The visual reference for designing Flow Tool Kit forms in Claude. Implementation partners use it to lay out forms and interfaces, then hand the design to Claude Code, which builds it with the real FlowToolKit package. Every component here is named and configured after an actual FlowToolKit field, so a design translates straight into field configuration.

These components are for designing, not for shipping. They redraw what the package renders in a Salesforce org so a design looks right. Production forms always come from the FlowToolKit LWCs.

## The look

FlowToolKit changes the look of a form through one value: the **brand color**. A Form Theme's `brandColor__c` (or a Form Style's `--ftk-color-primary`) is mapped onto every SLDS hook at once, which is why fields here show green where stock Salesforce shows blue:

- Focus: the border turns `brand` and the glow becomes `focus-ring` (`0 0 3px` brand) instead of Salesforce blue.
- Checked checkboxes fill with `brand` and draw an `on-brand` check, where stock SLDS draws a blue tick on white.
- Toggles, selected radios, selected separated buttons and brand buttons use `brand`, with `brand-hover` and `brand-active` derived from it.
- The text of an unselected separated button is `brand`.

To show a client's look, wrap the form in `FormStyle` with the client's saved Form Style values (see the Form Style card). Brand alone moves everything above. Picking those values for a converted form is part of the conversion workflow.

- **Color.** White fields on a white or `surface-muted` ground. Text in `text`, labels in `label`, placeholders in `placeholder`. One accent: `brand`. Errors in `error`.
- **Type.** `field-label` (12px) over `field-value` (13px). Help text is `field-help` (10.4px) in `help`. Label size can be raised with the `labelSize` option (the Label sizes group). The family is DM Sans, applied through `--ftk-font-family`; an unthemed form uses the site's font. The font file ships in the fonts folder and `tokens.css` loads it.
- **Shape.** `radius-medium` (4px) on inputs, buttons and cards; `radius-small` on checkboxes; `radius-survey` (10px) on Survey Buttons; `radius-pill` on toggles, radios and the attestation mark.
- **Size.** Controls are `control-height` (32px). Choice marks are `choice-mark` (16px).
- **Depth.** Flat. The shadows are `focus-ring`, `error-ring`, the open `dropdown`, and `frame-shadow` on a Shadow section.
- **Sections.** A section's title, subtitle and every field share one left edge: `section-inset` (0.8rem) for Classic, Card and Hero headers, and 1.25rem (20px) inside a Box or Shadow frame, where the frame border sits 20px from the fields and 24px below the last one. Classic headers draw a 2px `brand` rule; framed sections use `frame-border` at `radius-frame` (8px).

A client brand color must reach 4.5:1 against white for the same reasons `brand` does.

## Rules that always apply

**Do**
- Build forms from these components: fields inside a `Section`, each field wrapped in a `Column`, using the variant names exactly as written (`separatedbuttons`, `attestation`, and so on). Those are the stored configuration values.
- Use the 12-column field grid. A field spans whole columns at three container widths (large, medium below 800px, small below 500px). Width is measured from the form's container, not the screen.
- Keep labels above the field (`labelVariant` `standard`). Inline labels (`label-inline`) are supported but not recommended for most forms.
- Show required fields with `required`. The asterisk hangs outside the label's left edge, in `error`.
- Write error messages in Salesforce's voice: "Complete this field." for a missing required answer.
- Pick the control from the field's data type first: a Picklist field uses a `Picklist` variant, a Multi-Select Picklist a `MultiPicklist` variant, a Checkbox a `Checkbox` variant, a Number, Currency or Percent field a `NumberInput`, and a Date, Time or Date/Time field a `DateInput`.

**Don't**
- Don't invent input styles, heights, radii or focus rings. A real form can't reach them.
- Don't free-place fields. They sit on the 12-column grid.
- Don't use color alone to show state. Errors also carry a message; selected options also carry a fill or a mark.
- Don't use em dashes in field copy.

## Form-type rules

Which banner, button position, stage indicator, page headings and first page a form gets depends on its type, page count and length. The one canonical table is the form-type rules standard in the Flow Tool Kit plugin. In brief:

| Form | Banner | Buttons | Indicator |
| --- | --- | --- | --- |
| One page (survey or simple form) | Compact, Small, `singleCardHeader` | `Footer`, `spread` | Hidden |
| Two pages | Compact, Small, `singleCardHeader` | `Footer`, `spread` | Hidden |
| Three or more pages, not long | Compact, Small, `singleCardHeader` | `Docked`, `spread` | Hidden (`Hide_Stage_Indicator__c`) |
| Long: an application or grant with three or more pages, or any form of three or more pages and about 10 minutes or more | Overlay, Small, `header`, Display Template Header | `Docked`, `center`, Save Progress | Stages mode, `vertical`, review screen |

Forward buttons read Continue, never Next. On a form of three or more pages, a Stacked page header may carry Page n of m as its kicker, never as the title. Intro pages are rare: most forms need none. The valid case is a long-form application, especially in stages mode, where an About or Learn More page of long-form information before the application is valuable; its label is meaningful ("About the Program", "Learn More"), never "Welcome", and its button Learn More or Get Started. Never leave a page labelled "Welcome". Templates and recipes we ship keep the default theme on the Form Template, with no theme per template and no new packaged Form Theme records; a client's look is Form Style values, and a client org may still use its own theme.

## Components

Every component and variant, named exactly as stored. A name this table does not list cannot be built.

| Component | Configuration |
| --- | --- |
| `TextInput` | `stringType__c` = `standard` |
| `TextArea` | `stringType__c` = `textarea`, or a Long Text Area field; `textAreaMinHeight__c` / `textAreaMaxHeight__c` (`minHeight` for essay answers) |
| `Picklist` | `picklistType__c` = `standard`, `radio`, `radiobuttons`, `separatedbuttons`, `surveybuttons`, `pathbuttons`, `iconbuttons`, `visualpicker` |
| `MultiPicklist` | `picklistType__c` = `multiselectcheckbox`, `selectallmultiselectcheckbox`, `separatedbuttons`, `multiselectbadge`, `combobox`, `visualpicker`, `standard` (dual listbox); `max`; exclusive values such as None of the above |
| `Checkbox` | `booleanType__c` = `default` (toggle), `checkbox`, `attestation`, `picklist`, `radio`, `radiobuttons`; `booleanPicklistTypeOverride__c` = `True/False` (default), `Yes/No`, `Active/Inactive`, `Enabled/Disabled`, `Valid/Invalid`, `On/Off` for the two-choice labels and the positioned toggle's state text |
| `NumberInput` | `numberType__c` = `standard`, `stepper`, `slider`, `presetamounts`; format, min, max, step, presets |
| `DateInput` | type; `minDateType__c` / `maxDateType__c` limits |
| `Section` | `sectionTheme__c` = `clean`, `box`, `shadow`; header style `classic`, `classicSpread`, `card`, `outlined`, `hero`; accordion sections; the Form Theme heading colors |
| `Column` | `widthLarge__c`, `widthMedium__c`, `widthSmall__c` |
| `Divider` | `Divider_Style__c` (12 styles), as a divider section or a section header (`Header_Display__c` = `Divider`) |
| `FormStyle` | The 18 Basic overrides: brand, text, background and border colors, border thickness, corner radius, input size, text size, field spacing, label weight, section padding and font |
| `Icon` | Any SLDS 2.30.7 icon name: `utility:*`, `standard:*`, `action:*`, `custom:*`, `doctype:*` |
| `Lookup` | `referenceFieldOverrideType__c` = `standard`, `recordpicker`; `enableCustomLookup__c` (variant `customSearch`) |
| `Address` | Address lookup, State and Country picklists, per-part labels, placeholders and requiredness, read-only formatted address |
| `FormattedInput` | `phoneMask__c` = `(xxx) xxx-xxxx`, `xxx-xxx-xxxx`, `xx xxxx xxxx`, `xxxx xxx xxx`, `none` |
| `RichTextInput` | `richTextType__c` = `standard`; `RichTextFormats__c`; `enableRichPlainTextToggle__c`; `textAreaMinHeight__c` / `textAreaMaxHeight__c` |
| `RichText` | `Header_Text_Variant__c` = `default`, `highlight`, `info`, `warning`, `error`, `success` |
| `FieldPrompt` | `fieldPrompt__c`; `promptDisplayType__c` = `prompt`, `richtext`; `promptColor__c`, `promptFontColor__c` |
| `FileUpload` | `longTextType__c` = `fileUpload`; `uploadMultipleFiles__c`, `max`, `acceptedFormats__c`, `fileNameFormat__c`, `preventFileDeletion__c`, `disablePreviewLink__c` |
| `ImageUpload` | `richTextType__c` = `imageUpload` |
| `SignaturePad` | `richTextType__c` = `signaturePad` |
| `DisplayImage` | `contentAssetName` / `customImageLink`, `imageStyle`, `overlayHexColor`, `overlayOpacity`, `customRichText` with `overlayMode` (`viewAsPlainText__c`: rich text or HTML), `parallax` (`imageParallax__c`), top and bottom margin |
| `Illustration` | `type` (23 scenes), `size` `small` / `large`, title, subtitle, top and bottom margin |
| `LikertMatrix` | `Likert_Mode__c` = Picklist or Number, `Likert_Scale__c`, `Show_Total_Score__c`, `Total_Score_Label__c`; grid, stacked under 480px |
| `Repeater` | Repeats a form component once per record: `min` / `max`, `allowNew`, `allowDelete`, `allowClone`, `allowReposition`, `allowEdit`, `allowImport`, button labels, record widths and spacing. Not a table (`flowDataTable` is not drawn yet); pagination (`flowPagination`) when the records exceed `max` |
| `RecordCard` | `cardType`: `mediaTop`, `photoOverlay`, `dateTile`, `progress`, `headerBand`, `strip`, `countdown`, `iconLead`, `profile`, `fieldList`, `valueSpotlight`; `cardStyle` elevated, outlined, flat |
| `ContactUsForm` | The Contact Us form for a site's Contact page; the Site Blocks design system's Form Slot draws it |
| `VolunteerApplicationForm` | The volunteer application for a site's Volunteer page, on its first page; drawn by the Site Blocks Form Slot |
| `GrantApplicationForm` | A grant application with a header Banner and page rows, for an application's record page; drawn by the Site Blocks Form Slot |
| `Tabset` (with `Tab`) | `FlowToolKit__type__c` = `default`, `scoped`, `vertical`; section icon and error indicator per tab |
| `Carousel` (with `Tab`) | `FlowToolKit__type__c` = `carousel`: one section at a time, progress indicator, Back / Continue / Finish |
| `StageIndicator` | `Stage_Indicator_Type__c` = `base`, `path`, `vertical`, `footer base`, `footer path`; Stages Mode status markers |
| `StagesOverview` | `Stages_Mode__c`; `Stage_Mode_Layout__c`; page label, description, estimated time, button label; stage status |
| `Buttons` (alias `Navigation`) | Form Template: `Buttons_Position__c` = `Docked`, `Footer`, `Standard`; `Button_Alignment__c` = `start`, `center`, `end`, `spread`, `space`; page and submit button labels; Save Progress. Flow screen only: custom buttons, `numberOfButtonsToShow`, `groupButtons`, `showAsPath`, `enableModal` |
| `ReviewPage`, `ReviewSection`, `ReviewField` | `Enable_Review_Screen__c`, `Review_Page_Label__c`, `Review_Page_Subtitle__c`; Edit or View per section; values by data type |
| `FormTemplate` | The whole template: header and footer forms (`FormQualifiedApiName_Header__c` / `_Footer__c`, footer disabled), stage mode, page header, buttons, `readOnly`, `Enable_Autosave__c` (no visual), and `state` = `active`, `inactive`, `confirmation`, `loading`, `error` |
| `PageHeader` | Page `Header_Style__c` = `classic`, `classicSpread`, `hero`; kicker, lead, tags, `Header_Tags_Position__c`, icon, margins, `Show_Header__c` |
| `ConfirmationPage` | `Confirmation_Page_Message__c`, `Skip_Confirmation_Page__c`; View Receipt after payment |
| `LoadingStencil`, `Spinner` | Shown while a prefill flow runs |
| `ConfirmModal` | `modalHeading`, `modalSubheading`, `modalBody`, confirm and cancel labels, `modalTheme` |
| `SurveyQuestion`, `SurveyScope` | `Survey_Section__c`: question count, Required and Answered pills, Next, dimmed inactive questions |
| `PaymentStep`, `StripePaymentElement` | `Payment_Required__c`, `Payment_Conditions__c`; Hide Header, billing address, Link, Express Checkout and button type; payment, subscription or setup; declined payment and Payment Unavailable |
| `BrandFooter` | Free-version footer, logo left out |
| `LookupSearchTable` | `enableCustomLookup__c`, `customLookupHeader__c`, `customLookupSubheader__c` |
| `SectionGrid` | Sections with `large` / `medium` / `small` widths sit side by side |

The fields share the `flowFormFieldLabel` label: `required`, `helpText` with `helpTextDisplay` (`Hover Bubble`, `Below Label`, `Below Field`), `labelSize`, and `labelHidden` (builds as `labelVariant__c` `none`, which also drops the required star; `label-hidden` keeps the star). Every field also takes the shared `flowFormField` options: `labelVariant` (`standard`, `label-stacked`, `label-inline` with `inlineLabelWidth`, `label-hidden`, `none`), `prepend` / `append`, `labelRichText`, `topMargin` / `bottomMargin`, `alignCenter`, `plainText` (`viewAsPlainText__c`), `disableHelpText`, and `customValidationMessage`. `Column` takes `large="shrink"`. The TextInput card shows them all.

`FormStyle` takes the 139 Advanced tokens as `advanced` (`FTK.FORM_STYLE_ADVANCED`).

## Files

Everything else is found from here. Paths are from this folder.

| Path | What it holds |
| --- | --- |
| `Reference.md` | What this page leaves out: the three layers behind a form, the package source of each component, how to hand a design to Claude Code, the contrast figures, and what is not drawn. Read it before a handoff. |
| `tokens.json` | Every color, text style, spacing, radius, size and shadow by name, each with when to use it and whether a Form Theme, a Form Style or nothing can change it. |
| `tokens.css` | The same values as a stylesheet. It also loads the DM Sans font from the fonts folder. |
| `components/<Component>/README.md` | One card per component in the table above: its props, variants and rules. `preview.html` beside it draws every variant. |
| `components/index.d.ts` | Every component's props as types. |
| `components/bundle.js`, `components/bundle.css` | The components themselves and their stylesheet; a design loads both. |
| `components/lib/` | The libraries the bundle needs: React, ReactDOM, the SLDS icons and the illustrations. |
| `assets/Backgrounds/`, `assets/People/`, `assets/Bears/`, `assets/Logos/` | The photos, mascots and FlowToolKit logos the package ships, each file named by its Content Asset name. Each folder's `README.md` lists them. |
| `assets/Icons/README.md` | How to name an SLDS icon, and the icons' license. |
| `patterns/README.md`, `patterns/common-sections.json`, `patterns/common-forms.json` | Common sections and common forms, from the forms we build: the parts of a signature, address, parent or guardian, consents and the rest, and the common forms that suggest sections. A reference, never a form to paste in: the pattern defines a section, a component card defines a control. |
| `design-system.json` | The index of this design system: its title, namespace and libraries. |
