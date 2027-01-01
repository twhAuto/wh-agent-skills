#!/usr/bin/env python3
"""A project gets its skills in every worktree, and its pinned version moves only on purpose."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(path.parent.name for path in ROOT.glob('*/SKILL.md'))
MOUNT = '.agents/shared-skills'


class SubmoduleTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        self.env = {'PATH': os.environ['PATH'], 'HOME': str(self.tmp), 'GIT_ALLOW_PROTOCOL': 'file',
                    'GIT_CONFIG_NOSYSTEM': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
        (self.tmp / '.gitconfig').write_text('[user]\nname = Test\nemail = test@example.invalid\n'
                                             '[init]\ndefaultBranch = main\n')
        self.source, self.project = self.tmp / 'skills', self.tmp / 'project'
        self.git(self.tmp, 'init', '--quiet', 'skills')
        (self.source / 'skills.py').write_bytes((ROOT / 'skills.py').read_bytes())
        self.publish('one')
        self.git(self.tmp, 'init', '--quiet', 'project')
        (self.project / 'code.txt').write_text('code\n')
        self.commit(self.project, 'before the submodule')
        self.git(self.project, 'branch', 'old')
        self.git(self.project, 'submodule', '--quiet', 'add', str(self.source), MOUNT)
        link = self.project / '.agents/skills/demo'
        link.parent.mkdir()
        link.symlink_to('../shared-skills/demo')
        self.commit(self.project, 'add the submodule')

    def git(self, root, *args):
        return subprocess.check_output(['git', '-C', str(root), *args], env=self.env, text=True,
                                       stderr=subprocess.STDOUT).strip()

    def commit(self, root, message):
        self.git(root, 'add', '--all')
        self.git(root, 'commit', '--quiet', '--message', message)

    def publish(self, text):
        (self.source / 'demo').mkdir(exist_ok=True)
        (self.source / 'demo/SKILL.md').write_text(text)
        self.commit(self.source, text)

    def tool(self, *args, root=None, fails=False):
        result = subprocess.run([sys.executable, str((root or self.project) / MOUNT / 'skills.py'), *args],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(bool(result.returncode), fails, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def skill(self, root):
        return (root / '.agents/skills/demo/SKILL.md').read_text()

    def pinned(self, root):
        return self.git(root, 'rev-parse', f'HEAD:{MOUNT}')

    def worktree(self, name, start='main'):
        self.git(self.project, 'worktree', 'add', '--quiet', '-b', name, str(self.tmp / name), start)
        return self.tmp / name

    def test_new_worktree_has_the_pinned_version(self):
        self.tool('setup')
        self.publish('two')
        self.assertEqual(self.skill(self.worktree('feature')), 'one')
        self.tool('sync')
        self.assertEqual(self.skill(self.project), 'one')

    def test_following_main_updates_every_worktree_and_leaves_the_pin_alone(self):
        before = self.worktree('before')
        self.publish('two')
        self.tool('setup', '--follow-main')
        after = self.worktree('after')
        for root in (self.project, before, after):
            self.assertEqual(self.skill(root), 'two')
        self.publish('three')
        self.tool('sync', root=after)
        pin = self.pinned(after)
        for root in (self.project, before, after):
            self.assertEqual(self.skill(root), 'three')
            self.assertEqual(self.git(root, 'status', '--porcelain'), '')
        (after / 'code.txt').write_text('changed\n')
        self.git(after, 'add', '--all')
        self.git(after, 'commit', '--quiet', '--all', '--message', 'work')
        self.assertEqual(self.pinned(after), pin)

    def test_setup_again_returns_to_the_pinned_version(self):
        self.publish('two')
        self.tool('setup', '--follow-main')
        self.tool('setup')
        self.assertEqual(self.skill(self.project), 'one')
        self.assertEqual(self.git(self.project, 'status', '--porcelain'), '')

    def test_pin_moves_the_version_on_purpose_and_merges(self):
        self.publish('two')
        self.tool('setup', '--follow-main')
        bump, other = self.worktree('bump'), self.worktree('other')
        self.tool('pin', root=bump)
        self.git(bump, 'commit', '--quiet', '--message', 'move the pin')
        self.assertEqual(self.pinned(bump), self.git(self.source, 'rev-parse', 'HEAD'))
        self.git(other, 'merge', '--quiet', 'bump')
        self.assertEqual(self.pinned(other), self.pinned(bump))
        self.assertEqual(self.git(other, 'status', '--porcelain'), '')

    def test_merging_a_new_pin_updates_the_skills(self):
        self.tool('setup')
        self.publish('two')
        bump = self.worktree('bump')
        self.git(bump / MOUNT, 'fetch', '--quiet')
        self.git(bump / MOUNT, 'checkout', '--quiet', 'origin/main')
        self.tool('pin', root=bump)
        self.git(bump, 'commit', '--quiet', '--message', 'move the pin')
        self.git(self.project, 'merge', '--quiet', 'bump')
        self.assertEqual(self.skill(self.project), 'two')
        self.assertEqual(self.git(self.project, 'status', '--porcelain'), '')

    def test_pin_refuses_a_version_that_is_not_pushed(self):
        (self.project / MOUNT / 'demo/SKILL.md').write_text('mine')
        self.commit(self.project / MOUNT, 'local only')
        self.assertIn('not pushed', self.tool('pin', fails=True))

    def test_branch_from_before_the_submodule_stays_clean(self):
        for option in ([], ['--follow-main']):
            with self.subTest(option=option):
                self.tool('setup', *option)
                self.git(self.project, 'switch', '--quiet', 'old')
                self.assertEqual(self.git(self.project, 'status', '--porcelain'), '')
                self.git(self.project, 'switch', '--quiet', 'main')
                self.assertEqual(self.skill(self.project), 'one')
                self.assertEqual(self.git(self.project, 'status', '--porcelain'), '')

    def test_remove_worktree_keeps_unsaved_work(self):
        self.tool('setup', '--follow-main')
        tree = self.worktree('feature')
        skill = tree / MOUNT / 'demo/SKILL.md'

        def kept():
            self.assertIn('unsaved work', self.tool('remove-worktree', str(tree), fails=True))
            self.assertTrue(tree.exists())

        self.git(self.project, 'config', 'status.showUntrackedFiles', 'no')
        (tree / 'new.txt').write_text('new\n')
        kept()
        (tree / 'new.txt').unlink()
        self.git(tree / MOUNT, 'config', 'status.showUntrackedFiles', 'no')
        (tree / MOUNT / 'new.txt').write_text('new\n')
        kept()
        (tree / MOUNT / 'new.txt').unlink()
        skill.write_text('edited')
        kept()
        self.git(tree / MOUNT, 'checkout', '--quiet', '.')
        self.tool('remove-worktree', str(tree))
        self.assertFalse(tree.exists())

    def test_remove_worktree_keeps_skill_commits_that_are_not_pushed(self):
        self.tool('setup', '--follow-main')
        for name, save in (('stash', ['stash', '--quiet']), ('commit', ['commit', '--quiet', '--all', '-m', 'mine'])):
            with self.subTest(name):
                tree = self.worktree(name)
                (tree / MOUNT / 'demo/SKILL.md').write_text('edited')
                self.git(tree / MOUNT, *save)
                self.tool('sync')  # leaves the commit without a branch
                self.assertEqual(self.skill(tree), 'one')
                self.assertIn('unsaved work', self.tool('remove-worktree', str(tree), fails=True))
                self.assertTrue(tree.exists())

    def test_setup_leaves_another_hook_alone(self):
        for name in ('post-checkout', 'post-merge'):
            with self.subTest(name):
                hook = self.project / '.git/hooks' / name
                hook.parent.mkdir(exist_ok=True)
                hook.write_text('#!/bin/sh\necho mine\n')
                self.assertIn('left alone', self.tool('setup', fails=True))
                self.assertIn('echo mine', hook.read_text())
                hook.unlink()


class SkillFilesTest(unittest.TestCase):
    def test_each_skill_is_named_after_its_folder(self):
        self.assertIn('cross-review', SKILLS)
        for name in SKILLS:
            text = (ROOT / name / 'SKILL.md').read_text(encoding='utf-8')
            self.assertRegex(text, rf'\A---\nname: {name}\ndescription: \S')

    def test_relative_links_work(self):
        for path in ROOT.glob('**/*.md'):
            for target in re.findall(r'\]\(([^)#\s]+)', path.read_text(encoding='utf-8')):
                if '://' not in target and re.fullmatch(r'[\w./-]+', target) and target != 'NOTION_URL':
                    self.assertTrue((path.parent / target).exists(), f'{path.relative_to(ROOT)}: {target}')


if __name__ == '__main__':
    unittest.main()
