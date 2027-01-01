# Keep the project record current

Start with [where we are](persistence/README.md) and the latest entry in [what changed](persistence/history.md). Follow their links for the technical details.

For every change to research, data assumptions, code, tests, reviews, documentation or tooling, update the record in the same work session and include it in the same commit when committing. Group related edits into one update.

- Refresh the latest change in `persistence/README.md`. Keep the purpose, progress and open question clear. Distinguish proposed work, implementation, verification and owner acceptance.
- Prepend a short entry to `persistence/history.md` with the heading `## YYYY-MM-DD · What changed`. Say what happened, why it matters and where to find the change. Include verified results when relevant.
- Keep these two pages short and in plain English. Summarise older milestones as needed, preserving decisions and corrections. Put detailed plans, findings and test instructions in the relevant research or experiment folder.

The [local commit check](.githooks/pre-commit) requires a new staged history heading for changes outside persistence. In a fresh clone without existing hooks, enable it with `git config --local core.hooksPath .githooks`.

Work on one problem at a time. Respect the user's requested stage and choice of coding model. Use descriptive commit subjects in plain English.
