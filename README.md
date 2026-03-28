# Thought Bubble Audio - Podcast Migration Toolkit

Automated tools to migrate defunct podcasts from Fireside.fm to free hosting:
- **Audio**: Archived on [Internet Archive](https://archive.org) (free, permanent)
- **Website**: Static sites for GitHub Pages, or Blogger/Blogspot XML import
- **RSS Feeds**: Rewritten to point to archive.org audio URLs

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure archive.org credentials (one-time)
# Get keys at: https://archive.org/account/s3.php
ia configure

# Run the full migration pipeline
python migrate.py --all

# Or run with a dry-run first to preview
python migrate.py --all --dry-run
```

## Step-by-Step Usage

### 1. Download Episodes from Fireside.fm

```bash
# Fetch metadata only (no audio download - good for testing)
python migrate.py --download --metadata-only

# Download everything
python migrate.py --download

# Download a single podcast
python migrate.py --download --podcast beer-with-geeks
```

This parses RSS feeds and downloads all MP3 files to `downloads/<slug>/audio/`.

### 2. Upload to archive.org

```bash
# Preview what will be uploaded
python migrate.py --upload --dry-run

# Upload everything
python migrate.py --upload
```

Each podcast becomes one archive.org item (e.g., `https://archive.org/details/podcast-beer-with-geeks`).

**Prerequisites**: Create a free [archive.org account](https://archive.org/account/signup) and [get API keys](https://archive.org/account/s3.php).

### 3. Rewrite RSS Feeds

```bash
python migrate.py --rewrite-rss
```

Generates new RSS XML files in `output/` with audio URLs pointing to archive.org. Submit these to podcast directories (Apple Podcasts, Spotify, etc.) to update where listeners find your episodes.

### 4. Generate Static Websites

```bash
python migrate.py --generate-site
```

Generates:
- `output/sites/` - Static HTML sites with embedded audio players (for GitHub Pages)
- `output/blogger/` - Blogger XML import files (for Blogspot)

## Hosting Options

### Option A: GitHub Pages (Recommended for automation)
1. Push `output/sites/` to a GitHub repository
2. Enable GitHub Pages in repo Settings
3. Point your custom domain via DNS CNAME

### Option B: Blogger/Blogspot
1. Create a blog at [blogger.com](https://www.blogger.com)
2. Go to Settings > Other > Import Content
3. Upload the XML file from `output/blogger/`
4. Point your custom domain via DNS CNAME

## Configuration

Edit `podcasts.yaml` to adjust podcast list, archive.org settings, etc.

```yaml
podcasts:
  - name: "My Podcast"
    slug: "my-podcast"
    fireside_rss: "https://mypodcast.fireside.fm/rss"
    website: "https://www.mypodcast.com/"
    description: "A great podcast"
```

## Directory Structure

```
├── migrate.py              # Main orchestrator
├── podcasts.yaml           # Podcast configuration
├── requirements.txt        # Python dependencies
├── scripts/
│   ├── download_episodes.py  # RSS parser + audio downloader
│   ├── upload_to_archive.py  # archive.org uploader
│   ├── rewrite_rss.py        # RSS feed rewriter
│   └── generate_site.py      # Static site generator
├── downloads/              # Downloaded audio + metadata (git-ignored)
└── output/                 # Generated RSS feeds + sites (git-ignored)
```

## Podcasts

| Podcast | Slug |
|---------|------|
| Academy Rewind | `academy-rewind` |
| Batwoman TV Talk | `batwoman-tv-talk` |
| Beer With Geeks | `beer-with-geeks` |
| Everwood Podcast | `everwood-podcast` |
| Hate Watch With Us | `hate-watch-with-us` |
| Read Up Podcast | `read-up-podcast` |
| Smallville Anthology | `smallville-anthology` |
| Superman TV Talk | `superman-tv-talk` |
