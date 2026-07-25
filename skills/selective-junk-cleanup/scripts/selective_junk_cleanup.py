#!/usr/bin/env python3
"""Run junk_file_scanner.py, list removable candidates, and delete selections."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path


CANDIDATE_RE = re.compile(
    r"^\s*(?P<size>.+?)\s+\|\s+(?P<category>.+?)\s+\|\s+(?P<path>.+?)\s*$"
)


def resolve_scanner(scanner):
    path = Path(scanner).expanduser()
    if path.exists():
        return path.resolve()

    cwd_candidate = Path.cwd() / scanner
    if cwd_candidate.exists():
        return cwd_candidate.resolve()

    raise SystemExit(f"Scanner not found: {scanner}")


def run_scanner(args):
    scanner = resolve_scanner(args.scanner)
    command = [
        sys.executable,
        str(scanner),
        "--min-size",
        str(args.min_size),
        "--days-old",
        str(args.days_old),
        "--delete",
        "--dry-run",
    ]

    if args.home:
        command.extend(["--home", args.home])

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=args.timeout,
        check=False,
    )

    if result.returncode != 0:
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        raise SystemExit(result.returncode)

    candidates = parse_candidates(result.stdout)
    state = {
        "created_at": datetime.now().isoformat(),
        "scanner": str(scanner),
        "command": command,
        "candidates": candidates,
    }

    state_path = Path(args.state).expanduser().resolve()
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    print_candidate_list(candidates, state_path)


def parse_candidates(output):
    candidates = []
    in_candidates = False

    for line in output.splitlines():
        stripped = line.strip()
        if stripped == "Cleanup candidates:":
            in_candidates = True
            continue

        if in_candidates and stripped.startswith("Total removable:"):
            break

        if not in_candidates or not stripped:
            continue

        match = CANDIDATE_RE.match(line)
        if not match:
            continue

        candidate = match.groupdict()
        candidate["category"] = candidate["category"].strip()
        candidate["path"] = candidate["path"].strip()
        candidate["index"] = len(candidates) + 1
        candidates.append(candidate)

    return candidates


def print_candidate_list(candidates, state_path):
    if not candidates:
        print("No removable junk candidates found.")
        print(f"State file: {state_path}")
        return

    print("Removable junk candidates:")
    for candidate in candidates:
        print(
            f"{candidate['index']:>3}. [ ] {candidate['size']:>10} | "
            f"{candidate['category']} | {candidate['path']}"
        )

    print(f"\nState file: {state_path}")
    print("Ask the user which numbers to remove, then run delete with --approved.")


def parse_selection(selection, max_index):
    if not selection:
        raise SystemExit("Provide --select with numbers, ranges, or 'all'.")

    if selection.strip().lower() == "all":
        return set(range(1, max_index + 1))

    selected = set()
    for part in selection.split(","):
        part = part.strip()
        if not part:
            continue

        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start = int(start_s)
            end = int(end_s)
            if start > end:
                start, end = end, start
            selected.update(range(start, end + 1))
        else:
            selected.add(int(part))

    invalid = [value for value in selected if value < 1 or value > max_index]
    if invalid:
        raise SystemExit(f"Invalid selection index: {', '.join(map(str, sorted(invalid)))}")

    return selected


def safe_delete(path):
    target = Path(path).expanduser()
    try:
        resolved = target.resolve()
    except OSError:
        return False, "path could not be resolved"

    protected = {Path("/"), Path.home(), Path.home() / "Library", Path.home() / ".cache"}
    if resolved in protected:
        return False, "refusing to delete protected root"

    if not resolved.exists():
        return False, "path no longer exists"

    try:
        if resolved.is_dir():
            shutil.rmtree(resolved)
        else:
            resolved.unlink()
    except OSError as exc:
        return False, str(exc)

    return True, "removed"


def delete_selected(args):
    if not args.approved:
        raise SystemExit("Refusing to delete without --approved.")

    state_path = Path(args.state).expanduser().resolve()
    state = json.loads(state_path.read_text(encoding="utf-8"))
    candidates = state.get("candidates", [])
    selected = parse_selection(args.select, len(candidates))

    removed = []
    failed = []
    for candidate in candidates:
        if candidate["index"] not in selected:
            continue

        ok, message = safe_delete(candidate["path"])
        result = {
            "index": candidate["index"],
            "size": candidate["size"],
            "category": candidate["category"],
            "path": candidate["path"],
            "status": message,
        }
        if ok:
            removed.append(result)
        else:
            failed.append(result)

    for item in removed:
        print(f"Removed {item['index']}: {item['path']}")

    for item in failed:
        print(f"Failed {item['index']}: {item['path']} ({item['status']})")

    print(f"\nRemoved {len(removed)} item(s); {len(failed)} failed.")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="scan and list removable candidates")
    list_parser.add_argument("--scanner", default="junk_file_scanner.py")
    list_parser.add_argument("--home")
    list_parser.add_argument("--min-size", type=int, default=10)
    list_parser.add_argument("--days-old", type=int, default=30)
    list_parser.add_argument("--timeout", type=int, default=600)
    list_parser.add_argument("--state", default=".junk_cleanup_candidates.json")
    list_parser.set_defaults(func=run_scanner)

    delete_parser = subparsers.add_parser("delete", help="delete approved candidate indices")
    delete_parser.add_argument("--state", default=".junk_cleanup_candidates.json")
    delete_parser.add_argument("--select", required=True)
    delete_parser.add_argument("--approved", action="store_true")
    delete_parser.set_defaults(func=delete_selected)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
