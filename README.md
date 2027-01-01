# wh-agent-skills

Skills for coding agents (Claude Code and Codex), shared between projects as a Git submodule.

| Skill | What it does |
| --- | --- |
| [`link-ticket`](link-ticket/SKILL.md) | Ties every change to a Notion ticket |
| [`track-backlog`](track-backlog/SKILL.md) | Creates, orders and updates tickets |
| [`raise-pr`](raise-pr/SKILL.md) | Checks a branch and opens a draft pull request |
| [`cross-review`](cross-review/SKILL.md) | Has the other agent review a pull request ([guide](cross-review/guide.md)) |
| [`write-project-docs`](write-project-docs/SKILL.md) | Keeps docs short and about the current system |

The skills are written for the OrdinalFrontier projects. They read each project's integration
branch, checks and ticket backlog from its `AGENTS.md`. They also refer to its
`.github/pull_request_template.md` and `docs/developer/ai-development-policy.md`.

You need Git and Python 3.12. Cross-review also needs the GitHub, Claude and Codex
command-line tools.

## Add the skills to a project

```bash
git submodule add https://github.com/twhAuto/wh-agent-skills.git .agents/shared-skills
mkdir -p .agents/skills .claude/skills
```

Then link each skill the project uses. Agents see only the linked ones:

```bash
ln -s ../shared-skills/raise-pr .agents/skills/raise-pr
ln -s ../../.agents/skills/raise-pr .claude/skills/raise-pr
```

`raise-pr` needs `link-ticket`, `cross-review` and `write-project-docs`, and `link-ticket`
needs `track-backlog`. Commit `.gitmodules`, the submodule and the links.

## Get the skills in a clone

Clone with `--recurse-submodules`, or run `git submodule update --init` in a clone you have.
Then run this once, from the project:

```bash
python3 .agents/shared-skills/skills.py setup
```

It adds two Git hooks, which give each new worktree its skills and update them after a merge or
pull. Without them, a new worktree has no skills, and Git does not say so.

Run it again, with the same option if you used one, after the clone moves to a newer skills
version. That brings the hooks up to date.

## Choose the version

Each project pins one version, and a clone uses that version. To use the newest version in
all worktrees of a clone instead:

```bash
python3 .agents/shared-skills/skills.py setup --follow-main
python3 .agents/shared-skills/skills.py sync   # later, to get newer versions
```

Ordinary commits then leave the pinned version alone. To move it for everyone, run `pin` on a
branch, commit, and open a pull request. To go back to the pinned version, run `setup` without
the option.

## Remove a worktree

`git worktree remove` refuses a worktree with a submodule, and its `--force` option deletes
unsaved files. This removes a worktree unless it has uncommitted files, or skill changes that are
not pushed. Files that Git ignores are deleted with it:

```bash
python3 .agents/shared-skills/skills.py remove-worktree PATH
```

## Change a skill

Change it here in a pull request to `main`, and run the tests:

```bash
python3 tests/test-cross-review.py
python3 tests/test-skills.py
```

## Licence

[MIT](LICENSE). You may use, change and share the skills, also in your own projects.
