---
name: stripe-flow-fix
description: Finds an org's own flows that break on Stripe app 2.13 for Salesforce and fixes them as new versions that stay off until a yes. Use for "You have uncommitted work pending" on a flow that calls Stripe, "Stripe flow stopped working", "Stripe 2.13", or to check flows before the Stripe app upgrade. Needs Claude Code.
---

# Stripe Flow Fix

On Stripe app 2.13, a flow that changes something in Stripe and then calls Stripe again can stop with "You have uncommitted work pending". Setting Transaction Control to "Let the flow decide" on the later step fixes it. This skill reads every active flow, lists the ones that need it, saves each as a new version that is off, and turns them on after a second yes. Stripe requires 2.13 by January 31, 2027.

**Where a command runs.** A script's path (`scripts/...`, `../...`, `<skill>/...`) starts at this skill's folder, the one this page was read from: write that folder's full path in front of it. Stay in the person's project or working folder, where `_forms/` and the other files a command names are.

## Rules for every run

- **Changes in the org wait for a yes.** The save is one question and turning on is another, each alone in its message, and the turn ends there. A refused or failed change is a stop, never retried another way ([../../shared/standards/org-changes.md](../../shared/standards/org-changes.md), Changes in the org).
- **Say each question word for word, and pass each reply word for word.** Never shorten a reply to "yes". In production the yes has to name the org; the script checks.
- **Only the script changes a flow.** Never edit, deploy or turn on one another way, and never delete a version: the old one is the way back.
- **A flow from a package is never changed**, one from an unlocked package included. Its publisher fixes it, in a new version of the package. For the Stripe Connector Accelerator's own flows, that is its release for Stripe app 2.13.
- **Never say a flow works until someone has run it** the way it really starts. The script proves only what was saved.

## Where it runs

**Which surface.** The claude.ai app is chat, whatever it has (a shell, a folder, a cloud workspace), and so is a session that is not sure ([../../shared/standards/which-surface.md](../../shared/standards/which-surface.md), Which surface this is).

| Runtime | What works |
|---|---|
| Claude Code, with the Salesforce CLI signed in to the org | Everything below |
| claude.ai chat, with a connector or without | No list and no fix, because chat cannot save a flow. Say why the flow stops, give the steps in [references/why-flows-fail.md](references/why-flows-fail.md) (By hand in Flow Builder), and say in one line that Claude Code finds and fixes them all |

## 1. List

Ask which org only when the person has not named one and `flow-tool-kit.json` has none ([../../shared/standards/project-config.md](../../shared/standards/project-config.md)). Recommend a sandbox first: a flow has to be on to be tested the way it really starts.

```bash
python3 scripts/stripeflows.py list --target-org <org-alias>
```

It changes nothing. It reads six active flows at a time: 38 took about two minutes in a test.

**Run `list`, and `save` or `turn-on` with `--reply`, in the background, or with the longest time limit the tool has**, and wait for the end. A save takes about half a minute a flow. Then:

1. Say the list it prints: the flows to change, what a setting does not fix with what to do about each, and what could not be read. An error the person reported on a flow that is not in the list: say so, and read [references/why-flows-fail.md](references/why-flows-fail.md).
2. Some steps name no Stripe version: the list gives them `2022-11-15`, which keeps the answers the flow had before 2.13. A flow the person built **after** moving to 2.13 keeps its own: run `list` again with `--keep-version "<flow>"`.
3. Ask the question it prints under ASK, and end the turn.

## 2. Save

```bash
python3 scripts/stripeflows.py save [--flow "<flow>"]
python3 scripts/stripeflows.py save --reply "<their reply, word for word>"
```

The list already asked for every flow, so go straight to the second command. The first is for a person who wants only some of them: it asks for the ones named, and the reply then covers only those.

Each flow is read again, changed, saved as a new version that is off, and compared with what was sent. The version that runs stays on. Exit 2: the reply was no plain yes and nothing was sent: answer what they said, then ask the question it prints. Exit 1: it stopped, and says at which flow. Say that, and end the turn. After a fix, `save` alone asks for the flows that are left.

**"Sent, not confirmed", or a run that was cut off:** never say it was not saved, and never save by hand. Run `save` (or `turn-on`) without `--reply`: it looks at the org first, says what arrived, and asks only for the rest.

## 3. Turn on

```bash
python3 scripts/stripeflows.py turn-on [--flow "<flow>"]
python3 scripts/stripeflows.py turn-on --reply "<their reply, word for word>"
```

The first prints the second question, for every saved flow or only the ones named. The second acts on the reply. Before it, say who can be affected: [references/why-flows-fail.md](references/why-flows-fail.md), What the setting changes.

## Done when

Each flow that was turned on has been run by the person the way it really starts (its button, record or site page, with a Stripe test card in a sandbox), not only with Debug, which can still show the error after a correct fix. Say what is left: flows still off, and each line under "A setting does not fix these". To go back, turn the old version on in Setup, Flows.
