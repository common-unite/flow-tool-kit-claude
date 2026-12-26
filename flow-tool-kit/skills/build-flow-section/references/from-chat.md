# Build Flow Section: what chat hands over

No chat can put a flow in an org. The section comes as a file, and the person or Claude Code puts it there.

1. **Write the draft, in user mode,** with its exact commands ([org-connector.md](../../../shared/standards/org-connector.md), Chat's routes):

   ```bash
   python3 ../../shared/lib/chatflow.py save <file> --out flow.json
   ```

2. **For somebody who cannot deploy it,** give the Flow Builder steps to build it by hand from the gallery template: [flow-builder-steps.md](flow-builder-steps.md).
3. **Once it is in the org, turning it on is its own yes,** only when asked (`python3 ../../shared/lib/chatflow.py on`; new-mapping-flow's flow-save-api.md), or the person does it in Flow Builder.
4. **Then the page section is pointed at it,** through the plan and build-template's chat build, or by the person (SKILL.md, step 6).
