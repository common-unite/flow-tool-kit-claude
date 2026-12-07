"""Draw a Flow Tool Kit form design (plan.json) as a review canvas, and keep the plan and the canvas in step.

Modules:
    planrules   form-type rules, counted times and the normalization that writes them into plan.json
    conditions  show/hide rules: the text the canvas shows beside a governed field, and branch grouping
    built       what build-template will write (fields, rules, template), from the code it writes them with
    parity      the parity check: every board against the values build-template will write
    checks      the design checks that stop a plan the build would refuse or a reviewer would send back
    fieldfit    the field-fit check: an existing or packaged field only when its type and picklist values fit the question
    ladder      the field ladder: a proposed new Form Submission field moves to a packaged named field, then a generic slot, when one holds it
    sensitive   the sensitive-information check: a question form-migrate marked sensitive is built as asked, never
                second-guessed; and the mark's plain words on the review
    suggestions what an application lacks: the card that asks for an answer, and the check that only an approved one is in the form
    requiredness the required-flag check: each placed question keeps the source's flag, or the person confirmed the change
    edits       the fixes a run applies to plan.json before its checks (draw_plan.py --edits)
    nodes       a small element tree, written out as Design canvas markup or as a React page
    boards      the artboards: pages, stages overview, review, confirmations, emails, field audit, brand, source
    bannerhtml  the kit's Banner as plain markup, for a chat canvas, where a picture draws only from an <img src>
    letterhead  the email letterhead the email artboard draws
    tokens      Style Editor values to the saved --ftk- tokens the build applies
    publish     canvas.json, the publish batches, image uploads and the self-contained fallback page

Python 3 standard library only. Nothing here names a person, an org or a computer.
"""
