# Build Custom LWC: common mistakes

Read this before reporting a component done. Each row is a mistake seen on a real build and what to do instead. More, with symptoms and causes: [pitfalls.md](pitfalls.md).

| Mistake | Instead |
|---|---|
| Hand-writing inputs for questions the admin could build | Render the admin's form with `<FlowToolKit-flow-form is-extension>`; code adds behavior |
| Building a component where a formula, a rule or a Flow Section would do | Climb the ladder from the bottom and say why each rung does not fit |
| Events without `composed: true` | `bubbles: true, composed: true`, always |
| Recomputing in a `record` setter | Getters and `renderedCallback`, with a guard against resending |
| Hard-coded colors and fonts | Form Style variables with fallbacks; base components for buttons |
| Importing Flow Tool Kit's style sheets or modules | The wrapped form and the variables; the modules are internal |
| Binding `record` straight to the wrapped form | A copy, replaced only when a value changes |
| Inventing a permission set for the build | Ask which existing permission sets get the grants |
| Trusting a fee the browser calculated | Recalculate it in the conversion flow or before payment |
| Four new fields beside packaged ones that mean the same | The meaning check first; a new field only with the reason each candidate fails |
| "I'll add a small custom component", with no reason | The three ladder lines first |
| A bare component name (`feeSummarySection`) | The full name, `c:feeSummarySection` |
| Deployed but missing on an LWR site | The LWR support component in the Theme Footer, then publish |
| Calling it done from the deploy result | Preview, each audience and surface, the data read back |
