# Emails from claude.ai chat

Two changes in the org, each its own question in its own message: the email template, then naming it on the Form Template. Each waits for its own yes. The rules they keep to are in [../../shared/standards/org-connector.md](../../../shared/standards/org-connector.md) (What every change in chat keeps to): read it first. Claude Code has its own steps in SKILL.md.

**The switch.** The `Email templates` row of that page (Chat's routes). While it says `not yet`, none of the below runs: `chatemail.py` writes nothing and says so. Say that one line, hand over `build.json` and the template files, and stop.

**How a read and a change are sent** is the table at the top of build-template's `references/chat-build.md` (the part each connector takes, `path`, `params` and `soql` apart); save every answer whole, as it came back. **A yes the script refuses, and a no,** are step 4 there: say its one-line reason first, then the question word for word; after a no, nothing is asked again. The words handed in are the person's whole message, never cut or restated, and a refused answer closes its question: only their next message answers the one it prints.

## Steps

1. **The org context, then build and look.**
   ```bash
   python3 scripts/chatemail.py context _forms/<slug>/plan.json --out org.json     # its reads, then again with --rows; --instance-url when it asks
   python3 scripts/emailbuild.py build _forms/<slug>/plan.json --org org.json
   ```
   The first reads exactly the fields these emails merge and the images they show, never a list of every field, and writes `org.json`: make no read it did not print. For an answer with several choices (`several_choices` in what it prints) it also reads the choices, and the build merges a formula field that shows them as a list ([merge-fields.md](merge-fields.md), Several choices). Then SKILL.md, steps 1 and 2. With the preview, say each line it carries about a picture on a website. The person has agreed the words.
2. **The template, one at a time.**
   ```bash
   python3 scripts/chatemail.py template _forms/<slug>/emails/build.json --template <DeveloperName> --connector "<name>" --out email.json
   ```
   It prints its reads first: the org's namespace, whether the developer name is taken, and the Form Submission fields the email merges. Run each through the connector, save each answer whole, as it came back, under its key in one file, and run it again with `--rows <that file>` until it prints no more. Then it prints `ask`: ask it word for word, alone, and end the turn. It names the org, the template, the form and the subject, whether the form names this template already (read from the form itself: say nothing else about it), and what chat could not check. **The email needs a list field the org lacks:** this same question names the field, a permission set with Read on it alone, and who gets that set: one yes makes all of it, the template last. They want no new field: `emailbuild.py build ... --no-list-field`, then this step again; the email keeps the semicolons and says what they are. When the script says that field is not from chat, it prints both ways on: say them as printed.

   A staff notification's template is created the same way, on its own yes. Then `python3 scripts/chatemail.py staff _forms/<slug>/emails/build.json --out staff-flow.zip` writes its flow alone and prints the commands: give both, with each line of `say`.
3. **On the yes,** build-template's `chatbuild.py` (`python3 ../../shared/lib/siblings.py build-template --subdir scripts` prints its folder): `yes` with the printed `question` id, then `next` and `sent --rows <the whole answer>`, one at a time, as printed, with what chat-build.md says a change through Headless 360 also takes (the first reads again that the name is still free), then `reads`, and **`python3 scripts/chatemail.py check email.json --rows <file> --out fix.json`** (not chatbuild.py's own check: this one has the two limits to say, and a way on). The template is in the org when it passes: every value sent, read back by Id and equal, the HTML by what it says (Salesforce spells the same HTML its own way: an empty head, `<br />`, `&nbsp;`). **A real difference** prints what differs and one more question, with the one request that puts it right: ask it, word for word, alone, and on its yes the same steps with `fix.json`. One that stays is said, and stops there: the template is not named on the form, and the person looks at it in Setup.
4. **Naming it on the form, its own question**, after every template it names is in the org:
   ```bash
   python3 scripts/chatemail.py settings _forms/<slug>/emails/build.json --form "<Form Template>" --connector "<name>" --out settings.json
   ```
   It names each field, its new value and what it holds now, says whether sending is already on (real people then get the new email), and gives the one line to say: "To start sending, turn on Send Confirmation Email on the Form Template, once the sender is checked." Beside it is what else has to be true, from the form as it is: a Conversion Type that makes a Contact or Lead, and the access a guest and the user the email is sent as need. Say all of it (`say_beside_it`). When the form names the template already there is nothing to ask: say what `nothing_to_do` says. The same steps follow its yes, `chatemail.py check settings.json` too. Say that line again with the result.

## What it keeps to

- **The kind of template a deploy makes**: a Lightning template (`UiType` SFX, `TemplateType` custom, `TemplateStyle` none) on Form Submission, in Public Email Templates (the folder is the org's Id). The form looks for its confirmation by developer name and that object, and a classic template prints the merges as braces. Both values are compared when it is read back, and the form's fields are never set to a template of another kind.
- **Never a second one.** A developer name the org already has, in any folder, stops it: the newest by a name is the one that is sent.
- **The right names.** A merged field is read in the org and written the way the org stores it, under its own namespace too. One the org lacks stops it.
- **Two lines on its limits**, in both questions and again with the result. Not checked from chat: the Default Workflow User and Deliverability ("Check them in Setup, or in Claude Code"). Not shown from chat: the answers filled into the email, since no test email is sent from here (chat cannot read the sender).
- **Only the four fields that name a template** (`Email_Template_Name_Confirmation__c`, `_Saved__c`, `_Resume_Form__c`, `_Start_Form__c`) are written on the Form Template. Anything else in the build's settings is refused, whoever put it there.
- **Never from chat:** what turns sending on or decides who gets it (the Send switches, Recipients, Attach PDF: the person turns them on, or Claude Code sets them); a test email or a test submission, whoever asks and whatever address they give; changing or deleting a template the org has (the one update is the question above, for a template this file just made); a staff notification's flow (its template is made here, its flow is `chatemail.py staff`'s ZIP) and the answers PDF's running user (a deploy: hand over the file and the steps).
- **Another chat:** a requests file this chat did not make is refused ("cannot verify this file"). Run the same command again: it reads what is in the org, says so when the template is there exactly as built, and asks again for what is missing.
- **A refusal is a stop:** say what is in the org and what is missing. An answer that may have worked is `chatbuild.py unclear`: the org is read by the developer name before anything is sent again.
