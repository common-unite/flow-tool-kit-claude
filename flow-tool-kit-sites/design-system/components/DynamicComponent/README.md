# DynamicComponent

A form that saves a record with no Flow: a Form Component from the org, shown in its column, as a button that opens it, or as a pop-up when the page loads.

**Maps to:** Form (Dynamic Component), `FlowToolKit:lightningRecordFormDynamicDisplay`, placed as a page.json `component` item. Its property editor keeps every setting in one `properties` JSON string; `recordId` (default `{!recordId}`) and `objectApiName` (default `{!objectApiName}`) are attributes of their own. On another object's record page it creates a new record. The canvas has no org, so it draws a labelled frame naming the form, or the button or the pop-up marker.

Defaults are the ones the property editor reads in code; "not read" means the editor shows the control empty and the component takes no value.

| Prop (inside `properties`) | Options | Default |
| --- | --- | --- |
| `object` | The form's object API name | not read |
| `formSelectionMode` | `component` (an existing Form Component), `custom` (a form held inline in `formJsonConfig`) | `component` |
| `formQualifiedApiName` | The Form Component's API name | not read |
| `formJsonConfig` | The inline form, with `formSelectionMode: "custom"` | not read |
| `displayType` | `component` (in the column), `button` (opens a modal), `modal` (opens on load) | `component` |
| `modalSize` | `small`, `medium`, `large`, `full` | `medium` |
| `openModalButtonLabel` | The opening button's words, for `button` | `New Record` |
| `buttonLabel` | The Save button's words | `Save Record` |
| `buttonAlignment` | The Save button: `left`, `center`, `end` | `end` |
| `modalButtonAlignment` | The opening button: `left`, `center`, `end` | `end` |
| `modalButtonVariant` | `base`, `neutral`, `brand`, `brand-outline`, `destructive`, `destructive-text`, `inverse`, `success` | `neutral` |
| `modalButtonIcon` | An SLDS icon name on the opening button | `""` |
| `buttonColor`, `brandColor` | Colours | not read |
| `readOnly`, `surveyMode`, `hideModalHeader`, `dockedButtons`, `hideSuccessToast`, `hideButtons` | `true`, `false` | not read |
| `autoNavigate` | `true`, `false`: go somewhere after saving | not read |
| `autoNavigationType` | `record`, `webpage`, `list`, `experience` | `record` |
| `pageApiName` (experience), `webPage` (webpage), `listObjectName`, `listFilterName` (list) | Where `autoNavigate` goes | not read |
| `themeOverrideName` | A Theme's QualifiedApiName, over the form's own theme | `""` |
| `minHeight` | A CSS height | not read |
| `horizontalPadding`, `verticalPadding`, `topMargin`, `bottomMargin` | `none`, `xxx-small`, `xx-small`, `x-small`, `small`, `medium`, `large`, `x-large`, `xx-large` | `none` |
| `borderColor`, `borderWidth`, `borderRadius`, `backgroundColor` | Style | not read |
| `borderColorOpacity`, `backgroundOpacity` | 0 to 100 | `100` |
| `relatedFieldApiName` | A parent field path to edit through | not read |
| `confirmationMessage` | Rich text shown after a record is created | not read |
| `prefillObject` | JSON of field values for a new record; a value may come from a URL parameter or the page's record Id | not read |
| `filterSourceId` | An id shared with a Repeater's live filter | not read |
| `visibility` | A Visibility rule: `{ruleMode: showWhen or hideWhen, conditionType: AND, OR or CUSTOM, customLogic, conditions[]}` | none |

In page.json:

```json
{ "kind": "component", "definition": "FlowToolKit:lightningRecordFormDynamicDisplay",
  "attributes": { "properties": { "object": "Case", "formQualifiedApiName": "Contact_Us_Case", "displayType": "button",
                                  "openModalButtonLabel": "Contact us", "modalSize": "medium", "hideSuccessToast": true } } }
```

`properties` may be written as an object; build-site-pages stores it as the JSON string the component reads.

## When to use it

- A simple form that creates or updates one record with no Flow and no Form Template: a Contact Us creating a Case, a mailing-list signup creating a Lead, a record's details to edit on its own page. A form with pages, stages or a review step is a Form Template in a `FormSlot`.
- The same three ways to show as a `FormSlot`: inline when the page is for the form, a button for a side action, a pop-up on load only for a must-see notice.
- A record's values to read, not edit, on a page about something else: a `RecordCard` block. A list of records: a `Repeater`.

## On LWR

The same component, `FlowToolKit:lightningRecordFormDynamicDisplay`, with the same `properties`. On a record page the build writes `{!Route.recordId}` for `recordId`. In a tab it pads itself (`horizontalPadding` small, `verticalPadding` x-small) when drawn as a component. It loads its form by name, so an LWR site needs **FlowToolKit LWR Support** in its Theme Footer, then a Publish.
