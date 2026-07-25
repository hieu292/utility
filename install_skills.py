#!/usr/bin/env python3
"""Install the bundled cleanup skill for Codex and Claude Code."""

import argparse
import os
import shutil
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent
CODEX_SKILL_SOURCE = REPO_ROOT / "skills" / "selective-junk-cleanup"
CLAUDE_SKILL_SOURCE = REPO_ROOT / "claude-skills" / "selective-junk-cleanup"


def default_codex_home():
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()


def default_claude_home():
    return Path(os.environ.get("CLAUDE_HOME", Path.home() / ".claude")).expanduser()


def copy_skill(source, destination_root, dry_run=False):
    if not source.exists():
        raise SystemExit(f"Skill source not found: {source}")

    destination = destination_root / source.name
    if dry_run:
        print(f"Would install {source} -> {destination}")
        return destination

    destination_root.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
    print(f"Installed {source.name} -> {destination}")
    return destination


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--codex-skills-dir",
        type=Path,
        default=default_codex_home() / "skills",
        help="Codex skills directory (default: $CODEX_HOME/skills or ~/.codex/skills)",
    )
    parser.add_argument(
        "--claude-skills-dir",
        type=Path,
        default=default_claude_home() / "skills",
        help="Claude Code skills directory (default: $CLAUDE_HOME/skills or ~/.claude/skills)",
    )
    parser.add_argument(
        "--codex-only",
        action="store_true",
        help="Install only the Codex skill",
    )
    parser.add_argument(
        "--claude-only",
        action="store_true",
        help="Install only the Claude Code skill",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print install destinations without copying files",
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.codex_only and args.claude_only:
        parser.error("--codex-only and --claude-only cannot be used together")

    if not args.claude_only:
        copy_skill(
            CODEX_SKILL_SOURCE,
            args.codex_skills_dir.expanduser(),
            dry_run=args.dry_run,
        )

    if not args.codex_only:
        copy_skill(
            CLAUDE_SKILL_SOURCE,
            args.claude_skills_dir.expanduser(),
            dry_run=args.dry_run,
        )


if __name__ == "__main__":
    main()
