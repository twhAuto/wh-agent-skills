---
name: cross-review
description: Have the other agent (Codex or Claude) review a committed pull request and post its advisory report, then handle its findings within the round limit. Use for "cross-review this PR", "get Codex to review", "get Claude to review", or when the raise-pr skill asks for a review.
---

# Cross-review a pull request

The [guide](guide.md) owns the procedure, the limits and the comment format. Read it before the first review of a session.

1. Commit and push the change, and fetch the target branch.
2. From the root of the project, run the reviewer that did not write the change. Use the PR's real target branch and a new private output folder outside the repository:

   ```bash
   python3 .agents/skills/cross-review/scripts/cross-review.py --author claude \
     --pr NUMBER --base origin/TARGET --head HEAD \
     --output "$HOME/battlefield-reviews/REPOSITORY-prNUMBER-codex-1"
   ```

3. Check each finding against the code. Fix or dispute blocking ones, then test, commit and push.
4. Decide whether another round is worth it, as the guide describes, and post one author response that says why. The runner allows five rounds, up to ten if you decide that each further one is worth it, and never more.
