# Flow Access Fix: the grant and the assignment from chat

Step 3, from claude.ai chat with a Salesforce connector. Read this before the first grant or assignment from chat: the commands, the three steps, how a read and a change are sent, and what the scripts stop at.

Two changes, two questions, never in one message and never together with another change. The rules, and whether each route is on, are in [../../shared/standards/org-connector.md](../../../shared/standards/org-connector.md) (What chat builds, Chat's routes): access to a flow, access to an Apex class, giving someone a permission set, and giving a guest user anything. **Only in the permission set chat made for that form in this org** (build-template's `newfields.py --chat access`), by the plan's own record of it and the org's answer.

Each script prints its reads first (the org's namespace before any other), then the question to ask word for word, and writes the requests; send nothing it did not print, but for what chat-build.md says a change through Headless 360 also takes. build-template's scripts are in the folder that `python3 ../../shared/lib/siblings.py build-template --subdir scripts` prints:

```bash
python3 scripts/chataccess.py --flow <Flow_Api_Name> --plan plan.json --connector "<name>" --out grant.json     # or --class <Apex_Class>; --plan again for another form's set
python3 <build-template's scripts>/newfields.py plan.json --chat assign --person <user Id> --connector "<name>" --out assign.json     # the assignment
```

1. **Read.** Run each read it prints through the connector, save each answer whole, as it came back, under its key in one file, and run it again with `--rows <that file>` until it prints no more. A read that fails is a stop: say which.
2. **Ask `ask`, word for word**, alone, and end the turn. A grant's question names the flow or class, every permission set it goes into, and who has each set. An assignment's names each person and everything the set opens, read from the org. A guest user is said as **"anyone who is not signed in"**, in the question and in what you say afterwards.
3. **On the yes,** build-template's `chatbuild.py`: `yes` with the printed `question` id, then `next <file>`, one request at a time, each whole answer saved in a new file. The answer to the step `org` (which org is connected) goes back with `next <file> --org <its answer>`, which gives the change; every other answer with `sent <file> --step <its step> --rows <its answer>`, then `next <file>` again (the first ones read again what the question rested on, and anything else there now is a stop), then `reads` and `check`.

   The grant or the assignment is done when the check passes. A refusal is a stop: say what is in the org and what is missing, and delete nothing. An answer that may have worked is `unclear`: what it made is read before anything is sent again.

**How a read and a change are sent** is the table at the top of build-template's `references/chat-build.md` (the part each connector takes, `path`, `params` and `soql` apart); save every answer whole, as it came back. **A yes the script refuses, and a no,** are step 4 there: say what it prints, the same question with one line above it; after a no, nothing is asked again. The words handed in are the person's whole message, never cut or restated, and a refused answer closes its question: only their next message answers the one it prints.

They stop, with nothing written, at a set chat did not make (a profile's, a package's, and one a plan only names among them), at a set a guest has or that is inside a group and at a guest user (while that route is off), at a flow that runs in system mode, and at a flow another one runs in place of. The assignment alone has one case more: a set the org had already, given as it is, when the org says it opens this form's own fields and nothing else.

Say what it said, in one line, then the Setup steps ([references/setup-clicks.md](setup-clicks.md)). A flow that is only a draft can be granted. The grant does nothing until the flow requires permission to run: say so when it does not yet. A requests file from another chat is refused ("cannot verify this file"): run the same command again, which reads what is in the org and asks again only for what is missing. Nothing is bundled (the flow's subflow is its own grant, its own yes) and nothing is ever removed.
