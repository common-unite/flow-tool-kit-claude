# New Invocable Action: common mistakes

Read this before reporting an action done. Each row is a mistake seen on a real build and what to do instead.

| Mistake | Instead |
|---|---|
| An action for something a Get Records, formula or Transform does | Flow first, and state why Flow is not enough |
| A query or save inside the loop over requests, or inside `process` | Gather keys, query once into a Map, save once after the loop |
| Results in a different order from the requests, or fewer of them | One result per request, in request order |
| `global` | `public`; `global` is for managed packages |
| `without sharing`, or no `WITH USER_MODE` | `with sharing` and user mode; system mode only when the person agreed, on one query |
| Reading a field of a record the flow passed in without `isSet()` | Guard it, or take an Id and query the fields |
| Catching an exception and returning an empty result | Throw the custom exception for a flow built wrong; return a real result for unusual data |
| A description that names the class, a field API name or the history | Summary first, written for the admin |
| Writing the class without its test class, or the test later | Both, every time; the scaffold writes them together |
| A test that inserts records, queries org data or uses `SeeAllData` | Records in memory with fake Ids, and a mock of the seam |
| A query or save outside the seam, or logic inside it | One statement per seam method; everything else outside, where the tests run it |
| Calling the mock-only coverage 100 percent | Say plainly that the seam's lines are not run, and give the expected figure |
| A bulk test that only checks the result count | Check each of the 200 results, one seam call, and no query or DML in the org |
| Testing the flow only as an administrator | Give the flow's users Apex Class Access to the class, then run it as one of them |
| Renaming the class, method or a variable after flows use it | Choose names before the first flow; change labels and descriptions freely |
