#!/usr/bin/env python3
"""
macOS Development Junk File Scanner
Scans for unused files, caches, and development artifacts
"""

import os
import sys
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
        
        # Define patterns to scan
        self.patterns = {
            "Docker": [
                "~/Library/Containers/com.docker.docker/Data",
                "~/.docker",
            ],
            "Node.js/npm": [
                "~/.npm",
                "~/.node-gyp",
                "~/.nvm/.cache",
            ],
            "Python": [
                "~/.pyenv/versions/*/lib/python*/site-packages/__pycache__",
                "~/Library/Caches/pip",
                "~/Library/Caches/pypoetry",
                "~/.cache/pip",
                "~/.cache/pypoetry",
            ],
            "Go": [
                "~/go/pkg/mod/cache",
                "~/.cache/go-build",
            ],
            ".NET": [
                "~/.nuget/packages",
                "~/.dotnet/TelemetryStorageService",
            ],
            "Homebrew": [
                "~/Library/Caches/Homebrew",
                "/usr/local/Homebrew/Library/Homebrew/vendor/portable-ruby/current",
            ],
            "General Caches": [
                "~/Library/Caches",
                "~/Library/Logs",
            ],
            "Temporary": [
                "~/Library/Application Support/Code/Cache",
                "~/Library/Application Support/Code/CachedData",
            ]
        }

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

    def scan_node_modules(self):
        """Find node_modules directories"""
        print("Scanning for node_modules directories...")
        node_modules = []
        
        # Common locations
        search_dirs = [
            self.home / "Projects",
            self.home / "Documents",
            self.home / "Desktop",
            self.home / "Developer",
        ]
        
        for search_dir in search_dirs:
            if not search_dir.exists():
                continue
                
            for root, dirs, _ in os.walk(search_dir):
                if 'node_modules' in dirs:
                    nm_path = Path(root) / 'node_modules'
                    size = self.get_dir_size(nm_path)
                    last_mod = self.get_last_modified(nm_path)
                    
                    if size >= self.min_size_bytes or last_mod < self.cutoff_date:
                        node_modules.append({
                            'path': str(nm_path),
                            'size': size,
                            'size_fmt': self.format_size(size),
                            'last_modified': last_mod.strftime('%Y-%m-%d'),
                            'days_old': (datetime.now() - last_mod).days
                        })
                        self.total_size += size
                    
                    # Don't recurse into node_modules
                    dirs.remove('node_modules')
        
        if node_modules:
            self.results['node_modules'] = sorted(node_modules, key=lambda x: x['size'], reverse=True)

    def scan_venvs(self):
        """Find Python virtual environments"""
        print("Scanning for Python virtual environments...")
        venvs = []
        
        search_dirs = [
            self.home / "Projects",
            self.home / "Documents",
            self.home / "Desktop",
            self.home / "Developer",
            self.home / ".virtualenvs",
        ]
        
        for search_dir in search_dirs:
            if not search_dir.exists():
                continue
                
            for root, dirs, files in os.walk(search_dir):
                # Look for common venv indicators
                if 'pyvenv.cfg' in files or ('bin' in dirs and 'activate' in os.listdir(Path(root) / 'bin')):
                    venv_path = Path(root)
                    size = self.get_dir_size(venv_path)
                    last_mod = self.get_last_modified(venv_path)
                    
                    if size >= self.min_size_bytes or last_mod < self.cutoff_date:
                        venvs.append({
                            'path': str(venv_path),
                            'size': size,
                            'size_fmt': self.format_size(size),
                            'last_modified': last_mod.strftime('%Y-%m-%d'),
                            'days_old': (datetime.now() - last_mod).days
                        })
                        self.total_size += size
                    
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
                path = Path(os.path.expanduser(pattern))
                
                # Handle wildcards in path
                if '*' in str(path):
                    parent = path.parent
                    if parent.exists():
                        for match in parent.glob(path.name):
                            if match.exists():
                                self._add_scan_result(match, category_results)
                else:
                    if path.exists():
                        self._add_scan_result(path, category_results)
            
            if category_results:
                self.results[category] = sorted(category_results, key=lambda x: x['size'], reverse=True)

    def _add_scan_result(self, path, results_list):
        """Add a scan result if it meets criteria"""
        try:
            if path.is_file():
                size = path.stat().st_size
            else:
                size = self.get_dir_size(path)
            
            last_mod = self.get_last_modified(path)
            
            if size >= self.min_size_bytes or last_mod < self.cutoff_date:
                results_list.append({
                    'path': str(path),
                    'size': size,
                    'size_fmt': self.format_size(size),
                    'last_modified': last_mod.strftime('%Y-%m-%d'),
                    'days_old': (datetime.now() - last_mod).days,
                    'type': 'dir' if path.is_dir() else 'file'
                })
                self.total_size += size
        except (PermissionError, OSError) as e:
            pass

    def scan_docker(self):
        """Check Docker disk usage"""
        print("Checking Docker disk usage...")
        try:
            import subprocess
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
        self.scan_docker()
        
        return self.results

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
                print(f"  {item['size_fmt']:>12} | {item['days_old']:>4} days old | {item['path']}")
            
            if len(items) > 10:
                total_category = sum(i['size'] for i in items)
                print(f"  ... and {len(items) - 10} more ({self.format_size(total_category)} total)")
        
        print("\n" + "="*80)
        print(f"💾 Total potential cleanup: {self.format_size(self.total_size)}")
        print("="*80)
        print("\n⚠️  Review carefully before deleting anything!")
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
    
    args = parser.parse_args()
    
    scanner = DevJunkScanner(
        home_dir=args.home,
        min_size_mb=args.min_size,
        days_old=args.days_old
    )
    
    scanner.run_scan()
    scanner.print_report()
    
    if args.export:
        scanner.export_json()


if __name__ == '__main__':
    main()