# Reading a form in chat, without scripts

Use this when the session cannot run this skill's scripts: claude.ai chat with code execution off, or a form whose page the scripts cannot read. Use it too for any source no script reads: screenshots, phone photos of a paper form, a builder's preview. Claude is the parser. The result is the same as the scripts' result: a list shown for correction (a fillable PDF's is confirmed), then a `capture.json` for the manual adapter, with every claim's source stated.

If code execution is on, prefer the scripts: get the page into a file from Claude in Chrome (below), or the PDF from the person's upload, and run them. Use this page for whatever the scripts cannot reach.

**Contents**

- 1. Get the source in
- 2. Read every question
- 3. Show the extraction
- 4. Say how each part is known
- 5. Write capture.json
- 6. Plan without scripts

## 1. Get the source in

| Source | How |
|---|---|
| FormAssembly link (`tfaforms.com/<id>`, or an instance's `tfaforms.net` address) | With code execution on and a `www.tfaforms.com/<id>` link, fetch it first with the chat's own code: `python3 -I scripts/capture_public.py <id> _forms/formassembly-<id> "<Form name>"`. It only reads the public page (nothing is typed or sent to the form) and writes `ir.json` with every question, rule, formula and hidden field, and each custom script's code in `custom_scripts`: write what a script calculates into the plan, its numbers included (a table of income limits by household size, a fee per level). When `tfaforms.com` is not among the domains Claude may reach, it prints a STOP line: read it in Claude in Chrome instead, and say so in one line, with the reminder ([../../shared/standards/which-surface.md](../../../shared/standards/which-surface.md), Websites Claude may reach), after the read line the Chrome read's run prints, never before it. An instance's address, or code execution off: open it in Claude in Chrome, checked first, and read it there, read only (Reading a link in Claude in Chrome, below). Never ask for a saved page. With code execution on, this skill's runner script gives the whole form to the fetch's own reader; with it off, read the page text in Chrome as below |
| Google Form link (`docs.google.com/forms/...`) | The same, in Claude in Chrome: its page holds the whole form as data (`FB_PUBLIC_LOAD_DATA_`, positions below). Chrome cannot be turned on: the person pastes the questions and choices |
| PDF | Read the uploaded PDF directly, and say first whether it has fillable boxes (boxes you can type in) or none ("This PDF has no fillable boxes, so I'm reading the printed text."). Reading a fillable PDF directly shows the printed text, not the boxes' own types, choices and required flags: say so, and offer to read them with code execution on (`pdf_text.py --check`, then pypdf, [sources/pdf.md](sources/pdf.md)); go on from the printed text only on the person's word |
| Word document | Read the uploaded document directly; tick boxes, drop-downs and text boxes in it are questions |
| Screenshots or photos | Ask for one image per page or section, in order, including the bottom of long pages. Read them as in [Reading from images](#reading-from-images) |
| Any other builder (Microsoft Forms, Jotform, Typeform, Wufoo, Cognito Forms and so on) | Its link in Claude in Chrome: Chrome shows the page as drawn, questions included, which a fetch never gets because the form is drawn by script. Otherwise the pasted questions and choices |

Never ask anyone to download, save or attach a form's page. With Claude in Chrome off, say how to turn it on and to allow the form's site ([../../shared/standards/which-surface.md](../../../shared/standards/which-surface.md), Websites Claude may reach); the only other way is a pasted copy of the questions and choices.

### Reading a link in Claude in Chrome

Open the pasted link in Claude in Chrome, in one new tab, read it there and close the tab when the read is done. **This is the form's one read, done whole in the first reply, before the look question is asked:** the page text, the hidden questions and the rules below, written to the capture file and `ir.json` in that reply. A first look that reads only enough to name the form means a second read after the look answer; nothing opens the link after that answer.

- **Read only.** Never type, click, choose, focus or submit anything on the form, and no script sets a value, fires an event or writes anything into the page: a form that changed asks "Leave site?" when its tab closes, and the tab stays open.
- **A withheld result is not retried.** When Chrome withholds a result ("[BLOCKED: ...]"), what it held is not captured: never ask for it again in another shape. Name it in one line, mark it `not_captured`, and give the two ways to close it: the person pastes it (from the form's builder), or runs formassembly-capture in Claude Code, which reads the whole form.

| Builder | Read in the tab | The file, then the script |
|---|---|---|
| FormAssembly | No page text, screenshot or find: `capture_public.py`'s STOP line prints the whole read as one `browser_batch`: `navigate` to the form in the new tab, this skill's `scripts/read_formassembly_rules.js` (it writes nothing on the page and keeps only what the reader needs, in a short form: pages, sections, repeats, questions, choices, labels, text blocks, rules, formulas, hidden fields; no script code or link), its result in parts (`window.__ftkRules.slice(0, 900)` and on, since a result over about 1,000 characters is cut), and the tab closed. Three Chrome calls, no line between them: `tabs_context_mcp`, `tabs_create_mcp`, that batch with the new tab's id. No `browser_batch` tool: the same actions one call each | The batch's result as returned, in one command: `capture_public.py <id> _forms/formassembly-<id> "<Form name>" --chrome - <<'FTK_READ'`, the result, `FTK_READ`. It drops the tool's markers, checks the parts against the length the runner returned and saves them as `chrome.txt`; in the first reply the fetch's own reader writes `ir.json` and prints the read line. No count is said before it, and no capture is written by hand. A STOP is never edited past: say in one plain line that the form could not be read exactly, offer the paste or the allowed-domain route, and never mention a bug |
| Google Forms | `JSON.stringify(FB_PUBLIC_LOAD_DATA_)`, in parts of 20,000 characters (`.slice(0, 20000)`, then `.slice(20000, 40000)` and on), written together into one file, unchanged | `_forms/google-<slug>/page.html` holding `var FB_PUBLIC_LOAD_DATA_ = <the text>;`, then `capture_google_form.py "<the link>" _forms/google-<slug> --html _forms/google-<slug>/page.html` |
| Any other | `document.querySelector('form')?.outerHTML \|\| document.body.outerHTML`, in parts of 20,000 characters, written together into one file, unchanged | `_forms/html-<slug>/page.html`, then `capture_html.py _forms/html-<slug>/page.html _forms/html-<slug> "<Form name>"` |

A FormAssembly read's `<!-- S ... -->` note is a custom script, printed with the questions it names. Its code is not read in chat: Chrome withholds script code as cookie or query string data, and it is never reshaped to get past that filter. So a calculation the form shows (a total, a level, a fee) that no formula explains is `not_captured`, said in one line with the ways to get it: an Owner adds `tfaforms.com` to the domains Claude may reach and the form is fetched again in a new chat, the person pastes it from the FormAssembly builder, or runs formassembly-capture in Claude Code. A form of several pages that shows one page at a time: read each page the same way and keep the parts in order. With code execution off, read the same text yourself as below.

**A tab that will not close** (a "Leave site?" prompt): leave it open, never choose Leave for the person, and say it in one line: "The form's tab is still open in Chrome: close it and choose Leave. Nothing was sent."

## 2. Read every question

Read the whole source before writing anything. Keep the source's own words, typos included; note a suspected typo, never fix it.

### FormAssembly markup

| Marker | Means |
|---|---|
| `<fieldset>` and its `<legend>` | A section; nested fieldsets give the section path |
| `fieldset` with class `repeat` and `data-repeatlabel="..."` | A repeating section; the label is the add-another button text |
| `id="tfa_N"` on an `input`, `select`, `textarea`, or on the `span` or `table` wrapping a choice group | The question's id. Choice groups put the question id on the wrapper and each choice's id on its `input` |
| `<label for="tfa_N">` | The question text |
| `option` or `input type="radio"`/`"checkbox"` with its own `id="tfa_M"` | One choice, with its id |
| class `required` on the input or on its choice wrapper | Required. Read the wrapper too: the input may not say so |
| class names such as `validate-email`, `validate-date`, `validate-integer`, `validate-currency` | The real type. FormAssembly draws nearly every input as `type="text"`, so text alone means "unknown" |
| `data-condition="..."` | A show-and-hide rule on that element. Count with this exact attribute: `data-conditionals` is a different attribute (the list of elements a choice controls) |
| `formula=(...)` inside a class, and `calc-<name>` | A calculation and its variable name |
| `<div class="htmlSection" id="tfa_N">` | A text block (release, policy, instructions). Keep its formatting |
| `<script>` blocks inside the form | Custom scripts: list each, with what its code calculates, numbers included |
| `<form action="...">` | Where the answers go. A Salesforce connector exists behind it but is not on the page |

Rules read as `` `#tfa_5` OR `#tfa_6` ``: each `#tfa_N` is a choice id, so the rule says "shown when Yearly or Each month is chosen". Translate each id into its question and choice.

### Google Form data (`FB_PUBLIC_LOAD_DATA_`)

It is a JSON array. Read only these positions:

| Position | Holds |
|---|---|
| `data[1][8]` | Form title (`data[3]` if empty); `data[1][0]` the description |
| `data[1][1]` | The items, in page order |
| `item[1]`, `item[2]`, `item[3]` | Title, help text, type code |
| `item[4]` | The answer entries; a grid has one entry per row with its row label in `entry[3][0]` |
| `entry[0]`, `entry[1]`, `entry[2]` | Entry id (the question id, written `entry.<id>`), choices, required (1 or 0) |
| `choice[0]`, `choice[2]`, `choice[4]` | Choice text; the section item id this choice jumps to (-3: submits the form; any other negative number: read it on the live form); 1 when it is the Other choice with a text box |
| `item[5]` on a section item (type 8) | Where the section **before** it goes at its end ("After section 2: go to section 4"); empty: it continues into this one |

Type codes: 0 short answer, 1 paragraph, 2 multiple choice, 3 dropdown, 4 checkboxes, 5 linear scale (end labels in `entry[3]`), 6 title and description (a text block), 7 grid, 8 section (a new page; its `item[0]` is what choices jump to), 9 date, 10 time, 11 image, 12 video, 13 file upload, 18 rating. Any other code: list it as unknown and confirm it on the live form.

Branching is navigation: a section is reached by a choice that jumps to it, by continuing from the section before it, or by a section's own "go to" end (`item[5]` of the next section). **List every path to each section and write one rule that ORs them all**: "shown when 18 or older is Yes, or parent agreed is Yes", where a path from a section stands for whatever leads to that section. A rule from the jumps alone hides the section from everyone who arrives another way. A section everyone reaches has no rule. When the paths cannot be one rule, write none, set conditions to `not_captured`, and name every path in the confirmation.

### PDF

Use the markers in [sources/pdf.md](sources/pdf.md) ("What the parser reads as a question"): a label with a blank line is a text answer; drawn tick boxes under a question are its choices; "If yes" or "(If X is selected)" makes the next answer conditional; "Upload" or "Attach" is a file; a table with labelled rows and empty cells is one answer per row and column. A PDF never says whether a choice list allows one answer or several unless the wording does ("select all that apply"); list it as an unknown with the draft. A fillable PDF's boxes have names: list them beside the questions they belong to.

### Reading from images

Screenshots, phone photos of a paper form, a scan, a picture of a whiteboard sketch: Claude reads each image with its own vision. Nothing is installed and no text recognition tool is run.

1. **Put the images in order** and say how many there are. If a page looks missing (a jump in question numbers, "continued" with nothing before it, a section heading with no questions), list it as an unknown and read on.
2. **Read every image in full, top to bottom**, and list for each one: section headings (a number in a badge beside words that already say it, as in "1" beside "Section 1: Driving", is left out; a badge that is the only number stays; when the image does not show which it is, it is an unknown), every question in the source's own words, its answer shape (a line, a box, a row of circles, a grid, a signature line), every choice, every required mark (an asterisk, "required", bold), help text under a question, and instructions that act as rules ("If you answered yes, go to section 3", "Office use only").
3. **Read the answer shape, not just the words.** Circles mean one answer; squares usually mean several, but say "select all that apply" only when the form says it. A long box is a long answer. A row of lines under "Address" is an address block, one answer per line label.
4. **Mark what you cannot read as unknown, never guess it.** Cut off at the edge, blurred, covered by a thumb, a drop-down shown closed, handwriting over the printed text: write what you can see and list the part you could not read in the field's `unknown` (`label`, `type`, `required`, `options`, `help`, `show_when`). A closed drop-down's choices are `"unknown": ["options"]`, not an empty list.
5. **Ignore what a respondent wrote.** A photo of a filled-in form shows answers; they are not part of the form. Never copy them into the capture, and do not repeat personal details from them in the reply.
6. **A signature line is a question**, even inside a block the rebuild drops (card details): type `signature`, with its date and printed name. Say who signs. It stays a signature whoever keys the form in; never swap it for a "signed paper form received" box.
7. **Note the form's own look**, here and for a PDF: its layout (columns, which questions sit side by side, section order; give each question its line on the page as `row`, 1, 2, 3, and write its label exactly as printed, "(optional)" included, in `label_as_printed` when your `label` differs; a block printed as a grid with a header row and blank rows is a table), its main colors as hex (header bands, rules, the logo), its logo and its typefaces, so the first draft can look like the original. Keep them in `form.branding` (`colors`, `logo`, `fonts`) and name them in one line of the step 3 reply. The heading printed at the top goes in `source.header`, word for word: `organization`, `tagline`, `label` (its title line), `logo` (true when shown) and `time` ("About 10 minutes", only when printed); form-design puts it in the banner. With no brand kit, form-design draws the first draft in them without asking.
8. **List the unknowns with the draft**, under the step 3 table and again under the draft: "Unknown: the choices under Tools after the third; the photo is cut off." What an image does not show is never a question and never stops the draft; the person adds it in a line.

Coverage for an image read: sections, questions and choices `hand_authored`; validation `hand_authored` when every required mark was legible, otherwise `unknown`; conditions `hand_authored` when written rules were found, `unknown` when none were and nobody has said the form has none; connector `none_exist` for paper, `not_captured` for an online builder (it sends answers somewhere nobody has read).

## 3. Show the extraction

This comes before any plan or canvas, in every chat, code execution on or off. **A fillable PDF:** its first line is the boxes' count and split ("2 pages, 43 fillable fields (26 text, 15 choices, 2 signatures), 9 required"). When the look is not said, the look question is the message's one question ("If a count is off, say which with your answer.") and the reply ends there; while it is out, load the canvas tools (ToolSearch for the artifacts tools). The look already said, nothing is asked: go on, and the first canvas is the check of the read. **Any other source:** show it for correction and go on.

Show one table, then the counts, then what could not be read. A section has the title the form will have, its number once. Keep it short enough to read on a phone.

| Section | Id | Question | Type | Required | Choices | Shown when | Formula |
|---|---|---|---|---|---|---|---|
| About You | tfa_1 | Service area | dropdown | yes | North District, South District | | |
| About You | tfa_8 | Other amount | text | no | | Payment plan is Yearly or Each month | |
| Order | tfa_30 | Total | number | no | | | unit price times quantity |

> 3 sections, 24 questions, 61 choices, 5 show-and-hide rules, 1 formula, 1 custom script that looks up a postal code. Not visible on the page: where answers are saved in Salesforce (the connector), and any prefill. Correct anything that is wrong.

With code execution on, the counts are the printed read line's, never your own. With it off, count from the source, not from your table: `tfa_` question ids, choice items, Google items by type, and one rule per distinct condition (questions that share one `data-condition` are one rule, never one per attribute). If the counts disagree with the table, find the difference before showing it.

## 4. Say how each part is known

Every part gets one state. Claude reading the page counts as a person transcribing it.

| Part | State when Claude read the full markup or data | State when only rendered text was read |
|---|---|---|
| sections, questions, choices | `hand_authored` | `hand_authored` (sections beyond what was shown: `not_captured`) |
| validation | `hand_authored` | `not_captured` |
| conditions | `hand_authored`, or `none_exist` when the markup or data was read in full and holds none | `not_captured` |
| connector | FormAssembly: `not_captured` (it exists, it is not on the page). Google Forms, PDF, brief: `none_exist` | same |
| images | `hand_authored` or `none_exist` | `not_captured` |
| custom scripts | `hand_authored` (listed), `none_exist` when the markup has none | `not_captured` |

Never write `none_exist` for something that was not read. Name every `not_captured` part in the confirmation message, with how to close it (the form's page read in Claude in Chrome, the connector's read-only view, the account's API access).

## 5. Write capture.json

Show the list for correction, then write the capture in the manual adapter's format ([sources/google-forms.md](sources/google-forms.md), "The capture format"). Set `platform` to the source (`formassembly`, `google-forms`, `pdf`, `word`, `microsoft-forms`, `jotform`, `photo`, `screenshot` and so on), keep the source's ids in each field's `id`, put rules in `show_when`, formulas in a field `note`, `"save_and_resume": true` at the top when the form lets people save and come back (a FormAssembly `P` line, a "Save and resume later" link), so the rebuilt form keeps Save Progress, unreadable parts in a field's `unknown`, and the states from step 4 in `coverage`. Once the read is confirmed and the look answered, form-design's `first_pass.py` is the next command (a fillable PDF's answer in its `--read-confirmed`; it runs `plan_form.py` itself): no org read, field review or mapping comes before the first canvas. Then go back to **ftk-start**'s after-first-canvas.md, Draft first (load `flow-tool-kit:ftk-start` with the Skill tool; in chat, read its SKILL.md): the draft then takes a recommendation for whatever is missing and lists it as an assumption. Write it to a file when the session can (the outputs folder in chat), otherwise in the reply as a JSON block the person saves as `capture.json`.

## 6. Plan without scripts

With no scripts, give the plan as a table in the reply, in the same columns as the mappings file ([mapping-review.md](mapping-review.md)): question, Form Submission field, Built On, Reaches Target By, Verify In Org. Take the edition from the project config. Read Form Submission through a Salesforce connector when there is one; with no connector, use the packaged names you know and mark every row Verify In Org. The file and the scripts can produce the full plan later in Claude Code from the same `capture.json`.
