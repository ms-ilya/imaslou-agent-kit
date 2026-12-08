# ABOUTME: Checks design output paths and installs related files together with rollback on failure.

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile


def check_output(path):
    """Check all project-local parents and the destination, including dangling links."""
    # Keep '..' until every prefix has been checked. The OS follows a symlink
    # before walking up from it, while abspath would erase both components.
    output = Path.cwd() / path
    for component in reversed((output, *output.parents)):
        if not component.is_symlink():
            continue
        # The macOS aliases /tmp and /var can appear in absolute workspace paths.
        if (sys.platform == 'darwin' and component in (Path('/tmp'), Path('/var')) and
                component.resolve() == Path('/private') / component.name):
            continue
        print(f'FAIL  design output crosses a symlink: {component}', file=sys.stderr)
        sys.exit(2)
    if output.exists() and (not output.is_file() or output.stat().st_nlink != 1):
        print(f'FAIL  expected a regular, unlinked design file: {output}', file=sys.stderr)
        sys.exit(2)


def handle_interrupts():
    """Give the CLI a chance to roll back on termination as it does on Ctrl-C."""
    def interrupted(signum, frame):
        raise InterruptedError(f'interrupted by signal {signum}')

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)


@contextmanager
def staged_outputs(parent):
    """Install files in order, restoring old destinations and any external draft on failure."""
    work = Path(tempfile.mkdtemp(dir=parent, prefix='.design-'))
    staged = []
    keep = False
    try:
        yield work, staged
        originals = work / 'originals'
        originals.mkdir()
        for source, dest in staged:
            if not source.is_file() or source.is_symlink():
                raise OSError(f'missing or invalid staged file: {source}')
            if dest.exists():
                shutil.copy2(dest, originals / dest.name)

        try:
            for source, dest in staged:
                os.replace(source, dest)
        except BaseException:
            errors = []
            for source, dest in reversed(staged):
                try:
                    # The signal can land on either side of the rename. Its
                    # source is gone exactly when the replacement took effect.
                    if source.exists():
                        continue
                    backup = originals / dest.name
                    if source.parent != work or not backup.exists():
                        os.replace(dest, source)
                    if backup.exists():
                        os.replace(backup, dest)
                except (OSError, KeyboardInterrupt) as error:
                    errors.append(f'{dest}: {error or "interrupted"}')
            if errors:
                keep = True
                raise OSError(f'rollback incomplete, recovery files in {work}: ' + ', '.join(errors))
            raise
    finally:
        if not keep:
            # Cleanup cannot undo a completed install or change its verdict.
            try:
                shutil.rmtree(work)
            except (OSError, KeyboardInterrupt) as error:
                print(f'WARNING  could not clean up {work}: {error or "interrupted"}', file=sys.stderr)
