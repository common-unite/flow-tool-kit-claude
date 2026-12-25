# Builder Request (Flow Tool Kit 5.10 or later)

One package action, Flow Tool Kit: Builder Request, reads and builds forms in one call where Chat's routes ([org-connector.md](org-connector.md)) take several. It runs as the person (their object, field and record access) and needs the Form Builder (Administrator) or Form Builder (Manager) permission set.

**The gate.** Use it only when the org's Flow Tool Kit is 5.10 or later: the version org-catalog reads (`ftkversion.py`), then `builderrequest.available(version)`. Below 5.10, or with the action missing, the skill keeps its own path and says once: "This is faster on Flow Tool Kit 5.10 or later."

- **Call:** `POST /services/data/v67.0/actions/custom/apex/FlowToolKit__FormBuilderRequest_Invocable`. The prefix is the org's own: read it from `GET /services/data/v67.0/actions/custom/apex` (the action whose name ends in `FormBuilderRequest_Invocable`; none before it when the org's copy has no namespace), never assumed. Headless 360: `dispatch` with that `url`, method POST and the body below; a `skillId` only when the connector asks for one, found as [org-connector.md](org-connector.md) says (What chat builds). Claude Code: `python3 builderrequest.py call --target-org <alias> --op <op> --request-file <json>`, the shared script, in every skill that reads or builds forms.
- **Body:** `{"inputs": [{"operation": "<op>", "requestJson": "<the request, as one JSON string>"}]}`. At most 10 inputs a call; a `deployMetadataForm` goes alone, one form a call (`builderrequest.batch`).
- **Answer:** for each input `isSuccess`, `errorMessage` and `resultJson`, a JSON string; a refusal's is `{"schemaVersion": 1, "error": {"code": "..."}}`. `builderrequest.parse` gives each `ok`, `code`, `message` and `data`.

| Operation | Kind | One request (`requestJson`) |
|---|---|---|
| formCatalog | read, paged | `{"schemaVersion": 1, "objects": ["Contact"], "offset": 0, "pageSize": 25}` |
| getFormTemplate | read | `{"schemaVersion": 1, "templateId": "a0F000000000001AAA", "includeSectionJson": false}` |
| objectSchema | read, paged | `{"schemaVersion": 1, "objects": ["Contact", "FlowToolKit__Form_Submission__c"], "offset": 0}` |
| ensureFormObject | change | `{"schemaVersion": 1, "objectApiName": "Contact"}` |
| createFormComponent | change | `{"schemaVersion": 1, "component": {"QualifiedApiName": "Volunteer_Profile", ...}}` (the component's design) |
| createFormTemplate | change | `{"schemaVersion": 1, "template": {"formTemplate": {"Name": "Volunteer Sign Up"}, "formTemplatePages": [{"FlowToolKit__Position__c": 1, "FlowToolKit__Page_Label__c": "About you", "FlowToolKit__Form_Template_Page_Sections__r": {"records": [{"FlowToolKit__Position__c": 1, "FlowToolKit__Title__c": "About you", "FlowToolKit__Form_Component__c": "a2o000000000001AAA"}], "done": true, "totalSize": 1}}]}}` (a template's Export shape: no other key holds the sections; a section names its record component's Id) |
| deployMetadataForm | change, alone | `{"schemaVersion": 1, "form": {"QualifiedApiName": "Volunteer_Intake", "Label": "Volunteer intake", "*__sections__r": [...]}}` |

- **Pages are joined before anything uses them.** Send `offset` as the last page's `nextOffset` until it is null; formCatalog sends the first page's `asOf` on every later page; an objectSchema entry with `continued: true` joins the object of the same name (`builderrequest.pages`).
- **A refusal is a stop.** Say `builderrequest.stop_text`'s one line, and never send the same work through another call, tool or route without a new yes. The only resend is a `NOT_RUN` request, as it was, in a new call.
- **A change waits for the yes the skill already asks** ([org-changes.md](org-changes.md), Changes in the org), and every rule in What every change in chat keeps to ([org-connector.md](org-connector.md)) still holds: the read back included.
