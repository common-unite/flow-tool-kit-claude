# A field the org lacks, from chat

Read when the chat dry run stops on a missing field ([chat-build.md](chat-build.md) has how a request is sent). No form is created before every field has a home.

A generic field fits: ask step 1 first. They chose new fields: run the dry run with `--create-fields`, whose one question covers steps 2 to 4 and the form. **A new form runs none of 2 to 4 by hand.** Without `--answered`, 2 to 4 each ask their own question and end the turn.

## The steps

1. **Where the answers go.** `python3 scripts/newfields.py plan.json --home --only <fields>` takes the free generic fields from the library (a form that is built: its `reads`, given back with `--rows`), then prints the `ask`. The routes:
   - the form's generic fields (recommended whenever one fits; only the questions nothing fits are listed as new, and chat creates those);
   - chat creates them all (recommended only when nothing fits);
   - by hand, or Claude Code.
   - **A Claude Code session** (local or claude.ai/code, by the which-surface.md rule) that builds through the connector adds `--surface code --org <alias>` to this and every `newfields.py` step here.
2. **Chat creates them.** `newfields.py plan.json --chat fields --rows <file> --out fields.json` prints the question. The one yes covers every field in it. Then:
   - **`next --org` gives every field's create at once: send them all in one message, as parallel tool calls**, record each answer with `sent`, in any order, then `next` again. When the printed `skillId` is refused, `next` says to run discover and describe once, for all of them.
   - One whose answer may have worked is looked for by name first; not there, it goes once more under the same yes: no new question.
   - A field the org refused (`results` with `success` false, whatever the status) is said with its own error once every answer is in, and asked about again.
   - Then one Tooling read gives every field's stored name, which goes in the plan and is used from there.
   - `reads` prints one definition read per field (a Tooling query gives Metadata for one record at most): send them together, save each under its step, then one `check`, whose `fields` names each field that failed and why.
3. **Access.** `newfields.py plan.json --chat access --rows <file> --from fields.json --out access.json`: one permission set of chat's own for this form, with Read and Edit on exactly those fields, given to nobody. Nobody sees a new field until access is given. More fields later go into that same set.
   - **The fields were in the org already:** the same command without `--from` looks for a set of the form's name. `nothing_to_make`: say that line, make no set, and go to 4. Any other answer: say its reason and the Setup step, and stop. Never mark a field the org had as new (`new_field`) to reach this step.
4. **Who gets it.** `newfields.py plan.json --chat assign --rows <file> --out assign.json` asks: the account this chat is connected with, another person by name, or nobody.
   - A name is an answer, not a yes: run it again with `--named "<name>"` (or `--person <user Id>`), and ask what it prints.
   - **A set chat did not make** is asked about by the same command (`--permission-set` for the one the person named) only when it opens Read and Edit on this form's own fields and nothing else. It is given as it is.
   - A guest user gets it in Setup, never from chat.
   - No is a full answer: say who has to get the set before the form works for them.

## The other answers

- **Generic fields:** `newfields.py plan.json --use-generic --rows <file>` puts each one in the plan, with the question's own words as its label; draw the plan again. The questions it prints as `left` are the new fields: step 2 with `--only` those.
- **By hand:** give the person the list (label, type, object, choices) and the access it needs. Once done, resync the library, and use its names.
- **Claude Code (chat):** give them `plan.json` and `flow-tool-kit.json`.
- **The Salesforce CLI (Claude Code):** `newfields.py plan.json --list --only <fields>`, its ask word for word, then on the yes `--out`, deploy and assign, and read the org again from the dry run.
