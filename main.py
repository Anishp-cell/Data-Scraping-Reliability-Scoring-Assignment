"""
Multi-Source Data Scraper - Main Orchestrator
===============================================
Orchestrates blog, YouTube, and PubMed scrapers, applies trust scoring,
and saves structured JSON output.

Usage:
    python main.py
"""

import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Fix Windows console encoding for Unicode output
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(name)-20s | %(message)s',
    datefmt='%H:%M:%S',
)
logger = logging.getLogger(__name__)

# Project root
PROJECT_ROOT = Path(__file__).parent
OUTPUT_DIR = PROJECT_ROOT / 'output'


def ensure_output_dir():
    """Create output directory if it doesn't exist."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    logger.info(f"Output directory: {OUTPUT_DIR}")


def save_json(data, filename: str):
    """Save data to a JSON file in the output directory."""
    filepath = OUTPUT_DIR / filename
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    logger.info(f"Saved: {filepath} ({len(json.dumps(data, default=str))} chars)")


def print_banner():
    """Print a startup banner."""
    banner = """
+--------------------------------------------------------------+
|         Multi-Source Data Scraper & Trust Scorer              |
|                        v1.0.0                                |
+--------------------------------------------------------------+
|  Sources: 3 Blogs | 2 YouTube Videos | 1 PubMed Article     |
|  Output:  Structured JSON with trust scores                  |
+--------------------------------------------------------------+
    """
    print(banner)


def print_summary(all_sources):
    """Print a formatted summary table of scraped results."""
    print("\n" + "=" * 80)
    print(f"{'SCRAPING SUMMARY':^80}")
    print("=" * 80)
    print(f"{'#':<4} {'Type':<10} {'Trust':<10} {'Chunks':<8} {'Tags':<6} {'Title':<40}")
    print("-" * 80)

    for i, src in enumerate(all_sources, 1):
        title = src.get('title', src.get('source_url', 'N/A'))[:38]
        trust = src.get('trust_score', 0)
        chunks = len(src.get('content_chunks', []))
        tags = len(src.get('topic_tags', []))
        src_type = src.get('source_type', '?')

        if trust >= 0.7:
            trust_str = f"{trust:.3f} [OK]"
        elif trust >= 0.5:
            trust_str = f"{trust:.3f} [--]"
        else:
            trust_str = f"{trust:.3f} [!!]"

        print(f"{i:<4} {src_type:<10} {trust_str:<10} {chunks:<8} {tags:<6} {title}")

    # Print abuse flags if any
    flagged = [s for s in all_sources if s.get('abuse_flags')]
    if flagged:
        print("\n!! ABUSE FLAGS DETECTED:")
        for src in flagged:
            title = src.get('title', src.get('source_url', ''))[:50]
            for flag in src['abuse_flags']:
                print(f"   [{title}] -> {flag}")

    print("=" * 80)


def main():
    """Main orchestrator: scrape all sources, score, and save."""
    print_banner()
    start_time = time.time()
    ensure_output_dir()

    all_sources = []

    # --- Phase 1: Scrape Blogs ---
    print("\n[1/3] Scraping Blog Posts...")
    try:
        from scraper.blog_scraper import scrape_all_blogs
        blog_results = scrape_all_blogs()
        all_sources.extend(blog_results)
        logger.info(f"Blog scraping complete: {len(blog_results)} posts")
    except Exception as e:
        logger.error(f"Blog scraping failed: {e}", exc_info=True)
        blog_results = []

    # --- Phase 2: Scrape YouTube ---
    print("\n[2/3] Scraping YouTube Videos...")
    try:
        from scraper.youtube_scraper import scrape_all_youtube
        youtube_results = scrape_all_youtube()
        all_sources.extend(youtube_results)
        logger.info(f"YouTube scraping complete: {len(youtube_results)} videos")
    except Exception as e:
        logger.error(f"YouTube scraping failed: {e}", exc_info=True)
        youtube_results = []

    # --- Phase 3: Scrape PubMed ---
    print("\n[3/3] Scraping PubMed Articles...")
    try:
        from scraper.pubmed_scraper import scrape_all_pubmed
        pubmed_results = scrape_all_pubmed()
        all_sources.extend(pubmed_results)
        logger.info(f"PubMed scraping complete: {len(pubmed_results)} articles")
    except Exception as e:
        logger.error(f"PubMed scraping failed: {e}", exc_info=True)
        pubmed_results = []

    # --- Phase 4: Apply Trust Scores ---
    print("\n[*] Calculating Trust Scores...")
    try:
        from scoring.trust_score import apply_trust_scores
        all_sources = apply_trust_scores(all_sources)
        logger.info("Trust scoring complete")
    except Exception as e:
        logger.error(f"Trust scoring failed: {e}", exc_info=True)

    # --- Phase 5: Save Results ---
    print("\n[*] Saving Results...")

    # Save individual files
    if blog_results:
        save_json(blog_results, 'blogs.json')
    if youtube_results:
        save_json(youtube_results, 'youtube.json')
    if pubmed_results:
        save_json(pubmed_results, 'pubmed.json')

    # Save combined file
    save_json(all_sources, 'scraped_data.json')

    # --- Summary ---
    elapsed = time.time() - start_time
    print_summary(all_sources)

    print(f"\n[DONE] Pipeline complete in {elapsed:.1f}s")
    print(f"   Total sources scraped: {len(all_sources)}")
    print(f"   Output directory: {OUTPUT_DIR}")
    print(f"   Combined file: {OUTPUT_DIR / 'scraped_data.json'}")

    return all_sources


if __name__ == '__main__':
    main()
