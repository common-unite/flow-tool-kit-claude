# Where each component is used

What the catalog's `used_in` lists, place by place. org-catalog reads this when someone asks where a component is used, and before any shared component is updated in place.

`components[].used_in` is every place that names the component, and the list build-form-component reads before it asks to update a shared component in place:

- **Form Templates**: a page section, a section's table, bulk edit or edit form, a header or footer, or inside a section's own JSON.
- **Flows**: Form (Component), Form (Repeater), Form (Table) and Form (Lookup) screen components, by their form name inputs, including a constant or variable with a fixed value, and components placed inside a form's own JSON in the flow.
- **Lightning pages**: Form (Component) on a record, app or Home page.
- **Experience Cloud pages**: Form (Dynamic Component) or Form (Component), on Aura and LWR sites.
- **Wrapper components**: the org's own Lightning web components that render the package's form and name it (as new-record-page-form writes them). One that holds a copy of the form's JSON is marked `copy`: a change to the component does not reach it until the copy is made again.

Components inside components are in `used_by_components` (sections, table forms, bulk table forms, lookup fields). A form chosen at run time (a flow input from a formula or an input variable) cannot be tied to one component; it is listed in `run_time_forms`. When `placements.complete` is false, say which kinds of place were not read before any update in place. Components can also be found by the component browser's folder and tags (`folder`, `tags`, and the `filing` index).
