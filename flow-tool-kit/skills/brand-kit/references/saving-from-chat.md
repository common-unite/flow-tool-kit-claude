# The pictures, from chat

Chat never uploads pictures, makes one public or files one in the library: a picture's data is not sent through a connector. The person does it by hand, with the words this run prints.

1. **Read the org.** `orgsave.py queries` lists the reads and the shape to save them in (`stateShape`). Run them through the connector and save the answers as `org-state.json`.
2. **Get the words:**

   ```bash
   python3 scripts/orgsave.py chat _brand/<slug> --state org-state.json [--org-wide]
   ```

   `--org-wide` goes in only when the person answered org-wide for this save.
3. **Say its `say` as it is, and attach the files in `attach`.** It gives each picture's exact name, where to upload it (Files, Asset Library, as an Asset File guests may open), and where to choose it on the Form Template's Form Images tab. This is the one way offered from chat.
4. **Send `ops` after the yes.** It holds only the org-wide style values, and is empty for this form only. When the org refuses the write, the values go in through Form Builder's **Global Styles** tab: export the org's styles first, run `python3 scripts/brandkit.py global-styles brand-kit.json --org-wide --export exported.json --out global-styles-import.json`, and give the person the file for **Import**, which replaces every saved org style.
5. **Record the names** the person will use, so later builds find the pictures: `python3 <ftk-start folder>/scripts/ftk_config.py set-brand-kit <org Id> --images _brand/<slug>/org-save.json --slug <slug>`, and `set-org <org Id> --brand-kit use`.
