# New Record Page Form: common mistakes

Read this before reporting a page form done. Each row is a mistake seen on a real page and what to do instead.

| Mistake | Instead |
|---|---|
| Writing a custom Lightning web component for a form on a page | The package's form component, set up on the page; a wrapper only for autosave or a baked form on a Lightning record page |
| A Flow for a Contact Us form or a signup | The form component on the site page creates the record itself |
| Turning autosave on without being asked | The Save button; autosave only when the person asks, through the wrapper |
| By name, `Volunteer_Profile` renders nothing | A Form Component record is `Volunteer_Profile_v0` |
| A site form with nothing in Form Object Api Name on a page with no record | Type the object, or use Form (Dynamic Component), whose panel holds the object |
| Record Id left blank on a site record page | `{!recordId}` (or `{!Route.recordId}` on LWR) |
| Turning the access check off | Leave it on; without it a user blocked by sharing sees an editable form whose saves fail |
| Expecting guests to edit a record | A guest creates records but sees an existing record read only |
| A guest form that fails to save | Guest Create and field access, checked with flow-access-fix; then sf-guest-audit |
| An LWR page that fails to load, or an old version showing | FlowToolKit LWR Support in the Theme Footer, then Publish; publish after every change |
| Calling it done from the deploy result | Save a value, reload, and see it saved, as each audience |
