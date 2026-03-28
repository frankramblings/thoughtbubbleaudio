#!/usr/bin/env python3
"""
Generate static podcast websites from episode metadata.

Creates a simple, self-contained static site for each podcast that can be
hosted on GitHub Pages, Netlify, or any static hosting. Also generates a
Blogger-compatible XML import file for Blogspot hosting.

Usage:
    python scripts/generate_site.py [--config podcasts.yaml] [--downloads-dir downloads/] [--output-dir output/]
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


def format_duration(duration_str):
    """Format duration string for display."""
    if not duration_str:
        return ''
    # Already in HH:MM:SS or MM:SS format
    if ':' in str(duration_str):
        return str(duration_str)
    # Seconds
    try:
        secs = int(duration_str)
        hours, remainder = divmod(secs, 3600)
        mins, secs = divmod(remainder, 60)
        if hours:
            return f"{hours}:{mins:02d}:{secs:02d}"
        return f"{mins}:{secs:02d}"
    except (ValueError, TypeError):
        return str(duration_str)


def generate_github_pages_site(podcast_config, metadata, output_dir):
    """Generate a static HTML site suitable for GitHub Pages."""
    slug = podcast_config['slug']
    name = podcast_config['name']
    show = metadata['show']
    episodes = metadata['episodes']
    identifier = metadata.get('archive_org_identifier', f'podcast-{slug}')
    archive_base = metadata.get('archive_org_download_base', f'https://archive.org/download/{identifier}')

    site_dir = Path(output_dir) / 'sites' / slug
    site_dir.mkdir(parents=True, exist_ok=True)

    show_desc = show.get('description', podcast_config.get('description', ''))
    show_image = show.get('image', '')
    show_author = show.get('author', 'Thought Bubble Audio')

    # Build episode list HTML
    episodes_html = ''
    for i, ep in enumerate(episodes):
        title = ep.get('title', 'Untitled')
        desc = ep.get('description', '')
        pub_date = ep.get('published', '')
        duration = format_duration(ep.get('duration', ''))

        # Build audio URL from archive.org
        local_file = ep.get('local_filename', '')
        if local_file:
            audio_url = f"{archive_base}/{local_file}"
        else:
            audio_url = ep.get('archive_org_url', ep.get('audio_url', ''))

        # Format date
        date_display = ''
        if pub_date:
            try:
                dt = parse_date(pub_date)
                date_display = dt.strftime('%B %d, %Y')
            except (ValueError, TypeError):
                date_display = pub_date

        duration_html = f'<span class="duration">{duration}</span>' if duration else ''

        episodes_html += f"""
      <article class="episode" id="episode-{i}">
        <h3>{escape(title)}</h3>
        <div class="meta">
          <span class="date">{escape(date_display)}</span>
          {duration_html}
        </div>
        <audio controls preload="none">
          <source src="{escape(audio_url)}" type="audio/mpeg">
          <a href="{escape(audio_url)}">Download MP3</a>
        </audio>
        <div class="description">{desc}</div>
      </article>
"""

    # RSS feed link
    rss_path = f"../{slug}.xml"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(name)}</title>
  <meta name="description" content="{escape(show_desc)}">
  <link rel="alternate" type="application/rss+xml" title="{escape(name)} RSS Feed" href="{rss_path}">
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.6;
      color: #333;
      background: #f5f5f5;
    }}
    .container {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
    header {{
      text-align: center;
      padding: 40px 20px;
      background: linear-gradient(135deg, #1a1a2e, #16213e);
      color: white;
      border-radius: 12px;
      margin-bottom: 30px;
    }}
    header img {{
      width: 200px;
      height: 200px;
      border-radius: 16px;
      margin-bottom: 20px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }}
    header h1 {{ font-size: 1.8em; margin-bottom: 10px; }}
    header p {{ opacity: 0.9; max-width: 600px; margin: 0 auto; }}
    .links {{
      margin-top: 15px;
      display: flex;
      gap: 15px;
      justify-content: center;
      flex-wrap: wrap;
    }}
    .links a {{
      color: #fff;
      background: rgba(255,255,255,0.15);
      padding: 8px 16px;
      border-radius: 6px;
      text-decoration: none;
      font-size: 0.9em;
    }}
    .links a:hover {{ background: rgba(255,255,255,0.25); }}
    .episode {{
      background: white;
      border-radius: 10px;
      padding: 24px;
      margin-bottom: 16px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    }}
    .episode h3 {{ font-size: 1.2em; margin-bottom: 8px; color: #1a1a2e; }}
    .meta {{
      font-size: 0.85em;
      color: #666;
      margin-bottom: 12px;
      display: flex;
      gap: 15px;
    }}
    audio {{
      width: 100%;
      margin-bottom: 12px;
      border-radius: 8px;
    }}
    .description {{
      font-size: 0.95em;
      color: #555;
    }}
    .episode-count {{
      text-align: center;
      color: #666;
      margin-bottom: 20px;
      font-size: 0.9em;
    }}
    footer {{
      text-align: center;
      padding: 30px;
      color: #999;
      font-size: 0.85em;
    }}
    footer a {{ color: #666; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      {"<img src='" + escape(show_image) + "' alt='" + escape(name) + "'>" if show_image else ""}
      <h1>{escape(name)}</h1>
      <p>{escape(show_desc)}</p>
      <div class="links">
        <a href="{rss_path}">RSS Feed</a>
        <a href="https://archive.org/details/{identifier}">Archive.org</a>
      </div>
    </header>

    <p class="episode-count">{len(episodes)} episodes</p>

    <main>
{episodes_html}
    </main>

    <footer>
      <p>Audio hosted on <a href="https://archive.org/details/{identifier}">Internet Archive</a></p>
      <p>Part of <a href="https://www.thoughtbubbleaudio.com">Thought Bubble Audio</a></p>
    </footer>
  </div>
</body>
</html>
"""

    index_path = site_dir / 'index.html'
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"  Static site: {index_path}")
    return site_dir


def generate_blogger_import(podcast_config, metadata, output_dir):
    """Generate a Blogger/Blogspot XML import file (Atom format).

    This creates an XML file that can be imported into Blogger via:
    Settings > Other > Import Content
    """
    slug = podcast_config['slug']
    name = podcast_config['name']
    show = metadata['show']
    episodes = metadata['episodes']
    identifier = metadata.get('archive_org_identifier', f'podcast-{slug}')
    archive_base = metadata.get('archive_org_download_base', f'https://archive.org/download/{identifier}')

    blogger_dir = Path(output_dir) / 'blogger'
    blogger_dir.mkdir(parents=True, exist_ok=True)

    entries_xml = ''
    for i, ep in enumerate(episodes):
        title = escape(ep.get('title', 'Untitled'))
        desc = ep.get('description', '')
        pub_date = ep.get('published', '')

        local_file = ep.get('local_filename', '')
        if local_file:
            audio_url = f"{archive_base}/{local_file}"
        else:
            audio_url = ep.get('archive_org_url', ep.get('audio_url', ''))

        # Parse and format date for Atom
        try:
            dt = parse_date(pub_date)
            atom_date = dt.strftime('%Y-%m-%dT%H:%M:%S.000+00:00')
        except (ValueError, TypeError):
            atom_date = datetime.now().strftime('%Y-%m-%dT%H:%M:%S.000+00:00')

        duration = format_duration(ep.get('duration', ''))
        duration_text = f"<p><strong>Duration:</strong> {duration}</p>" if duration else ""

        # Build post content with embedded audio player
        content = f"""<![CDATA[
<div class="podcast-episode">
  {duration_text}
  <audio controls style="width:100%">
    <source src="{audio_url}" type="audio/mpeg">
    <a href="{audio_url}">Download MP3</a>
  </audio>
  <div class="episode-description">{desc}</div>
  <p><a href="{audio_url}">Direct Download (MP3)</a></p>
</div>
]]>"""

        # Blogger import uses a specific Atom format
        entries_xml += f"""
  <entry>
    <id>post-{slug}-{i}</id>
    <published>{atom_date}</published>
    <updated>{atom_date}</updated>
    <category scheme="http://schemas.google.com/g/2005#kind" term="http://schemas.google.com/blogger/2008/kind#post"/>
    <title type="text">{title}</title>
    <content type="html">{content}</content>
    <author>
      <name>{escape(show.get('author', 'Thought Bubble Audio'))}</name>
    </author>
  </entry>
"""

    blogger_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:openSearch="http://a9.com/-/spec/opensearchrss/1.0/"
      xmlns:blogger="http://schemas.google.com/blogger/2008"
      xmlns:georss="http://www.georss.org/georss"
      xmlns:gd="http://schemas.google.com/g/2005"
      xmlns:thr="http://purl.org/syndication/thread/1.0">
  <id>blog-{slug}</id>
  <title type="text">{escape(name)}</title>
  <subtitle type="text">{escape(show.get('description', ''))}</subtitle>
  <author>
    <name>{escape(show.get('author', 'Thought Bubble Audio'))}</name>
  </author>
  <generator>Podcast Migration Tool</generator>
{entries_xml}
</feed>
"""

    blogger_path = blogger_dir / f"{slug}-blogger-import.xml"
    with open(blogger_path, 'w', encoding='utf-8') as f:
        f.write(blogger_xml)
    print(f"  Blogger import: {blogger_path}")
    return blogger_path


def main():
    parser = argparse.ArgumentParser(description='Generate static podcast websites')
    parser.add_argument('--config', default='podcasts.yaml', help='Path to podcast config YAML')
    parser.add_argument('--downloads-dir', default='downloads', help='Directory with downloaded episode metadata')
    parser.add_argument('--output-dir', default='output', help='Directory for generated sites')
    parser.add_argument('--podcast', help='Only process this podcast slug')
    parser.add_argument('--format', choices=['all', 'github-pages', 'blogger'], default='all',
                        help='Output format (default: all)')
    args = parser.parse_args()

    config = load_config(args.config)
    podcasts = config['podcasts']

    if args.podcast:
        podcasts = [p for p in podcasts if p['slug'] == args.podcast]
        if not podcasts:
            print(f"Error: No podcast found with slug '{args.podcast}'")
            sys.exit(1)

    for podcast in podcasts:
        slug = podcast['slug']
        name = podcast['name']
        print(f"\nGenerating site for: {name}")

        metadata = load_metadata(args.downloads_dir, slug)
        if not metadata:
            print(f"  ERROR: No metadata found. Run download_episodes.py first.")
            continue

        if args.format in ('all', 'github-pages'):
            generate_github_pages_site(podcast, metadata, args.output_dir)

        if args.format in ('all', 'blogger'):
            generate_blogger_import(podcast, metadata, args.output_dir)

    # Generate a network landing page
    if args.format in ('all', 'github-pages') and len(podcasts) > 1:
        generate_network_page(podcasts, args.downloads_dir, args.output_dir)

    print("\nDone!")


def generate_network_page(podcasts, downloads_dir, output_dir):
    """Generate a landing page for the entire podcast network."""
    print(f"\nGenerating network landing page...")
    site_dir = Path(output_dir) / 'sites'
    site_dir.mkdir(parents=True, exist_ok=True)

    cards_html = ''
    for podcast in podcasts:
        slug = podcast['slug']
        name = podcast['name']
        metadata = load_metadata(downloads_dir, slug)
        if not metadata:
            continue

        show = metadata['show']
        desc = show.get('description', podcast.get('description', ''))
        image = show.get('image', '')
        ep_count = len(metadata.get('episodes', []))

        image_html = f'<img src="{escape(image)}" alt="{escape(name)}">' if image else ''

        cards_html += f"""
      <a href="{slug}/index.html" class="card">
        {image_html}
        <div class="card-body">
          <h2>{escape(name)}</h2>
          <p>{escape(desc[:150])}</p>
          <span class="ep-count">{ep_count} episodes</span>
        </div>
      </a>
"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Thought Bubble Audio: Podcasts For The Modern Geek</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f5f5f5;
      color: #333;
    }}
    .container {{ max-width: 900px; margin: 0 auto; padding: 20px; }}
    header {{
      text-align: center;
      padding: 50px 20px;
      background: linear-gradient(135deg, #1a1a2e, #16213e);
      color: white;
      border-radius: 12px;
      margin-bottom: 30px;
    }}
    header h1 {{ font-size: 2em; margin-bottom: 10px; }}
    header p {{ opacity: 0.9; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
      gap: 20px;
    }}
    .card {{
      background: white;
      border-radius: 12px;
      overflow: hidden;
      text-decoration: none;
      color: inherit;
      box-shadow: 0 1px 3px rgba(0,0,0,0.1);
      transition: transform 0.2s, box-shadow 0.2s;
    }}
    .card:hover {{
      transform: translateY(-2px);
      box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    }}
    .card img {{
      width: 100%;
      aspect-ratio: 1;
      object-fit: cover;
    }}
    .card-body {{ padding: 16px; }}
    .card h2 {{ font-size: 1.1em; margin-bottom: 6px; color: #1a1a2e; }}
    .card p {{ font-size: 0.85em; color: #666; margin-bottom: 8px; }}
    .ep-count {{ font-size: 0.8em; color: #999; }}
    footer {{ text-align: center; padding: 30px; color: #999; font-size: 0.85em; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Thought Bubble Audio</h1>
      <p>Podcasts For The Modern Geek</p>
    </header>
    <div class="grid">
{cards_html}
    </div>
    <footer>
      <p>Audio preserved on <a href="https://archive.org">Internet Archive</a></p>
    </footer>
  </div>
</body>
</html>
"""

    index_path = site_dir / 'index.html'
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"  Network page: {index_path}")


if __name__ == '__main__':
    main()
