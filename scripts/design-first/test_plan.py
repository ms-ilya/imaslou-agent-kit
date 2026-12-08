#!/usr/bin/env python3
# ABOUTME: Exercises the installed plan tools with independent mutations of a disposable export project.

import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

SCRIPTS = Path(os.environ.get('DESIGN_FIRST_SCRIPTS',
                              Path(__file__).resolve().parents[2] / 'plugins/design-first/scripts'))
OWNER = "Given an owner, when exporting, then a report appears."
MEMBER = "Given a member, when downloading, then the saved report opens."
DENIAL = "Given a guest, when downloading, then access is denied."
LIMIT = "An export finishes within 2 seconds."


class ExportProject(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='export project ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.spec = self.root / 'spec.md'
        self.plan = self.root / 'plan'
        self.tasks = self.plan / 'tasks'
        self.tasks.mkdir(parents=True)
        self.map = self.plan / 'plan.md'
        self.map.write_text("""# Implementation plan: Export

## Approach
Save before downloading.

## Milestones
- **M1 — Export**: T01, T02

## Task graph

## Not planned

## Enabling work

## Plan assumptions

## Open questions carried from the spec
""")
        self.spec.write_text(f"""# Reports

Unrelated text from the introduction.

## Requirements
FR-001  Owners can export.
FR-002  Members can download.

## Acceptance scenarios
FR-001  {OWNER}
FR-002  {MEMBER}
FR-002  {DENIAL}
""")
        self.task('T01', 'FR-001', OWNER)
        self.task('T02', 'FR-002', MEMBER, 'T01')

    def task(self, tid, ident, quote, depends='—'):
        path = self.tasks / f'{tid}.md'
        if not path.exists():
            members = sorted([tid, *(f.stem for f in self.tasks.glob('T*.md'))])
            self.map.write_text(re.sub(r'^- \*\*M1 — Export\*\*:.*$',
                                      '- **M1 — Export**: ' + ', '.join(members),
                                      self.map.read_text(), count=1, flags=re.M))
        path.write_text(f"""# {tid} — Deliver {ident}

Covers: {ident}
Depends on: {depends}
Milestone: M1
Status: Planned

## Action items
- [ ] Exercise the client

## Done when
- {ident}  {quote}

## Execution summary
""")

    def run_tool(self, name, *args, status=0):
        proc = subprocess.run(['bash', SCRIPTS / name, self.plan, *args],
                              cwd=self.root, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=10)
        self.assertEqual(proc.returncode, status, proc.stdout)
        return proc.stdout

    def check(self, *args, error=None, regenerate=True):
        if regenerate:
            self.run_tool('make-progress.sh')
        out = self.run_tool('check-plan.sh', '--spec', self.spec, '--repo-root', self.root,
                            *args, status=1 if error else 0)
        if error:
            self.assertRegex(out, error)
        return out

    def add_help(self):
        self.spec.write_text(self.spec.read_text().replace('## Acceptance scenarios',
            'FR-003  Publish help.\n\n## Acceptance scenarios') +
            'FR-003  Given a reader, when opening help, then the topic appears.\n')
        self.task('T03', 'FR-003', 'Given a reader, when opening help, then the topic appears.')

    def issues(self, *markers):
        text = ''.join(f'- [NEEDS CLARIFICATION: {m}]\n' for m in markers)
        self.spec.write_text(self.spec.read_text().split('## Open questions')[0]
                             + '## Open questions\n' + text)
        header = '## Open questions carried from the spec\n'
        self.map.write_text(self.map.read_text().split(header)[0] + header + text)

    def state(self, tid, status='Planned', blockers=''):
        f = self.tasks / f'{tid}.md'
        original = f.read_text()
        header = f'Status: {status}\n'
        if blockers:
            header += f'Blocked by: {blockers}\n'
        f.write_text(original.split('Status:')[0] + header + '\n## Action items'
                     + original.split('## Action items', 1)[1])

    def completed_export(self):
        self.add_help()
        self.task('T04', 'FR-003', 'Given a reader, when opening help, then the topic appears.', 'T01')
        self.run_tool('make-progress.sh', '--spec', self.spec, '--replan')
        for tid in ('T01', 'T02', 'T03', 'T04'):
            f = self.tasks / f'{tid}.md'
            f.write_text(f.read_text().replace('Status: Planned', 'Status: Done').replace(
                '[ ]', '[x]') + f'Prior {tid} passed in release 7.\n')
        self.check()
        self.spec.write_text(self.spec.read_text().replace('Owners can export.', 'Export masks names.')
                             .replace(OWNER, 'Given an owner, when exporting, then names are masked.'))


class PlanChecks(ExportProject):
    def test_completion_conditions(self):
        self.check()
        f = self.tasks / 'T02.md'
        original = f.read_text()
        line = f'- FR-002  {MEMBER}'
        for replacement in ['', '- FR-002', 'FR-002  ' + MEMBER, '- FR-002  ' + OWNER,
                            '- FR-002  ' + MEMBER[:14], '- FR-002  Not a real scenario.',
                            '- FR-002  Unrelated text from the introduction.']:
            with self.subTest(condition=replacement):
                f.write_text(original.replace(line, replacement))
                self.check(error=r'T02\.md: .*FR-002')
        f.write_text(original.replace(line, ''))
        self.check('--closed-world')
        f.write_text(original.replace(MEMBER, DENIAL))
        self.check()

    def test_wrapped_and_decorated_scenarios(self):
        self.spec.write_text(self.spec.read_text().replace(
            'FR-002  ' + MEMBER,
            '**FR-002:** Given a member, when downloading,\n  then the saved report opens.'))
        self.check()
        self.task('T02', 'FR-002', MEMBER.split(', then')[0], 'T01')
        self.check(error=r'T02\.md: .*FR-002')

    def test_unindented_scenario_wrap_is_part_of_the_condition(self):
        prefix, outcome = OWNER.split(' then ')
        self.spec.write_text(self.spec.read_text().replace(
            OWNER, prefix + '\nthen ' + outcome + '\n- Separate note.\n\nUnrelated paragraph.'))
        self.task('T01', 'FR-001', prefix)
        self.check(error=r'T01\.md: .*FR-001')
        self.task('T01', 'FR-001', OWNER)
        self.check()
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn(OWNER, self.map.read_text())
        self.state('T01', 'Done')
        self.state('T02', 'Done')
        self.spec.write_text(self.spec.read_text().replace(outcome, 'names are masked.'))
        self.check(error=r'baseline.*FR-001')
        self.run_tool('make-progress.sh', '--replan')
        self.check()
        export = (self.tasks / 'T01.md').read_text()
        self.assertIn(OWNER, export)
        self.assertIn('Revalidate: FR-001', export)
        self.assertIn(prefix + ' then names are masked.', export.split('## Done when')[1])
        self.assertIn('Revalidate: T01', (self.tasks / 'T02.md').read_text())

    def test_not_planned_ignores_ids_in_the_reason(self):
        self.spec.write_text(self.spec.read_text() +
                             '\n## Success criteria\nSC-001  Within 2 seconds.\nSC-002  Within 2 Mb.\n')
        self.map.write_text(self.map.read_text().replace(
            '## Not planned', '## Not planned\n- SC-001 — Wait for SC-002 to stabilize.'))
        self.check(error=r'no task covers.*SC-002')
        self.map.write_text(self.map.read_text().replace(
            '- SC-001 — Wait for SC-002', '- SC-001, SC-002 — Wait for FR-099'))
        self.check()

    def test_multiple_claims_and_criterion(self):
        self.spec.write_text(self.spec.read_text() + f'\n## Success criteria\nSC-001  {LIMIT}\n')
        f = self.tasks / 'T02.md'
        body = f.read_text().replace('Covers: FR-002', 'Covers: FR-002, SC-001')
        for quote in ['', f'- SC-001  {MEMBER}', f'- FR-002  {LIMIT}']:
            f.write_text(body.replace(MEMBER, MEMBER + '\n' + quote))
            self.check(error=r'T02\.md: .*SC-001')
        f.write_text(body.replace(MEMBER, MEMBER + '\n- SC-001  ' + LIMIT))
        self.check()

    def test_task_edges_and_stale_map(self):
        self.task('T03', 'FR-002', DENIAL)
        self.check()
        graph = self.map.read_text()
        self.assertIn('| T01 | M1 | Planned |', graph)
        self.assertIn('| T03 | Deliver FR-002 | FR-002 | — |', graph)
        self.task('T02', 'FR-002', MEMBER, 'T01, T9')
        self.check(error='invalid prerequisite')
        self.task('T02', 'FR-002', MEMBER, 'T99')
        self.check(error='T99, which has no task file')
        self.task('T02', 'FR-002', MEMBER, 'T01')
        self.task('T01', 'FR-001', OWNER, 'T02')
        self.check(error='dependency cycle')
        self.task('T01', 'FR-001', OWNER)
        self.check()
        self.map.write_text(graph.replace('Deliver FR-002', 'Stale title'))
        self.check(error='fallen behind', regenerate=False)
        self.run_tool('make-progress.sh', '--check', status=1)

    def test_prerequisite_header_is_unambiguous(self):
        f = self.tasks / 'T02.md'
        previous = f.read_text()
        for value in ('', 'Depends on:', 'Depends on: —\nDepends on: T01'):
            f.write_text(previous.replace('Depends on: T01', value))
            self.check(error='T02.md: .*Depends on')

    def test_milestone_members_are_unique_in_packet(self):
        tree = self.root / 'tree.md'
        tree.write_text('# Design tree: Export\n')
        self.map.write_text(self.map.read_text().replace('T01, T02', 'T01, T02 — T02 supersedes T99.'))
        self.check()
        packet = self.run_tool('make-plan-packet.sh', '--tree', tree, '--spec', self.spec)
        self.assertIn('- M1 — Export: T01, T02\n', packet)

    def test_milestone_members_match_task_files_in_both_directions(self):
        initial = self.map.read_text()
        for members, problem in (
                ('T01 — T02 is a follow-up.', r'T02.*M1'),
                ('T01, T02, T99', r'M1.*T99.*no task file'),
                ('T01, T02\n- **M2 — Help**: T02', r'M2.*T02.*M1')):
            with self.subTest(members=members):
                self.map.write_text(initial.replace('T01, T02', members))
                self.check(error=problem)
        self.map.write_text(initial.replace('T01, T02', 'T01, T02, T99'))
        self.check('--closed-world')
        self.map.write_text(initial + '\n## Milestones\n- **M2 — Unexpected**: T99\n')
        self.check(error='duplicate ## Milestones')

    def test_copied_question_and_multiple_blockers(self):
        self.add_help()
        first = 'Q99 — May owners export reports? FR-001 depends on this decision.'
        second = 'Q8 — Critical: member access · Affects: FR-002 · Check: Read the license.'
        self.issues(first)
        self.check(error=r'T01\.md: .*Q99')
        self.state('T01', 'Blocked', 'Q99')
        self.check(error=r'T02\.md: .*Q99')
        self.state('T02', 'Blocked', 'T01')
        self.assertIn('Ready (1): T03', self.check())
        self.state('T03', 'Blocked', 'Q99')
        self.check(error=r'T03\.md: .*Q99')
        self.state('T03')
        self.issues(first, second)
        self.check(error=r'T02\.md: .*Q8')
        self.state('T02', 'Blocked', 'Q99, Q8')
        self.check()
        self.assertRegex(self.map.read_text(), r'T02 .*Blocked: Q8, Q99')
        self.issues(second)
        self.state('T01')
        self.check(error=r'T02\.md: .*Q99')
        self.state('T02', 'Blocked', 'Q8')
        self.assertIn('Ready (2): T01, T03', self.check())
        self.issues()
        self.state('T02')
        self.assertIn('Ready (2): T01, T03', self.check())
        self.assertIn('Waiting: T01', self.map.read_text())

    def test_import_reconciliation_and_help(self):
        migration = 'Given a source record, when importing, then its ID survives.'
        reconcile = 'Given an imported ID, when matching, then the source record is found.'
        self.spec.write_text(f"""## Requirements
FR-001  Import vendor records.
FR-002  Reconcile against source IDs.

## Acceptance scenarios
FR-001  {migration}
FR-002  {reconcile}
""")
        self.add_help()
        self.task('T01', 'FR-001', migration)
        self.task('T02', 'FR-002', reconcile, 'T01')
        self.issues('Q7 — Critical: ID stability · Affects: FR-001 · Check: Obtain the vendor guarantee.')
        self.check(error=r'T01\.md: .*Q7')
        self.state('T01', 'Blocked', 'Q7')
        self.state('T02', 'Blocked', 'T01')
        self.assertIn('Ready (1): T03', self.check())
        self.assertEqual(self.map.read_text().count('Blocked: Q7'), 2)
        self.issues()
        self.state('T01')
        self.state('T02')
        self.check(error='fallen behind', regenerate=False)
        self.assertIn('Ready (2): T01, T03', self.check())

    def test_all_blocked_and_invalid_references(self):
        question = 'Q7 — Critical: import IDs · Affects: FR-001 · Check: Obtain the vendor guarantee.'
        self.issues(question)
        self.state('T01', 'Blocked', 'Q7')
        self.state('T02', 'Blocked', 'Q7')
        self.assertIn('Ready (0): none', self.check())
        for blocker in ('Q70', 'T99', 'T02', 'unknown', '[NEEDS CLARIFICATION: Q7 — other]'):
            self.state('T02', 'Blocked', blocker)
            self.check(error=r'T02\.md: .*block')
        self.state('T02', 'Blocked', 'T01')
        self.state('T01', 'Blocked', f'[NEEDS CLARIFICATION: {question}]')
        self.check()
        self.issues('Q7 — Critical: import IDs · Affects: FR-099 · Check: Obtain the guarantee.')
        self.check(error='Q7.*FR-099')

    def test_unknown_scope_and_plan_only_decision(self):
        self.issues('Q6 — Does the client need the old format?')
        self.check(error='Q6.*scope')
        self.assertNotIn('| Ready |', self.map.read_text())
        self.issues()
        self.map.write_text(self.map.read_text() + '\n## Planning questions\n'
                            '- Q91 — Can we drop support? · Affects: FR-001 · Check: Obtain approval.\n')
        self.check(error=r'T01\.md: .*Q91')
        self.state('T01', 'Blocked', 'Q91')
        self.state('T02', 'Blocked', 'Q91')
        self.assertIn('Ready (0): none', self.check())

    def test_questions_can_block_enabling_work(self):
        self.add_help()
        self.task('T04', '—', '')
        self.task('T01', 'FR-001', OWNER, 'T04')
        self.map.write_text(self.map.read_text().replace(
            '## Enabling work\n', '## Enabling work\n- T04 provisions the backend for T01.\n'))
        self.map.write_text(self.map.read_text() + '\n## Planning questions\n'
                            '- Q91 — Which backend may we provision? · Affects: T04 · Check: Obtain approval.\n')
        self.check(error=r'T04\.md: .*Q91')
        self.state('T04', 'Blocked', 'Q91')
        self.state('T01', 'Blocked', 'T04')
        self.state('T02', 'Blocked', 'T01')
        self.assertIn('Ready (1): T03', self.check())
        self.assertEqual(self.map.read_text().count('Blocked: Q91'), 3)

        self.map.write_text(self.map.read_text().replace('Affects: T04', 'Affects: T99'))
        self.check(error='Q91: unknown affected task T99')
        self.assertNotIn('| Ready |', self.map.read_text())

        self.issues('Q91 — Critical: Backend permission · Affects: FR-001 · Check: Obtain approval.')
        scoped = self.map.read_text() + '- Scope Q91: FR-001, T04 — Provisioning needs approval too.\n'
        self.map.write_text(scoped)
        self.assertIn('Ready (1): T03', self.check())
        self.map.write_text(scoped.replace('Scope Q91: FR-001, T04', 'Scope Q91: T04'))
        self.check(error='Q91: conflicting scope declarations')

    def test_explicit_scope_supplements_requirement_mentions(self):
        self.add_help()
        self.task('T02', 'FR-002', MEMBER)
        self.spec.write_text(self.spec.read_text().replace('Owners can export.', 'Export depends on Q7.'))
        self.issues('Q7 — Await permission.')
        self.map.write_text(self.map.read_text() + '- Scope Q7: FR-001, FR-002 — Both need permission.\n')
        self.state('T01', 'Blocked', 'Q7')
        self.check(error=r'T02\.md: .*Q7')
        self.state('T02', 'Blocked', 'Q7')
        self.assertIn('Ready (1): T03', self.check())
        valid = self.map.read_text()
        for label in ('**Scope Q7:**', '**Scope** Q7:', '_Scope_ Q7:'):
            with self.subTest(label=label):
                self.map.write_text(valid.replace('Scope Q7:', label))
                self.assertIn('Ready (1): T03', self.check())
        self.map.write_text(valid.replace('- Scope Q7:', '  Scope Q7:'))
        self.check(error='invalid scope')
        self.assertNotIn('| Ready |', self.map.read_text())
        self.map.write_text(valid.replace('Scope Q7: FR-001, FR-002', 'Scope Q7: FR-002'))
        self.check(error='Q7.*scope omits FR-001')
        self.assertNotIn('| Ready |', self.map.read_text())
        self.map.write_text(valid + '- Scope Q7: none — Contradictory declaration.\n')
        self.check(error='Q7.*invalid scope')
        self.assertNotIn('| Ready |', self.map.read_text())
        self.map.write_text(valid.replace('Scope Q7:', 'Scope Q77:'))
        self.state('T02')
        self.check(error='Q77.*unknown question')
        self.assertNotIn('| Ready |', self.map.read_text())

    def test_italic_planning_question_is_not_a_placeholder(self):
        self.map.write_text(self.map.read_text() + '\n## Planning questions\n- _none_\n')
        self.check()
        self.map.write_text(self.map.read_text().replace(
            '_none_', '_Q7 — Retire client? · Affects: FR-001 · Check: Obtain approval._'))
        self.check(error=r'T01\.md: .*Q7')
        self.state('T01', 'Blocked', 'Q7')
        self.state('T02', 'Blocked', 'Q7')
        self.assertIn('Ready (0): none', self.check())
        self.add_help()
        self.map.write_text(self.map.read_text() +
                            '  _Q8 — Can we offer help? · Affects: FR-003 · Check: Confirm._\n')
        self.check(error='invalid planning question')
        self.assertNotIn('| Ready |', self.map.read_text())

    def test_replan_rejects_malformed_headers_before_advancing_baseline(self):
        self.completed_export()
        consumer = self.tasks / 'T02.md'
        original = consumer.read_text()
        for field, malformed in [('Depends on: T01', 'Depends on: T1'),
                                 ('Depends on: T01', 'Depends on: T01, T3'),
                                 ('Covers: FR-002', 'Covers: FR-002, FR-X')]:
            with self.subTest(malformed=malformed):
                consumer.write_text(original.replace(field, malformed))
                before = {f: f.read_bytes() for f in [self.map, *self.tasks.iterdir()]}
                self.assertIn('T02', self.run_tool('make-progress.sh', '--replan', status=2))
                self.assertEqual(before, {f: f.read_bytes() for f in before})
        consumer.write_text(original)
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn('Revalidate: T01', consumer.read_text())
        self.check()

    def test_replan_preserves_results_and_unrelated_files(self):
        self.completed_export()
        prior = {f: f.read_bytes() for f in self.tasks.iterdir()}
        self.check(error='FR-001')
        self.map.write_text(self.map.read_text() + '\n## Contracts and verification\n'
                            '- Unchanged T01 -> T04 — The help link uses only the unchanged file name.\n')
        self.run_tool('make-progress.sh', '--replan', '--spec', self.spec)
        self.check()
        for f, old in prior.items():
            current = f.read_text()
            if f.stem in ('T03', 'T04'):
                self.assertEqual(old, f.read_bytes())
                continue
            self.assertIn('Status: Done', current)
            self.assertIn('Revalidate:', current)
            self.assertIn('- [x] Exercise the client', current)
            self.assertEqual(current.count(f'Prior {f.stem} passed in release 7.'), 1)
        export = (self.tasks / 'T01.md').read_text()
        self.assertIn('Owners can export.', export)
        self.assertIn(OWNER, export)
        self.assertIn('## Done when\n\n- FR-001  Given an owner, when exporting, then names are masked.', export)
        self.assertIn('Revalidate: T01', (self.tasks / 'T02.md').read_text())
        self.assertNotIn('Unchanged T01 -> T04', self.map.read_text())
        after = {f: f.read_bytes() for f in [self.map, *self.tasks.iterdir()]}
        self.run_tool('make-progress.sh', '--replan', '--spec', self.spec)
        self.assertEqual(after, {f: f.read_bytes() for f in after})
        self.assertNotIn('| Ready |', self.map.read_text())

    def test_statement_only_change_blockers_and_recovery(self):
        self.completed_export()
        self.spec.write_text(self.spec.read_text().replace(
            'Given an owner, when exporting, then names are masked.', OWNER))
        self.check(error='baseline.*FR-001')
        self.task('T05', 'FR-002', DENIAL, 'T02')
        self.run_tool('make-progress.sh', '--replan', '--spec', self.spec)
        self.assertIn('Ready (0): none', self.check())
        self.assertIn('Waiting: T02', self.map.read_text())
        self.assertIn('Revalidate: FR-001', (self.tasks / 'T01.md').read_text())
        self.assertIn('Revalidate: T01', (self.tasks / 'T04.md').read_text())
        marker = 'Q9 — Critical: license · Affects: FR-001 · Check: Obtain the license.'
        for blocked in (True, False):
            comment = f'- [NEEDS CLARIFICATION: {marker}]\n' if blocked else ''
            self.spec.write_text(self.spec.read_text().split('## Open questions')[0]
                                 + '## Open questions\n' + comment)
            header = '## Open questions carried from the spec\n'
            before, after = self.map.read_text().split(header)
            self.map.write_text(before + header + comment + '\n## ' + after.split('## ', 1)[1])
            for tid in ('T01', 'T02', 'T04', 'T05'):
                f = self.tasks / f'{tid}.md'
                body = f.read_text()
                if blocked:
                    body = body.replace('Status: Planned', 'Status: Blocked').replace(
                        'Status:', 'Blocked by: Q9\nStatus:')
                else:
                    body = body.replace('Status: Blocked', 'Status: Planned').replace('Blocked by: Q9\n', '')
                f.write_text(body)
            self.run_tool('make-progress.sh', '--spec', self.spec, '--replan')
            self.assertIn('Ready (0): none', self.check())
            row = next(l for l in self.map.read_text().splitlines() if l.startswith('| T01 |'))
            self.assertEqual('Blocked: Q9' in row, blocked)
            self.assertIn('Revalidate', row)
            self.assertIn('Prior T01 passed', (self.tasks / 'T01.md').read_text())

    def test_scenario_only_change_and_read_only_controls(self):
        self.completed_export()
        self.spec.write_text(self.spec.read_text().replace('Export masks names.', 'Owners can export.'))
        old = {f: f.read_bytes() for f in [self.map, *self.tasks.iterdir()]}
        self.run_tool('make-progress.sh', '--check', '--replan', status=2)
        # A stale baseline changes availability before it changes any task.
        self.assertIn('stale task graph', self.run_tool('make-progress.sh', '--check', status=1))
        self.assertEqual(old, {f: f.read_bytes() for f in old})
        self.run_tool('make-progress.sh', '--replan')
        self.check()
        export = (self.tasks / 'T01.md').read_text()
        self.assertIn('Revalidate: FR-001', export)
        self.assertIn('names are masked.', export)
        self.assertIn(OWNER, export)

    def test_unknown_and_corrupt_baseline(self):
        self.state('T01', 'Done')
        self.run_tool('make-progress.sh', '--replan', '--spec', self.spec)
        self.assertIn('Revalidate: missing prior evidence', (self.tasks / 'T01.md').read_text())
        self.assertIn('Ready (0): none', self.check())
        self.map.write_text(self.map.read_text().replace('```json', '```broken'))
        prior = self.map.read_bytes()
        self.run_tool('make-progress.sh', '--replan', '--spec', self.spec, status=2)
        self.assertEqual(self.map.read_bytes(), prior)
        self.check(error='baseline', regenerate=False)

    def test_added_scenario_needs_a_task_before_advancing_baseline(self):
        self.run_tool('make-progress.sh', '--replan')
        self.state('T01', 'Done')
        self.check()
        task = self.tasks / 'T01.md'
        original = {path: path.read_bytes() for path in (self.map, task)}
        scenario = 'Given no reports, when exporting, then an empty CSV is downloaded.'
        self.spec.write_text(self.spec.read_text() + f'FR-001  {scenario}\n')

        rejected = self.run_tool('make-progress.sh', '--replan', status=2)
        self.assertIn(f'FR-001: {scenario}', rejected)
        self.assertEqual(original, {path: path.read_bytes() for path in original})

        self.task('T03', 'FR-001', scenario)
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn(scenario, self.map.read_text())
        self.assertEqual(task.read_bytes(), original[task])
        self.assertIn('Ready (2): T02, T03', self.check())

    def test_added_scenario_on_retained_task_requires_revalidation(self):
        self.run_tool('make-progress.sh', '--replan')
        self.state('T01', 'Done')
        task = self.tasks / 'T01.md'
        scenario = 'Given no reports, when exporting, then an empty CSV is downloaded.'
        self.spec.write_text(self.spec.read_text() + f'FR-001  {scenario}\n')
        task.write_text(task.read_text().replace(OWNER, f'{OWNER}\n- FR-001  {scenario}'))

        self.run_tool('make-progress.sh', '--replan')
        history, current = task.read_text().split('## Done when', 1)
        self.assertIn('Revalidate: FR-001', history)
        self.assertNotIn(scenario, history)
        self.assertIn(scenario, current)
        self.assertIn('Ready (0): none', self.check())

    def test_review_uses_the_same_saved_inputs(self):
        tree = self.root / 'tree.md'
        tree.write_text('# Design tree: Export\n')
        packet = self.root / 'packet.md'
        self.task('T02', 'FR-002', MEMBER)
        progress = self.run_tool('make-progress.sh', '--spec', self.spec, '--replan')
        digest = 'Spec SHA-256: ' + hashlib.sha256(self.spec.read_bytes()).hexdigest()
        self.assertIn(digest, progress)
        self.run_tool('make-plan-packet.sh', '--tree', tree, '--spec', self.spec, '--out', packet)
        self.assertIn(digest, packet.read_text())
        self.assertIn('No review evidence for this revision', packet.read_text())
        self.assertNotIn('already been through its own critic', packet.read_text())
        self.assertIn('Ready (2): T01, T02', self.check('--review-packet', packet))
        for f in (self.spec, tree, self.map, self.tasks / 'T01.md'):
            previous = f.read_bytes()
            f.write_bytes(previous + b'\nUnreviewed edit.\n')
            self.check('--review-packet', packet, error='review packet is stale')
            f.write_bytes(previous)
        self.check('--review-packet', packet)
        self.run_tool('check-plan.sh', '--spec', self.spec, '--review-packet',
                      self.root / 'missing.md', status=2)

    def test_packet_preserves_review_gaps_and_blocked_history(self):
        self.completed_export()
        tree = self.root / 'tree.md'
        tree.write_text('# Design tree: Export\n')
        self.map.write_text(self.map.read_text() + '\n## Review evidence\n'
                            'B2 export remains unresolved. Upstream reply unavailable.\n'
                            '## Planning questions\n'
                            '- Q91 — Retire client? · Affects: FR-001 · Check: Obtain approval.\n')
        for tid in ('T01', 'T02', 'T04'):
            f = self.tasks / f'{tid}.md'
            f.write_text(f.read_text().replace('Status: Done', 'Status: Done\nBlocked by: Q91'))
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn('Ready (0): none', self.check())
        packet = self.run_tool('make-plan-packet.sh', '--tree', tree, '--spec', self.spec)
        for text in ('B2 export remains unresolved.', 'Q91 — Retire client?',
                     'Availability: Blocked: Q91', 'Revalidate: FR-001', 'Revalidate: T01'):
            self.assertIn(text, packet)

    def test_withdrawn_requirement_is_historical(self):
        self.spec.write_text(self.spec.read_text().replace(
            'Owners can export.', '(withdrawn — see Clarifications)').replace(f'FR-001  {OWNER}\n', ''))
        self.assertIn('T01', self.run_tool('make-progress.sh', '--replan', status=2))
        self.task('T02', 'FR-002', MEMBER)
        (self.tasks / 'T01.md').unlink()
        self.map.write_text(self.map.read_text().replace('T01, T02', 'T02').replace(
            '## Not planned', '## Not planned\n- FR-001 — Withdrawn by the owner.'))
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn('Ready (1): T02', self.check())
        self.run_tool('make-progress.sh', '--replan')
        self.check()

    def test_scope_cannot_contradict_the_saved_requirement(self):
        self.spec.write_text(self.spec.read_text().replace('Owners can export.', 'Export depends on Q7.'))
        self.issues('Q7 — Await permission · Affects: none · Check: Confirm with the owner.')
        self.check(error='Q7.*FR-001')
        self.issues('Q7 — Await permission · Affects: FR-XYZ · Check: Confirm with the owner.')
        self.check(error='Q7.*scope')

    def test_planning_questions_cannot_hide_a_second_blocker(self):
        for text in ('## Planning questions\n- Q10 — Scope? · Affects: FR-002 · Check: Ask.\n'
                     '## Planning questions\n- Q11 — Access? · Affects: FR-001 · Check: Ask.\n',
                     '## Planning questions\nQ11 — Access? · Affects: FR-001 · Check: Ask.\n'):
            self.map.write_text(self.map.read_text().split('## Planning questions')[0] + text)
            self.check(error=r'(?i)duplicate ## Planning questions|invalid planning question')
            self.assertNotIn('| Ready |', self.map.read_text())

    def test_history_survives_heading_whitespace(self):
        self.completed_export()
        f = self.tasks / 'T01.md'
        f.write_text(f.read_text().replace('## Done when', '##  Done when').replace(
            '## Execution summary', '##\tExecution summary'))
        self.map.write_text(self.map.read_text().replace('## Not planned', '##\tNot planned'))
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn('## Prior conditions', f.read_text())
        self.assertIn(OWNER, f.read_text())
        self.assertIn('Owners can export.', f.read_text())
        self.assertTrue(f.read_text().endswith('##\tExecution summary\nPrior T01 passed in release 7.\n'))
        self.assertIn('##\tNot planned', self.map.read_text())
        self.check()

    def test_indented_headings_preserve_history_and_blockers(self):
        self.completed_export()
        task = self.tasks / 'T01.md'
        task.write_text(task.read_text().replace('## Done when', '  ## Done  when ##')
                        .replace('## Execution summary', '   ## Execution summary'))
        self.map.write_text(self.map.read_text().replace('## Not planned', '  ## Not planned'))
        self.run_tool('make-progress.sh', '--replan')
        self.assertIn('\n   ## Execution summary\nPrior T01 passed', task.read_text())
        self.assertIn('\n  ## Not planned\n', self.map.read_text())
        self.check()
        previous = self.map.read_text()
        for heading in ('  ## Planning questions', '## Planning questions ##', '## Planning  questions'):
            with self.subTest(heading=heading):
                self.map.write_text(previous + '\n' + heading +
                                    '\n- Q7 — Allow exports? · Affects: FR-001 · Check: Ask.\n')
                self.check(error=r'T01.*Q7')
                self.assertRegex(self.map.read_text(), r'T01 .*Blocked: Q7')

    def test_scenarios_shared_across_independent_tasks(self):
        self.task('T03', 'FR-002', DENIAL)
        self.run_tool('make-progress.sh', '--replan')
        self.state('T01', 'Done')
        self.state('T02', 'Done')
        self.state('T03', 'Done')
        member = self.tasks / 'T02.md'
        previous = member.read_bytes()
        revised = 'Given a guest, when downloading, then no file is created.'
        self.spec.write_text(self.spec.read_text().replace(DENIAL, revised))
        self.run_tool('make-progress.sh', '--replan')
        self.check()
        self.assertEqual(member.read_bytes(), previous)
        guest = (self.tasks / 'T03.md').read_text()
        self.assertIn('Revalidate: FR-002', guest)
        active = guest.split('## Done when')[1]
        self.assertIn(revised, active)
        self.assertNotIn(MEMBER, active)

    def test_linked_artifacts_cannot_overwrite_application_files(self):
        tree = self.root / 'tree.md'
        tree.write_text('# Design tree: Export\n')
        app = self.root / 'export.py'
        original = b'print(7)\n'
        app.write_bytes(original)
        work = self.root / '.work'
        work.mkdir()
        packet = work / 'packet.md'
        packet.symlink_to(app)
        self.run_tool('make-plan-packet.sh', '--tree', tree, '--spec', self.spec,
                      '--out', packet, status=2)
        self.assertEqual(app.read_bytes(), original)
        packet.unlink()
        work.rmdir()
        work.symlink_to(self.root, target_is_directory=True)
        self.run_tool('make-plan-packet.sh', '--tree', tree, '--spec', self.spec,
                      '--out', work / 'export.py', status=2)
        self.assertEqual(app.read_bytes(), original)
        self.check()
        contents = self.map.read_bytes()
        self.map.unlink()
        app.write_bytes(contents)
        self.map.symlink_to(app)
        self.state('T01', 'Done')
        self.run_tool('make-progress.sh', '--replan', status=2)
        self.assertEqual(app.read_bytes(), contents)
        self.assertNotIn('Revalidate:', (self.tasks / 'T01.md').read_text())

    def test_malformed_milestone_cannot_disappear_from_packet(self):
        self.map.write_text(self.map.read_text().replace('**M1 — Export**:', '**M1 — Export** includes'))
        self.check(error='Milestones')

    def test_unbulleted_or_capitalized_planning_questions(self):
        heading = '## Planning questions\n'
        issue = 'Q11 — Retire client? · Affects: FR-001 · Check: Obtain approval.\n'
        initial = self.map.read_text()
        self.map.write_text(initial + heading + '   ' + issue)
        self.check(error='invalid planning question')
        self.map.write_text(initial + heading.title() + '- ' + issue)
        self.check(error='must be blocked by Q11')

    def test_enabling_task(self):
        self.task('T03', '—', '')
        self.map.write_text(self.map.read_text().replace('## Enabling work',
                                                         '## Enabling work\n- T03 enables T02.'))
        self.check()
        self.task('T04', '—', '')
        self.map.write_text(self.map.read_text().replace('T03 enables T02.', 'T03 enables T04.'))
        self.check(error='T04.*not listed under ## Enabling work')


if __name__ == '__main__':
    unittest.main()
