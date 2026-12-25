# Common mistakes

Each row restates a rule of ftk-start's pages. Read it when a run went wrong or the person corrects a step.

| Mistake | Instead |
|---|---|
| Running org-catalog, or reading the org, before a form's first canvas | The draft comes first and needs no org. The library check and the catalog come after the first canvas (after-first-canvas.md), and the org is read only on a yes |
| Running the catalog before an open request's one question, or for an advice question | One question and end the turn, or the answer itself; the catalog comes after a form's first canvas, once per conversation |
| A round of setup questions (edition, audience, brand kit) | The defaults, named in one plan line; asked only when a step needs the answer |
| Asking questions before giving advice | Recommend first, with the assumption in one line, then offer the next step |
| A skill name in an answer, a plan or a file the person reads | Say what happens, in plain words |
| Calling claude.ai's Salesforce card the person's connector, or suggesting a connector | With no connector on, say so first, what chat can still do, and how to connect Headless 360 |
| Asking for a saved page of a form link, or reading the link without Claude in Chrome | Open the pasted link in Claude in Chrome, checked first; the only fallback is a pasted copy of the questions and choices |
| Settling the setup answers again for an org already in the config | Read the config; ask only what is missing |
| Picking one of several Salesforce connectors silently, or changing an org the yes did not name | Name the connector; with more than one, ask which, and record it with the org Id. Any org may be built in, production included, after a yes that names it |
| Refusing to build because the org is production, or sending the person to another org first | Ask the build's own question, naming the org and saying it is production |
| Sending a partner in chat to Claude Code for something chat can do | Do it here, after its own yes (What chat builds) |
| Creating a form while a field it needs is missing | Ask where each answer goes first: every field has a home before the template is created |
| Acting on claude.ai memory or an earlier chat as fact (assuming staff use, skipping standalone vs a step in a flow) | Treat it as a hint: confirm org, form, standalone or flow step, and who fills it in, in one quick line |
| Asking a question the source or org answers | Show what you found and ask to confirm |
| Skipping the plan and running skills straight away | One short plan, stated in plain words, then carry on |
| Asking "should I use the form-migrate skill?" or waiting for a go-ahead on a clear request | Choose the skills yourself; ask only about an open use case, in plain words |
| Drawing a source form, or taking the catalog, before the look is answered; asking the look a second time, beside a second question, or when the request said which | The look is the first reply's one question, once; an answer already given is recorded |
| Asking "Is that read right?" of a fillable PDF, beside the look or on its own | The read is a statement beside the look question; the look said, the first canvas is its check |
| A round of questions about the gaps before or after the draft (the confirmation, senders, Save Progress, images, reviewers) | Draft with each taken as its recommendation, list them as assumptions, and ask only what blocks the build |
| Asking about something because it feels important | If no script or standard refuses to go on without the answer, it is an assumption |
| Planning a request you did not understand | One plain question first, with a best guess |
| Treating a sandbox's unlimited behaviour as proof of the paid edition | Ask; production's edition is what matters |
| Using another account's design system link | None for a canvas: it carries the plugin's own files. This account's own copy only when the person wants one |
| Installing a design system when one exists, or a second copy | Find it by link, or by title and type; update it in place, same link (`ds_install.py decide`) |
| Promising a deploy, or a route that is not on from chat yet | Say the case that fits in What chat builds (the org connector standard): "Not from chat yet", and how it gets done |
