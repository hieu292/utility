# macOS Development Junk File Scanner

A Python utility to scan your macOS system for unused development files, caches, and artifacts that are taking up disk space.

## Features

- Scans for large or old `node_modules` directories
- Finds Python virtual environments (venv, virtualenv)
- Checks common cache directories (Docker, npm, pip, Homebrew, etc.)
- Reports Docker disk usage
- Exports results to JSON for further analysis

## Requirements

- Python 3.6+
- macOS (tested on macOS)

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

# Scan a custom directory
python junk_file_scanner.py --home /path/to/directory

# Combine options
python junk_file_scanner.py --min-size 100 --days-old 90 --export
```

## What It Scans

- **node_modules**: JavaScript/Node.js dependencies
- **Python venvs**: Virtual environments in common project locations
- **Docker**: Container images and build cache
- **npm/Node.js**: npm cache, node-gyp, nvm cache
- **Python**: pip cache, pypoetry cache, __pycache__ directories
- **Go**: Module cache, build cache
- **.NET**: NuGet packages, telemetry
- **Homebrew**: Package cache
- **IDE caches**: VS Code cache and cached data
- **System**: General caches and logs

## Output

The scanner provides a formatted report showing:
- Category of junk files
- Size of each item
- Age in days
- Full path to the item
- Total potential cleanup size

## Safety

This tool only scans and reports - it does not delete anything. Always review the results carefully before manually removing any files or directories.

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
