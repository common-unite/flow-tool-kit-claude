# Guest and portal forms: payments and links

Read before the build is planned, when a guest or portal audience is chosen, and carry these into the plan.

## Conditional payment

A Form Template can require payment only when the answers match conditions (for example, Amount above zero and Fee Waived not checked): Form Template Settings, Payment Settings, Require payment when. It sets Payment Required and Payment Conditions on the template.

- Matching responses save as Pending Payment and go on to the payment step; others submit normally. A rule that cannot be read blocks submission rather than waiving payment.
- The guest (or portal) permission set needs read on the template's **Payment Conditions** field and on **every field a condition reads**, or the rule fails for that audience. Hand the permission set to flow-access-fix (load `flow-tool-kit:flow-access-fix` with the Skill tool; in chat, read its SKILL.md).
- Collecting payment needs the Stripe connector extension.

## Links that fill in fields (URL parameters)

- **A Time field** takes the 24-hour clock in a link: `9:30`, `09:30`, `14:05`, `09:30:15`, with an optional trailing `Z`. `9:30 PM`, `noon` or `25:00` are skipped and the field stays blank.
- **A Lookup or Id field, and the reserved `sourceId` parameter:** a 15-character record Id is turned into its 18-character form before any prefill flow sees it, so links built from email merge fields (which write 15 characters) work.
- **Text and External Id fields are never converted,** so a prefill flow that matches on a text field holding an Id must compare 18-character values itself.

## Any audience

On an LWR site, publish the site after every package upgrade or component change, so the site serves the new version.
