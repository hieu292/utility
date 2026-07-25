#!/usr/bin/env python3
"""
macOS Development Junk File Scanner
Scans for unused files, caches, and development artifacts
"""

import os
import glob
import shutil
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
import json
from collections import defaultdict


class DevJunkScanner:
    def __init__(self, home_dir=None, min_size_mb=10, days_old=30):
        self.home = Path(home_dir or os.path.expanduser("~"))
        self.min_size_bytes = min_size_mb * 1024 * 1024
        self.cutoff_date = datetime.now() - timedelta(days=days_old)
        self.results = defaultdict(list)
        self.total_size = 0
        self.removed_size = 0
        self.remove_errors = []
        self._seen_paths = set()
        
        # Only include paths that are reasonable to delete directly. Broad roots
        # like ~/Library/Caches are intentionally avoided.
        self.patterns = {
            "Node.js/npm": [
                "~/.npm/_cacache",
                "~/.npm/_logs",
                "~/.node-gyp",
                "~/.nvm/.cache",
                "~/Library/Caches/Yarn",
                "~/Library/pnpm/store",
                "~/.pnpm-store",
                "~/.cache/yarn",
                "~/.cache/pnpm",
                "~/.cache/bun",
            ],
            "Python": [
                "~/.pyenv/versions/*/lib/python*/site-packages/__pycache__",
                "~/Library/Caches/pip",
                "~/Library/Caches/pypoetry",
                "~/.cache/pip",
                "~/.cache/pypoetry",
                "~/.cache/pipenv",
            ],
            "Go": [
                "~/go/pkg/mod/cache",
                "~/.cache/go-build",
            ],
            "Rust": [
                "~/.cargo/registry/cache",
                "~/.cargo/git/db",
            ],
            ".NET": [
                "~/.dotnet/TelemetryStorageService",
            ],
            "Homebrew": [
                "~/Library/Caches/Homebrew",
            ],
            "IDE Caches": [
                "~/Library/Application Support/Code/Cache",
                "~/Library/Application Support/Code/CachedData",
                "~/Library/Application Support/Code/Code Cache",
                "~/Library/Application Support/Code/GPUCache",
                "~/Library/Caches/com.microsoft.VSCode",
                "~/Library/Caches/JetBrains/*",
            ],
            "Xcode": [
                "~/Library/Developer/Xcode/DerivedData",
            ],
        }

        self.project_junk_dirs = {
            ".cache",
            ".mypy_cache",
            ".pytest_cache",
            ".ruff_cache",
            ".tox",
            ".turbo",
            ".vite",
            "build",
            "coverage",
            "dist",
            "__pycache__",
        }

        self.project_search_dirs = [
            self.home / "Projects",
            self.home / "Documents",
            self.home / "Desktop",
            self.home / "Developer",
        ]

    def get_dir_size(self, path):
        """Calculate total size of directory"""
        total = 0
        try:
            for entry in os.scandir(path):
                if entry.is_file(follow_symlinks=False):
                    total += entry.stat().st_size
                elif entry.is_dir(follow_symlinks=False):
                    total += self.get_dir_size(entry.path)
        except (PermissionError, OSError):
            pass
        return total

    def get_last_modified(self, path):
        """Get last modified time of file/directory"""
        try:
            return datetime.fromtimestamp(os.path.getmtime(path))
        except (OSError, ValueError):
            return datetime.now()

    def format_size(self, size_bytes):
        """Format bytes to human readable format"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} PB"

    def expand_pattern(self, pattern):
        """Expand ~ relative to the configured home directory."""
        if pattern == "~":
            return str(self.home)
        if pattern.startswith("~/"):
            return str(self.home / pattern[2:])
        return os.path.expanduser(pattern)

    def is_safe_removal_path(self, path):
        """Guard against deleting home, filesystem roots, or unrelated paths."""
        try:
            resolved = Path(path).resolve()
            home = self.home.resolve()
        except OSError:
            return False

        protected = {
            Path("/"),
            home,
            home / "Documents",
            home / "Desktop",
            home / "Downloads",
            home / "Library",
            home / "Library" / "Application Support",
            home / "Library" / "Caches",
            home / ".cache",
            home / ".Trash",
        }

        if resolved in protected:
            return False

        try:
            resolved.relative_to(home)
            return True
        except ValueError:
            return False

    def _result_for_path(self, path):
        if path.is_file():
            size = path.stat().st_size
            item_type = "file"
        else:
            size = self.get_dir_size(path)
            item_type = "dir"

        last_mod = self.get_last_modified(path)
        return {
            'path': str(path),
            'size': size,
            'size_fmt': self.format_size(size),
            'last_modified': last_mod.strftime('%Y-%m-%d'),
            'days_old': (datetime.now() - last_mod).days,
            'type': item_type,
            'removable': self.is_safe_removal_path(path),
        }

    def scan_node_modules(self):
        """Find node_modules directories"""
        print("Scanning for node_modules directories...")
        node_modules = []

        for search_dir in self.project_search_dirs:
            if not search_dir.exists():
                continue
                
            for root, dirs, _ in os.walk(search_dir):
                if 'node_modules' in dirs:
                    nm_path = Path(root) / 'node_modules'
                    self._add_scan_result(nm_path, node_modules)
                    
                    # Don't recurse into node_modules
                    dirs.remove('node_modules')
        
        if node_modules:
            self.results['node_modules'] = sorted(node_modules, key=lambda x: x['size'], reverse=True)

    def scan_venvs(self):
        """Find Python virtual environments"""
        print("Scanning for Python virtual environments...")
        venvs = []
        
        search_dirs = [
            *self.project_search_dirs,
            self.home / ".virtualenvs",
        ]
        
        for search_dir in search_dirs:
            if not search_dir.exists():
                continue
                
            for root, dirs, files in os.walk(search_dir):
                # Look for common venv indicators
                has_activate = False
                if 'bin' in dirs:
                    try:
                        has_activate = 'activate' in os.listdir(Path(root) / 'bin')
                    except OSError:
                        has_activate = False

                if 'pyvenv.cfg' in files or has_activate:
                    venv_path = Path(root)
                    self._add_scan_result(venv_path, venvs)
                    
                    # Don't recurse into venv
                    dirs.clear()
        
        if venvs:
            self.results['python_venvs'] = sorted(venvs, key=lambda x: x['size'], reverse=True)

    def scan_patterns(self):
        """Scan predefined patterns"""
        print("Scanning cache and artifact directories...")
        
        for category, patterns in self.patterns.items():
            category_results = []
            
            for pattern in patterns:
                for match in glob.glob(self.expand_pattern(pattern)):
                    path = Path(match)
                    if path.exists():
                        self._add_scan_result(path, category_results)
            
            if category_results:
                self.results[category] = sorted(category_results, key=lambda x: x['size'], reverse=True)

    def scan_project_junk(self):
        """Find common project-local build artifacts and tool caches."""
        print("Scanning project build artifacts and tool caches...")
        project_results = []

        for search_dir in self.project_search_dirs:
            if not search_dir.exists():
                continue

            for root, dirs, _ in os.walk(search_dir):
                removable_dirs = [name for name in dirs if name in self.project_junk_dirs]

                for dirname in removable_dirs:
                    junk_path = Path(root) / dirname
                    self._add_scan_result(junk_path, project_results)

                dirs[:] = [
                    name for name in dirs
                    if name not in self.project_junk_dirs and name != "node_modules"
                ]

        if project_results:
            self.results['project_artifacts'] = sorted(
                project_results,
                key=lambda x: x['size'],
                reverse=True,
            )

    def _add_scan_result(self, path, results_list):
        """Add a scan result if it meets criteria"""
        try:
            resolved = str(Path(path).resolve())
            if resolved in self._seen_paths:
                return
            
            item = self._result_for_path(path)
            last_mod = datetime.strptime(item['last_modified'], '%Y-%m-%d')

            if item['size'] >= self.min_size_bytes or last_mod < self.cutoff_date:
                results_list.append(item)
                self.total_size += item['size']
                self._seen_paths.add(resolved)
        except (PermissionError, OSError, ValueError):
            pass

    def scan_docker(self):
        """Check Docker disk usage"""
        print("Checking Docker disk usage...")
        try:
            result = subprocess.run(['docker', 'system', 'df', '-v'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                self.results['docker_info'] = result.stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

    def run_scan(self):
        """Execute all scans"""
        print(f"\n🔍 Starting scan of {self.home}")
        print(f"   Looking for files/dirs > {self.format_size(self.min_size_bytes)}")
        print(f"   or older than {(datetime.now() - self.cutoff_date).days} days\n")
        
        self.scan_node_modules()
        self.scan_venvs()
        self.scan_patterns()
        self.scan_project_junk()
        self.scan_docker()
        
        return self.results

    def cleanup_candidates(self):
        """Return removable scan results in largest-first order."""
        candidates = []
        for category, items in self.results.items():
            if category == 'docker_info':
                continue

            for item in items:
                if item.get('removable'):
                    candidates.append((category, item))

        return sorted(candidates, key=lambda x: x[1]['size'], reverse=True)

    def remove_junk(self, assume_yes=False, dry_run=False):
        """Remove all safe cleanup candidates found by the scan."""
        candidates = self.cleanup_candidates()
        if not candidates:
            print("\nNo safe cleanup candidates found.")
            return 0

        print("\nCleanup candidates:")
        for category, item in candidates:
            print(f"  {item['size_fmt']:>12} | {category:>18} | {item['path']}")

        total = sum(item['size'] for _, item in candidates)
        print(f"\nTotal removable: {self.format_size(total)}")

        if dry_run:
            print("Dry run only. Nothing removed.")
            return 0

        if not assume_yes:
            answer = input("Delete these files and directories? Type 'delete' to continue: ")
            if answer.strip().lower() != 'delete':
                print("Cleanup cancelled.")
                return 0

        removed_count = 0
        for _, item in candidates:
            path = Path(item['path'])
            try:
                if not self.is_safe_removal_path(path) or not path.exists():
                    continue

                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()

                self.removed_size += item['size']
                removed_count += 1
                print(f"Removed: {path}")
            except OSError as exc:
                self.remove_errors.append({'path': str(path), 'error': str(exc)})
                print(f"Failed: {path} ({exc})")

        print(f"\nRemoved {removed_count} item(s), freeing about {self.format_size(self.removed_size)}.")
        if self.remove_errors:
            print(f"{len(self.remove_errors)} item(s) could not be removed.")

        return removed_count

    def print_report(self):
        """Print formatted report"""
        print("\n" + "="*80)
        print("📊 SCAN RESULTS")
        print("="*80 + "\n")
        
        if not self.results:
            print("✨ No junk files found matching the criteria!")
            return
        
        for category, items in self.results.items():
            if category == 'docker_info':
                print(f"\n🐳 Docker System Usage:")
                print("-" * 80)
                print(items)
                continue
            
            if not items:
                continue
                
            print(f"\n📁 {category.replace('_', ' ').title()}:")
            print("-" * 80)
            
            for item in items[:10]:  # Show top 10 per category
                removable = "removable" if item.get('removable') else "review"
                print(
                    f"  {item['size_fmt']:>12} | {item['days_old']:>4} days old | "
                    f"{removable:>9} | {item['path']}"
                )
            
            if len(items) > 10:
                total_category = sum(i['size'] for i in items)
                print(f"  ... and {len(items) - 10} more ({self.format_size(total_category)} total)")
        
        print("\n" + "="*80)
        print(f"💾 Total potential cleanup: {self.format_size(self.total_size)}")
        print("="*80)
        print("\n⚠️  Review carefully before deleting anything!")
        print("💡 Use '--delete' to remove safe candidates, or '--delete --yes' to skip confirmation")
        print("💡 Tip: Use 'docker system prune -a' to clean Docker")
        print("💡 Tip: Use 'npm cache clean --force' for npm cache")
        print("💡 Tip: Use 'brew cleanup' for Homebrew")

    def export_json(self, filename='junk_scan_results.json'):
        """Export results to JSON file"""
        output = {
            'scan_date': datetime.now().isoformat(),
            'total_size_bytes': self.total_size,
            'total_size_formatted': self.format_size(self.total_size),
            'results': dict(self.results)
        }
        
        # Remove docker_info from JSON export
        if 'docker_info' in output['results']:
            del output['results']['docker_info']
        
        with open(filename, 'w') as f:
            json.dump(output, f, indent=2)
        
        print(f"\n📄 Results exported to: {filename}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Scan macOS for development junk files and unused artifacts'
    )
    parser.add_argument('--min-size', type=int, default=10,
                       help='Minimum size in MB to report (default: 10)')
    parser.add_argument('--days-old', type=int, default=30,
                       help='Report files older than N days (default: 30)')
    parser.add_argument('--export', action='store_true',
                       help='Export results to JSON file')
    parser.add_argument('--home', type=str,
                       help='Custom home directory to scan (default: current user)')
    parser.add_argument('--delete', action='store_true',
                       help='Remove safe scan results after reporting')
    parser.add_argument('--yes', action='store_true',
                       help='Skip delete confirmation; only applies with --delete')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show cleanup candidates without deleting; only applies with --delete')
    
    args = parser.parse_args()
    
    scanner = DevJunkScanner(
        home_dir=args.home,
        min_size_mb=args.min_size,
        days_old=args.days_old
    )
    
    scanner.run_scan()
    scanner.print_report()

    if args.delete:
        scanner.remove_junk(assume_yes=args.yes, dry_run=args.dry_run)
    
    if args.export:
        scanner.export_json()


if __name__ == '__main__':
    main()
