# Build Email Templates: common mistakes

Read this before reporting an email build done. Each row is a mistake seen on a real build and what to do instead.

| Mistake | Instead |
|---|---|
| `{{Form_Template__r.Name}}` or any relationship merge | Direct Form Submission fields; write the form's name into the words |
| A multi-select answer merged as it is, or "a new field would be needed" and nothing offered | The build merges a list field and the one question names it with its access; turned down, `--no-list-field` and the email says what the semicolon is |
| "The form names this template already" and "it does not until it is named there" in one reply | The one line the question prints, read from the form |
| A resume link built with `pv9` or `recordId` | Merge `{{FlowToolKit__Internal_Resume_Link__c}}` |
| A Save Progress email on a stages-mode form | Stages sends the Resume Form email; Save Progress never sends there |
| A template in a new custom folder | `unfiled$public` (Public Email Templates); a new folder can deploy Hidden and break the deploy |
| Images from the site, Lightning or a static resource | Public Asset Files at their `file-asset-public` address, built per org |
| Deploying a sandbox build to another org | Build again with that org's context: the image addresses carry the org |
| Expecting the branded Save Progress email for a guest with no Contact 1 | That guest gets the built-in email by design. Tell the person |
| Testing the confirmation on a form that creates no Contact or Lead | The confirmation needs Contact 1 or Lead 1 after conversion |
| One yes taken for the deploy, the fields and the test together | One question per change, each in its own turn (`emailbuild.py ask`) |
| The template made with anonymous Apex, or as a record, in Claude Code | The source deploy, or the follow-up that names it |
| A second template by a developer name the org has, from chat | It could be sent in the first one's place. This form's own is changed in place, with what changes in the question; one that another form or flow uses too is not touched, and the new one gets a number |
| A classic template, or one with no object, from chat | Only the record `emailbuild.py` built: a Lightning template on Form Submission. The form looks for that object, and a classic template prints the merges as braces |
| The whole staff notification handed over from chat as files, or its flow with a deploy command of your own | Its template is created in chat; only its flow is handed over, with the command the script prints, which names the one file. A command for the flows folder sends every flow in it |
| Emails written from chat with requests of your own, "instead of the step-by-step scripts" | `chatemail.py start`, `all`, then `go`: one question, and as few steps. The question then names all of it, who gets the access included |
| A field for each choice, so an email shows one on each line | One field: `"choices_as": "lines"`. A new choice is a change to one formula |
| Turning on Send Confirmation Email, Recipients or Attach PDF from chat | Never: naming the template is all chat writes there. Give the person the one line |
| A test email from chat, because they asked for one | Never. Say what was not checked; they submit the form themselves, or test in Claude Code |
| A test refused because staff would be emailed, so the notification's addresses are changed | Never: who gets the live email does not change. The test is a follow-up the person does by submitting the form |
| "I'll create a test submission, then..." and creating it | Saying is not asking: `ask --step test`, and end the turn |
| A test submission created, then the send refused for an unverified Default Workflow User | The sender check first (step 6) |
| Calling it done after the deploy | A test email read back is the proof |
| Using the person's, the admin's or any real address as the test recipient | `ftk.test.recipient@example.org`, from `emailbuild.py test-submission`. The person sees it in an inbox by submitting the form themselves |
| Attach PDF on, no running user | Deploy the subscriber config, then Suspend and Resume the trigger |
| A staff notification's flow copied or deployed to a second org | It finds the form by its record, and the record differs in each org, so there it does nothing. Make it again for that org, with the Id of its form |
