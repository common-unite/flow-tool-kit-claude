# Consolidate Sections: from chat

With a Salesforce connector, run the queries through the connector and the scripts in the code sandbox, steps 1 and 2 of SKILL.md. From chat the work stops at the approved dry run.

**The repoint is not available from chat yet:** the connector runs no Apex, and no script carries a section-by-section update with its question, its yes, its saved fields and its read back ([org-connector.md](../../../shared/standards/org-connector.md), Chat's routes: a route is on only when a script carries it). Say so plainly, in one line, and hand over the dry run folder:

- Claude Code creates the component, repoints and keeps the rollback;
- or the person imports `components/<Name>.json` (**Form Components, Import Form Component**) and points each listed section at it in Form Builder.

Chat deletes nothing either, so the cleanup is theirs too.

**The skill folder alone is copied into the sandbox,** so org-catalog's and build-form-component's scripts are not beside it. Grouping then uses the catalog's repeated JSON sections only (one-off record components are left out, and the dry run says so), and the build needs build-form-component's writer: have the person import the JSON the dry run describes, or use Claude Code.
