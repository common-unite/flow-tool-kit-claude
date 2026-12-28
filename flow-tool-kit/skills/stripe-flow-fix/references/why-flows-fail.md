# Why a flow fails on Stripe app 2.13

What breaks, what the setting does, what it cannot fix, and where each statement comes from.

**Contents**

- What breaks
- What the setting changes
- By hand in Flow Builder
- What a setting cannot fix
- Staff and visitors
- What the list does not see
- Where this comes from

## What breaks

1. **A second call after a change.** The Stripe app saves a record in Salesforce after each change it sends to Stripe. Salesforce allows no further call to an outside service while that save is pending. So any Stripe step after a change fails, one that only reads included. So does a call to any other service: an External Service action, or an HTTP callout made in Flow Builder. [Tested for Stripe steps, Salesforce, Stripe]
2. **A call that names no Stripe version.** "Call a Stripe API Endpoint" with the version blank used `2022-11-15` before, and uses `2025-04-30.basil` on 2.13. Some answers have another shape, so a field can come back blank with no error. An invoice, for one, no longer has `payment_intent`, and a product no longer has `features`. With `2022-11-15` named, `features` is back. [Stripe, Tested]

**A record the flow itself saves before a Stripe step gives the same error**: a Create, Update or Delete Records step with no screen between them. That is so on every version of the Stripe app, so the list does not name it. The same setting on the Stripe step fixes it. [Salesforce]

Not affected: reads with no change before them, one change and nothing after it, and steps with a screen or a real pause between them. [Tested]

## What the setting changes

"Let the flow decide" saves what is pending and starts a new transaction before the step, only when it is needed. [Salesforce]

- Steps already done stay done when a later step fails.
- Between two screens nothing waits: the person sees the usual spinner, and the next screen has its values. In the tests it came in under two seconds, with one later step and with two. Steps after the last screen were not tested. [Tested]
- With no screen open, in a flow that a record or a program starts, the later steps run in the background, and each one can wait up to about a minute. In the tests a record-triggered flow with one was done after about 50 seconds, and a flow with two after about two minutes. [Tested]
- Apex or an outside system that starts the flow gets its answer before the flow ends, so an output such as an invoice id can still be blank, and the flow's status reads `Waiting`. Check what the caller does with it before turning the flow on. [Tested]

## By hand in Flow Builder

1. Open the flow. Find each step that creates, updates, sends, pays, expires or deletes something in Stripe. Count a step that runs one of the Stripe Connector's flows too.
2. Find each Stripe step, and each call to another service, that can run after one of those with no screen between them. Look inside loops, subflows and fault paths.
3. On each: Advanced, Transaction Control, **Let the flow decide**.
4. On "Call a Stripe API Endpoint" with a blank API version, type `2022-11-15`. A flow built after the move to 2.13 gets the version it was built with.
5. Save as a new version. Turn it on, then run it the way it really starts.

## What a setting cannot fix

| What | What to do |
|---|---|
| The org's own Apex action that calls out and is not marked | A developer adds `callout=true` to its `@InvocableMethod` line. Without it the setting does nothing. Then run the list again [Salesforce, Tested] |
| Apex that calls Stripe twice itself | A developer turns the save off (`performDmlSaveAfterCalls` false) on every call but the last. The 2022 actions have no such switch: move to the direct call or a 2025 action [Stripe, Tested] |
| Another package's Apex action after a change. Its code is hidden, so the list cannot tell whether it calls out | Check by hand: set Transaction Control to "Let the flow decide" on it and run it once. If it still fails, ask that package's publisher |
| A flow that came with an unlocked package | Make the change in the package's own source: its next version puts the old flow back |
| A version taken from a variable or formula | Check that it is never blank |
| A step on the path that runs as soon as a record is saved | Move it to the path that runs asynchronously, where Transaction Control can be set [Spec] |
| The Stripe Connector's own customer action, or one of its flows | Install the Stripe Connector release made for Stripe app 2.13 [Spec] |
| A Process Builder process or another kind of flow | Make the change in Setup, or move the work to a flow |

## Staff and visitors

A step that changes something in Stripe with a 2022 action can stop for people who are not admins, after Stripe has already acted: the app then saves its own log record, and they may have no access to it. Transaction Control does not help. Test the flow in a sandbox as one of those people. To fix it, replace the step with the same action from Stripe's 2025 extension and set `performDmlSaveAfterCalls` to false; its answers have another shape, so check every field the flow reads. This was seen with one 2022 action; the others were not tested. [Spec]

## What the list does not see

- Flows that are off, and newer drafts. Run the list again before turning one on.
- Apex that calls Stripe through another class, unless its action is marked `callout=true`, and Apex outside flows.
- Standard actions that call an outside service. Look for one after a change.
- The steps of packaged flows. A call of a packaged Stripe flow counts as a change, so a step after it may get the setting without needing it. That does no harm: with nothing pending, the step runs as before. [Salesforce]

## Where this comes from

- **Tested:** the Stripe Connector Accelerator's own flows and small test flows, run on Stripe app 2.13 with only this setting changed (December 2026). The list, the save and the turning on ran on a scratch org too: each saved copy differed from the old version in the steps the list named and nowhere else, and a newer draft stayed.
- **Spec:** the accelerator's plan for Stripe app 2.13 and its upgrade guide.
- **Salesforce:** the Apex Developer Guide, "Making Callouts to External Systems from Invocable Actions": the flow starts a new transaction only when the action is marked `callout=true`, the step lets the flow decide, and something is pending.
- **Salesforce, other services:** the Spring '21 release notes, "Avoid Callout Errors in Screen Flows Automatically": Transaction Control is there for all custom actions, and for standard actions only if they perform a callout. Flow files saved by Flow Builder hold it on External Service actions too. A fixed External Service step has not been run in our tests.
- **Stripe:** its support page "Upgrade the Stripe App for Salesforce Platform to version 2.13".
