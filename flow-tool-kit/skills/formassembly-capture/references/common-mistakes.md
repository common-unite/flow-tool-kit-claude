# FormAssembly account capture: common mistakes

Read this before reporting a capture done. Each row is a mistake seen on a real capture and what to do instead.

| Mistake | Instead |
|---|---|
| Asking for the token in the chat, or saving it to a file "for next time" | The plugin's sensitive setting, or the environment variable; a pasted token is revoked and replaced |
| Opening a browser without asking | The API and exports first; the browser only on a yes, only for connector pages, only where the person can sign in |
| Trusting a capture because the parser ran without error | Run `verify.py`; it is the only completeness check |
| Reading "no connector page" as "no connector" | Coverage stays `not_captured`; the summary says the steps are unknown |
| Archiving only active forms | Capture all; the keep list only decides what gets built |
| Typing the keep list by hand | Use the statuses and the "keep too?" lines |
| Skipping the check pass because the summaries read well | Run it: in real captures about one claim in five was false and plausible, most of them two fields with the same label read as one |
| Counting steps or mappings by hand for a page | Use the rendered page |
| Removing a helper field that existed only as the old connector's match key | List it as a retirement candidate (rebuild check 11); the org decides, after its other users are listed |
