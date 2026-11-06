# team-learning/

Everything in this folder exists to help the team learn and hand work over. **None of it is
part of the product.** The app, its tests, and the design docs never import or link to it.

Removing it for a clean submission:

- **Zip only:** `git archive --format=zip -o codepop-submission.zip HEAD`. The repo's
  `.gitattributes` already excludes `team-learning/`, `CLAUDE.md`, and `.claude/`.
- **Clean repo:** `git rm -r team-learning CLAUDE.md .claude` in a final merge request.

CI's `clean-submission-check` job deletes these paths and runs the tests, which proves
nothing depends on them.

| File | What it is |
| --- | --- |
| `handoff.md` | Start here if you are taking over as team lead |
| `demo.md` | 5-minute demo script for the first-pass refactor |
| `adr/` | Architecture decision records: one short file per design decision |
