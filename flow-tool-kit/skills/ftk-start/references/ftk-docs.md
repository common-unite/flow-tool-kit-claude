# The Flow Tool Kit docs in Claude

Flow Tool Kit's published docs have their own docs server, so Claude can search and read them in a conversation. It is optional, public and free: no sign-in, and it never reaches a Salesforce org. Read this page when the person asks to connect the docs ("connect the Flow Tool Kit docs", "can Claude read your docs?", or a pasted address ending in `/~gitbook/mcp`), or asks how Flow Tool Kit works.

**The address, exactly:** `https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/~gitbook/mcp`

## Connect it: walk the person through it

Look first: tools named `searchDocumentation`, `getPage` and `askQuestion`, under a Flow Tool Kit docs name, mean it is on already. Say so, and answer the question they came with.

Otherwise give the steps for where they are, all at once, and the address on its own line to copy. **The person does each step themselves.** Never add the connector, change its tool permissions or turn it on for them, in Chrome or any other way, and never ask for a login: there is none.

**In the claude.ai app (web or desktop):**

1. Open **Customize > Connectors** (in some versions of the desktop app: **Plugins** in the left sidebar, then **Connectors**).
2. Select **Add**, then **Add custom connector**.
3. Name it `Flow Tool Kit Docs`, paste the address and select **Continue**. Choose **No sign-in** if it asks, leave headers blank, and select **Add**.
4. Open the connector and set its three read-only tools, **Search documentation**, **Get page content** and **Ask a question**, to **Always allow**. Leave the one that sends feedback to us set to ask.
5. Start a new chat and turn the connector on there, from the **+** menu, **Connectors**.

- **Team and Enterprise:** an Owner adds it once, in **Organization settings > Connectors** (**Add**, **Custom**, **Web**); then each member selects **Connect** in **Customize > Connectors**. **Always allow** shows only when an Owner has turned it on for connector tools, under **Organization settings > Capabilities**.
- **Free:** one custom connector in all. Say it before they add it: the docs would take the place their Salesforce connector needs. Recommend keeping that place for Salesforce.

**In Claude Code:** one command in their own shell, then a new session:

```bash
claude mcp add --transport http --scope user flow-tool-kit-docs https://common-unite.gitbook.io/flow-tool-kit-or-form-and-table-builder/~gitbook/mcp
```

Claude Code asks before each tool's first use; they choose not to be asked again for the three read-only ones.

**Check it:** in the new chat or session, ask "Search the Flow Tool Kit docs for field validation." The answer links to a page on common-unite.gitbook.io.

## Use it when it is on

- **A question about how Flow Tool Kit works** (a setting, a component, an error, a release): search the docs, read the page that matches, and answer with its link. Before memory, and before a web search.
- **A build follows this plugin's skills.** The docs explain the product; they never replace a step, a check or a question of a skill, and no form waits for them. Where the two disagree on what a setting does, the org's own read settles it.
- **Nothing private goes in a search:** no client or organization name, no record data, no login.
- **Never send feedback through it** without the person's yes to the exact words.
- **It is not a Salesforce connector.** It never counts as one when you check whether the org can be reached.

**Not on:** answer anyway, and offer it in one line, once, only when the question was about how the product works. Never in a form's first reply, and never as a step a build needs.
