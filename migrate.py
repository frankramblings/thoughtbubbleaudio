#!/usr/bin/env python3
"""
Podcast Migration Tool - Main Orchestrator

Migrates podcasts from Fireside.fm to archive.org (audio) and
free static hosting (website).

Usage:
    # Full migration pipeline:
    python migrate.py --all

    # Individual steps:
    python migrate.py --download          # Step 1: Download episodes from RSS
    python migrate.py --download --metadata-only  # Step 1 (metadata only, no audio)
    python migrate.py --upload            # Step 2: Upload to archive.org
    python migrate.py --upload --dry-run  # Step 2 (preview only)
    python migrate.py --rewrite-rss       # Step 3: Generate new RSS feeds
    python migrate.py --generate-site     # Step 4: Generate static websites

    # Process a single podcast:
    python migrate.py --all --podcast beer-with-geeks
"""

import argparse
import subprocess
import sys
from pathlib import Path


def run_step(description, cmd):
    """Run a migration step, printing output in real time."""
    print(f"\n{'#'*60}")
    print(f"# {description}")
    print(f"{'#'*60}\n")

    result = subprocess.run(cmd, cwd=Path(__file__).parent)
    if result.returncode != 0:
        print(f"\nERROR: Step failed with exit code {result.returncode}")
        print("Fix the issue and re-run this step, or continue with --skip-errors")
        return False
    return True


def main():
    parser = argparse.ArgumentParser(
        description='Podcast Migration Tool - Fireside.fm to archive.org + free hosting',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Steps:
  1. Download: Fetch RSS feeds and download audio from Fireside.fm
  2. Upload: Upload audio files to archive.org
  3. Rewrite RSS: Generate new RSS feeds with archive.org URLs
  4. Generate Site: Create static websites for free hosting

Examples:
  python migrate.py --all                          # Run everything
  python migrate.py --download --metadata-only     # Just fetch metadata
  python migrate.py --upload --dry-run             # Preview uploads
  python migrate.py --all --podcast beer-with-geeks  # Single podcast
        """)

    parser.add_argument('--all', action='store_true', help='Run all migration steps')
    parser.add_argument('--download', action='store_true', help='Step 1: Download episodes')
    parser.add_argument('--upload', action='store_true', help='Step 2: Upload to archive.org')
    parser.add_argument('--rewrite-rss', action='store_true', help='Step 3: Rewrite RSS feeds')
    parser.add_argument('--generate-site', action='store_true', help='Step 4: Generate static sites')

    parser.add_argument('--config', default='podcasts.yaml', help='Config file path')
    parser.add_argument('--downloads-dir', default='downloads', help='Downloads directory')
    parser.add_argument('--output-dir', default='output', help='Output directory')
    parser.add_argument('--podcast', help='Only process this podcast slug')
    parser.add_argument('--metadata-only', action='store_true', help='Only fetch metadata (no audio download)')
    parser.add_argument('--dry-run', action='store_true', help='Preview uploads without uploading')
    parser.add_argument('--skip-errors', action='store_true', help='Continue on step failure')

    args = parser.parse_args()

    if not any([args.all, args.download, args.upload, args.rewrite_rss, args.generate_site]):
        parser.print_help()
        sys.exit(1)

    python = sys.executable
    base_args = []
    if args.podcast:
        base_args += ['--podcast', args.podcast]

    steps = []

    if args.all or args.download:
        cmd = [python, 'scripts/download_episodes.py',
               '--config', args.config,
               '--output-dir', args.downloads_dir] + base_args
        if args.metadata_only:
            cmd.append('--metadata-only')
        steps.append(('Step 1: Download episodes from Fireside.fm', cmd))

    if args.all or args.upload:
        cmd = [python, 'scripts/upload_to_archive.py',
               '--config', args.config,
               '--downloads-dir', args.downloads_dir] + base_args
        if args.dry_run:
            cmd.append('--dry-run')
        steps.append(('Step 2: Upload audio to archive.org', cmd))

    if args.all or args.rewrite_rss:
        cmd = [python, 'scripts/rewrite_rss.py',
               '--config', args.config,
               '--downloads-dir', args.downloads_dir,
               '--output-dir', args.output_dir] + base_args
        steps.append(('Step 3: Rewrite RSS feeds with archive.org URLs', cmd))

    if args.all or args.generate_site:
        cmd = [python, 'scripts/generate_site.py',
               '--config', args.config,
               '--downloads-dir', args.downloads_dir,
               '--output-dir', args.output_dir] + base_args
        steps.append(('Step 4: Generate static websites', cmd))

    print("=" * 60)
    print("Podcast Migration Tool")
    print("=" * 60)
    print(f"\nConfig: {args.config}")
    print(f"Downloads: {args.downloads_dir}/")
    print(f"Output: {args.output_dir}/")
    if args.podcast:
        print(f"Podcast: {args.podcast}")
    print(f"\nRunning {len(steps)} step(s)...\n")

    results = {}
    for desc, cmd in steps:
        success = run_step(desc, cmd)
        results[desc] = success
        if not success and not args.skip_errors:
            print("\nStopping due to error. Use --skip-errors to continue.")
            sys.exit(1)

    print(f"\n\n{'='*60}")
    print("Migration Summary")
    print(f"{'='*60}")
    for desc, success in results.items():
        status = "DONE" if success else "FAILED"
        print(f"  [{status}] {desc}")

    print("\nNext steps:")
    if args.all or args.generate_site:
        print("  - GitHub Pages: Push output/sites/ to a GitHub repo with Pages enabled")
        print("  - Blogger: Import output/blogger/*-blogger-import.xml via Blogger Settings")
    if args.all or args.rewrite_rss:
        print("  - Submit output/*.xml RSS feeds to podcast directories (Apple, Spotify, etc.)")
    print("  - Update DNS/redirects from old domains to new hosting")


if __name__ == '__main__':
    main()
