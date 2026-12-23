# Flow Access Fix: common mistakes

Read this before reporting an access fix done. Each row is a mistake seen on a real fix and what to do instead.

| Mistake | Instead |
|---|---|
| Asking which site before saying anything | The four usual causes and what the org read ruled out, then the one question |
| A debug log as the next step | `flowaccess.py reproduce` first: it changes nothing. The log is its own question, last |
| "The fix depends on a log" when `diagnose` found the flow | Name the flow and the grant from its `fix` lines now |
| Granting the flow and stopping | Restrict it too: a grant does nothing on an unrestricted flow |
| Restricting the flow and stopping | Grant it to every audience, staff included |
| Debugging object access, field access or Apex first | The two steps first, every time |
| Testing in the guest session that was already open | A new private window, or the logout address |
| Checking the packaged save flow when an override is active | Check and grant the flow that runs |
| Adding your flow to a packaged permission set | The org's own set for that audience |
| A guest sharing rule with no criteria | Criteria from what the flow reads |
| A guest rule on Form Submission to clear the pre-fill warning, offered or asked for | Refused: anyone could read the form's default answers. The two ways in guest-sharing.md, The pre-fill warning |
| A system-mode copy built from an old file or from source | Retrieve the packaged flow from the same org first |
| From chat, granting the flow and assigning the set on one yes | Two questions, each alone: `chataccess.py`, then `newfields.py --chat assign` |
| "The guest user" in a question a partner answers | "Anyone who is not signed in" |
| From chat, a record for a set chat did not make, a guest user or a system-mode flow | `chataccess.py` stops there: say what it said, with the Setup steps |
| Activating a system-mode copy without the person's yes | Deploy it inactive, say that every audience's saves will run through it in system mode, activate on their yes |
| One yes taken for the copy's deploy, grant, assignment and activation | Four questions, in that order, each in its own message |
| Building the save override for a guest form that submits once | Only Save Progress, Stages or Autosave need it; otherwise the packaged flow stays |
| An Edit permission set for the guest user | Guests save through the save override; Salesforce blocks Edit for guests |

## Done when

SKILL.md, Done when, in full.

- The message is gone for every audience, tested in a new session as that audience.
- Every flow a guest or portal user runs, and every subflow, requires permission to run and is granted in the org's own set for that audience.
- Every record a guest flow or form reads is shared by a read-only guest rule the person agreed to, with criteria, and nothing more.
- A guest form with Save Progress, Stages, Autosave or resume has its active system-mode copies, each deployed, granted, assigned and activated on its own yes, and a resume walk passed in a new private window (the person's own, or Claude Code's save walk on their yes). An org whose guest forms each submit once keeps the packaged flows, and the person was told why.
- Everything created carries a description in the shape [../../shared/standards/documentation.md](../../../shared/standards/documentation.md) sets: what it is for and, for system mode, why.
- The person has a short list of what changed and why, and of what is not from chat yet with who does it.
