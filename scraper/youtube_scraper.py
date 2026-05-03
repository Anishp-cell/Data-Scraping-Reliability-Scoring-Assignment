"""
YouTube Scraper
================
Extracts video metadata and transcripts from YouTube videos using yt-dlp
for metadata and youtube-transcript-api for transcripts. No API key required.
"""

import logging
import re
from typing import Dict, List, Optional

from utils.chunking import chunk_content, chunk_transcript
from utils.tagging import extract_topic_tags

logger = logging.getLogger(__name__)

DEFAULT_YOUTUBE_URLS = [
    "https://www.youtube.com/watch?v=hJP5GqnTrNo",  # AI in Healthcare
    "https://www.youtube.com/watch?v=2ePf9rue1Ao",  # Machine Learning Basics
]

BACKUP_YOUTUBE_URLS = [
    "https://www.youtube.com/watch?v=Gfr50f6ZBvo",
    "https://www.youtube.com/watch?v=ukzFI9rgwfU",
]


def _extract_video_id(url: str) -> Optional[str]:
    """Extract video ID from various YouTube URL formats."""
    patterns = [
        r'(?:v=|/v/|youtu\.be/)([a-zA-Z0-9_-]{11})',
        r'(?:embed/)([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def _get_transcript(video_id: str) -> Optional[list]:
    """Fetch transcript for a YouTube video, trying multiple languages."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        ytt_api = YouTubeTranscriptApi()
        transcript = ytt_api.fetch(video_id, languages=['en', 'en-US', 'en-GB'])
        # Convert FetchedTranscript to list of dicts
        entries = []
        for snippet in transcript:
            entries.append({
                'text': snippet.text if hasattr(snippet, 'text') else str(snippet),
                'start': snippet.start if hasattr(snippet, 'start') else 0,
                'duration': snippet.duration if hasattr(snippet, 'duration') else 0,
            })
        return entries
    except Exception as e:
        logger.warning(f"Transcript not available for {video_id}: {e}")
        return None


def _get_metadata_yt_dlp(url: str) -> Optional[Dict]:
    """Extract video metadata using yt-dlp (no download, just info)."""
    try:
        import yt_dlp
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'extract_flat': False,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return {
                'title': info.get('title', 'Untitled'),
                'channel': info.get('channel', info.get('uploader', 'Unknown')),
                'upload_date': info.get('upload_date', 'Unknown'),
                'description': info.get('description', ''),
                'view_count': info.get('view_count', 0),
                'like_count': info.get('like_count', 0),
                'duration': info.get('duration', 0),
                'tags': info.get('tags', []),
                'categories': info.get('categories', []),
            }
    except Exception as e:
        logger.error(f"yt-dlp metadata extraction failed for {url}: {e}")
        return None


def scrape_youtube(url: str) -> Optional[Dict]:
    """Scrape a single YouTube video for metadata and transcript."""
    logger.info(f"Scraping YouTube: {url}")

    video_id = _extract_video_id(url)
    if not video_id:
        logger.error(f"Could not extract video ID from {url}")
        return None

    # Get metadata via yt-dlp
    meta = _get_metadata_yt_dlp(url)
    if not meta:
        logger.error(f"Failed to get metadata for {url}")
        return None

    # Get transcript
    transcript_entries = _get_transcript(video_id)

    # Build content chunks
    if transcript_entries:
        content_chunks = chunk_transcript(transcript_entries)
        full_text = ' '.join(e.get('text', '') for e in transcript_entries)
    else:
        # Fallback: chunk the description
        full_text = meta.get('description', '')
        content_chunks = chunk_content(full_text) if full_text else ["No transcript available"]

    # Format upload date from YYYYMMDD to YYYY-MM-DD
    raw_date = meta.get('upload_date', 'Unknown')
    if raw_date and raw_date != 'Unknown' and len(raw_date) == 8:
        published_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
    else:
        published_date = raw_date

    title = meta.get('title', 'Untitled')
    topic_tags = extract_topic_tags(full_text, title=title)

    # Supplement with yt-dlp tags if our extraction is sparse
    if len(topic_tags) < 3 and meta.get('tags'):
        for tag in meta['tags'][:5]:
            if tag and tag.lower() not in [t.lower() for t in topic_tags]:
                topic_tags.append(tag)
            if len(topic_tags) >= 8:
                break

    return {
        "source_url": url,
        "source_type": "youtube",
        "title": title,
        "description": meta.get('description', '')[:500],
        "author": meta.get('channel', 'Unknown'),
        "published_date": published_date,
        "language": "en",
        "region": "US",
        "topic_tags": topic_tags[:8],
        "trust_score": 0.0,
        "content_chunks": content_chunks,
        "metadata": {
            "view_count": meta.get('view_count', 0),
            "like_count": meta.get('like_count', 0),
            "duration_seconds": meta.get('duration', 0),
            "has_transcript": transcript_entries is not None,
        }
    }


def scrape_all_youtube(urls: Optional[List[str]] = None) -> List[Dict]:
    """Scrape multiple YouTube videos with backup fallbacks."""
    target_urls = urls or DEFAULT_YOUTUBE_URLS
    results = []
    for url in target_urls:
        result = scrape_youtube(url)
        if result:
            results.append(result)
    if len(results) < 2:
        used = {r['source_url'] for r in results}
        for backup in BACKUP_YOUTUBE_URLS:
            if backup not in used and len(results) < 2:
                result = scrape_youtube(backup)
                if result:
                    results.append(result)
    logger.info(f"Scraped {len(results)} YouTube videos total")
    return results
