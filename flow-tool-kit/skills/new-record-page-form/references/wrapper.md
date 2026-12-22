# New Record Page Form: the wrapper component, step by step

The fallback, in full: a component of your own, only when the page settings cannot do the job. SKILL.md says when it qualifies.

Write a component of your own only when the page settings cannot do the job. Two things qualify:

- **Autosave.** Saving each change as it is made, with no Save button, is a property of the record form that neither page component exposes. Do not offer it unprompted: it is rarely wanted on a record page. It fits a profile-style form edited in place, one field at a time (a phone number, a note), and not a form whose fields should change together, since each valid change saves at once.
- **A form kept in source on a Lightning record page.** Form (Component) on a Lightning page takes only a Form Component's name, so the form has to exist as a record in every org. A wrapper with the form baked in deploys with the code and needs no Form Component record. (On a site page, Form (Dynamic Component)'s custom JSON already does this, so no wrapper is needed there.)

`scripts/record_page_form.py` writes the wrapper: a few lines that place the package's record form with the page's record, the object fixed, the access check on, and the form baked in (or named). The Save button shows by default; `--autosave` turns on autosave and hides the Save button together.

1. **The JSON, as the org saved it.** The Form Component's **Export** action (copy the whole token), or with a connector `SELECT FlowToolKit__FormConfigJSON__c FROM FlowToolKit__Form_Component__c WHERE FlowToolKit__QualifiedApiName__c = '<Name>'`. Save it to `_forms/<slug>/<slug>.json` ([naming](../../../shared/standards/documentation.md), section 6) exactly as given; never retype it. Only JSON the org saved renders right: hand-written JSON lacks the version and section layout keys a save adds, and field widths come out wrong. `inspect` warns when they are missing.
2. **Read it:** `python3 scripts/record_page_form.py inspect _forms/<slug>/<slug>.json` prints the object, the label in App Builder, the component name (`c:` plus the object and label), the fields, and what the form needs in the org (custom sections, flows, embedded components). `--name` and `--label` override.
3. **Write it:**

   ```bash
   python3 scripts/record_page_form.py write _forms/<slug>/<slug>.json \
       --lwc-dir force-app/main/default/lwc [--site] [--autosave]
   ```

   It writes the bundle (scoped to the one object, with a description in the [documentation](../../../shared/standards/documentation.md) shape), its Jest test, the Jest stub for the package's record form and the `jest.config.js` mapping when missing. `--component-name <Name>_v0 --object <Object> --label <text>` names a saved Form Component instead of baking JSON. `--force` replaces a component of the same name. For custom sections on an LWR site, `record_page_form.py lwr-support --lwc-dir force-app/main/default/lwc c:<section>` adds them to the site's support component.
4. **Test:** `npx sfdx-lwc-jest -- force-app/main/default/lwc/<name>`. The test fails if the save choice changes (the Save button shown and autosave off by default; autosave on and the Save button hidden with `--autosave`), if the access check or record binding is removed, or if the baked form stops parsing or names another object.
5. **Deploy and place** it like the package component (it appears in App Builder's Custom list on its object's pages only), then the same access and checks. With autosave, check by changing a typed field and waiting a moment instead of pressing Save.

A finished wrapper is in [assets/volunteer-profile/](../assets/volunteer-profile/README.md).
