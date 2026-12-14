# Flow Access Fix: the first reply

The shape of the first reply to a report of the access message, in full. SKILL.md holds the order; read this before writing that reply.

The first reply to a report of this error **explains before it asks**. Run the read-only checks the org allows first (section 1), then answer in this shape, in this order:

1. **The usual causes**, all four, in a short paragraph or list, for a guest form:
   - the form's flow, or **a subflow it calls**, is **not granted** to the guest user's permission set (Form Flow (Guest User));
   - the flow is set to **require permission to run** with no grant, or is granted without that setting: each needs the other;
   - **Save Progress, Stages or a resume link** needs a **system-mode copy** of the save or prefill flow, which is the org's own choice to make (section 7);
   - the **sharing** on the records the flow reads: no guest sharing rule.
2. **What the org read has already ruled out, or found**, one line each ("Save Progress is off on every guest template, so not the third"). When `diagnose` found a flow the guest cannot run, **name that flow and the exact grant** its `fix` lines print (the flow, the permission set) now: no log is needed first.
3. **One question, last: which site, and which form** (its public address is best). One question, not two, and no cause waits on its answer. Skip it when the request named them.

Signed-in and staff reports take the same shape with that audience's set. The next step after the answer is the no-browser reproduction (section 4), never a debug log.
