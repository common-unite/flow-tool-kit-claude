---
name: new-invocable
description: Builds an Invocable Action, the Apex class a flow calls as an Action, with its test class, for a step Flow cannot do well, such as totals from an aggregate query, text parsing, sorting or matching across many records, or a call to an outside service. Use for "an invocable" or "an Apex action for my flow".
---

# New Invocable Action

An Invocable Action is an Apex class a flow calls like any other Action element. Admins keep the logic they can see in Flow; the action does the one step Flow cannot do well, and hands values back.

Flow comes first. Write an action only when Flow cannot do the step, or can only do it badly:

- **totals and counts across many records** (an aggregate query returns the sums; Flow would load every row and loop);
- **text work**: parsing, patterns, formatting an address or a name;
- **matching, sorting or grouping** large collections;
- **calls to outside services** that need Apex;
- **anything that must stay one query for a whole batch**, where a Flow loop would repeat per record.

If a Get Records, a formula, a Transform or an existing action does the job, say so and stop.

**Called by** build-flow-section and new-mapping-flow when a step needs Apex, and directly. **Hands back** to the skill or person that asked, with the action's label and its inputs and outputs, ready for the Action element.

## Rules for every run

**Changes in the org wait for a yes.** Every deploy, publish, record build, rebuild or delete in the org is asked in its own message, and the turn ends at the question. A refused or failed change is a stop, never retried another way ([../../shared/standards/org-changes.md](../../shared/standards/org-changes.md), Changes in the org).

**Which org.** In claude.ai chat with more than one Salesforce connector, never pick one silently: use the connector recorded for this org in `flow-tool-kit.json`, or ask which one first. Any org may be read or changed, production included, and every change waits for a yes that names the org ([../../shared/standards/org-connector.md](../../shared/standards/org-connector.md)).

- **An action never ships without its tests,** and the tests touch no data: no DML, no SOQL against org data, no `SeeAllData`.
- **User mode throughout:** `with sharing`, `WITH USER_MODE` on every query, `as user` on every save. System mode only after the person agreed to exactly what it exposes, on one query, with the reason in a comment.
- **Never claim the tests pass, or give a coverage figure as measured,** before they ran in an org.
- **Only what a flow needs today:** no inputs, outputs or options "in case".

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| claude.ai chat | Steps 1 to 5: decide, name, write the class and its test class (always both), and run `scripts/new_invocable.py scaffold` and `check` in the code sandbox. With a Salesforce connector, also step 1's look at the org's existing actions |
| Claude Code, local or on the web, with the Salesforce CLI | Everything, including deploying, running the tests in the org and reporting the numbers |

**Chat cannot deploy Apex or run Apex tests.** Say so in one line and hand over the four files for Claude Code (or for the person's own deployment tool).

## 1. Look for one that exists

Before writing anything, check what the org already has, and **ask, naming what you found**; never reuse or duplicate silently: "Get Account Giving Summary already returns this year's total for an account. Use it, or build a new one?" Extending an existing action means adding an input or output to it; never rename what flows already use.

1. **Actions in the org.** List every Apex action the org's flows can call, Flow Tool Kit's included, and read the labels for one that does the job (add its name, `.../actions/custom/apex/<name>`, to see its inputs and outputs):

   ```bash
   sf api request rest "/services/data/v62.0/actions/custom/apex" -o <org-alias>
   ```

   In chat, list them through the connector. Without one, ask the person, and go on.
2. **Classes in the project.** Search the project's classes for `@InvocableMethod`, and note the `Category` the others use (step 3).
3. **Flow's own actions and elements.** Many asks are a standard action (Send Email, Post to Chatter, Create Records) or a Transform, a collection filter or a sort.

## 2. Settle what it does

Write the action's contract from the request, then **show it for confirmation** rather than asking open questions:

- **Label**: the verb phrase the admin will search for (`Get Account Giving Summary`).
- **Inputs**: each with its type, whether it is required, and what a blank means. Prefer Ids and plain values; take a record only when the flow already has it and the action needs several of its fields.
- **Outputs**: each with its type and its value when there is nothing to report (0, blank).
- **Who runs it**: staff in a screen flow, a guest or member on a site, a record-triggered or scheduled flow, or a Flow Tool Kit conversion. It decides the access work ([references/pattern.md](references/pattern.md), Access).
- **What it reads and saves**: the objects and fields. Read only what the outputs need.

## 3. Name it

- Class `<Object>_<Action>_Invocable`, at most 35 characters so the test class fits Apex's 40 (`Account_Giving_Summary_Invocable`). Method: a camelCase verb (`getGivingSummary`).
- Category: optional. If the project's other actions share one, use it; otherwise leave it out unless the person wants their actions grouped.
- Labels and descriptions, summary first: [references/labels-and-descriptions.md](references/labels-and-descriptions.md).

## 4. Scaffold and write it

From the project folder (the one with `sfdx-project.json`), where `<this skill>` is the folder this file is in:

```bash
python3 <this skill>/scripts/new_invocable.py scaffold --name "Account Giving Summary" \
  --label "Get Account Giving Summary" --method getGivingSummary \
  --description "Totals the won opportunities on an account for one calendar year: ..." \
  --input "accountId|Id|Account ID|The organization or household account whose giving to total.|required" \
  --input "year|Integer|Year|The calendar year to total, such as 2026. Leave blank for the current year." \
  --output "totalAmount|Decimal|Total Amount|The sum of the won gifts in the year. 0 when there were none." \
  --object Account [--saves] [--category "<the project's category>"]
```

What each argument means, and running it in chat with no project: [references/pattern.md](references/pattern.md), The scaffold's arguments. It writes the class, its test class and both `-meta.xml` files, always all four together. It refuses to overwrite any of them: when the class exists, retrieve the org's copy and edit that.

Then fill in the TODOs in the shape of [references/pattern.md](references/pattern.md), with the finished action [examples/account-giving-summary/](examples/account-giving-summary/) open beside you:

- **bulk first**: gather every request's keys into Sets, query once into a Map, and build each result in `process` from the Map;
- **a data-access seam**: every query and save in `DatabaseAccess`, behind the `DataAccess` interface, one statement per method;
- the custom exception, with a message that says what to fix, for a flow built wrong; a normal result for unusual data;
- `isSet()` before reading any field of a record the flow hands in.

## 5. Write the tests and check the code

The test class builds records in memory, swaps the seam for a mock, and asserts both the results and what the mock was asked to read or save. Write each scenario in [references/testing.md](references/testing.md), The tests to write, the 200-request bulk test included. A database test is added only on request (the same page).

```bash
python3 <this skill>/scripts/new_invocable.py check force-app/main/default/classes/Account_Giving_Summary_Invocable.cls
```

Fix every ERROR. Read every WARN; a TODO left behind is a WARN. It is a pattern check, not a compiler, and cannot follow a call into another class: read the code too.

**Coverage, said plainly:** the tests never run the lines inside the seam that do the real query or save. Tell the person that and the expected figure ([references/testing.md](references/testing.md), Coverage), then the real one from step 6.

## 6. Deploy and run the tests (Claude Code)

1. **Retrieve before you deploy** when the class already exists in the org, and merge: never overwrite a change someone made there.
2. **Deploy the four files and run the test class in the same step**. A failing test or a class under 75 percent coverage stops the deploy, and nothing is saved:

   ```bash
   sf project deploy start --source-dir force-app/main/default/classes/Account_Giving_Summary_Invocable.cls \
     --source-dir force-app/main/default/classes/Account_Giving_Summary_Invocable_Test.cls \
     --test-level RunSpecifiedTests --tests Account_Giving_Summary_Invocable_Test -o <org-alias>
   ```

3. **If a test fails,** the action's logic or the test's expectation is wrong; fix that. A mock-only test saves nothing, so it cannot fail on the org's own rules.
4. **Report the numbers** in a table: [references/testing.md](references/testing.md), Report the numbers.

In chat: hand over the four files and the deploy command above. The person runs it in Claude Code, or deploys with their own tool and runs the test class in Setup, Apex Test Execution.

## 7. Hand it to the flow

Give the caller (the person, build-flow-section or new-mapping-flow) what the Action element needs: the action's label to search for, each input with what to pass, and each output with what it holds.

**Everyone who runs the flow needs access to the class:** without it the flow fails for them, though it works for an administrator. Who gets it where, guests and conversion flows included: [references/pattern.md](references/pattern.md), Access.

## Done when

- The action does a step Flow could not do well, and no existing action did it (step 1 was asked, naming what was found).
- The class and its test class exist together, in the pattern's shape, and `new_invocable.py check` reports no errors.
- The test class covers each scenario, and the person was told the expected coverage and what the tests do not run.
- The flow's users have Apex Class Access to the class through a permission set.
- In Claude Code: deployed with its tests passing, and the numbers reported. In chat: the four files and the deploy command handed over, with the one line saying deploying needs Claude Code.

Before reporting the action done, check it against [references/common-mistakes.md](references/common-mistakes.md).
