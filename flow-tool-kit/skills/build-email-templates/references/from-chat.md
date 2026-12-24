# Emails from claude.ai chat

Two commands: `chatemail.py all` builds the emails and prints one question that names every change; `chatemail.py go` takes the yes and gives the prepared requests, a group at a time. **Never write an email, its field or its access yourself.**

`python3 scripts/chatemail.py start` prints this page and makes `_canvas/`. It starts empty: list nothing.

**The switch.** The `Email templates` row of [the connector page](../../../shared/standards/org-connector.md) (Chat's routes), which the script reads itself. While it says `not yet`, none of the below runs: say so, hand over `build.json` and the template files, stop.

## The two commands

1. **The saved design first.** In a new chat list this account's artifacts, once: the form's review canvas has its name, or nearly. Beside that call (Headless 360), `discover` "create an sObject record via headless" and, for listed choices, "permission sets". Then, in one step, **read its `project/ftk-settings.json` and `project/plan.json` by their paths, and save each exactly as it came into `_canvas/`, one file for each read** (two canvases: `_canvas/1/`, `_canvas/2/`). A canvas of several forms has no `plan.json`: read every `plan-<slug>.json` its `ftk-settings.json` lists, each saved under its name. In that step too, the brand kit's `project/brand-kit.json` ([brand-kit.md](../../../shared/standards/brand-kit.md) says where it is), and `describe` what discover found until one creates a record of any object, and one names FieldPermissions: `--skills`. The script takes this form's alone. None: `--canvas none`, and the form is read from the org.
2. **Everything up to the question,** from a few short answers:
   ```bash
   python3 scripts/chatemail.py all --form "<the form's name>" --emails confirmation,staff,resume --choices "confirmation:<a question whose choices they want listed>" --choices "staff:<another>" --show "staff:<an ordinary answer>" --brand brand-kit.json --skills record=<sor_id>,access=<sor_id> --connector "<name>" --out email.json
   ```
   Leave out what they did not ask for (`--emails` takes `saved` too). **The form is its record.** Several with its name: the question says which it is for (the newest) and lists the others. They mean another: the same command with `--form-id <its id>` (`go` says so too). Never ask for a rename. `--choices` puts each choice on its own line (`--choices-as list`: commas), `--show` is any other answer; `--show staff:all`, every answer of every section. **`confirmation:` or `staff:` before one keeps it to that email:** the confirmation shows only what they asked for in it; one with neither is in both. A resume email shows no answers: `resume:` and `saved:` are refused. **What is given for staff is all it shows:** each one they listed, name and phone too. None: the contact answers. `--contact`: who to write to; `--fill "[blank]=<words>"`: what goes in a blank the question names. `--words <file>`: only words the person gave.
   - **Type no color, font, name or plan.** The script writes it, with the form's own confirmation words. Emails already drawn keep their words.
   - **Never stop to ask who gets the staff notice.** `--staff-to <address>` when they said it; else the question proposes the address the form gives for questions, or says the flow waits for one.
   - **The resume email is one for the organization,** made in the same question and not switched on: naming it on the form is its switch, and `--use-resume` does that, only when they said so. **An email the form names already is live once it is made:** a resume email always, a confirmation when its sending is on. The question says it.
   - **Emails already written in a plan:** `all _forms/<slug>/plan.json` without `--emails` ([emails-format.md](emails-format.md)). A several-choices answer takes `"choices_as": "lines"` there, never a merge or a field for each choice.
   - **Its reads:** run every read it prints in one message, **each once**, save each answer whole, as it came back, under its key in one file, and run the same command with `--rows <that file>`, until it prints no `reads`. An answer in a file of its own: `--row <key>=<file>`. It keeps the answers: a change of words reads nothing again. They changed the org: `--fresh`. `to_fix`: put it right and run it again, or ask them. `look_at` is not saved: it says what to take from the answer. `ask_them` (the org's address, for a logo): ask it and end the turn. It is never a list of every field: make no read it did not print.
   - **The reply:** `say_first`, as printed, opens it: **the plugin's version line is in every first reply, a stop or a question too**, then what the org lacks or has already. `preview` and `emails`: show preview.html with each subject; `words` is what each says: never search the page. **It is a preview, not a review canvas.** Say `say_with_the_preview`. `ask`: the question, word for word, last in the same reply, and the only one. It names the org, every template with its form and subject, the new field, the permission set **and who gets it**, and whether real people then get the new email. Then the turn ends.

   They want other words: `--words`, and run it again. They want no new field: `--no-list-field`; the email keeps the semicolons. When that field is not from chat, the script prints both ways on: say them as printed.
3. **On their answer:**
   ```bash
   python3 scripts/chatemail.py go email.json --question <id> --words "<their whole message>"       # the yes, and the first group
   python3 scripts/chatemail.py go email.json --answers answers.json                               # what came back; the next group
   ```
   Each run prints `send`: all of it goes in one message, as parallel tool calls, as printed. Headless 360: a read is `dispatch_readonly` with `url` = `path`, `method` GET, `queryParams` = `params`; a change is `dispatch` with `url` = `path`, `method`, `body` and `skillId`, a field's `params` as `queryParams`; both with `userType` `builder` (another connector: the table at the top of build-template's `references/chat-build.md`). **Every request is whole, its `skillId` too: look nothing up, and read nothing it did not print**. Only when it prints `find` (no `--skills` was given) or `first` (one was refused): that `discover` and its `describe` calls, once, and the sor_id as `"skills": {"record": "<sor_id>"}` beside the answers. Save every whole answer in one JSON file, each under its step, and run it again. The words are their whole message, never cut or restated. **A yes it refuses:** say its one-line reason first, then only the short question it prints, never the list again; after a no, nothing is asked again. Only their next message answers it.
   - **Done** is `passed`: every value read back by Id and equal. The reply is `say_with_it`, every line in its order, nothing before the first (**whether a staff notice goes out now, and what its file changes**), then each `hand_over`.
   - **`hand_over` is the staff notification's flow,** which chat cannot make: attach the ZIP, and give its commands and its `say` lines as printed. Write none of your own. Another org: `staff --form-id <its Id there>`.
   - **A stop** prints `tell_them`: say it word for word and end the turn.
   - **A real difference** in a template prints one more question, with the request that puts it right in a file of its own: ask it, and on its yes `go` with that file. `still_differs` is what the correction did not touch: say each line, never that everything reads back.

## In parts

For one template or the form's fields alone, each its own question, one request at a time through build-template's `chatbuild.py` (`yes`, `next`, `sent --rows <the whole answer>`, `reads`; `python3 ../../shared/lib/siblings.py build-template --subdir scripts`: its folder):

```bash
python3 scripts/chatemail.py context _forms/<slug>/plan.json --out org.json      # the org context, then emailbuild.py build
python3 scripts/chatemail.py template _forms/<slug>/emails/build.json --template <DeveloperName> --connector "<name>" --out email.json
python3 scripts/chatemail.py settings _forms/<slug>/emails/build.json --form "<Form Template>" --connector "<name>" --out settings.json
python3 scripts/chatemail.py staff _forms/<slug>/emails/build.json --out staff-flow.zip
python3 scripts/chatemail.py check email.json --rows <file> --out fix.json       # settings.json too; not chatbuild.py's own check
```

`settings` runs after every template it names is in the org. Nothing to ask: say `nothing_to_do`.

## What it keeps to

- **The kind of template a deploy makes**: a Lightning template (`UiType` SFX, `TemplateType` custom, `TemplateStyle` none) on Form Submission, in Public Email Templates.
- **Never a second one.** Where the org has the name the new email takes the next free one, and the question says so.
- **The right names.** A merged field is read in the org and written the way the org stores it, its namespace too. One it lacks stops it.
- **Two lines on its limits**, in the question and again with the result. Not checked from chat: the Default Workflow User and Deliverability ("Check them in Setup, or in Claude Code"). Not shown from chat: the answers filled into the email.
- **Only the four fields that name a template** (`Email_Template_Name_Confirmation__c`, `_Saved__c`, `_Resume_Form__c`, `_Start_Form__c`) are written on the Form Template. Anything else in the build's settings is refused.
- **Never from chat:** what turns sending on or decides who gets it (Send switches, Recipients, Attach PDF); a test email or a test submission, whoever asks and whatever address they give; changing or deleting a template the org has (but a difference in one just made); a staff notification's flow (the `hand_over`) and the answers PDF's running user (hand over the file and the steps).
- **Another chat's** requests file is refused ("cannot verify this file").
- **A refusal is a stop:** say what is in the org and what is missing.
