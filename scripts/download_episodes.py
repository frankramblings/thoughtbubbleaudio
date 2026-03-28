#!/usr/bin/env python3
"""
Download all podcast episodes from Fireside.fm RSS feeds.

Parses each podcast's RSS feed, extracts episode metadata and audio URLs,
then downloads the MP3 files to a local directory structure.

Usage:
    python scripts/download_episodes.py [--config podcasts.yaml] [--output-dir downloads/] [--podcast SLUG]
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import feedparser
import requests
import yaml


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def sanitize_filename(name):
    """Remove characters that are problematic in filenames."""
    keepchars = (' ', '.', '_', '-')
    return "".join(c for c in name if c.isalnum() or c in keepchars).strip()


def parse_rss_feed(feed_url):
    """Parse an RSS feed and return structured episode data."""
    print(f"  Fetching RSS feed: {feed_url}")
    feed = feedparser.parse(feed_url)

    if feed.bozo and not feed.entries:
        print(f"  WARNING: Feed parse error: {feed.bozo_exception}")
        return None, []

    show_info = {
        'title': feed.feed.get('title', ''),
        'description': feed.feed.get('description', ''),
        'link': feed.feed.get('link', ''),
        'image': '',
        'author': feed.feed.get('author', ''),
        'language': feed.feed.get('language', 'en'),
        'categories': [],
    }

    # Extract show image
    if hasattr(feed.feed, 'image') and feed.feed.image:
        show_info['image'] = feed.feed.image.get('href', '')
    if not show_info['image'] and hasattr(feed.feed, 'itunes_image'):
        show_info['image'] = feed.feed.itunes_image.get('href', '')

    # Extract categories
    if hasattr(feed.feed, 'tags'):
        show_info['categories'] = [t.term for t in feed.feed.tags if t.term]

    episodes = []
    for entry in feed.entries:
        episode = {
            'title': entry.get('title', 'Untitled'),
            'description': entry.get('summary', ''),
            'published': entry.get('published', ''),
            'guid': entry.get('id', ''),
            'link': entry.get('link', ''),
            'duration': '',
            'audio_url': '',
            'audio_type': 'audio/mpeg',
            'audio_length': 0,
            'season': '',
            'episode_number': '',
        }

        # Extract audio enclosure
        for enclosure in entry.get('enclosures', []):
            if enclosure.get('type', '').startswith('audio/'):
                episode['audio_url'] = enclosure.get('href', '')
                episode['audio_type'] = enclosure.get('type', 'audio/mpeg')
                episode['audio_length'] = int(enclosure.get('length', 0) or 0)
                break

        # iTunes metadata
        if hasattr(entry, 'itunes_duration'):
            episode['duration'] = entry.itunes_duration
        if hasattr(entry, 'itunes_season'):
            episode['season'] = entry.itunes_season
        if hasattr(entry, 'itunes_episode'):
            episode['episode_number'] = entry.itunes_episode

        if episode['audio_url']:
            episodes.append(episode)
        else:
            print(f"  Skipping '{episode['title']}' - no audio enclosure found")

    print(f"  Found {len(episodes)} episodes with audio")
    return show_info, episodes


def download_file(url, dest_path, retries=3):
    """Download a file with resume support and retries."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    # Check for existing partial download
    existing_size = dest_path.stat().st_size if dest_path.exists() else 0

    for attempt in range(retries):
        try:
            headers = {}
            if existing_size > 0:
                headers['Range'] = f'bytes={existing_size}-'

            response = requests.get(url, headers=headers, stream=True, timeout=60)

            # If server doesn't support range, start over
            if response.status_code == 200 and existing_size > 0:
                existing_size = 0
            elif response.status_code == 416:
                # Range not satisfiable - file is already complete
                print(f"    Already downloaded: {dest_path.name}")
                return True
            elif response.status_code not in (200, 206):
                print(f"    HTTP {response.status_code} for {url}")
                continue

            total_size = int(response.headers.get('content-length', 0)) + existing_size
            mode = 'ab' if response.status_code == 206 else 'wb'

            with open(dest_path, mode) as f:
                downloaded = existing_size
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)

            # Verify size if known
            if total_size > 0 and downloaded < total_size:
                print(f"    Incomplete download ({downloaded}/{total_size}), retrying...")
                existing_size = downloaded
                continue

            return True

        except (requests.RequestException, IOError) as e:
            print(f"    Download error (attempt {attempt + 1}/{retries}): {e}")
            time.sleep(2 ** attempt)

    return False


def download_podcast(podcast_config, output_dir):
    """Download all episodes for a single podcast."""
    name = podcast_config['name']
    slug = podcast_config['slug']
    feed_url = podcast_config['fireside_rss']

    print(f"\n{'='*60}")
    print(f"Processing: {name}")
    print(f"{'='*60}")

    show_info, episodes = parse_rss_feed(feed_url)
    if show_info is None:
        print(f"  FAILED to parse feed for {name}")
        return False

    podcast_dir = Path(output_dir) / slug
    podcast_dir.mkdir(parents=True, exist_ok=True)

    # Save metadata
    metadata = {
        'show': show_info,
        'episodes': episodes,
        'source_feed': feed_url,
        'podcast_config': podcast_config,
    }
    metadata_path = podcast_dir / 'metadata.json'
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2, default=str)
    print(f"  Saved metadata to {metadata_path}")

    # Download cover art
    if show_info.get('image'):
        ext = Path(urlparse(show_info['image']).path).suffix or '.jpg'
        cover_path = podcast_dir / f"cover{ext}"
        if not cover_path.exists():
            print(f"  Downloading cover art...")
            download_file(show_info['image'], cover_path)

    # Download episodes
    audio_dir = podcast_dir / 'audio'
    audio_dir.mkdir(exist_ok=True)

    success_count = 0
    for i, episode in enumerate(episodes, 1):
        url = episode['audio_url']
        ext = Path(urlparse(url).path).suffix or '.mp3'
        # Use episode number or index for ordering
        ep_num = episode.get('episode_number') or str(i).zfill(3)
        safe_title = sanitize_filename(episode['title'])[:80]
        filename = f"{ep_num}-{safe_title}{ext}"
        dest = audio_dir / filename

        # Store the local filename in metadata for later use
        episode['local_filename'] = filename

        if dest.exists() and dest.stat().st_size > 0:
            print(f"  [{i}/{len(episodes)}] Already exists: {filename}")
            success_count += 1
            continue

        print(f"  [{i}/{len(episodes)}] Downloading: {filename}")
        if download_file(url, dest):
            success_count += 1
        else:
            print(f"  FAILED: {filename}")

    # Re-save metadata with local filenames
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2, default=str)

    print(f"\n  Completed: {success_count}/{len(episodes)} episodes downloaded")
    return True


def main():
    parser = argparse.ArgumentParser(description='Download podcast episodes from Fireside.fm RSS feeds')
    parser.add_argument('--config', default='podcasts.yaml', help='Path to podcast config YAML')
    parser.add_argument('--output-dir', default='downloads', help='Directory to save downloads')
    parser.add_argument('--podcast', help='Only process this podcast slug (e.g. "beer-with-geeks")')
    parser.add_argument('--metadata-only', action='store_true', help='Only fetch metadata, skip audio downloads')
    args = parser.parse_args()

    config = load_config(args.config)
    podcasts = config['podcasts']

    if args.podcast:
        podcasts = [p for p in podcasts if p['slug'] == args.podcast]
        if not podcasts:
            print(f"Error: No podcast found with slug '{args.podcast}'")
            sys.exit(1)

    print(f"Will process {len(podcasts)} podcast(s)")
    print(f"Output directory: {args.output_dir}")

    for podcast in podcasts:
        if args.metadata_only:
            name = podcast['name']
            slug = podcast['slug']
            print(f"\n{'='*60}")
            print(f"Fetching metadata: {name}")
            print(f"{'='*60}")
            show_info, episodes = parse_rss_feed(podcast['fireside_rss'])
            if show_info:
                podcast_dir = Path(args.output_dir) / slug
                podcast_dir.mkdir(parents=True, exist_ok=True)
                metadata = {
                    'show': show_info,
                    'episodes': episodes,
                    'source_feed': podcast['fireside_rss'],
                    'podcast_config': podcast,
                }
                with open(podcast_dir / 'metadata.json', 'w') as f:
                    json.dump(metadata, f, indent=2, default=str)
                print(f"  Saved {len(episodes)} episodes metadata")
        else:
            download_podcast(podcast, args.output_dir)

    print("\n\nDone!")


if __name__ == '__main__':
    main()
