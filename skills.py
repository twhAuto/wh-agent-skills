#!/usr/bin/env python3
"""Manage the shared skills in a project that holds this repository as a submodule.

  setup [--follow-main]  fill every worktree of this clone, and new ones as they are made
  sync                   bring every worktree to its skills version
  pin                    stage the checked-out skills version as the one the project pins
  remove-worktree PATH   remove a worktree, unless it holds unsaved work

A clone uses the version that the project pins. With --follow-main it uses the newest
version instead, and ordinary commits leave the pinned version alone.
"""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MARK = '# Installed by skills.py of wh-agent-skills.'
FOLLOW = 'skills.followMain'
# Git runs this after a checkout, after a merge or pull, and in each new worktree. It must not
# fail them.
HOOKS = ('post-checkout', 'post-merge')
HOOK = f'''#!/bin/sh
{MARK}
[ "${{3:-1}}" = 1 ] || exit 0  # files were checked out, not a commit
unset $(git rev-parse --local-env-vars)
path='PATH'
git ls-files --stage -- "$path" | grep -q '^160000 ' || exit 0
if [ "$(git config --type=bool {FOLLOW})" = true ]; then
  [ -e "$path/.git" ] || git submodule --quiet update --init --remote -- "$path"
  git update-index --skip-worktree -- "$path"
else
  git submodule --quiet update --init -- "$path"
fi
[ -e "$path/skills.py" ] || echo "The shared skills are missing. Run: git submodule update --init $path" >&2
exit 0
'''


def git(root, *args, check=True):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True)
    if check and result.returncode:
        raise ValueError(result.stderr.strip() or f'git {args[0]} failed')
    return result.stdout.strip()


def project():
    """The project's worktree that holds this submodule, and the submodule's path in it."""
    root = git(HERE, 'rev-parse', '--show-superproject-working-tree')
    if not root:
        raise ValueError('Run the copy of skills.py inside a project that holds it as a submodule')
    return Path(root), HERE.relative_to(Path(root).resolve()).as_posix()


def worktrees(root):
    paths = [Path(line.removeprefix('worktree '))
             for line in git(root, 'worktree', 'list', '--porcelain').splitlines() if line.startswith('worktree ')]
    return [path for path in paths if (path / '.git').exists()]


def holds(tree, path):
    """Whether the branch of this worktree has the submodule; older branches may not."""
    return git(tree, 'ls-files', '--stage', '--', path).startswith('160000 ')


def sync(root, path):
    follow = git(root, 'config', '--type=bool', FOLLOW, check=False) == 'true'
    failed = False
    for tree in worktrees(root):
        if not holds(tree, path):
            continue
        try:
            # Hidden from commits only while following, so that they cannot move the pinned version.
            git(tree, 'update-index', '--skip-worktree' if follow else '--no-skip-worktree', '--', path)
            git(tree, 'submodule', '--quiet', 'update', '--init', *(['--remote'] if follow else []), '--', path)
            print(f'{git(tree / path, "rev-parse", "--short", "HEAD")}  {tree}')
        except ValueError as error:
            failed = True
            print(f'not updated: {tree}: {error}', file=sys.stderr)
    if failed:
        raise ValueError('Some worktrees were not updated')


def setup(root, path, follow):
    if git(root, 'config', 'core.hooksPath', check=False):
        raise ValueError('This clone sets core.hooksPath. Add the hook from skills.py to that folder yourself')
    common = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir'))
    hooks, exclude = [common / 'hooks' / name for name in HOOKS], common / 'info/exclude'
    for hook in hooks:
        if hook.exists() and MARK not in hook.read_text(encoding='utf-8'):
            raise ValueError(f'{hook} exists and is not from skills.py, so it was left alone')
    for hook in hooks:
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(HOOK.replace('PATH', path), encoding='utf-8')
        hook.chmod(0o755)
    # Git leaves the folder behind on a branch without the submodule; keep it out of commits there.
    lines = exclude.read_text(encoding='utf-8').splitlines() if exclude.exists() else []
    if f'/{path}' not in lines:
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text('\n'.join([*lines, f'/{path}']) + '\n', encoding='utf-8')
    git(root, 'config', FOLLOW, 'true' if follow else 'false')
    sync(root, path)


def pin(root, path):
    if not git(HERE, 'branch', '--remotes', '--contains', 'HEAD'):
        raise ValueError('This skills version is not pushed, so nobody else could get it')
    follow = git(root, 'config', '--type=bool', FOLLOW, check=False) == 'true'
    git(root, 'update-index', '--no-skip-worktree', '--', path)
    git(root, 'add', '--', path)
    if follow:
        git(root, 'update-index', '--skip-worktree', '--', path)
    print(f'Staged {git(HERE, "rev-parse", "--short", "HEAD")} as the pinned version. Commit it to keep it.')


def remove_worktree(root, path, target):
    target = target.resolve()
    if target not in [tree.resolve() for tree in worktrees(root)]:
        raise ValueError(f'{target} is not a worktree of this project')
    # --force skips Git's own check, and the submodule's history goes with the worktree: look for
    # edits, and for commits and stashes that are not on the remote, even ones no branch holds.
    unsaved = git(target, 'status', '--porcelain', '--untracked-files=all', '--ignore-submodules=none')
    skills = target / path
    if (skills / '.git').exists():
        unsaved += git(skills, 'status', '--porcelain', '--untracked-files=all')
        unsaved += git(skills, 'log', '--oneline', '--all', '--reflog', '--not', '--remotes')
    if unsaved:
        raise ValueError(f'{target} holds unsaved work, so it was kept:\n{unsaved}')
    git(root, 'worktree', 'remove', '--force', str(target))
    print(f'Removed {target}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('setup').add_argument('--follow-main', action='store_true')
    commands.add_parser('sync')
    commands.add_parser('pin')
    commands.add_parser('remove-worktree').add_argument('path', type=Path)
    args = parser.parse_args()
    try:
        root, path = project()
        if args.command == 'setup':
            setup(root, path, args.follow_main)
        elif args.command == 'sync':
            sync(root, path)
        elif args.command == 'pin':
            pin(root, path)
        else:
            remove_worktree(root, path, args.path)
    except ValueError as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
