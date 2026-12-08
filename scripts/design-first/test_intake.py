#!/usr/bin/env python3
# ABOUTME: Exercises brief provenance and specification publication in a disposable project.

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(os.environ.get('DESIGN_FIRST_SCRIPTS',
                              Path(__file__).resolve().parents[2] / 'plugins/design-first/scripts'))
LIMIT = 'Export the full report within two seconds for every workspace.'
GOAL = 'Enable self-service reporting.'
EXCLUSION = 'Exclude guest access.'
BRIEF = f"""# Brief: Export

## Goal and done-means
- {GOAL}
- {LIMIT}

## Out of scope
- {EXCLUSION}

## User input
- U1 — Export as CSV.

## Q&A
### Round 1
"""


class DesignProject(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='export intake ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.brief = self.root / 'brief.md'
        self.tree = self.root / 'tree.md'
        template = (SCRIPTS.parent / 'skills/specify/references/tree-format.md').read_text()
        self.record = re.search(r'```skeleton\n(.*?)\n```', template, re.S).group(1)
        for heading, body in [('Reads', '- brief.md'), ('Grounding facts', ''),
                              ('Frontier', ''), ('Blocked', ''), ('Deferred', '')]:
            self.record = re.sub(rf'(^## {heading}[^\n]*\n).*?(?=^## )',
                                 rf'\1{body}\n\n', self.record, flags=re.M | re.S)
        self.record = self.record.replace('Clear* (1 deferred)', 'Clear')

    def tool(self, name, *args, status=0):
        proc = subprocess.run(['bash', SCRIPTS / name, *args], cwd=self.root, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        self.assertEqual(proc.returncode, status, proc.stdout)
        return proc.stdout

    def import_choices(self, *choices, status=0):
        entries = ''.join(f'- **Q{i} Export** → {claim} [P1]\n'
                          f'  *Why:* Confirmed choice. From brief.md, "{key}". (r0)\n'
                          for i, (claim, key) in enumerate(choices, 1))
        self.tree.write_text(re.sub(r'(?<=## Settled\n).*?(?=^## )', entries + '\n',
                                    self.record, flags=re.M | re.S))
        return self.tool('check-tree.sh', self.tree, '--repo-root', self.root, status=status)


class IntakeChecks(DesignProject):
    def test_parent_brief_cannot_supply_a_missing_project_source(self):
        self.brief.write_text(BRIEF)
        self.import_choices(('Export as CSV.', 'U1'))
        project = self.root / 'nested'
        project.mkdir()
        tree = project / 'tree.md'
        shutil.copyfile(self.tree, tree)
        self.tool('check-tree.sh', tree)
        self.assertIn('brief.md', self.tool('check-tree.sh', tree, '--repo-root', project, status=1))
        subprocess.run(['git', 'init', '-q', project], check=True)
        self.assertIn('brief.md', self.tool('check-tree.sh', tree, status=1))
        shutil.copyfile(self.brief, project / 'brief.md')
        self.tool('check-tree.sh', tree)

    def test_packet_uses_the_project_glossary(self):
        project = self.root / 'project'
        folder = project / 'docs'
        folder.mkdir(parents=True)
        tree = folder / 'tree.md'
        tree.write_text(self.record.replace('- brief.md', '- GLOSSARY.md'))
        spec = folder / 'spec.md'
        spec.write_text('# Export\n')
        (self.root / 'GLOSSARY.md').write_text('## Batch\nParent definition.\n')
        self.assertIn('Parent definition.', self.tool('make-packet.sh', spec, '--tree', tree))
        subprocess.run(['git', 'init', '-q', project], check=True)
        self.assertNotIn('Parent definition.', self.tool('make-packet.sh', spec, '--tree', tree))
        (project / 'GLOSSARY.md').write_text('## Batch\nProject definition.\n')
        self.assertIn('Project definition.', self.tool('make-packet.sh', spec, '--tree', tree))

    def test_summary_is_not_an_answer(self):
        for claim, section in [(LIMIT, 'Goal and done-means'), (GOAL, 'Goal and done-means'),
                               (EXCLUSION, 'Out of scope')]:
            with self.subTest(claim=claim):
                self.brief.write_text(BRIEF)
                out = self.import_choices((claim, section), status=1)
                self.assertIn('Q1', out)
                self.assertIn('source', out)
                self.brief.write_text(BRIEF + f'1. **Agreed?** Answered: {claim}\n')
                self.import_choices((claim, 'R1.1'))

    def test_mixed_support_and_invented_answer(self):
        self.brief.write_text(BRIEF + f'1. **Goal?** Answered: {GOAL}\n'
                              f'2. **Limit?** Recommended: {LIMIT} Answered: Undecided.\n')
        for claim, key in [(EXCLUSION, 'R1.1'), (LIMIT, 'R1.2'), (GOAL, 'R3.1'),
                           ('CSV', 'U99'), ('CS', 'U1')]:
            with self.subTest(claim=claim, key=key):
                out = self.import_choices((GOAL, 'R1.1'), (claim, key), status=1)
                failures = '\n'.join(line for line in out.splitlines() if line.startswith('FAIL'))
                self.assertIn('Q2', failures)
                self.assertNotIn('Q1', failures)
        self.import_choices((GOAL, 'R1.1'), ('CSV', 'U1'))

    def test_only_supported_choices_reach_the_spec(self):
        for supported in (False, True):
            with self.subTest(supported=supported):
                self.brief.write_text(BRIEF + (f'1. **Target?** Answered: {LIMIT}\n' if supported else ''))
                choices = [('Export as CSV.', 'U1')]
                if supported:
                    choices.append((LIMIT, 'R1.1'))
                self.import_choices(*choices)
                draft = self.root / 'spec.draft.md'
                draft.write_text("""# Report

## Requirements
FR-001  Export as CSV.
        ← Settled Q1

## Acceptance scenarios
FR-001  Given a report, when exporting, then a CSV appears.
""" + ('\n## Success criteria\nSC-001  Every workspace exports in 2 seconds.\n'
       '        ← Settled Q2\n' if supported else ''))
                if not supported:
                    invalid = self.root / 'unsupported.md'
                    invalid.write_text(draft.read_text() + '\n## Success criteria\n'
                                       'SC-001  Every workspace exports in 2 seconds.\n'
                                       '        ← Settled Q2\n')
                    self.assertIn('SC-001', self.tool('check-spec.sh', invalid,
                                                      '--tree', self.tree, status=1))
                self.tool('publish-spec.sh', self.root, '--fresh')
                published = (self.root / 'spec.md').read_text()
                self.assertEqual('2 seconds' in published, supported)
                self.assertEqual('R1.1' in (self.root / 'traceability.md').read_text(), supported)

    def test_owner_access_from_an_incomplete_brief(self):
        self.brief.write_text('# Brief: Export\n## User input\n- U1 — Export as CSV.\n'
                              '## Open questions\n- Who may export?\n')
        self.import_choices(('Export as CSV.', 'U1'))
        self.tree.write_text(self.tree.read_text().replace('## Frontier',
            '- **Q2 Access** → Only the owner may export. [P1]\n'
            '  *Why:* Other viewers must be denied. (r1)\n\n## Frontier'))
        self.tool('check-tree.sh', self.tree, '--repo-root', self.root)
        draft = self.root / 'spec.draft.md'
        denial = 'FR-002  Given a non-owner, when exporting, then access is denied.'
        body = f"""# Export

## Requirements
FR-001  Export as CSV.
        ← Settled Q1
FR-002  Only the owner may export.
        ← Settled Q2

## Acceptance scenarios
FR-001  Given an owner, when exporting, then a CSV appears.
{denial}
"""
        for missing in ('← Settled Q2', denial):
            draft.write_text(body.replace(missing, ''))
            out = self.tool('check-spec.sh', draft, '--tree', self.tree, status=1)
            self.assertIn('FR-002', out)
        draft.write_text(body)
        packet = self.tool('make-packet.sh', draft, '--tree', self.tree)
        self.assertIn('Only the owner may export.', packet)
        self.assertIn('non-owner', packet)
        self.tool('publish-spec.sh', self.root)
        self.tool('check-spec.sh', self.root / 'spec.md', '--tree', self.tree)
        trace = (self.root / 'traceability.md').read_text()
        self.assertRegex(trace, r'FR-002.*Q2 Access.*Only the owner may export')
        self.assertFalse((self.root / 'plan').exists())

    def test_publication_reopens_imported_evidence(self):
        answer = BRIEF + f'1. **Target?** Answered: {LIMIT}\n'
        self.brief.write_text(answer)
        self.import_choices((LIMIT, 'R1.1'))
        draft = self.root / 'spec.draft.md'
        body = f"""# Export
## Requirements
FR-001  {LIMIT}
        ← Settled Q1
## Acceptance scenarios
FR-001  Given any workspace, when exporting, then the report arrives within two seconds.
"""
        draft.write_text(body)
        self.tool('check-spec.sh', draft, '--tree', self.tree)
        self.brief.write_text(answer.replace('Answered:', 'Recommended:'))
        out = self.tool('publish-spec.sh', self.root, status=1)
        self.assertIn('Q1: source', out)
        self.assertIn('NOT PUBLISHED', out)
        self.assertEqual(draft.read_text(), body)
        for name in ('spec.md', 'traceability.md'):
            self.assertFalse((self.root / name).exists())
        self.brief.write_text(answer)
        self.tool('publish-spec.sh', self.root)
        saved = [self.root / name for name in ('spec.md', 'traceability.md')]
        before = [file.read_bytes() for file in saved]
        self.brief.unlink()
        stage = self.root / '.work' / 'edit'
        stage.mkdir(parents=True)
        (stage / 'brief.md').write_text(answer)
        (stage / 'tree.md').write_bytes(self.tree.read_bytes())
        (stage / draft.name).write_text(body)
        out = self.tool('publish-spec.sh', stage, '--amend', saved[0], status=1)
        self.assertIn('brief.md', out)
        draft.write_text(body)
        for flags in ((), ('--fresh',)):
            self.assertIn('brief.md', self.tool('publish-spec.sh', self.root, *flags, status=1))
            self.assertEqual([file.read_bytes() for file in saved], before)
            self.assertEqual(draft.read_text(), body)

    def test_provisional_scope_and_resume(self):
        self.brief.write_text('# Brief: Migration\n## User input\n'
                              '- U1 — Preserve imported identifiers.\n- U2 — Publish a help page.\n')
        self.import_choices(('Preserve imported identifiers.', 'U1'), ('Publish a help page.', 'U2'))
        base = self.tree.read_text()
        vendor = 'Read the vendor migration contract for an explicit ID guarantee. Without it, hold import.'
        help_check = 'Ask the publisher for the licensed wording. Without it, hold publication.'
        def record(issues):
            lines = ''.join(f'- **{q} Evidence** — Critical: {scope} · Check: {check} (r0)\n'
                            for q, scope, _, check in issues)
            self.tree.write_text(base.replace('## Protocol', '## Protocol\nStatus: Provisional')
                                 .replace('## Strategy', lines + '\n## Strategy'))
        def draft(issues):
            markers = ''.join(f'- [NEEDS CLARIFICATION: {q} — Critical: {why} · Affects: {ids} · Check: {check}]\n'
                              for q, why, ids, check in issues)
            return """# Migration

**Provisional** — evidence pending.

## Requirements
FR-001  Preserve imported identifiers.
        ← Settled Q1
FR-002  Publish a help page.
        ← Settled Q2

## Acceptance scenarios
FR-001  Given an import, when records migrate, then their identifiers match.
FR-002  Given a reader, when opening help, then the page is available.

## Open questions
""" + markers
        issues = [('Q7', 'Import needs stable IDs', 'FR-001', vendor),
                  ('Q8', 'Help needs licensed text', 'FR-002', help_check)]
        path = self.root / 'spec.draft.md'
        record(issues)
        self.tool('check-tree.sh', self.tree, '--repo-root', self.root)
        original = self.tree.read_text()
        self.tree.write_text(original.replace(' · Check: ' + vendor, ''))
        self.assertIn('Q7', self.tool('check-tree.sh', self.tree, status=1))
        self.tree.write_text(original)
        for old, new in [('**Provisional**', 'Ready'), (' · Affects: FR-001', ''),
                         ('Affects: FR-001', 'Affects: FR-999'), (vendor, 'A trial passed.'),
                         ('Critical: Import', 'Import'), (' · Check: ' + vendor, ''),
                         ('Publish a help page.', 'Publish a help page subject to Q7.')]:
            with self.subTest(mutation=new):
                path.write_text(draft(issues).replace(old, new))
                self.assertIn('Q7', self.tool('check-spec.sh', path, '--tree', self.tree, status=1))
        path.write_text(draft(issues))
        scoped = original.replace(' · Check: ' + vendor, ' · Affects: FR-001 · Check: ' + vendor)
        for scope in ('FR-002', 'FR-001, FR-002', 'none', 'FR-XYZ'):
            with self.subTest(scope=scope):
                self.tree.write_text(scoped.replace('Affects: FR-001', 'Affects: ' + scope))
                out = self.tool('check-spec.sh', path, '--tree', self.tree, status=1)
                self.assertIn('Q7', out)
                self.assertIn('Affects', out)
                if scope == 'FR-XYZ':
                    self.assertIn('Affects', self.tool('check-tree.sh', self.tree, status=1))
        self.tree.write_text(scoped)
        self.tool('publish-spec.sh', self.root)
        self.assertIn(vendor, (self.root / 'spec.md').read_text())
        record(issues[1:])
        archived = next(line for line in scoped.splitlines() if line.startswith('- **Q7 '))
        resumed = self.tree.read_text().replace('## Frontier',
            '- **Q7 Guarantee** → The vendor guarantees stable IDs for this migration.\n'
            '  *Why:* Confirmed in vendor migration terms, section 4. (r1)\n\n## Frontier')
        resumed = resumed.partition('## History\n')[0].replace('## Frontier',
            f'## History\n{archived}\n\n## Frontier')
        for separator in (' ', '\t'):
            self.tree.write_text(resumed.replace('## Frontier (askable now)',
                f'##{separator}Frontier\n{archived}'))
            self.assertIn('question id reused', self.tool('check-tree.sh', self.tree, status=1))
        self.tree.write_text(resumed)
        path.write_text(draft(issues[1:]))
        self.tool('check-tree.sh', self.tree, '--repo-root', self.root)
        self.tool('publish-spec.sh', self.root)
        saved = self.root / 'spec.md'
        self.tool('check-spec.sh', saved, '--tree', self.tree)
        self.assertNotIn('Q7 — Critical', saved.read_text())
        self.assertIn('Q8 — Critical', saved.read_text())
        self.assertIn(help_check, saved.read_text())

    def test_older_answer_and_unattributed_exclusion(self):
        named = BRIEF.replace('## Goal', '## Summary\nSam wants to export reports.\n\n## Goal')
        for brief, speaker in ((BRIEF, 'User'), (named, 'Sam')):
            self.brief.write_text(brief + f'1. **Goal?** Recommended: {LIMIT} {speaker} chose “{GOAL}”\n')
            self.import_choices((GOAL, 'R1.1'))
            self.import_choices((LIMIT, 'R1.1'), status=1)
        for context in ('Match what the pilot team', 'Use the demo. The pilot team', 'Use the demo. Vendor'):
            self.brief.write_text(named + f'1. **Target?** Recommended: {context} chose “{LIMIT}”\n')
            self.assertIn('Q1: source', self.import_choices((LIMIT, 'R1.1'), status=1))
        self.brief.write_text(f'# Export\n## Out of scope\n- {EXCLUSION}\n')
        self.import_choices((EXCLUSION, 'Out of scope'), status=1)

    def test_wrapped_answer_stays_with_its_question(self):
        self.brief.write_text(BRIEF + f'1. **Target?**\n   Recommended: {GOAL}\n'
                              '   Answered: Export the full report within two seconds\n'
                              '   for every workspace.\n'
                              f'2. **Guests?** Answered: {EXCLUSION}\n')
        self.import_choices((LIMIT, 'R1.1'), (EXCLUSION, 'R1.2'))
        self.brief.write_text(self.brief.read_text().replace('\n   for every', '\nfor every'))
        self.import_choices((LIMIT, 'R1.1'), (EXCLUSION, 'R1.2'))
        self.import_choices((GOAL, 'R1.1'), status=1)
        self.import_choices((EXCLUSION, 'R1.1'), status=1)
        for reply in ('', ' Undecided.'):
            self.brief.write_text(BRIEF + f'1. **Target?** Answered:{reply}\n'
                                  f'   Recommended: {LIMIT}\n')
            self.import_choices((LIMIT, 'R1.1'), status=1)
        self.brief.write_text(BRIEF + f'###\tRound 2\n1. **Target?** Answered: {LIMIT}\n')
        self.import_choices((LIMIT, 'R1.1'), status=1)
        self.import_choices((LIMIT, 'R2.1'))

    def test_recommendations_and_quoted_field_names_are_not_replies(self):
        for fields in (f'Answered: No.\tRecommended: {LIMIT}',
                       f'Answered: No.\n   **Recommended:** {LIMIT}',
                       f'Answered: No.\n   ***Recommended:*** {LIMIT}',
                       f'Answered: No.\n**Recommended**: {LIMIT}',
                       f'Recommended: Use the template “Answered: {LIMIT}”',
                       f"Recommended: Use the template 'Example Answered: {LIMIT}'",
                       f'Recommended: Use the template ‘Example Answered: {LIMIT}’',
                       f'Recommended: Use the template «Example Answered: {LIMIT}»',
                       f'Recommended: Use the template "Example Answered: {LIMIT}"'):
            with self.subTest(fields=fields):
                self.brief.write_text(BRIEF + f'1. **Target?** {fields}\n')
                self.assertIn('Q1: source', self.import_choices((LIMIT, 'R1.1'), status=1))
                if fields.startswith('Answered:'):
                    self.import_choices(('No.', 'R1.1'))
        self.brief.write_text(BRIEF + f'1. **Goal?** Recommended: “Answered: {LIMIT}” '
                              f'**Answered:** {GOAL}\n')
        self.import_choices((GOAL, 'R1.1'))
        self.import_choices((LIMIT, 'R1.1'), status=1)

    def test_soft_wrap_ends_at_a_new_block(self):
        for block in ('\n', '> ', '~~~\n', '| ', '#### ', '2) ', '  * '):
            with self.subTest(block=block):
                self.brief.write_text(BRIEF + f'1. **Target?** Answered: No.\n{block}{LIMIT}\n')
                self.import_choices((LIMIT, 'R1.1'), status=1)

    def test_wrapped_input_stays_with_its_excerpt(self):
        brief = BRIEF.replace('- U1 — Export as CSV.', '- U1 — Export the full report within\n'
                              '  two seconds for every workspace.\n'
                              f'  - {EXCLUSION}\n- U2 — {GOAL}')
        self.brief.write_text(brief)
        self.import_choices((LIMIT, 'U1'), (GOAL, 'U2'))
        self.brief.write_text(brief.replace('\n  two seconds', '\ntwo seconds'))
        self.import_choices((LIMIT, 'U1'), (GOAL, 'U2'))
        for other in (GOAL, EXCLUSION):
            self.import_choices((other, 'U1'), status=1)
        self.brief.write_text(brief.replace('  - ', '  Recommended: '))
        self.import_choices((EXCLUSION, 'U1'), status=1)
        self.brief.write_text(brief.replace('- U2 —', '- U1 —'))
        self.import_choices((LIMIT, 'U1'), status=1)

    def test_policy_exclusion_and_brief_summary(self):
        policy = f'# Export policy\n## Decision\n{GOAL}\n## Out of scope\n- {EXCLUSION}\n'
        self.brief.write_text(policy)
        self.import_choices((EXCLUSION, 'Out of scope'))
        self.import_choices((GOAL, 'Out of scope'), status=1)
        self.brief.write_text(policy.replace('# Export policy', '# Brief: Export'))
        self.import_choices((EXCLUSION, 'Out of scope'), status=1)

    def test_external_decision_and_missing_text(self):
        self.brief.write_text(f'# Export policy\n## Decision\n{GOAL}\n## Proposal\n{LIMIT}\n')
        self.import_choices((GOAL, 'Decision'))
        self.import_choices((GOAL, 'Invented'), status=1)
        self.import_choices((LIMIT, 'Decision'), status=1)
        self.brief.write_text('# Brief: Export\n## User input\n- U1 — Download a report.\n')
        self.assertIn("document's wording", self.import_choices((LIMIT, 'U1'), status=1))


if __name__ == '__main__':
    unittest.main()
