# Repeating Data: the questions, and worded recommendations

Steps 1 and 2 of SKILL.md, for a Repeater or Table on its own. All examples are invented.

## The questions

| Need | Ask, in their words |
|---|---|
| What a row is | Not asked when it is plain: a person typed in full (a household member, a reference, an emergency contact) or a record in short cells (a shift, an activity, a cost) |
| How many rows | Their own words, kept in `rows.stated`, and never asked again once said. Else "How many do people usually list? A. 1 to 4 B. 5 to 20 C. More than 20" |
| How much per row | "How many questions about each one? A. A few, up to 7 B. 8 or more" (Additional information for the questions themselves; count them) |
| What shows at a glance | "Which details tell them apart?" with the two or three likeliest pairs from their questions as options (the key columns, for a Table) |
| Where | "Where do people fill this in? A. In a form on its own (recommended) B. In a step of a flow you are building" |
| Rows in | "Start with the ones you already have on file? A. No, start empty (recommended) B. Yes, filled in from Salesforce" Always settled, and said with the **Section Tag** (SKILL.md, step 3) |
| Rows out | "What should each one become in Salesforce? A. A Contact B. A Lead C. A Case D. Nothing" |
| Reuse | Not asked by default: the org catalog shows it. Ask only when the person mentions related forms |

## Worded recommendations

> Your paper form prints the household as a table and you want it to look like the original, so it is a **Table**: the same columns, New and Edit in a window, and room for more than the five printed rows. A Repeater, with every question on the page, comes with the optimised look.

> The application takes one to eight household members, each with a name, birthdate, relationship and income. I recommend a **Repeater**, minimum 1 and maximum 8 as you said: each row is a person typed in full, and only a Repeater keeps those limits. A Table would show one line each and open a window. It starts empty, with the Section Tag Household Members ready if returning families should be prefilled later.
> A. Repeater (recommended) B. Table. Other: ... Additional information (optional): ...

> Each household lists two or three children, and you need name, birthdate, school and grade for each. I recommend a **Repeater**: four questions, a few rows, everything on the page as they type. A Table would hide the questions behind an Edit window.
> A. Repeater (recommended) B. Table. Other: ... Additional information (optional): ...

> The event needs up to 20 volunteers, each with first name, last name, email, role, title, T-shirt size, availability and two demographic questions. I recommend a **Table**: it shows First name, Last name and Email for all 20 on one screen, and each row's Edit opens a window with the other questions. A Repeater would be a scroll of 20 full forms.
> A. Table (recommended) B. Repeater. Other: ... Additional information (optional): ...

> Only two past jobs, but each has eight questions and the page already has three sections. I recommend a **Table** to keep the page compact: Employer and Title as columns, the rest in the window. A Repeater shows everything at once if you prefer.
> A. Table (recommended) B. Repeater. Other: ... Additional information (optional): ...
