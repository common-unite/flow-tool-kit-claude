# Common mistakes

Each row restates a rule in ftk-start's SKILL.md. Read it when a run went wrong or the person corrects a step.

| Mistake | Instead |
|---|---|
| Designing before org-catalog ran | Catalog first, every time, even with a catalog file present |
| Asking the setup questions again for an org already in the config | Read the config; ask only what is missing |
| Picking one of several Salesforce connectors silently, or building in a live org | Name the connector; with more than one, ask which, record it with the org Id, and use a live org for reads only |
| Acting on claude.ai memory or an earlier chat as fact (assuming staff use, skipping standalone vs a step in a flow) | Treat it as a hint: confirm org, form, standalone or flow step, and who fills it in, in one quick line |
| Asking a question the source or org answers | Show what you found and ask to confirm |
| Skipping the plan and running skills straight away | One short plan, stated in plain words, then carry on |
| Asking "should I use the form-migrate skill?" or waiting for a go-ahead on a clear request | Choose the skills yourself; ask only about an open use case, in plain words |
| Designing with the confirmation idea, senders, Save Progress or images unknown | The gap round after the source is read: only what is missing, each with a default |
| Planning a request you did not understand | Clarifying questions first, each with a best guess |
| Treating a sandbox's unlimited behaviour as proof of the paid edition | Ask; production's edition is what matters |
| Using another account's design system link | Install this account's own copy from the shipped files |
| Promising a deploy in chat | Say which steps need Claude Code and hand over the files |
