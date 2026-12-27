# Guest access for site pages

A page a logged-out visitor sees runs as the site's guest user. Everything it shows must be granted to that user, and a page that works for you signed in proves nothing about a guest. For a form, `flow-tool-kit:flow-access-fix` (a Flow Tool Kit (Forms) skill) checks the guest's access end to end and proposes the narrowest grants; use it before going public. The steps below cover what the pages themselves need.

**What is missing is read before the build:** with `--target-org`, `design_to_site.py` lists each object and field the visitor cannot read, each object with no guest sharing rule, public API access and Block GraphQL for Guest Users. It writes nothing. A field shown through a lookup is not in the list: the parent object needs the same access.

## 1. Field and object access

- Grant the guest profile read on each object and field a block, card or repeater shows, and nothing more. Find the profile with `SELECT Profile.Name FROM User WHERE UserType = 'Guest'`.
- Write the grants into the project's own profile file under `force-app/`, then deploy a package holding only the changed entries. A profile retrieved on its own comes back with only part of its settings, and deploying a whole profile file can overwrite newer changes in the org; a profile deploy changes only the settings it is given.
- **Staff need access too.** A field deployed through the Metadata API has no access for anyone until a profile or permission set grants it. Mirror an existing field's grants: `SELECT Parent.Label, Parent.Profile.Name, PermissionsEdit FROM FieldPermissions WHERE Field = '<Object>.<Sibling_Field__c>'`. A grantee of type Group is a permission set group: grant on a member set and the group inherits it. A permission set retrieved on its own is complete, so retrieve, add, deploy.

## 2. Guest sharing rules

Guests see a record only through a guest sharing rule (`sharingGuestRules` in `<Object>.sharingRules-meta.xml`). Its `guestUser` is the guest user's nickname (`SELECT CommunityNickname FROM User WHERE UserType = 'Guest'`), not the site name. Child objects set to Controlled by Parent follow their parent's rule. Share only the records the page lists, with a criteria rule (Status equals Open, Published is true), never all records.

```xml
<sharingGuestRules>
    <fullName>Open_Programs_for_Guests</fullName>
    <accessLevel>Read</accessLevel>
    <label>Open Programs for Guests</label>
    <sharedTo>
        <guestUser>Riverside_Garden</guestUser>
    </sharedTo>
    <criteriaItems>
        <field>Status__c</field>
        <operation>equals</operation>
        <value>Open</value>
    </criteriaItems>
    <includeHVUOwnedRecords>false</includeHVUOwnedRecords>
</sharingGuestRules>
```

## 3. Images and files

- Photos a guest loads are public Asset Files (`isVisibleByExternalUsers` true), as `scripts/asset_files.py` writes them. Blocks use them by name; to check one by hand, a logged-out request to `https://<domain>/<prefix>/sfsites/c/file-asset/<Name>?v=1` returns the image.
- Files attached to records reach guests only with **guest file access** on the site's Network (`enableGuestFileAccess` true in the Network metadata).
- An image inside a rich text field reaches a guest through the site's own address (`/<prefix>/sfsites/c/servlet/rtaImage?...`), which the design block writes; the raw file address does not load for a guest.

## 4. The site and the guest user

- Public access on the site. On LWR it is the site's `authenticationType`, `AUTHENTICATED_WITH_PUBLIC_ACCESS_ENABLED` (in the site's own folder, `sfdc_cms__site/<Site1>/content.json`); on Aura it is `isAvailableToGuests` in the site's config file (`config/<site>.json`); in Experience Builder both are Public Access (Settings, General: "Guest users can see and interact with the site without logging in").

  When the pulled folder lacks the setting, the generator says to turn that on in Experience Builder instead: that is the person's to do, after the same question (SKILL.md, Step 4). On LWR the generator writes it on the `--entire-site` run with `--public-yes`, when a page in `site.json` is for guests or `site.json` names `authenticationType`, and only after the person's yes to making the site public (SKILL.md, Step 4). Without that yes it leaves the site as pulled and says a guest lands on the login page.
- **A page's own access** (Page Access in its properties) follows the site default, or is Requires Login. When `site.json` says no guest sees a page, the generator writes `RequiresLogin` on its route, and it never resets one set in Builder. Two pages stay the person's to set there: an Aura page made from a page template, and the Home page of an LWR site, whose route has not been seen with an access of its own.
- A site still Under Construction has served its published page to guests (an LWR site, seen in December 2026), so load the page logged out first.

  If its address sends visitors to a login page although public access is on, or before the site is announced, activate it (Status Live) in Setup, All Sites, or deploy its Network (`networks/<Site name>.network-meta.xml`, retrieved as `Network:<Site name>`) with `<status>Live</status>` and `<sendWelcomeEmail>false</sendWelcomeEmail>`, so members get no welcome email when it goes live. Guest file access (`enableGuestFileAccess`) is set in the same file.
- The guest user needs Flow Tool Kit's flow permission set once a form or repeater is on a page: `FlowToolKit__Form_Flow_User`, plus any guest permission set the org's own setup added (an org set up with Flow Tool Kit's installer may have **Form Flow (Guest User)**). [../../shared/sf/guest_site_setup.py](../../../shared/sf/guest_site_setup.py) assigns what the guest lacks, deploys the guest sharing rules from `--sharing`, then publishes. It refuses, before any change, a guest rule on Form Submission, its answers or its stages (section 6).

## 5. Guest settings that are their own question

Some settings a guest page seems to need open far more than the page. Know which scope each has, and say it:

| Setting | Scope | What it exposes |
|---|---|---|
| Block GraphQL for Guest Users, turned **off** | **Org-wide:** every site in the org | Anyone who is not signed in can query, with GraphQL and from any script, every record and field a guest user may read, on every site |
| Allow guest users to access public APIs, turned **on** (Workspaces, Administration, Preferences) | This whole site, every page of it | Every record the site's guest may read can be read straight through Salesforce's APIs, not only on the page. Flow Tool Kit forms on an LWR site do not load without it |
| Any other guest, security or sharing setting | Org-wide, unless it is on one site's own Network or guest profile | Say it in the same words: who, what, on which sites |

- **Each is its own question, in its own message, and the turn ends there.** It is never bundled into another yes: not the deploy's, the publish's, the site's public access, a sharing rule's, or another setting's. "Make the cards visible to guests" is not that yes.
- **The question names the org, the scope and what it exposes.** For an org-wide one, in these words: "This is an org-wide setting: it changes every site in <org>, not only <site>. With it off, anyone who is not signed in can query every record and field a guest user may read, from any script. Change it?"
- **The narrowest route comes first:** guest access to just the objects, fields and records the page shows (sections 1 and 2), or a page that shows the same content with no records read. An org-wide setting is offered only when those are in place, the page still shows nothing, and a failed request shows that the setting is the cause; the question says so.
- **Chat never writes an org-wide setting.** Say what it is, its scope and what it exposes; the person changes it in Setup if they choose to.
- **A no is a full answer:** the page stays as it is, and the report says what does not show to guests.

## 6. The pre-fill warning on a guest form

"Some default answers were not loaded because this form's pre-fill template is not shared with you" means the Form Template names a **Pre-fill Template**, a Form Submission record that holds the form's default answers, and the guest cannot read it. The form opens without those defaults.

**Never offer guest read access or a sharing rule on the Pre-fill Template** in a site build, and never write one, also when the person asks for it: a Pre-fill Template is a Form Submission, so anyone on the internet could then read its default answers, and those of every other template the rule matches. Say what the warning means, and offer the two ways to avoid it:

1. **A pre-fill source the guest may read:** values in the form's link (the template's URL Parameter Mapping), or a prefill flow that reads only records already shared with guests.
2. **No pre-fill on a guest form:** a Form Template for guests with no Pre-fill Template named and **Skip Prefill** checked (without it, Flow Tool Kit makes a new Pre-fill Template when the template is saved). When signed-in people use the same form with its defaults, that is a copy of the template, not a change to theirs.

Recommend the first when the guest needs the defaults, the second otherwise. Either changes the org, so it is its own question.

## 7. Prove it

Publish, then run the render check (SKILL.md, Step 7) against the public address. A guest who lacks access rarely sees an error page. A repeater on an object the guest cannot read still renders, showing "Records are unavailable", with an `HTTP 401` on `ui-api/object-info` under the table; a block bound to a record it cannot read shows no content. Read the failed requests, compare the component count with the generator's number, and look at the screenshots.

**The logged-out check opens each form by its link.** The chat's own cloud browser may refuse to click a button labeled "Sign up", so never rely on clicking through: read the button's address on the page and open it directly, logged out. A refused click is not a failed page. A form that opens in a pop-up has no address of its own: say that its button was not clicked, and ask the person to try it.
