#!/usr/bin/env python3
"""Offline iOS localization inventory, review packets and selected write-back."""

import argparse
import sqlite3
import sys
from pathlib import Path

from inventory import Inventory, encode, require
from workflow import DEPTH, apply, fresh, packet, record, report, scan, workspace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("scan", "packet", "record", "report", "apply"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("project", type=Path)
        if name == "scan":
            cmd.add_argument("--source")
            cmd.add_argument("--target", action="append", default=[])
            cmd.add_argument("--key", action="append", default=[])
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
        if name in ("record", "apply"):
            cmd.add_argument("input", type=Path)
        if name == "apply":
            cmd.add_argument("--confirm", action="store_true", required=True)
    args = vars(parser.parse_args())
    root = args.pop("project").resolve(strict=True)
    require(root.is_dir(), "Project must be a directory")
    action = args.pop("action")
    with workspace(root) as db:
        if action == "scan":
            require(not args["recheck"] or (args["key"] and args["mode"] != "validate"),
                    "Recheck requires explicit keys and a linguistic mode")
            scan(db, Inventory(root, args))
            result = report(db, root)
        elif action == "record":
            result = record(db, args["input"])
        elif action == "packet":
            result = packet(db, args["batch"], args["blind"], args["candidates"])
        elif action == "report":
            fresh(db, root)
            result = report(db, root)
        else:
            result = apply(db, root, args["input"])
    print(encode(result))
    return int(bool(result.get("blockers")))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error, RecursionError) as error:
        print(f"mobile-localization: {error}", file=sys.stderr)
        sys.exit(2)
