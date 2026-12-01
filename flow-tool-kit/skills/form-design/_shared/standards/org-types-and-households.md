# Org types and households: what "add a Contact to an Account" means

Every skill that plans a conversion follows this page: ftk-start (the first question round), org-catalog (the detection), form-design (the people sections), build-template (the template's conversion values), new-mapping-flow (the work list), build-repeater and build-table (member rows). Adding a Contact to an Account means something different in each org type, so **detect the org type first, before any conversion is planned**. A plan that sets `Contact1 👉 Add to Account` without knowing the org type can leave every person in the wrong place.

## 1. Detect the org type, then the extension

org-catalog writes both answers into `catalog.json` under `conversion` (`catalog-format.md`). Read them there. With no catalog (chat without the connector, or a catalog over 24 hours old), run org-catalog first; never guess from the org's name or from what the partner says.

| Org type | It is this when | Notes |
|---|---|---|
| NPSP | The `npsp` package namespace is installed, or the objects `npe5__Affiliation__c` and `npe01__Contacts_And_Orgs_Settings__c` exist | Wins when the org also has person accounts |
| Nonprofit Cloud | `ProgramEnrollment`, `GiftTransaction` or `IndividualApplication` exists, or `PartyRelationshipGroup` exists and person accounts are on | People are Person Accounts |
| Sales Cloud | None of the above | Also every custom org. The skills set up no householding here (section 4) |
| unknown | The object read failed | Ask once which one it is; do not plan conversion until it is known |

NPSP's own account model also matters: read `npe01__Contacts_And_Orgs_Settings__c.npe01__Account_Processor__c`. Only **Household Account** is covered here. One-to-One and Individual (bucket) models are legacy: say so, and treat the org as one the skills do not set up a household for.

**The Flow Tool Kit extension** (one per platform) does the householding. Both extensions share the `FlowToolKit` namespace, so they are told apart by name, never by namespace:

| | NPSP extension | Nonprofit Cloud extension |
|---|---|---|
| Package name | `Flow Tool Kit: NPSP \| Form Template Extension` | `Flow Tool Kit: NPC \| Form Template Extension` |
| A flow only it has | `FlowToolKit__NPSP_Utility_Upsert_Affiliation` | `FlowToolKit__NPC_Utility_Upsert_Party_Relationship_Group` |
| Wired in when the Controller default names | `FlowToolKit__NPSP_Form_Submission_Convert_Process_Form_Submission_Overridable` | `FlowToolKit__NPC_Form_Submission_Convert_Process_Form_Submission_Overridable` |
| Install plan | Install Flow Tool Kit for NPSP (slug `npsp`) | Install Flow Tool Kit for Nonprofit Cloud (slug `npc`) |

`installed` and `wired` are different states. An extension can be installed with the conversion defaults still on the base flows (every template then runs the base conversion). Installed but not wired: tell the partner to run the install plan's **Apply Conversion Mapping Defaults** step again, or to edit the existing `FlowToolKit__` records of the Form Template Conversion Mapping Default (Controller, Primary_Contact, Alternate_Contact, plus Account for Nonprofit Cloud) in Setup. Never create a new record there: a record without the prefix makes every conversion fail with "Row with duplicate DeveloperName".

## 2. No extension installed: recommend it first

In an NPSP or Nonprofit Cloud org with no extension, **stop before planning conversion** and say, in the plan and in the reply:

> This org runs NPSP (or Nonprofit Cloud). Householding there is not what the base Flow Tool Kit does, so I strongly recommend installing the Flow Tool Kit extension first. It carries the conversion flows and controllers that build and name households, and its install plan updates your form templates with them, adds the picklist values the templates need and points the conversion defaults at them. Install it here: <plan link>. You can skip it and build your own conversion, and I will help, but that is a larger piece of work and the extension is the recommended path.

The plan link is `https://install.common-unite.com/products/flow-tool-kit/<version>/npsp` or `.../npc`, where `<version>` is the product's most recent version label: read it with `curl -s "https://install.common-unite.com/api/products/?slug=flow-tool-kit"` (`most_recent_version.label`). The NPSP plan is not listed on the product's front page, so always give the partner the direct link. If the label cannot be read, give `https://install.common-unite.com/products/flow-tool-kit` and name the plan. <!-- partner-clean: allow R1 -->

The install plan's extension steps run on a **first install only**. On an upgrade they do not repeat, so the picklist values and conversion defaults an earlier install set stay as they are; check them (section 4) rather than assume.

**If the partner declines**, they are accepting that they build the conversion themselves. Record it once (`intake.conversion_extension` = `declined` in the plan, or `"conversion": {"extension": "declined"}` in `mapping-spec.json`) and never ask again. The skills then build the Form Template, its pages and its sections, and set **no people conversion** (no Conversion Type, rules, record types, matching rules or member-section rules). Say once, plainly: householding in NPSP or Nonprofit Cloud has a known meaning that the extension handles; without it, or the partner's own build, it will not work, and the conversion is theirs to build. The extension is highly recommended, and the skills cannot help with the conversion process without it. This applies only to NPSP and Nonprofit Cloud orgs: every other org is regular Salesforce (section 4).

## 3. Extension installed and wired: the values to set

Set these on the Form Template and its sections. The extensions add **no** value to the per-object Conversion Map Flow picklists: they take over by repointing the org's conversion defaults, so every template left on `Default` already runs them. Leave every `Conversion_Map_Flow_*` field on `Default`. (To run an extension flow on one template only, add a picklist value whose API name is the flow's full API name and select it on that template: this is the generic mechanism in new-mapping-flow, and nothing ships for it.)

`Conversion_Rules__c` is a restricted, dependent multi-select: a value the Conversion Type does not offer is rejected. The install plan maps these under **Contact(s)**, so a people-first template uses `Conversion_Type__c` = `Contact(s)`.

### NPSP extension

| Case | Account (Record Type) | Conversion Rules | Contact Matching Rules |
|---|---|---|---|
| A household (head and members) | `HH_Account` (label Household): this alone switches Household mode on | `Contact1; Contact1 👉 Add to Account; Contact2; Contact2 👉 Add to Account`, plus `Account` only when the form answers write onto the Household | `NPSP_Contact_Personal_Email_Match` (no `npsp__` prefix: a prefixed value silently filters out every match) |
| An organization (an employer, a partner agency) | `Organization` | `Account; Contact1; Contact1 👉 Add to Account` | the same |
| People only | none | `Contact1; Contact2` | the same |

What the extension does with them:

- **People convert first.** Contact 1 is saved with **no** Account, so NPSP builds and **names** the Household (a returning person brings their existing one). The Account rule then updates that Household; Contact 2 and the member rows wait for it.
- **Joining the Household is Add to Account's job, not Household mode's.** Without the Add to Account rules each person lands in a separate Household.
- **An Organization is never put in `Contact.AccountId`.** The extension links the person with an affiliation (`npe5__Affiliation__c`, status Current, primary only when the person has none). A person saved with an Organization in `AccountId` gets no household, and their gifts roll up to the Organization.
- **One template builds one Account.** A form for a household that also asks for an employer cannot build both: the template is `HH_Account` or `Organization`. Build the household; keep the employer as an answer on the submission and say so.
- Never write the household's **Name**: NPSP names it (Automatic Household Naming, and a user-controlled name is left alone). No household name question.
- **Member rows** (a repeater or table of people): the section's **Conversion Rule** is `Contact2` and **Add to Account** is on (`Conversion_Rule__c` = `Contact2`, `Add_to_Account__c` = true). Rows converted through the Contact 2 fields join the Household, or gain the affiliation, whatever the template-level rules say.
- The extension also maps Email Type, Phone Type and Do Not Call to NPSP's fields, and the `Contact1_Primary_Contact__c` and `Contact2_Primary_Contact__c` checkboxes set the Account's primary contact.
- NPSP settings it relies on: Account Model is Household Account; the TDTM handlers `ACCT_IndividualAccounts_TDTM` and `AFFL_Affiliations_TDTM` are active.

### Nonprofit Cloud extension

| Case | Contact (Record Type) | Account (Record Type) | Conversion Rules | Contact Matching Rules |
|---|---|---|---|---|
| A household | `PersonAccount` | `Household` | `Account; Account is Household; Contact1; Contact1 👉 Add to Account; Contact1 👉 Is Primary Group; Contact1 👉 Included In Group; Contact2; Contact2 👉 Add to Account; Contact2 👉 Is Primary Group; Contact2 👉 Included In Group`, plus `Create Relationships` when each member's relationship to the head is asked | `Standard_PersonAccount_Match_Rule_v1_0` |
| An organization | `PersonAccount` | `Organization` | `Account; Contact1; Contact1 👉 Add to Account` | the same |
| People only | `PersonAccount` | none | `Contact1; Contact2` | the same |

What the extension does with them:

- **People are Person Accounts.** Contact 1 and Contact 2 convert to Person Accounts only when Contact (Record Type) names the person record type; a non-person value logs an Error. A standard Contact matching rule never matches a Person Account, so the person matching rule is required.
- **A household is four records:** a business Account, a Party Relationship Group (type Household), one Account Contact Relation per member (the membership, with a role) and optionally Contact Contact Relations between people. Adding a person to a household means a **relation row, never `AccountId`**: a Person Account's own `AccountId` cannot move.
- `Account is Household` switches household mode on (a Household record type does too). The extension finds the person's existing household or builds one, and **names it** from the company name when the form has one, otherwise "<Contact 1 last name> Household".
- `Create Relationships` writes the family links in both directions (the inverse role, or the same role when symmetric). `Is Primary Group` and `Included In Group` set the flags on the membership.
- **Member rows:** `Conversion_Rule__c` = `Contact2` and `Add_to_Account__c` = true on the section, the same as NPSP.
- No household name question here either.

### Checking the values exist

The install plan adds them on a first install. Before writing a plan that uses one, read the org (the picklist's values through the field definition, or the template's field describe) and report any value the org lacks: `HH_Account` and `Organization` on Account (Record Type) (NPSP); `Account is Household`, the Group flags and `Create Relationships` on Conversion Rules, and `PersonAccount` on Contact (Record Type) (Nonprofit Cloud). A missing value means the install plan's setup steps did not run for this org: say so and point at the plan, never add the value silently.

## 4. Sales Cloud and custom orgs: Account conversion plus Add to Account

Every org that is not NPSP or Nonprofit Cloud is regular Salesforce. Add to Account only puts the Contact on that Account (`Contact.AccountId`). The skills set up **no householding and no household name question**: what a household means in such an org is the client's own definition, which the skills cannot know and do not try to build.

| The form | Conversion Type | Conversion Rules |
|---|---|---|
| Any form that converts people (the default) | `Account` | `Account; Contact1; Contact1 👉 Add to Account` |
| It also asks for a second person, or repeats people | `Account` | add `Contact2; Contact2 👉 Add to Account` |
| Repeated people (members, attendees) | on the member section, `Conversion_Rule__c` = `Contact2`, its questions on the Contact 2 fields, and **Add to Account** on, the same as NPSP and Nonprofit Cloud | |
| The partner says no Account is wanted (`conversion.account` = `none`) | `Contact(s)` | `Contact1` (and `Contact2`) |

- The Account rule names the new Account from the **Company** answer (there is no default name). A form about an organization with no Company or Account Name question gets a warning: add the question, or convert the people with no Account.
- A household form never gains a Household name question for this (a form that should look like the original would show a question its source does not ask). The household is named after its people instead: clone `Form_Submission_Convert_Process_Account_Overridable` (Conversion Map Flow (Account)), map Account Name to Contact 1's last name plus " Household" when Company is blank, and select the clone on the template. `household_setup.py` returns this as `account_name`.
- `Account` and the Add to Account rules are offered under the Conversion Types `Account` and `Other` in the base package, not under `Contact(s)`.
- A Contact with no Account is private: only its owner and administrators see it.
- If the org has Contacts to Multiple Accounts on, the direct Account is `AccountId` and any further one is an Account Contact Relation the skills do not write.

## 5. The traps, by consequence

| Trap | Consequence |
|---|---|
| `AccountId` set to an Organization in an NPSP org | The person gets no household; their gifts roll up to the Organization. Use an affiliation |
| `Contact1 👉 Add to Account` with no Account rule or record type in NPSP | The person joins whatever Account the submission already has; with none, nothing |
| Extension installed, defaults not wired | Every template runs the base conversion; households are not built |
| `npsp__NPSP_Contact_Personal_Email_Match` typed with the prefix | Every returning person is created again as a duplicate |
| A Contact matching rule on a Person Account | It never matches; use a person matching rule |
| Writing a household's Name | NPSP and the Nonprofit Cloud extension name it; a typed name is left alone or overwritten |
| One template for a household and an employer | One template builds one Account; the second is lost |
| A member section planned or built on `Contact1` (2.2.0 and earlier set it on regular Salesforce) | The planner, `repeater.py`, `table.py` and the build refuse it and change nothing. Convert or reprocess the rows waiting, move the row's questions to the Contact 2 fields, set the `Contact2` rule in the spec, run `section` again and rebuild. The people its rows already became stay as they are |
| A rebuild of the template while member rows are unconverted | Rows point at deleted sections and are skipped; convert or reprocess first |

## 6. Where these facts come from

The extension behaviour is the extensions' own documentation and flows, read against the 5.4 base and checked in a dev org of each type; the NPSP rules are NPSP's open-source code (account model setting, household detection by `npe01__SYSTEM_AccountType__c`, auto-household on a Contact with no Account, affiliations by Primary Affiliation); the Nonprofit Cloud model is Salesforce's Nonprofit Cloud household documentation. Nonprofit Cloud details Salesforce has not published a single answer for (which field of the Party Relationship Group holds the Household type, whether the household Account needs a record type) belong to the extension, not to the skills: when asked, say the extension handles it and name what to check in a test submission.
