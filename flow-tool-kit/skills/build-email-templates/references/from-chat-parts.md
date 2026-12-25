# Emails from chat, one part at a time

When only one template, or the form's fields alone, is wanted. The whole of it in one question: [from-chat.md](from-chat.md).

For one template or the form's fields alone, each its own question, through build-template's `chatbuild.py` (`yes`, `next`, `next --org <answer>` for step `org`, `sent --step <step> --rows <answer>` for others, `reads`; `python3 ../../shared/lib/siblings.py build-template --subdir scripts`: its folder):

```bash
python3 scripts/chatemail.py context _forms/<slug>/plan.json --out org.json # the org context, then emailbuild.py build
python3 scripts/chatemail.py template _forms/<slug>/emails/build.json --template <DeveloperName> --connector "<name>" --out email.json
python3 scripts/chatemail.py settings _forms/<slug>/emails/build.json --form "<Form Template>" --connector "<name>" --out settings.json
python3 scripts/chatemail.py staff _forms/<slug>/emails/build.json --out staff-flow.zip
python3 scripts/chatemail.py check email.json --rows <file> --out fix.json # settings.json too, not chatbuild.py's
```

`settings` runs after every template it names is in the org. Nothing to ask: say `nothing_to_do`.
