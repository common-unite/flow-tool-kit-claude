# Changing a form that is built, from chat

Read when the form is in the org already (the plan has `build.template_id`, or the person names a live form). How a request is sent, the yes and the stops are chat-build.md's.

- **One setting is a rebuild too,** never a write of your own. First of all: `python3 scripts/changeform.py --form "<its name>" --edits -` (it says what it takes), then what each command prints. It makes the change in the plan, prints the reads and the question, and the canvas follows the org. No copies by hand, and never read the form another way. Something else asked for in the same message (an email): `--other "<that part, in their words>"`, done after this change.
- **A whole plan** takes the dry run of chat-build.md, which prints `reads` first. It updates the template, its pages and its sections in their place, and creates what is new.
- **`nothing_to_change`:** say it and stop.
- **A line nobody asked for** is one the plugin adds itself, and says so beside the question: a rule of the live form that does not work, a page or section numbered again or there twice. It stays, and the person decides by the question. A part they do not want: `python3 scripts/changeform.py <plan> --without "<its name>"`, which asks again without it. A rule they leave alone is not offered again in this chat.

What the question tells the person, each in its own line:

- **A page is known by what it is, not by its number**: the record the last build left for it, then its title and the sections on it. A page put before the others, moved or renamed keeps its record and its sections, and the question says "Page 2, Household, is new. The pages after it move one down."
- **A page or section the design dropped stays**, named: the person removes it in Form Builder. A page goes after the design's own. A question dropped from a section that stays comes off, named by its label.
- **A section moved to another page** is written again there, since Salesforce moves no section to another page. The old one stays, and the question always names it: its questions are asked twice until the person deletes it in Form Builder. The same is said of one an earlier change left.
- **Texts.** A text an earlier build wrote (`build.wrote` in the plan), still as it wrote it, that the design no longer has is emptied, and the question names each. One somebody changed since, or that only a hand put in the plan, stays and is named. Any other text is never touched.
- **How to get back.** Never make a copy nobody asked for.

What is there is read again after the yes, and each level is read back after it is written, before the next one. A record missing, a value not as sent, or a page the design does not have is a stop that names it: say it as printed.
