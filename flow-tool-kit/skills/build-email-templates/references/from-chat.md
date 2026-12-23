# Emails from claude.ai chat

Two commands: `chatemail.py all` reads the org, builds the emails and prints one question that names every change; `chatemail.py go` takes the yes and gives the prepared requests, a group at a time, to send in one message. That is as short as writing the changes yourself, and everything in it was named, is read again before it is written, and is compared after. **Never write an email, its field or its access with requests of your own:** the person would be asked about less than what happens. The rules they keep to are in [../../shared/standards/org-connector.md](../../../shared/standards/org-connector.md) (What every change in chat keeps to). Claude Code has its own steps in SKILL.md.

**The switch.** The `Email templates` row of that page (Chat's routes). While it says `not yet`, none of the below runs: `chatemail.py` writes nothing and says so. Say that one line, hand over `build.json` and the template files, and stop.

## The two commands

1. **Write the emails** into `_forms/<slug>/plan.json` (or `emails.json`, the same keys: [emails-format.md](emails-format.md)): the form's name, its style, and each email's subject, heading and words. What they asked about an answer with several choices goes in as `"choices_as": "lines"` in `emails` (one on each line) or `"list"` (commas between them, what it is without a word on it). Never a merge or a field for each choice: one field shows them all.
2. **Everything up to the question:**
   ```bash
   python3 scripts/chatemail.py all _forms/<slug>/plan.json --connector "<name>" --out email.json      # its reads; then again with --rows <file>
   ```
   Run every read it prints in one message, save each answer whole, as it came back, under its key in one file, and run it again with `--rows <that file>`: once, or twice when an answer has several choices. It asks for the My Domain URL only when the emails show an Asset File. It reads exactly the fields these emails merge, never a list of every field: make no read it did not print. Then it has built the emails and prints the reply:
   - `say_first`: the plugin's version line, and each list field the org has already, with what using or changing it means. First in the reply, as printed.
   - `preview` and `emails`: show preview.html with each subject. **It is a preview, not a review canvas:** say `say_with_the_preview`. A canvas is drawn only when form-design designs the form and its emails.
   - `ask`: the question, word for word, last in the same reply. It names the org, every template with its form and subject, the new field, the permission set **and who gets it**, each field on the form with its value now, whether real people then get the new email, and what chat could not check. Then the turn ends.

   They want other words: change the plan and run it again. They want no new field: again with `--no-list-field`; the email keeps the semicolons and says what they are. When the script says that field is not from chat, it prints both ways on: say them as printed.
3. **On their answer:**
   ```bash
   python3 scripts/chatemail.py go email.json --question <id> --words "<their whole message>"       # the yes, and the first group
   python3 scripts/chatemail.py go email.json --answers answers.json                               # what came back; the next group
   ```
   Each run prints `send`: all of it goes out in one message, as parallel tool calls, exactly as printed (how a read and a change are sent: the table at the top of build-template's `references/chat-build.md`, with what chat-build.md says a change through Headless 360 also takes). Save every whole answer in one JSON file, each under its step, and run it again. The words are the person's whole message, never cut or restated. **A yes it refuses:** say its one-line reason first, then the question word for word; after a no, nothing is asked again. Only their next message answers it. A plain email is four groups (read again, the templates, the form, the read back); a new field adds four.
   - **Done** is `passed`: every value read back by Id and equal. Say it, each line of `say_with_it`, and each `hand_over`.
   - **`hand_over` is the staff notification's flow,** which chat cannot make: attach the ZIP, and give its commands and its `say` lines as printed. The deploy command names that one file. Never write one of your own: a command that names the flows folder sends every flow in it. It comes with `nothing_to_do` too, when the emails are there already. The flow is for this org alone: for another org it is made again, there or with `staff --form-id <the form's Id there>`.
   - **A stop** prints `tell_them`: say it word for word and end the turn. It names what is in the org and what is missing, and its yes goes on from there. A change that came back with no answer is looked for by its name before it is sent again.
   - **A real difference** in a template prints one more question, with the request that puts it right in a file of its own: ask it, and on its yes `go` with that file. One that stays is said, and the person looks at it in Setup. `still_differs` is what the correction did not touch: say each line, never that everything reads back.

## In parts

For one template alone, or the form's fields alone, each with its own question in its own message, one request at a time through build-template's `chatbuild.py` (`yes`, `next`, `sent --rows <the whole answer>`, `reads`: `python3 ../../shared/lib/siblings.py build-template --subdir scripts` prints its folder):

```bash
python3 scripts/chatemail.py context _forms/<slug>/plan.json --out org.json      # the org context, then emailbuild.py build
python3 scripts/chatemail.py template _forms/<slug>/emails/build.json --template <DeveloperName> --connector "<name>" --out email.json
python3 scripts/chatemail.py settings _forms/<slug>/emails/build.json --form "<Form Template>" --connector "<name>" --out settings.json
python3 scripts/chatemail.py staff _forms/<slug>/emails/build.json --out staff-flow.zip
python3 scripts/chatemail.py check email.json --rows <file> --out fix.json       # settings.json too; not chatbuild.py's own check
```

`settings` runs after every template it names is in the org. When the form names the template already there is nothing to ask: say what `nothing_to_do` says.

## What it keeps to

- **The kind of template a deploy makes**: a Lightning template (`UiType` SFX, `TemplateType` custom, `TemplateStyle` none) on Form Submission, in Public Email Templates (the folder is the org's Id). The form looks for its confirmation by developer name and that object, and a classic template prints the merges as braces. Both values are compared when it is read back, and the form's fields are never set to a template of another kind.
- **Never a second one.** A developer name the org already has, in any folder, stops it: the newest by a name is the one that is sent.
- **The right names.** A merged field is read in the org and written the way the org stores it, under its own namespace too. One the org lacks stops it.
- **Two lines on its limits**, in the question and again with the result. Not checked from chat: the Default Workflow User and Deliverability ("Check them in Setup, or in Claude Code"). Not shown from chat: the answers filled into the email, since no test email is sent from here (chat cannot read the sender).
- **Only the four fields that name a template** (`Email_Template_Name_Confirmation__c`, `_Saved__c`, `_Resume_Form__c`, `_Start_Form__c`) are written on the Form Template. Anything else in the build's settings is refused, whoever put it there.
- **Never from chat:** what turns sending on or decides who gets it (the Send switches, Recipients, Attach PDF: the person turns them on, or Claude Code sets them); a test email or a test submission, whoever asks and whatever address they give; changing or deleting a template the org has (the one update is a real difference in a template this file just made); a staff notification's flow (its template is made here, its flow is the `hand_over`) and the answers PDF's running user (a deploy: hand over the file and the steps).
- **Another chat:** a requests file this chat did not make is refused ("cannot verify this file"). Run the same command again: it reads what is in the org, says so when the template is there exactly as built, and asks again for what is missing.
- **A refusal is a stop:** say what is in the org and what is missing. An answer that may have worked is recorded as it came: the org is read by the developer name before anything is sent again.
