# ABOUTME: Prepares traceability and publishes the checked spec last so failed amendments can be resumed.

from pathlib import Path
import shutil
import subprocess
import sys

from .output import check_output, handle_interrupts, staged_outputs


def publish(draft, tree, spec):
    saved_tree = spec.with_name('tree.md')
    trace = spec.with_name('traceability.md')
    if spec in (trace, saved_tree, draft):
        raise OSError('expected distinct design artifacts')
    for path in (draft, tree, spec, saved_tree, trace):
        check_output(path)

    script = Path(__file__).resolve().parents[1] / 'make-traceability.sh'
    with staged_outputs(spec.parent) as (work, staged):
        staged_trace = work / trace.name
        result = subprocess.run(['bash', script, draft, '--tree', tree, '--out', staged_trace,
                                 '--publish-as', spec], stdout=subprocess.PIPE, text=True)
        if result.returncode:
            print(result.stdout, end='')
            raise OSError('traceability could not be generated')
        staged.append((staged_trace, trace))
        if tree != saved_tree:
            shutil.copy2(tree, work / saved_tree.name)
            staged.append((work / saved_tree.name, saved_tree))
        staged.append((draft, spec))

    return result.stdout.replace(str(staged_trace), str(trace), 1)


if __name__ == '__main__':
    handle_interrupts()
    draft, tree, spec = map(Path, sys.argv[1:])
    try:
        report = publish(draft, tree, spec)
    except (OSError, KeyboardInterrupt) as error:
        print(f'NOT PUBLISHED — {error or "interrupted"}', file=sys.stderr)
        sys.exit(2)
    print(f'PUBLISHED  {spec}')
    print(report, end='')
