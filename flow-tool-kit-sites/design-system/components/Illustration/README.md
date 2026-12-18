# Illustration

One of the package's SLDS scenes with a title and a subtitle: an empty state, a "nothing here yet", a page that is coming soon.

**Maps to:** the package's `FlowToolKit:displayIllustration`, shown in Builder as Form (Illustration), placed as a page.json `component` item. The canvas draws it with the Forms bundle's own displayIllustration (`FTK.Illustration`) and the same scenes.

Defaults are the component's js-meta.xml defaults; "none" means it has none.

| Prop (an attribute) | Options | Default |
| --- | --- | --- |
| `type` | `Base`, `Camping`, `Maintenance`, `Desert`, `Road`, `No Access`, `Balloon`, `Lightning`, `Axe`, `Not Available`, `Fishing`, `Mountain`, `No Events`, `No Tasks`, `Setup`, `Gone Fishing`, `No Access #2`, `No Content`, `No Preview`, `Preview`, `Research`, `Approval`, `Spinner` <!-- partner-clean: allow R4 --> | `Base` |
| `size` | `small`, `large` | `small` |
| `title` | Text | none |
| `subtitle` | Text | none |
| `topMargin` | `slds-m-top_none`, `slds-m-top_xxx-small`, `slds-m-top_xx-small`, `slds-m-top_x-small`, `slds-m-top_small`, `slds-m-top_medium`, `slds-m-top_large`, `slds-m-top_x-large`, `slds-m-top_xx-large` | `slds-m-top_none` |
| `bottomMargin` | `slds-m-bottom_none` to `slds-m-bottom_xx-large`, the same sizes | `slds-m-bottom_none` |
| `recordId` | The record a Visibility rule is checked against; with none, a `?recordId=` URL parameter | `{!recordId}` |
| `properties` | `{ "visibility": <rule> }`, the rule `{ruleMode: showWhen or hideWhen, conditionType: AND, OR or CUSTOM, customLogic, conditions[]}` | none |

In page.json:

```json
{ "kind": "component", "definition": "FlowToolKit:displayIllustration",
  "attributes": { "type": "No Events", "size": "large", "title": "No events yet", "subtitle": "New dates are posted every month." } }
```

`properties` may be written as an object; build-site-pages stores it as the JSON string the component reads.

## When to use it

- A page or tab that is empty on purpose, or shows a state: no events yet, coming soon, no access.
- Not for a Repeater with no records: the Repeater draws its own empty state (`emptyMessage`). Not as a picture: an `Image` block or a block's image.

## On LWR

The same component and scenes. In a tab it has no padding setting, so it gets a small Style panel padding.
