#!/usr/bin/env python3
# ABOUTME: Exercises failed design writes and redirected paths in a disposable export project.

import os
import subprocess
import unittest

from test_plan import ExportProject, SCRIPTS


class DesignWrites(ExportProject):
    def test_replan_write_failure_preserves_completed_work(self):
        self.completed_export()
        # The first revision fits. Writing the second hits the child process's
        # file size limit partway through its execution history.
        later = self.tasks / 'T02.md'
        with later.open('a') as log:
            log.write('Release 7 passed.\n' * 4096)
        before = {f: f.read_bytes() for f in [self.map, *self.tasks.iterdir()]}
        proc = subprocess.run(['bash', '-c', 'ulimit -f 24 && exec bash "$@"', 'test',
                               SCRIPTS / 'make-progress.sh', self.plan, '--replan'],
                              cwd=self.root, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=10)
        for path, content in before.items():
            self.assertEqual(path.read_bytes(), content, str(path))
        self.assertFalse(list(self.plan.glob('.design-*')))
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn('FAIL', proc.stdout)
        self.assertNotIn('revalidation needed:', proc.stdout)
        self.run_tool('make-progress.sh', '--replan')
        self.assertEqual(later.read_text().count('Release 7 passed.'), 4096)
        self.assertIn('Revalidate: T01', later.read_text())

    def test_parent_traversal_through_link_cannot_redirect_replan(self):
        self.state('T01', 'Done')
        before = {f: f.read_bytes() for f in [self.map, *self.tasks.iterdir()]}
        link = self.root / 'review'
        link.symlink_to(self.tasks, target_is_directory=True)
        proc = subprocess.run(['bash', SCRIPTS / 'make-progress.sh', link / '..',
                               '--spec', self.spec, '--replan'],
                              cwd=self.root, text=True, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn('symlink', proc.stderr)
        self.assertEqual({f: f.read_bytes() for f in before}, before)

    def test_parent_traversal_through_link_cannot_redirect_reports(self):
        tree = self.root / 'tree.md'
        tree.write_text('# Design tree: Export\n')
        work = self.plan / '.work'
        work.mkdir()
        folder = self.root / 'src' / 'folder'
        folder.mkdir(parents=True)
        link = work / 'review'
        link.symlink_to(folder, target_is_directory=True)
        application = folder.parent / 'export.py'
        original = b'print(7)\n'
        application.write_bytes(original)
        os.link(application, folder.parent / 'packet.md')
        out = link / '..' / 'packet.md'
        for name, args in (
                ('make-plan-packet.sh', [self.plan, '--spec', self.spec, '--tree', tree]),
                ('make-packet.sh', [self.spec, '--tree', tree]),
                ('make-traceability.sh', [self.spec, '--tree', tree]),
                ('spec-diff.sh', [self.spec, self.spec])):
            with self.subTest(name=name):
                proc = subprocess.run(['bash', SCRIPTS / name, *args, '--out', out],
                                      cwd=self.root, text=True, capture_output=True, timeout=10)
                self.assertEqual(application.read_bytes(), original)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn('symlink', proc.stderr)
                self.assertEqual(list(work.iterdir()), [link])

        self.run_tool('make-plan-packet.sh', '--tree', tree, '--spec', self.spec,
                      '--out', self.tasks / '..' / 'packet.md')
        self.assertTrue((self.plan / 'packet.md').is_file())


if __name__ == '__main__':
    unittest.main()
