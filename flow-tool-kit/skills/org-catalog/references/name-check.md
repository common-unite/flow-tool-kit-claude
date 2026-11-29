# Name check before any new field

Before any skill creates a field on Form Submission (or any object the catalog read), check the name:

```bash
python3 scripts/catalog.py name-check ftk-catalog/<org Id>/catalog.json --object Form_Submission__c --field Shirt_Size__c
```

It answers `free`, `exists` (reuse it), or `twin`: a name that matches a packaged Form Submission field without its prefix, such as your Submitted_By__c beside FlowToolKit__Submitted_By__c. The Conversion Setup action leaves such a field out of the record it hands a flow, because inside the package the bare name means the packaged field; never create one, and read an existing one with your own Get Records.

Field existence comes from FieldDefinition (Tooling API) or a metadata list of CustomField, never from a describe: a describe silently leaves out any field the running user cannot read, so a field you cannot see looks like a field that does not exist.
