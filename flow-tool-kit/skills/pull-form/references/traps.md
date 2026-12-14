# Pull Form: traps

Read this before reporting a pull done, and when a pulled form looks wrong after a deploy. Each row is a trap seen on a real pull and what to do.

| Trap | What to do |
|---|---|
| The CLI's default org taken as the answer | With none saved, ask: exit 7 prints the choices |
| Files from a namespaced org landed as they are | Exit 6: offer the rename; `--prefix-names` only on a yes |
| Two forms share a label | The script lists both; ask, and pull by API name |
| A section shows a component from another form | Listed under "Outside this form"; `--with-dependencies` pulls it |
| A rule or condition is tied to the form only through a section, field or rule | Found by the pull; never hand-pick files |
| Text names a label that is not a Form Label | Listed as such. Flow Tool Kit fills `{{$Label.Name}}` only from Form Labels, never from a Salesforce custom label, so that text is empty on the form in every org; create the Form Label in Form Builder and pull again |
| An LWC section shows on a record page but is blank on an LWR site | The site bundles the component only when a component on the site imports it by name; see the report's LWR line |
| An image is missing after the deploy | Its Asset File was not in the target org; pull with `--with-dependencies`, or create the Asset File there with the same name |
| Records marked deleted in Form Builder | Pulled as they are and counted in the report; they stay hidden wherever they are deployed |
| A record deleted in the org since the last pull | Its file stays in the project and is listed; removing it from another org needs a destructive deploy |
| An older Flow Tool Kit version lacks a column | The script leaves the column out and names it in the report |
| A run stopped half way | Delete any leftover `.pull-form-<id>/` folder in the project, and consider adding `.pull-form-*/` to `.gitignore` |
| Deployed elsewhere and the old form still shows | Reset Form Cache in the target org's Form Builder |
