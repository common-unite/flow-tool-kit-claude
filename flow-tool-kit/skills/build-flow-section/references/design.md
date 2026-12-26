# Build Flow Section: designing the section

Step 2. Write down, before any flow:
- **What it reads** from the org, and as whom (step 7). Every record a guest or portal user sees through this flow is exposure: read only what the screen shows.
- **How it finds the right records.** A filter reads a field that says what the record is: the meaning check first (an Account's Type, a record type, a field the org already has). When the org has no such field, offer to add one after a yes, as one lettered question with the choices to add (a County checkbox on Account, a County value of its Type, or a County record type) and the Flow Section's choices filtered on it.

  A filter on part of a name ("ends in County") also catches the wrong records (Bank of Harbor County): it is used only when the person turns the field down, and the reply says what it would catch.
- **What it asks**: the screens, in order, each named for what it asks (`Choose_Primary_Contact`, never `Screen_2`).
- **What it hands back**: the Form Submission fields it sets (only these; each through the meaning check, so an existing field that holds the answer, such as the packaged County, is the recommended choice, and a new lookup is offered only with what it adds), and rows if it manages a repeater or table, with every saved row it removes still in the collection, flagged `IsDeleted`.
- **Who drives the buttons**: the page (one screen, the usual case) or the flow (several screens, or Save Progress that must keep the person on the screen). See [references/buttons-and-saving.md](buttons-and-saving.md).
- **Save Progress**: on (the default when the template allows it) or off.

A Flow Section **hands values back and never writes records itself**. The form saves the submission and the conversion creates the records. The one write it may make is Save Progress, through the packaged save flow, which the scaffold wires for you.
