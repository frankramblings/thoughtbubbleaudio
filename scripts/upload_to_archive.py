#!/usr/bin/env python3
"""
Upload podcast episodes to archive.org using the Internet Archive Python library.

Prerequisites:
    1. Create a free archive.org account at https://archive.org/account/signup
    2. Get your API keys at https://archive.org/account/s3.php
    3. Configure credentials:
       $ ia configure
       (or set environment variables IA_ACCESS_KEY and IA_SECRET_KEY)

Usage:
    python scripts/upload_to_archive.py [--config podcasts.yaml] [--downloads-dir downloads/] [--podcast SLUG]
"""

import argparse
import json
import os
import sys
from pathlib import Path

import internetarchive as ia
import yaml


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_metadata(downloads_dir, slug):
    metadata_path = Path(downloads_dir) / slug / 'metadata.json'
    if not metadata_path.exists():
        return None
    with open(metadata_path) as f:
        return json.load(f)


def make_archive_identifier(podcast_slug):
    """Create an archive.org identifier for a podcast.

    Archive.org identifiers must be unique. We prefix with 'podcast-' to
    avoid collisions and make items discoverable.
    """
    return f"podcast-{podcast_slug}"


def upload_podcast(podcast_config, downloads_dir, config_defaults, dry_run=False):
    """Upload a single podcast's episodes to archive.org as one item."""
    slug = podcast_config['slug']
    name = podcast_config['name']

    print(f"\n{'='*60}")
    print(f"Uploading: {name}")
    print(f"{'='*60}")

    metadata = load_metadata(downloads_dir, slug)
    if not metadata:
        print(f"  ERROR: No metadata.json found in {downloads_dir}/{slug}/")
        print(f"  Run download_episodes.py first.")
        return False

    show = metadata['show']
    episodes = metadata['episodes']
    audio_dir = Path(downloads_dir) / slug / 'audio'

    if not audio_dir.exists():
        print(f"  ERROR: Audio directory not found: {audio_dir}")
        return False

    audio_files = sorted(audio_dir.glob('*'))
    if not audio_files:
        print(f"  ERROR: No audio files found in {audio_dir}")
        return False

    print(f"  Found {len(audio_files)} audio files to upload")

    # Build archive.org item metadata
    identifier = make_archive_identifier(slug)
    collection = config_defaults.get('archive_org_collection', 'opensource_audio')
    mediatype = config_defaults.get('archive_org_mediatype', 'audio')
    license_url = config_defaults.get('archive_org_license', '')

    ia_metadata = {
        'collection': collection,
        'mediatype': mediatype,
        'title': name,
        'description': show.get('description', podcast_config.get('description', '')),
        'creator': show.get('author', 'Thought Bubble Audio'),
        'subject': ['podcast'] + show.get('categories', []),
        'language': show.get('language', 'en'),
    }
    if license_url:
        ia_metadata['licenseurl'] = license_url

    # Add original feed URL for reference
    ia_metadata['source'] = podcast_config.get('fireside_rss', '')

    print(f"  Archive.org identifier: {identifier}")
    print(f"  Collection: {collection}")
    print(f"  Title: {name}")

    if dry_run:
        print(f"\n  [DRY RUN] Would upload {len(audio_files)} files to: https://archive.org/details/{identifier}")
        for f in audio_files:
            print(f"    - {f.name} ({f.stat().st_size / 1024 / 1024:.1f} MB)")
        return True

    # Also upload cover art if available
    files_to_upload = list(audio_files)
    cover_files = list(Path(downloads_dir, slug).glob('cover.*'))
    files_to_upload.extend(cover_files)

    print(f"\n  Uploading {len(files_to_upload)} files to archive.org...")
    print(f"  This may take a while depending on file sizes and connection speed.\n")

    try:
        # Upload all files as a single item
        responses = ia.upload(
            identifier,
            files=[str(f) for f in files_to_upload],
            metadata=ia_metadata,
            retries=5,
            retries_sleep=10,
            verbose=True,
        )

        # Check responses
        all_ok = all(r.status_code == 200 for r in responses)
        if all_ok:
            print(f"\n  SUCCESS: All files uploaded!")
            print(f"  View at: https://archive.org/details/{identifier}")
            print(f"  Download page: https://archive.org/download/{identifier}")
        else:
            failed = [r for r in responses if r.status_code != 200]
            print(f"\n  WARNING: {len(failed)} upload(s) had issues")
            for r in failed:
                print(f"    {r.status_code}: {r.text[:200]}")

        # Save the archive.org URLs back to metadata
        archive_base_url = f"https://archive.org/download/{identifier}"
        for episode in episodes:
            local_file = episode.get('local_filename', '')
            if local_file:
                episode['archive_org_url'] = f"{archive_base_url}/{local_file}"

        metadata['archive_org_identifier'] = identifier
        metadata['archive_org_url'] = f"https://archive.org/details/{identifier}"
        metadata['archive_org_download_base'] = archive_base_url

        metadata_path = Path(downloads_dir) / slug / 'metadata.json'
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2, default=str)
        print(f"  Updated metadata.json with archive.org URLs")

        return all_ok

    except Exception as e:
        print(f"\n  ERROR uploading: {e}")
        print(f"\n  Make sure you've configured archive.org credentials:")
        print(f"    $ pip install internetarchive")
        print(f"    $ ia configure")
        print(f"  Or set IA_ACCESS_KEY and IA_SECRET_KEY environment variables.")
        return False


def main():
    parser = argparse.ArgumentParser(description='Upload podcast episodes to archive.org')
    parser.add_argument('--config', default='podcasts.yaml', help='Path to podcast config YAML')
    parser.add_argument('--downloads-dir', default='downloads', help='Directory with downloaded episodes')
    parser.add_argument('--podcast', help='Only process this podcast slug')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be uploaded without uploading')
    args = parser.parse_args()

    config = load_config(args.config)
    defaults = config.get('defaults', {})
    podcasts = config['podcasts']

    if args.podcast:
        podcasts = [p for p in podcasts if p['slug'] == args.podcast]
        if not podcasts:
            print(f"Error: No podcast found with slug '{args.podcast}'")
            sys.exit(1)

    # Check credentials unless dry run
    if not args.dry_run:
        access = os.environ.get('IA_ACCESS_KEY', '')
        secret = os.environ.get('IA_SECRET_KEY', '')
        ia_config = Path.home() / '.config' / 'internetarchive' / 'ia.ini'
        ia_config_alt = Path.home() / '.ia'

        if not access and not ia_config.exists() and not ia_config_alt.exists():
            print("WARNING: No archive.org credentials found.")
            print("Run 'ia configure' or set IA_ACCESS_KEY/IA_SECRET_KEY env vars.")
            print("Get your keys at: https://archive.org/account/s3.php")
            print("\nContinuing anyway (upload will fail if not configured)...\n")

    results = {}
    for podcast in podcasts:
        success = upload_podcast(podcast, args.downloads_dir, defaults, dry_run=args.dry_run)
        results[podcast['name']] = success

    print(f"\n\n{'='*60}")
    print("Upload Summary")
    print(f"{'='*60}")
    for name, success in results.items():
        status = "OK" if success else "FAILED"
        print(f"  [{status}] {name}")


if __name__ == '__main__':
    main()
