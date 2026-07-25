# macOS Development Junk File Scanner

A Python utility to scan your macOS system for unused development files, caches, and artifacts that are taking up disk space.

## Features

- Scans for large or old `node_modules` directories
- Finds Python virtual environments (venv, virtualenv)
- Checks common cache directories (Docker, npm, pip, Homebrew, etc.)
- Finds common project build artifacts and tool caches
- Removes safe cleanup candidates with explicit confirmation
- Reports Docker disk usage
- Exports results to JSON for further analysis

## Requirements

- Python 3.6+
- macOS (tested on macOS)

## Agent Skills

This repo includes a `selective-junk-cleanup` skill for both Codex and Claude Code. The skill wraps the scanner's dry-run cleanup output, saves candidates to `.junk_cleanup_candidates.json`, and lets the agent delete only the candidate numbers you explicitly approve.

Install both skill variants:

```bash
python install_skills.py
```

By default, the installer copies:

- `skills/selective-junk-cleanup` to `$CODEX_HOME/skills/selective-junk-cleanup` or `~/.codex/skills/selective-junk-cleanup`
- `claude-skills/selective-junk-cleanup` to `$CLAUDE_HOME/skills/selective-junk-cleanup` or `~/.claude/skills/selective-junk-cleanup`

Useful options:

```bash
# Preview install destinations
python install_skills.py --dry-run

# Install only one agent variant
python install_skills.py --codex-only
python install_skills.py --claude-only

# Use custom skill directories
python install_skills.py --codex-skills-dir /path/to/codex/skills --claude-skills-dir /path/to/claude/skills
```

## Usage

Basic scan with default settings (files > 10MB or older than 30 days):

```bash
python junk_file_scanner.py
```

### Options

```bash
# Set minimum file size threshold (in MB)
python junk_file_scanner.py --min-size 50

# Set age threshold (in days)
python junk_file_scanner.py --days-old 60

# Export results to JSON
python junk_file_scanner.py --export

# Show what would be removed without deleting anything
python junk_file_scanner.py --delete --dry-run

# Remove safe cleanup candidates after typing a confirmation prompt
python junk_file_scanner.py --delete

# Remove safe cleanup candidates without the interactive prompt
python junk_file_scanner.py --delete --yes

# Scan a custom directory
python junk_file_scanner.py --home /path/to/directory

# Combine options
python junk_file_scanner.py --min-size 100 --days-old 90 --delete --export
```

## What It Scans

- **node_modules**: JavaScript/Node.js dependencies
- **Python venvs**: Virtual environments in common project locations
- **Docker**: Container images and build cache
- **npm/Node.js**: npm cache, node-gyp, nvm cache
- **Python**: pip cache, pypoetry cache, __pycache__ directories
- **Go**: Module cache, build cache
- **Rust**: Cargo registry and git caches
- **.NET**: NuGet packages, telemetry
- **Homebrew**: Package cache
- **IDE caches**: VS Code cache and cached data
- **Xcode**: DerivedData
- **Project artifacts**: `dist`, `build`, `coverage`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.turbo`, `.vite`, and `.cache`

## Output

The scanner provides a formatted report showing:
- Category of junk files
- Size of each item
- Age in days
- Whether the item is safe to remove automatically or should be reviewed
- Full path to the item
- Total potential cleanup size

## Safety

By default this tool only scans and reports. It deletes files only when `--delete` is provided.

Deletion is intentionally conservative:

- The interactive cleanup prompt requires typing `delete` unless `--yes` is provided.
- `--dry-run` lists cleanup candidates without deleting them.
- Broad roots like your home directory, `~/Library`, `~/Library/Caches`, `~/.cache`, and `~/.Trash` are not removed automatically.
- Docker cleanup is reported as usage information; use Docker's own prune command for removal.

Always review results carefully before using `--delete --yes`.

## Cleanup Tips

After reviewing the scan results, you can clean up using these commands:

```bash
# Docker cleanup
docker system prune -a

# npm cache cleanup
npm cache clean --force

# Homebrew cleanup
brew cleanup

# pip cache cleanup
pip cache purge
```

## License

MIT
