# RecordForm

A Form Component from the org in its column, creating or editing a record with no Flow. No button or pop-up, no property editor: every setting is a flat attribute.

**Maps to:** the package's `FlowToolKit:lightningRecordForm`, shown in Builder as Form (Component), placed as a page.json `component` item. The canvas has no org, so it draws a labelled frame naming the form and its Save button.

Defaults are the component's js-meta.xml defaults; "none" means it has none.

| Prop (an attribute) | Options | Default |
| --- | --- | --- |
| `recordId` | The record to edit; bind `{!recordId}` | none (build-site-pages writes the page's binding) |
| `objectApiName` | The form's object API name | `{!objectApiName}` |
| `formQualifiedApiName` | The Form Component's API name | none |
| `confirmationMessage` | Rich text shown after a record is created | none |
| `readOnly` | `true`, `false`: shows the record with every field disabled; never creates | none |
| `hideButtons` | `true`, `false`: no Save button | none |
| `checkRecordAccess` | `true`, `false`: read only, with no buttons, when the user may only read the record | `true` |
| `hideHeaders` | `true`, `false`: no section headers | `false` |
| `bottomMargin` | `slds-m-bottom_none`, `slds-m-bottom_xxx-small`, `slds-m-bottom_xx-small`, `slds-m-bottom_x-small`, `slds-m-bottom_small`, `slds-m-bottom_medium`, `slds-m-bottom_large`, `slds-m-bottom_x-large`, `slds-m-bottom_xx-large` | `slds-m-bottom_none` |
| `dockedButtons` | `true`, `false`: buttons in a fixed footer | none |
| `buttonAlignment` | `start`, `center`, `end` | `end` |
| `buttonLabel` | The Save button's words | `Save Record` |
| `prefillObject` | JSON of field values for a new record, such as `{"Origin": "Web"}`; `{"source": "urlParameter", "param": "pv1"}` reads a URL parameter, `{"source": "pageRecordId"}` the page's record Id | none |
| `stampFormQualifiedApiName` | `true`, `false`: writes the form's name into the record's `FormQualifiedApiName__c` | none |
| `isAlternativeForm` | `true`, `false` (Edit Related Record): edit the record the page's record looks up to | none |
| `relatedFieldApiName` | The lookup to follow, such as `AccountId` or `Account.ParentId`; a `User.` path starts from the logged-in user | none |

In page.json:

```json
{ "kind": "component", "definition": "FlowToolKit:lightningRecordForm",
  "attributes": { "formQualifiedApiName": "Account_Details", "readOnly": true, "buttonAlignment": "center" } }
```

## When to use it

- A record's own form inline, with no display choice: an account's details on its record page, a portal user's own organization through a `User.` path.
- Use a `DynamicComponent` instead when the form opens from a button or a pop-up, needs padding, a border, a theme override or a Visibility rule, or goes somewhere after saving. A form with pages or stages is a Form Template in a `FormSlot`.

## On LWR

The same component with the same attributes. On a record page the build writes `{!Route.recordId}` for `recordId`. It has no padding setting, so in a tab it gets a small Style panel padding. An LWR site that shows it needs **FlowToolKit LWR Support** in its Theme Footer, then a Publish.
