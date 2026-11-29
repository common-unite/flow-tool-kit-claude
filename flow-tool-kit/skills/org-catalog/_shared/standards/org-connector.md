# Which Salesforce connector

In claude.ai chat a partner often has several Salesforce connectors on at once, one per org ("Release Preview (Studio)", "Riverside UAT", "Riverside Production"). Never pick one silently.

## Before the first org read or write in a chat

1. **List the Salesforce connectors available**, each by its name as the chat shows it.
2. **One connector:** name it in one plan line ("Reading your org through Riverside UAT.") and go on.
3. **More than one:** ask one multiple-choice question ([asking.md](asking.md)), each connector an option by its name, the recommended one first:

```
1. Which org should I use?
   A. Riverside UAT (recommended)
   B. Release Preview (Studio)
   C. Riverside Production (live org: reads only)
   Other: ...
   Additional information (optional): ...
```

   Recommend the connector the project config already names for this work; otherwise the sandbox the request points to.
4. **Record it.** Save the connector's name with the org Id in `flow-tool-kit.json` (`orgs.<org Id>.connector`; ftk-start's `ftk_config.py set-org <org-id> --connector "<name>"`), so every later step and skill reuses it without asking.
5. **Confirm again** when memory, an earlier chat or the config points at a different org or connector than the one in use, or when the recorded connector is not in this chat.

## A live org's connector is for reads only

A connector whose name says Production, Prod or Live, or whose org is not a sandbox, is used only to read (org-catalog, field-audit, a guest audit's reads). Builds, record writes and test data go to a sandbox or scratch org connector. If production is the only connector, read from it, build nothing, and say in one line which org the build needs.

## Every skill that calls a connector

Use the connector recorded for this org, and name it in the step's first line. A skill run on its own, with nothing recorded, asks the question above first.
