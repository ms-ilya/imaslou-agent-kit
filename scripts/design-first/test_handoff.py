#!/usr/bin/env python3
# ABOUTME: Exercises installed helper isolation and verifies evidence at the final handoff.

import shutil
import unittest

from test_plan import ExportProject, OWNER


class HandoffChecks(ExportProject):
    def setUp(self):
        super().setUp()
        self.tree = self.root / 'tree.md'
        self.tree.write_text('# Design tree: Export\n')
        self.packet = self.root / 'packet.md'
        self.run_tool('make-progress.sh', '--replan')

    def make_packet(self, *args):
        self.run_tool('make-plan-packet.sh', '--tree', self.tree, '--spec', self.spec,
                      '--out', self.packet, *args)
        return self.packet.read_text()

    def test_project_modules_cannot_shadow_helpers(self):
        for name in ('availability', 'output', 'replan', 'record', 'json'):
            (self.root / (name + '.py')).write_text(
                "with open('imported', 'a') as log: log.write(__name__ + '\\n')\n")
        self.make_packet()
        self.assertIn('PLAN OK', self.check('--review-packet', self.packet))
        self.assertFalse((self.root / 'imported').exists())

    def test_partial_plan_checks_only_the_changed_file(self):
        edited = self.tasks / 'T01.md'
        edited.write_text(edited.read_text().replace('Deliver FR-001', 'Generate CSV'))
        self.check('--closed-world', regenerate=False)
        self.check(error='task graph.*title differs', regenerate=False)

        unrelated = self.tasks / 'T02.md'
        unrelated.write_bytes(b'\xff')
        for path in (edited, self.map):
            with self.subTest(path=path):
                out = self.check('--closed-world', '--changed-file', path, regenerate=False)
                self.assertIn('PLAN OK (closed-world)', out)
        edited.write_text(edited.read_text().replace('Covers: FR-001', 'Covers: FR-999'))
        self.check('--closed-world', '--changed-file', edited, error='fabricated citation',
                   regenerate=False)

    def test_missing_baseline_cannot_release_a_consumer(self):
        self.state('T01', 'Done')
        self.map.write_text(self.map.read_text().split('## Requirement baseline')[0])
        self.spec.write_text(self.spec.read_text().replace('Owners can export.', 'Export masks names.'))
        out = self.check(error='missing requirement baseline')
        self.assertNotIn('Ready (', out)
        self.assertRegex(self.map.read_text(), r'\| T02 .*Waiting: T01')
        self.check('--closed-world')
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn('missing prior evidence', self.check())
        self.assertIn('Ready (0): none', self.check())

    def test_packet_content_is_bound_to_the_reviewed_inputs(self):
        reply = self.root / 'first-pass.md'
        reply.write_text('BLOCKING\n- B1 Missing caller.\n')
        for args in [(), ('--lens', 'coverage'), ('--pass1', reply)]:
            with self.subTest(args=args):
                original = self.make_packet(*args)
                self.assertIn(OWNER, original)
                self.check('--review-packet', self.packet)
                for broken in (original.split('\n## ', 1)[0], original.replace(OWNER, 'Skipped.'),
                               original + 'Unreviewed change.\n'):
                    self.packet.write_text(broken)
                    out = self.check('--review-packet', self.packet, error='review packet')
                    self.assertNotIn('Ready (', out)

    def test_bad_or_stale_baseline_holds_dependents_before_comparison(self):
        self.state('T01', 'Done')
        self.spec.write_text(self.spec.read_text().replace('Owners can export.', 'Export masks names.'))
        original = self.map.read_text()
        duplicate = original.replace('"FR-002": [', f'"FR-001": ["Export masks names.", "{OWNER}"],\n  "FR-002": [')
        for variant in (original, original.replace('```json', '```broken'), duplicate):
            with self.subTest(baseline=variant[-250:]):
                self.map.write_text(variant)
                self.check(error='baseline')
                self.assertRegex(self.map.read_text(), r'\| T02 .*Waiting: T01')
                if variant != original:
                    prior = self.map.read_bytes()
                    self.run_tool('make-progress.sh', '--replan', status=2)
                    self.assertEqual(self.map.read_bytes(), prior)

    def test_packet_tracks_input_files_before_markdown_normalization(self):
        self.make_packet()
        for path in (self.tree, self.map, self.tasks / 'T01.md'):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original.replace(b'\n', b'\r\n'))
                self.check('--review-packet', self.packet, error='review packet', regenerate=False)
                path.write_bytes(original)
        other = self.root / 'other'
        other.mkdir()
        shutil.copyfile(self.spec, other / 'spec.md')
        shutil.copyfile(self.tree, other / 'tree.md')
        self.run_tool('check-plan.sh', '--spec', other / 'spec.md', '--review-packet', self.packet, status=1)


if __name__ == '__main__':
    unittest.main()
