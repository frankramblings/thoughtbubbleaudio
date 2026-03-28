#!/usr/bin/env python3
"""
Rewrite RSS feeds to point audio URLs to archive.org.

Reads the original RSS feed, replaces Fireside.fm audio URLs with archive.org
URLs, and outputs a new RSS feed XML file suitable for submitting to podcast
directories as a redirect.

Usage:
    python scripts/rewrite_rss.py [--config podcasts.yaml] [--downloads-dir downloads/] [--output-dir output/]
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import yaml
from dateutil.parser import parse as parse_date


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_metadata(downloads_dir, slug):
    metadata_path = Path(downloads_dir) / slug / 'metadata.json'
    if not metadata_path.exists():
        return None
    with open(metadata_path) as f:
        return json.load(f)


def generate_rss(podcast_config, metadata, archive_base_url):
    """Generate an RSS 2.0 podcast feed with archive.org audio URLs."""
    show = metadata['show']
    episodes = metadata['episodes']

    # Use archive.org URL as the new base
    identifier = metadata.get('archive_org_identifier', f"podcast-{podcast_config['slug']}")
    if not archive_base_url:
        archive_base_url = f"https://archive.org/download/{identifier}"

    show_title = escape(show.get('title', podcast_config['name']))
    show_desc = escape(show.get('description', podcast_config.get('description', '')))
    show_link = escape(metadata.get('archive_org_url', f"https://archive.org/details/{identifier}"))
    show_image = escape(show.get('image', ''))
    show_author = escape(show.get('author', 'Thought Bubble Audio'))
    show_language = show.get('language', 'en')

    categories_xml = ''
    for cat in show.get('categories', []):
        categories_xml += f'    <itunes:category text="{escape(cat)}" />\n'

    items_xml = ''
    for episode in episodes:
        ep_title = escape(episode.get('title', 'Untitled'))
        ep_desc = escape(episode.get('description', ''))
        ep_pub = episode.get('published', '')
        ep_guid = escape(episode.get('guid', episode.get('link', '')))
        ep_duration = episode.get('duration', '')

        # Build archive.org audio URL
        local_file = episode.get('local_filename', '')
        if local_file:
            audio_url = f"{archive_base_url}/{local_file}"
        else:
            # Fall back to original URL
            audio_url = episode.get('audio_url', '')

        audio_url_escaped = escape(audio_url)
        audio_type = episode.get('audio_type', 'audio/mpeg')
        audio_length = episode.get('audio_length', 0)

        duration_xml = ''
        if ep_duration:
            duration_xml = f'      <itunes:duration>{escape(str(ep_duration))}</itunes:duration>'

        items_xml += f"""    <item>
      <title>{ep_title}</title>
      <description><![CDATA[{episode.get('description', '')}]]></description>
      <pubDate>{ep_pub}</pubDate>
      <guid isPermaLink="false">{ep_guid}</guid>
      <enclosure url="{audio_url_escaped}" length="{audio_length}" type="{audio_type}" />
{duration_xml}
    </item>
"""

    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
     xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
     xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{show_title}</title>
    <link>{show_link}</link>
    <description>{show_desc}</description>
    <language>{show_language}</language>
    <itunes:author>{show_author}</itunes:author>
    <itunes:image href="{show_image}" />
{categories_xml}
{items_xml}
  </channel>
</rss>
"""
    return rss


def main():
    parser = argparse.ArgumentParser(description='Rewrite RSS feeds with archive.org audio URLs')
    parser.add_argument('--config', default='podcasts.yaml', help='Path to podcast config YAML')
    parser.add_argument('--downloads-dir', default='downloads', help='Directory with downloaded episode metadata')
    parser.add_argument('--output-dir', default='output', help='Directory for generated RSS files')
    parser.add_argument('--podcast', help='Only process this podcast slug')
    parser.add_argument('--archive-base-url', help='Override archive.org base download URL')
    args = parser.parse_args()

    config = load_config(args.config)
    podcasts = config['podcasts']

    if args.podcast:
        podcasts = [p for p in podcasts if p['slug'] == args.podcast]
        if not podcasts:
            print(f"Error: No podcast found with slug '{args.podcast}'")
            sys.exit(1)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for podcast in podcasts:
        slug = podcast['slug']
        name = podcast['name']

        print(f"Generating RSS for: {name}")

        metadata = load_metadata(args.downloads_dir, slug)
        if not metadata:
            print(f"  ERROR: No metadata found. Run download_episodes.py first.")
            continue

        rss_content = generate_rss(podcast, metadata, args.archive_base_url)

        rss_path = output_dir / f"{slug}.xml"
        with open(rss_path, 'w', encoding='utf-8') as f:
            f.write(rss_content)
        print(f"  Saved: {rss_path}")

    print("\nDone! RSS feeds saved to:", output_dir)


if __name__ == '__main__':
    main()
