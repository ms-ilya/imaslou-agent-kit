#!/usr/bin/env python3
"""Offline iOS localization inventory, review packets and selected write-back."""

import argparse
import re
import sqlite3
import sys
from pathlib import Path

from inventory import Inventory, encode, require
from workflow import (DEPTH, apply, export_reviews, fresh, import_reviews, memory, packet,
                      record, report, run_info, scan, workspace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("scan", "packet", "record", "report", "export", "import", "apply"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("project", type=Path)
        cmd.add_argument("--task", help="Unique lead ID shared across this task's commands")
        if name in ("report", "apply"):
            completion = cmd.add_mutually_exclusive_group()
            completion.add_argument("--progress", action="store_true", help="Keep the task open for further checks")
            if name == "report":
                completion.add_argument("--handoff", action="store_true", help="Release an unfinished task, retaining its state")
        if name == "scan":
            cmd.add_argument("--inline", action="store_true", help="Return preview data on stdout without files")
            cmd.add_argument("--source")
            cmd.add_argument("--target", action="append", default=[])
            cmd.add_argument("--key", action="append", default=[])
            cmd.add_argument("--resource", action="append", default=[], help="Owned file or directory under PROJECT")
            cmd.add_argument("--preview", action="store_true", help="Inspect scope without replacing open packets")
            cmd.add_argument("--mode", choices=("audit", "translate", "localize-all", "ux-review", "validate"),
                             default="audit")
            cmd.add_argument("--depth", choices=DEPTH, default="standard")
            cmd.add_argument("--batch-size", type=int, default=24)
            cmd.add_argument("--pseudo", action="store_true")
            cmd.add_argument("--recheck", action="store_true", help="Reopen the selected keys for review")
        if name == "packet":
            cmd.add_argument("--batch", type=int)
            review = cmd.add_mutually_exclusive_group()
            review.add_argument("--blind", action="store_true", help="Neutral review input for shipped text")
            review.add_argument("--candidates", type=Path, help="Neutral review input for the selected drafts")
        if name in ("record", "apply", "import"):
            cmd.add_argument("input", type=Path)
        if name == "import":
            cmd.add_argument("--accept", help="Import only ready matches from this comparison digest")
        if name == "apply":
            operation = cmd.add_mutually_exclusive_group(required=True)
            operation.add_argument("--confirm", action="store_true")
            operation.add_argument("--preview", action="store_true")
            cmd.add_argument("--expect", help="Require the selection digest of a previous preview")
    args = vars(parser.parse_args())
    try:
        root = args.pop("project").resolve(strict=True)
    except RuntimeError as exc:  # pathlib reports symlink cycles this way on Python 3.9.
        raise ValueError(f"Cannot resolve project: {exc}") from exc
    require(root.is_dir(), "Project must be a directory")
    action = args.pop("action")
    preview = args.pop("preview", False)
    task = args.pop("task")
    require(task is None or re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", task), "Invalid task ID")
    inline = args.pop("inline", False)
    final = not args.pop("progress", False)
    require(not inline or preview, "--inline requires --preview")
    for field in ("input", "candidates"):
        if args.get(field) == Path("-"):
            args[field] = sys.stdin.buffer.read()
    with memory() if inline else workspace(root, preview=action == "scan" and preview, task=task) as db:
        if action == "scan":
            require(not args["recheck"] or (args["key"] and args["mode"] != "validate" and not preview),
                    "Recheck requires explicit keys and a linguistic mode")
            scan(db, Inventory(root, args, preview=preview))
            prefix = "validate-" if args["mode"] == "validate" else "preview-"
            result = report(db, root, prefix=prefix if preview else "", inline=inline,
                            final=not preview and args["mode"] == "validate")
            if preview:
                result["resources"] = run_info(db)["resources"]
        elif action == "record":
            result = record(db, root, args["input"])
        elif action == "packet":
            result = packet(db, root, args["batch"], args["blind"], args["candidates"])
        elif action == "report":
            fresh(db, root)
            result = report(db, root, final=final, handoff=args["handoff"])
        elif action == "export":
            result = export_reviews(db, root)
        elif action == "import":
            result = import_reviews(db, root, args["input"], args["accept"])
        else:
            result = apply(db, root, args["input"], preview=preview, expect=args["expect"], final=final)
    print(encode(result))
    return int(bool(result.get("blockers")))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error, RecursionError) as error:
        print(f"mobile-localization: {error}", file=sys.stderr)
        sys.exit(2)
