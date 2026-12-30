"""Private workspace accounting and ownership for generated reports."""

import hashlib
import os
import stat
import tempfile
from pathlib import Path

from inventory import digest, encode, require


def identity(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"Unsafe report path: {path}")
    return f"{info.st_dev}:{info.st_ino}"


def checksum(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


class Artifacts:
    """Track only published files. The caller holds the project's exclusive lock."""

    def __init__(self, db, folder):
        self.db = db
        self.folder = folder
        self.files = {}
        for name, owner, inode, sha, size in db.execute("SELECT * FROM artifacts"):
            path = folder / name
            if (path.parent == folder and path.is_file() and identity(path) == inode
                    and path.stat().st_size == size and checksum(path) == sha):
                self.files[name] = (owner, inode, sha, size)
        self.created, self.removed, self.database = db.execute("SELECT * FROM storage").fetchone()
        self.staged = {}

    def prefix(self, prefix, task):
        # A legacy, edited or foreign report must survive even a fresh scan.
        for candidate in (prefix, prefix + "localization-"):
            for suffix in ("results.jsonl", "report.json", "report.md"):
                name = candidate + suffix
                if name in self.files:
                    if prefix and self.files[name][0] != task:
                        break
                elif (self.folder / name).exists():
                    break
            else:
                return candidate
        raise ValueError(f"Report slots occupied in {self.folder}. Use an inline preview.")

    def stage(self, name):
        path = self.folder / name
        require(not path.exists() or name in self.files, f"Unowned report: {path}")
        stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.folder, delete=False)
        path = Path(stream.name)
        self.staged[name] = (path, identity(path))
        return stream

    def close(self):
        for path, inode in self.staged.values():
            if path.exists() and identity(path) == inode:
                path.unlink()

    def verify(self, name):
        path = self.folder / name
        _, inode, sha, _ = self.files[name]
        require(identity(path) == inode and checksum(path) == sha, f"Report changed: {path}")

    def publish(self, name, owner):
        temp, inode = self.staged[name]
        require(identity(temp) == inode, f"Staged file changed: {temp}")
        path = self.folder / name
        size, sha = temp.stat().st_size, checksum(temp)
        previous = self.files.get(name)
        if previous:
            self.verify(name)
            if previous[2] == sha and previous[0] == owner:
                return
            self.removed += previous[3]
            os.replace(temp, path)
        else:
            # Exclusive creation protects a file added after staging.
            os.link(temp, path)
            temp.unlink()
        self.created += size
        self.files[name] = (owner, identity(path), sha, size)
        # A later publication can fail. The next run must still recognize
        # each file that already reached its final path.
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO artifacts VALUES (?,?,?,?,?)", (name, *self.files[name]))
            self.totals()
            self.save()

    def disposable(self, task):
        if not task:
            return []
        names = [prefix + suffix for prefix in ("preview-", "preview-localization-")
                 for suffix in ("results.jsonl", "report.json", "report.md")]
        return [name for name in names if name in self.files and self.files[name][0] == task]

    def finish(self, names):
        for name in names:
            self.verify(name)
            (self.folder / name).unlink()
            self.removed += self.files.pop(name)[3]
            with self.db:
                self.db.execute("DELETE FROM artifacts WHERE name=?", (name,))
                self.save()

    def totals(self):
        pages, = self.db.execute("PRAGMA page_count").fetchone()
        size, = self.db.execute("PRAGMA page_size").fetchone()
        database = pages * size
        self.created += max(0, database - self.database)
        self.removed += max(0, self.database - database)
        self.database = database
        return dict(created_bytes=self.created, removed_bytes=self.removed,
                    remaining_bytes=database + (self.folder / "owner").stat().st_size
                    + sum(entry[3] for entry in self.files.values()))

    def save(self):
        self.db.execute("UPDATE storage SET created=?, removed=?, database_bytes=?",
                        (self.created, self.removed, self.database))

    def summarize(self, prefix, task, summary, markdown):
        # Include both summaries in their own totals. Reuse an identical report
        # without charging another replacement just for updating the counters.
        names = (prefix + "report.json", prefix + "report.md")
        disposable = self.disposable(task) if summary["finished"] else []
        totals = self.totals()
        cleanup = sum(self.files[name][3] for name in disposable)
        totals["removed_bytes"] += cleanup
        totals["remaining_bytes"] -= cleanup
        summary["storage"] = totals

        def render():
            return (encode(summary) + "\n", markdown(summary, prefix))

        content = render()
        if not disposable and all(name in self.files and self.files[name][0] == task
               and self.files[name][2] == digest(text.encode()) for name, text in zip(names, content)):
            with self.db:
                self.save()
            return totals
        removed = sum(self.files[name][3] for name in names if name in self.files)
        for _ in range(10):
            created = sum(len(text.encode()) for text in content)
            summary["storage"] = dict(created_bytes=totals["created_bytes"] + created,
                                      removed_bytes=totals["removed_bytes"] + removed,
                                      remaining_bytes=totals["remaining_bytes"] + created - removed)
            content = render()
            if sum(len(text.encode()) for text in content) == created:
                break
        else:
            raise ValueError("Unstable report sizes")
        for name, text in zip(names, content):
            with self.stage(name) as stream:
                stream.write(text)
        for name in names:
            self.publish(name, task)
        self.finish(disposable)
        return summary["storage"]
