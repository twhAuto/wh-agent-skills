# wh-agent-skills: agent guidance

[`README.md`](README.md) explains what this repository holds and how projects use it.

- Follow the
  [rules for every OrdinalFrontier repository](https://github.com/twhAuto/wh-dev-tools/blob/main/AGENTS.md#rules-for-every-ordinalfrontier-repository).
  The skills that they name are the folders here.
- Tickets are `AH-NN`, in the **Agent Hub Backlog** of the **Agent Hub** page in Notion.
- `main` is the integration branch. Create every work branch from a freshly fetched
  `origin/main` and open its pull request with `--base main`.
- A skill must fit every project that links it. Leave the paths, checks and runbooks of one
  project to its own `AGENTS.md`.
- This repository is public. Keep credentials, private addresses and personal data out.
- Before opening a pull request, run `python3 tests/test-cross-review.py` and
  `python3 tests/test-skills.py`.
- To cross-review a pull request here, follow the [cross-review skill](cross-review/SKILL.md)
  with `cross-review/scripts/cross-review.py` as the path of the script.
