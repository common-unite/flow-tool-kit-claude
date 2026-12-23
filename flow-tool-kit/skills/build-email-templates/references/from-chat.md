# Emails from claude.ai chat

Two commands: `chatemail.py all` reads the org, builds the emails and prints one question that names every change; `chatemail.py go` takes the yes and gives the prepared requests, a group at a time, to send in one message. Everything in it was named, is read again before it is written, and is compared after. **Never write an email, its field or its access with requests of your own:** the person would be asked about less than what happens.

**The switch.** The `Email templates` row of [the connector page](../../../shared/standards/org-connector.md) (Chat's routes), which the script reads itself. While it says `not yet`, none of the below runs: `chatemail.py` writes nothing and says so. Say that one line, hand over `build.json` and the template files, and stop.

## The two commands

1. **Everything up to the question,** from a few short answers:
   ```bash
   python3 scripts/chatemail.py all --form "<the form's name>" --emails confirmation,staff --choices "<the question whose choices they want listed>" --staff-to <address> --brand brand-kit.json --connector "<name>" --out email.json
   ```
   Leave out what they did not ask for. `--emails`: confirmation, staff, saved, resume. `--choices` puts each choice on its own line (`--choices-as list`: commas). `--show "<question>"`: another answer. `--contact`: who to write to, when it stops for want of one. `--words <file>`: only words the person gave. The resume email is one for the organization: one the org has is used as it is.
   - **Type no color, font, name or plan.** The script writes the plan, with the form's own confirmation words. `--brand` is the kit's `project/brand-kit.json`, saved as it came ([brand-kit.md](../../../shared/standards/brand-kit.md) says where it is); leave it out when the design wears the brand already or there is no kit.
   - **The saved design:** a `_forms/<slug>/plan.json` of this chat is found by the form's name. One saved elsewhere: `--design <file>`. Emails it drew, or an `emails.json` beside it holds, keep their words: the script writes a file of its own, never over those. Only the canvas's link: do not type its plan out; the script reads the form instead.
   - **Emails already written in a plan:** `all _forms/<slug>/plan.json` without `--emails` ([emails-format.md](emails-format.md)). A several-choices answer takes `"choices_as": "lines"` there, never a merge or a field for each choice.
2. **Its reads:** run every read it prints in one message, save each answer whole, as it came back, under its key in one file, and run the same command with `--rows <that file>`, until it prints no `reads`: twice, a third time when the org has an email by one of these names (it is compared) or a hand-written plan's images or lists come up late. `ask_them` (the org's address, for a logo): ask it and end the turn. `look_at` is the one read that is not saved: it says what to take from the answer. It is never a list of every field: make no read it did not print. Then it has built the emails and prints the reply:
   - `say_first`: the plugin's version line, each email the form names that the org does not have, and each list field the org has already. First in the reply, as printed.
   - `preview` and `emails`: show preview.html with each subject. **It is a preview, not a review canvas:** the very HTML that is created, with made-up answers in it. Say `say_with_the_preview`.
   - `ask`: the question, word for word, last in the same reply. It names the org, every template with its form and subject, the new field, the permission set **and who gets it**, whether real people then get the new email, and what chat could not check. Then the turn ends.

   They want other words: `--words`, and run it again. They want no new field: again with `--no-list-field`; the email keeps the semicolons and says what they are. When the script says that field is not from chat, it prints both ways on: say them as printed.
3. **On their answer:**
   ```bash
   python3 scripts/chatemail.py go email.json --question <id> --words "<their whole message>"       # the yes, and the first group
   python3 scripts/chatemail.py go email.json --answers answers.json                               # what came back; the next group
   ```
   Each run prints `send`: all of it goes out in one message, as parallel tool calls, exactly as printed. Headless 360: a read is `dispatch_readonly` with `url` = `path`, `method` GET, `queryParams` = `params`; a change is `dispatch` with `url` = `path`, `method`, `body` and `skillId`, a new field's `params` as `queryParams`; both with `userType` `builder` (another connector: the table at the top of build-template's `references/chat-build.md`). **`find`** comes once, with the first reads: run each `discover` and the `describe` calls after it beside them, take the skill whose describe names the addresses in `its_describe_names`, and save its sor_id as `"skills": {"record": "<sor_id>"}` beside the answers. Every later request is then printed whole: look nothing else up. Save every whole answer in one JSON file, each under its step, and run it again. The words are the person's whole message, never cut or restated. **A yes it refuses:** say its one-line reason first, then the question word for word; after a no, nothing is asked again. Only their next message answers it. A plain email is four groups (read again, the templates, the form, the read back); a new field adds four.
   - **Done** is `passed`: every value read back by Id and equal. Say it, each line of `say_with_it`, and each `hand_over`.
   - **`hand_over` is the staff notification's flow,** which chat cannot make: attach the ZIP, and give its commands and its `say` lines as printed. The deploy command names that one file. Never write one of your own: a command that names the flows folder sends every flow in it. It comes with `nothing_to_do` too. The flow is for this org alone: for another org it is made again, there or with `staff --form-id <the form's Id there>`.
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
