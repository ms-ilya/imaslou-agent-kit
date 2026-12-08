#!/usr/bin/env python3
# ABOUTME: Exercises compatibility decisions, saved-revision gates and interrupted publication in a disposable project.

import hashlib
import io
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from test_intake import DesignProject, SCRIPTS

sys.path.insert(0, str(SCRIPTS))
from lib import publish


KEEP = 'Keep installed clients working.'
CHANGE = 'Require an upgrade to see job state.'
ORIGINAL = 'Given an installed client, when fetching a job, then it can read the id.'
REVISED = 'Given an upgraded client, when fetching a job, then it can read the state.'
HELP = 'Given a reader, when opening help, then the job guide appears.'


class PlanningAmendments(DesignProject):
    def setUp(self):
        super().setUp()
        self.spec = self.root / 'spec.md'
        self.trace = self.root / 'traceability.md'
        self.stage = self.root / '.work' / 'amend-Q91'
        self.draft = self.stage / 'spec.draft.md'
        self.plan = self.root / 'plan'
        self.brief.write_text(f'# Brief: Jobs\n## User input\n- U1 — {KEEP}\n- U2 — Publish help.\n')
        self.import_choices((KEEP, 'U1'), ('Publish help.', 'U2'))
        (self.root / 'spec.draft.md').write_text(f"""# Jobs
## Requirements
FR-001  {KEEP}
        ← Settled Q1
FR-002  Publish help.
        ← Settled Q2

## Acceptance scenarios
FR-001  {ORIGINAL}
FR-002  {HELP}
""")
        self.tool('publish-spec.sh', self.root)
        self.originals = self.saved()

    def saved(self):
        return [file.read_bytes() for file in (self.spec, self.tree, self.trace)]

    def approved_draft(self):
        self.stage.mkdir(parents=True)
        record = self.tree.read_text().replace('Round: 1 of 2', 'Round: 2 of 3')
        record = record.replace('## Sessions\n- 2026-08-21 r0–r1 (initial)',
                                '## Sessions\n- 2026-08-21 r0–r1 (initial)\n- 2026-08-22 r2 (amend)')
        record = record.replace(f'- **Q1 Export** → {KEEP} [P1]', f'- ~~**Q1 Export** → {KEEP} [P1]~~')
        record = record.replace('## Frontier', f'- **Q91 Compatibility** → {CHANGE} [P1]\n'
                                '  *Why:* User chose to retire the strict reader for FR-001. (r2)\n\n## Frontier')
        (self.stage / 'tree.md').write_text(record)
        self.draft.write_text(self.spec.read_text().replace(KEEP, CHANGE)
                              .replace('Settled Q1', 'Settled Q91').replace(ORIGINAL, REVISED))

    def check_tasks(self, quote, pending=False, status=0):
        tasks = self.plan / 'tasks'
        tasks.mkdir(parents=True, exist_ok=True)
        question = ('## Planning questions\n- Q91 — May we require an upgrade? · Affects: FR-001'
                    ' · Check: Obtain the decision and verify publication.\n') if pending else ''
        (self.plan / 'plan.md').write_text('# Implementation plan: Jobs\n## Approach\nCheck clients.\n'
            '## Milestones\n- **M1 — Jobs**: T01, T02\n## Task graph\n\n## Not planned\n'
            '## Enabling work\n## Plan assumptions\n## Open questions carried from the spec\n' + question)
        for n, scenario in [(1, quote), (2, HELP)]:
            state = 'Blocked\nBlocked by: Q91' if pending and n == 1 else 'Planned'
            (tasks / f'T0{n}.md').write_text(f'# T0{n} — Deliver FR-00{n}\nCovers: FR-00{n}\n'
                f'Depends on: —\nMilestone: M1\nStatus: {state}\n## Done when\n- FR-00{n}  {scenario}\n')
        self.tool('make-progress.sh', self.plan)
        return self.tool('check-plan.sh', self.plan, '--spec', self.spec, '--repo-root', self.root,
                         status=status)

    def test_routine_fact_in_review_packet(self):
        (self.root / 'reader.py').write_text('def read(job):\n    return job["id"]\n')
        check = self.root / 'test_reader.py'
        check.write_text('from reader import read\nassert read({"id": 7}) == 7\n')
        subprocess.run([sys.executable, '-B', check], check=True)
        self.assertIn('Ready (2): T01, T02', self.check_tasks(ORIGINAL))
        plan = self.plan / 'plan.md'
        evidence = 'reader.py:2 reads id and test_reader.py:2 expects 7.'
        plan.write_text(plan.read_text() + '\n## Contracts and verification\n' + evidence + '\n')
        packet = self.tool('make-plan-packet.sh', self.plan, '--spec', self.spec, '--tree', self.tree)
        self.assertIn(evidence, packet)
        self.assertEqual(self.saved(), self.originals)

    def exercise_strict_client(self):
        (self.root / 'client.py').write_text("""def decode(job):
    if set(job) != {'id'}:
        raise ValueError('unexpected job fields')
    return job['id']
""")
        caller = self.root / 'check_client.py'
        caller.write_text("from client import decode\nimport json, sys\nassert decode(json.loads(sys.argv[1])) == 7\n")
        for value, code in [('{"id":7}', 0), ('{"id":7,"state":"done"}', 1)]:
            result = subprocess.run([sys.executable, '-B', caller, value], text=True, capture_output=True)
            self.assertEqual(result.returncode, code, result.stderr)
            if code:
                self.assertIn('unexpected job fields', result.stderr)

    def test_strict_caller_and_refusal(self):
        self.exercise_strict_client()
        self.check_tasks(ORIGINAL)
        self.assertIn('FR-001', self.check_tasks(REVISED, status=1))
        self.assertEqual(self.saved(), self.originals)

    def review_draft(self):
        packet = self.stage / 'packet.md'
        self.tool('make-packet.sh', self.draft, '--tree', self.stage / 'tree.md', '--out', packet)
        self.assertIn(CHANGE, packet.read_text())
        self.assertIn(REVISED, packet.read_text())
        # A synthetic reply exercises the review gate without claiming a live critic.
        reply = self.stage / 'critique.md'
        reply.write_text('VERDICT: ship\nCONFIDENCE: high — checked the packet\nBLIND SPOT: rollout\n\n'
                         'CHECKED AND SOUND\n- FR-001 agrees with Q91.\n- FR-002 still provides help.\n')
        self.tool('check-critique.sh', reply, '--single', '--packet', packet)

    def publish_and_read_back(self):
        self.tool('publish-spec.sh', self.stage, '--amend', self.spec, '--allow-reword')
        self.tool('check-spec.sh', self.spec, '--tree', self.tree)
        self.assertIn(CHANGE, self.tree.read_text())
        self.assertIn(REVISED, self.spec.read_text())
        self.assertIn(HELP, self.spec.read_text())
        self.assertRegex(self.trace.read_text(), 'FR-001.*Q91 Compatibility')
        self.assertNotIn(str(self.stage), self.trace.read_text())

    def test_unanswered_then_approved(self):
        self.assertIn('Ready (1): T02', self.check_tasks(ORIGINAL, pending=True))
        self.assertEqual(self.saved(), self.originals)
        self.approved_draft()
        self.review_draft()
        self.assertIn('FR-001', self.check_tasks(REVISED, status=1))
        self.assertEqual(self.saved(), self.originals)
        self.publish_and_read_back()
        self.assertIn('Ready (2): T01, T02', self.check_tasks(REVISED))

    def test_compatibility_handoff_with_completed_history(self):
        self.exercise_strict_client()
        self.check_tasks(ORIGINAL)
        manifest = self.plan / 'plan.md'
        manifest.write_text(manifest.read_text().replace('T01, T02', 'T01, T02, T03'))
        completed = self.plan / 'tasks/T01.md'
        downstream = self.plan / 'tasks/T03.md'
        downstream.write_text(completed.read_text().replace('T01 — Deliver', 'T03 — Verify')
                              .replace('Depends on: —', 'Depends on: T01'))
        self.tool('make-progress.sh', self.plan, '--spec', self.spec, '--replan')
        action = '- [x] Check the installed reader'
        summary = 'Release 7 read id 7 with the installed client.'
        completed.write_text(completed.read_text().replace('Status: Planned', 'Status: Done')
                             .replace('## Done when', f'## Action items\n{action}\n## Done when')
                             + f'## Execution summary\n{summary}\n')
        self.tool('make-progress.sh', self.plan, '--spec', self.spec)
        check = ('--spec', self.spec, '--repo-root', self.root)
        self.tool('check-plan.sh', self.plan, *check)

        # Two copies start from the same completed work. Only the second lacks
        # authorization to publish the otherwise independent help topic.
        held = self.root / 'help pending'
        shutil.copytree(self.plan, held)
        pending = held / 'tasks/T02.md'
        pending.write_text(pending.read_text().replace('Status: Planned', 'Status: Blocked\nBlocked by: Q92'))
        (held / 'plan.md').write_text(manifest.read_text() + '\n## Planning questions\n'
            '- Q92 — May we publish the guide? · Affects: FR-002 · Check: Obtain rights clearance.\n')
        self.tool('make-progress.sh', held, '--spec', self.spec)
        self.tool('check-plan.sh', held, *check)

        def hashes():
            return {f: hashlib.sha256(f.read_bytes()).digest() for f in self.root.rglob('*') if f.is_file()}

        before = hashes()
        self.approved_draft()
        self.review_draft()
        original = downstream.read_text()
        downstream.write_text(original.replace(ORIGINAL, REVISED))
        self.assertRegex(self.tool('check-plan.sh', self.plan, *check, status=1), r'T03\.md: .*FR-001')
        downstream.write_text(original)
        self.assertEqual(self.saved(), self.originals)
        self.publish_and_read_back()

        allowed = {self.spec, self.tree, self.trace}
        for plan, ready in [(self.plan, 'Ready (1): T02'), (held, 'Ready (0): none')]:
            with self.subTest(plan=plan.name):
                task, child = plan / 'tasks/T01.md', plan / 'tasks/T03.md'
                allowed.update((task, child, plan / 'plan.md'))
                self.tool('make-progress.sh', plan, '--spec', self.spec, '--replan')
                history = task.read_text()
                for detail in ('Status: Done', action, summary, 'Revalidate: FR-001', KEEP):
                    self.assertEqual(history.count(detail), 1)
                self.assertIn(ORIGINAL, history.split('## Done when')[0])
                self.assertIn(REVISED, history.split('## Done when')[1])
                child.write_text(original.replace(ORIGINAL, REVISED).replace(
                    'Status: Planned', 'Status: Blocked\nBlocked by: T01'))
                self.tool('make-progress.sh', plan, '--spec', self.spec)
                self.tool('make-progress.sh', plan, '--spec', self.spec, '--check')
                self.assertIn(ready, self.tool('check-plan.sh', plan, *check))
                self.assertRegex((plan / 'plan.md').read_text(), r'\| T03 \| .*Blocked \| Waiting: T01')
                packet = self.tool('make-plan-packet.sh', plan, '--tree', self.tree, '--spec', self.spec)
                self.assertIn(REVISED, packet)
                self.assertIn('Blocked by: T01', packet)

        after = hashes()
        self.assertEqual(set(after), set(before) | {self.stage / name for name in
                                                   ('tree.md', 'packet.md', 'critique.md')})
        self.assertEqual({f for f in before if before[f] != after[f]}, allowed)

    def test_custom_path_and_wrong_stage(self):
        chosen = self.root / 'saved design.md'
        self.approved_draft()
        self.spec.rename(chosen)
        wrong = self.stage.rename(self.root / 'other')
        self.tool('publish-spec.sh', wrong, '--amend', chosen, '--allow-reword', status=2)
        self.assertEqual(chosen.read_bytes(), self.originals[0])
        wrong.rename(self.stage)
        self.tool('publish-spec.sh', self.stage, '--amend', chosen, '--allow-reword')
        self.tool('check-spec.sh', chosen, '--tree', self.tree)
        self.assertIn(REVISED, chosen.read_text())
        self.assertIn(str(chosen), self.trace.read_text())
        self.assertFalse(self.spec.exists())

    def test_amendment_requires_a_saved_spec(self):
        self.approved_draft()
        application = self.root / 'app.py'
        application.write_text('print(123)\n')
        for path in (application, self.tree, self.trace, self.root / 'TREE.md'):
            with self.subTest(path=path):
                out = self.tool('publish-spec.sh', self.stage, '--amend', path, '--allow-reword', status=2)
                self.assertIn('NOT PUBLISHED', out)
                self.assertEqual(self.saved(), self.originals)
                self.assertEqual(application.read_text(), 'print(123)\n')
                self.assertTrue(self.draft.exists())

    def test_amendment_uses_the_targets_project_even_from_a_parent(self):
        project = self.root / 'checkout'
        project.mkdir()
        subprocess.run(['git', 'init', '-q', project], check=True)
        self.approved_draft()
        for item in (self.spec, self.tree, self.trace, self.stage.parent):
            item.rename(project / item.name)
        spec = project / self.spec.name
        args = (project / '.work' / self.stage.name, '--amend', spec, '--allow-reword')
        self.assertIn('brief.md', self.tool('publish-spec.sh', *args, status=1))
        self.assertEqual(spec.read_bytes(), self.originals[0])
        self.brief.rename(project / 'brief.md')
        self.tool('publish-spec.sh', *args)

    def test_failed_checks_and_traceability(self):
        self.approved_draft()
        args = (self.stage, '--amend', self.spec)
        self.tool('publish-spec.sh', *args, status=1)
        self.assertEqual(self.saved(), self.originals)
        copy = self.root / 'plugin'
        shutil.copytree(SCRIPTS.parent, copy)
        (copy / 'scripts/make-traceability.sh').write_text('echo "simulated trace failure" >&2\nexit 2\n')
        output = self.tool(copy / 'scripts/publish-spec.sh', *args, '--allow-reword', status=2)
        self.assertIn('simulated trace failure', output)
        self.assertNotIn('PUBLISHED  ', output)
        self.assertTrue(self.draft.exists())
        self.assertEqual(self.saved(), self.originals)
        self.assertIn('Ready (1): T02', self.check_tasks(ORIGINAL, pending=True))

    def test_interruption_during_final_rename(self):
        self.approved_draft()
        revised = self.draft.read_bytes()
        real_replace = os.replace

        def interrupt(source, dest):
            if source == self.draft and dest == self.spec:
                if after_rename:
                    real_replace(source, dest)
                raise KeyboardInterrupt
            real_replace(source, dest)

        for after_rename in (False, True):
            with self.subTest(after_rename=after_rename):
                with mock.patch.object(os, 'replace', interrupt), self.assertRaises(KeyboardInterrupt):
                    publish.publish(self.draft, self.stage / 'tree.md', self.spec)
                self.assertEqual(self.saved(), self.originals)
                self.assertEqual(self.draft.read_bytes(), revised)
        self.assertIn('Ready (1): T02', self.check_tasks(ORIGINAL, pending=True))

    def test_failed_rollback_retains_backups_and_restores_other_files(self):
        self.approved_draft()
        real_replace = os.replace

        def fail_rename(source, dest):
            if dest == self.spec or (dest == self.tree and source.parent.name == 'originals'):
                raise OSError('simulated rename failure')
            real_replace(source, dest)

        with mock.patch.object(os, 'replace', fail_rename), self.assertRaisesRegex(
                OSError, 'rollback incomplete') as failure:
            publish.publish(self.draft, self.stage / 'tree.md', self.spec)
        recovery, = self.root.glob('.design-*')
        self.assertIn(str(recovery), str(failure.exception))
        self.assertEqual((recovery / 'originals/tree.md').read_bytes(), self.originals[1])
        self.assertEqual(self.spec.read_bytes(), self.originals[0])
        self.assertEqual(self.trace.read_bytes(), self.originals[2])
        self.assertTrue(self.draft.exists())

    def test_cleanup_error_after_publication_reports_the_saved_revision(self):
        self.approved_draft()
        with mock.patch.object(shutil, 'rmtree', side_effect=OSError('cannot remove temporary files')), \
                mock.patch('sys.stderr', new_callable=io.StringIO) as errors:
            report = publish.publish(self.draft, self.stage / 'tree.md', self.spec)
        self.assertIn('cannot remove temporary files', errors.getvalue())
        self.assertIn(str(self.trace), report)
        self.assertIn(REVISED, self.spec.read_text())
        self.assertIn(CHANGE, self.tree.read_text())
        self.assertIn('Q91 Compatibility', self.trace.read_text())
        self.assertFalse(self.draft.exists())


if __name__ == '__main__':
    unittest.main()
