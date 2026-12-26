# Field Audit: reading the org from chat

Step 2 of SKILL.md, with a Salesforce connector that runs SOQL. The connector runs each query; `audit.py`, in code execution, says which are next and builds the files from the rows.

Loop until nothing is left.

```bash
python3 scripts/audit.py next-queries raw.json --flows named   # options are fixed by the first call
```

It prints a JSON list of `{key, soql, tooling, optional, why}`; `[]` means the reads are done. For each query, run its `soql` through the connector, save what came back to a file, and add it:

```bash
python3 scripts/audit.py add raw.json --key <key> --records-file rows.json
python3 scripts/audit.py add raw.json --key <key> --error "<the error message, word for word>"
```

- `tooling: true`: use the connector's Tooling API option if it has one; otherwise run the same SOQL as a plain query (FieldDefinition and EntityParticle answer both ways). Flow metadata needs the Tooling API; without it the flows are listed as not scanned.
- Pass every error through `--error` exactly as the connector gave it. When it names a column (`No such column`, `Didn't understand relationship`), the same key comes back from `next-queries` without that column; run it again. `optional` queries may fail for good; the files say what is missing.
- Rows can be added as the connector returns them (a list, `{"records": [...]}` or `{"result": {"records": [...]}}`). Long JSON fields (`FormConfigJSON__c`, `config__c`, `Prefill_Values__c`) must arrive whole: if the connector truncates long text, page the query with `LIMIT` and `OFFSET`, or by Id, and add the pages together as one list.

Then build:

```bash
python3 scripts/audit.py build raw.json [--template "<Name or Id>"] [--instance-url https://<my-domain>.my.salesforce.com]
```

`--instance-url` turns the record and Setup columns into links. What each query reads and why: [reading-the-org.md](reading-the-org.md).
