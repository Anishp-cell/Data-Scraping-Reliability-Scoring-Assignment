"""
Blog Scraper
=============
Extracts structured content and metadata from blog posts using trafilatura
for content extraction and BeautifulSoup as a metadata fallback.
"""

import json
import logging
import re
from typing import Dict, List, Optional

import requests
import trafilatura
from bs4 import BeautifulSoup
from langdetect import detect, LangDetectException

from utils.chunking import chunk_content
from utils.tagging import extract_topic_tags

logger = logging.getLogger(__name__)

DEFAULT_BLOG_URLS = [
    "https://www.who.int/news-room/feature-stories/detail/who-outlines-considerations-for-regulation-of-artificial-intelligence-for-health",
    "https://healthitanalytics.com/news/how-healthcare-organizations-are-preparing-for-ai-governance",
    "https://www.wired.com/story/artificial-intelligence-revolutionize-healthcare/",
]

BACKUP_BLOG_URLS = [
    "https://blog.google/technology/health/how-ai-can-strengthen-body-health-understanding/",
    "https://www.ibm.com/think/topics/artificial-intelligence-in-healthcare",
    "https://news.microsoft.com/source/features/ai/how-ai-is-transforming-healthcare/",
    "https://www.nature.com/articles/s41746-023-00879-8",
]


HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
}


def scrape_blog(url: str) -> Optional[Dict]:
    """Scrape a single blog post and return structured data."""
    logger.info(f"Scraping blog: {url}")
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        html = response.text
    except requests.RequestException as e:
        logger.error(f"Failed to fetch {url}: {e}")
        return None

    content = trafilatura.extract(html, include_comments=False, include_tables=True, favor_recall=True)
    if not content:
        content = _fallback_content(html)
    if not content:
        logger.error(f"No content extracted from {url}")
        return None

    metadata = trafilatura.extract_metadata(html)
    soup = BeautifulSoup(html, 'lxml')
    title = _get_title(metadata, soup)
    language = _detect_lang(content)

    return {
        "source_url": url,
        "source_type": "blog",
        "title": title,
        "description": _get_description(metadata, soup),
        "author": _get_author(metadata, soup),
        "published_date": _get_date(metadata, soup),
        "language": language,
        "region": _infer_region(url, language),
        "topic_tags": extract_topic_tags(content, title=title),
        "trust_score": 0.0,
        "content_chunks": chunk_content(content),
    }


def scrape_all_blogs(urls: Optional[List[str]] = None) -> List[Dict]:
    """Scrape multiple blogs with backup fallbacks to reach 3 results."""
    target_urls = urls or DEFAULT_BLOG_URLS
    results = []
    for url in target_urls:
        result = scrape_blog(url)
        if result:
            results.append(result)
    if len(results) < 3:
        used = {r['source_url'] for r in results}
        for backup_url in BACKUP_BLOG_URLS:
            if backup_url not in used and len(results) < 3:
                result = scrape_blog(backup_url)
                if result:
                    results.append(result)
    logger.info(f"Scraped {len(results)} blog posts total")
    return results


def _get_author(metadata, soup):
    if metadata and metadata.author:
        return metadata.author
    for name in ['author', 'article:author', 'dc.creator']:
        tag = soup.find('meta', attrs={'name': name}) or soup.find('meta', attrs={'property': name})
        if tag and tag.get('content'):
            return tag['content'].strip()
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            ld = json.loads(script.string)
            if isinstance(ld, list): ld = ld[0]
            af = ld.get('author', {})
            if isinstance(af, dict): return af.get('name', 'Unknown')
            if isinstance(af, list) and af:
                return af[0].get('name', 'Unknown') if isinstance(af[0], dict) else str(af[0])
        except Exception:
            continue
    return "Unknown"


def _get_date(metadata, soup):
    if metadata and metadata.date:
        return metadata.date
    for name in ['article:published_time', 'datePublished', 'date', 'DC.date.issued']:
        tag = soup.find('meta', attrs={'property': name}) or soup.find('meta', attrs={'name': name})
        if tag and tag.get('content'):
            return tag['content'].strip()[:10]
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            ld = json.loads(script.string)
            if isinstance(ld, list): ld = ld[0]
            dp = ld.get('datePublished', '')
            if dp: return str(dp)[:10]
        except Exception:
            continue
    return "Unknown"


def _get_title(metadata, soup):
    if metadata and metadata.title:
        return metadata.title
    og = soup.find('meta', attrs={'property': 'og:title'})
    if og and og.get('content'):
        return og['content'].strip()
    t = soup.find('title')
    if t: return t.get_text(strip=True)
    h1 = soup.find('h1')
    if h1: return h1.get_text(strip=True)
    return "Untitled"


def _get_description(metadata, soup):
    if metadata and metadata.description:
        return metadata.description
    for attr in [{'name': 'description'}, {'property': 'og:description'}]:
        tag = soup.find('meta', attrs=attr)
        if tag and tag.get('content'):
            return tag['content'].strip()
    return ""


def _fallback_content(html):
    soup = BeautifulSoup(html, 'lxml')
    for tag_name in ['script', 'style', 'nav', 'footer', 'header', 'aside']:
        for tag in soup.find_all(tag_name):
            tag.decompose()
    for selector in [soup.find('article'), soup.find('main')]:
        if selector:
            text = selector.get_text(separator='\n\n', strip=True)
            if len(text) > 200: return text
    paras = soup.find_all('p')
    text = '\n\n'.join(p.get_text(strip=True) for p in paras if len(p.get_text(strip=True)) > 50)
    return text if len(text) > 200 else None


def _detect_lang(text):
    try:
        return detect(text[:5000])
    except LangDetectException:
        return "en"


def _infer_region(url, language):
    for domain, region in {'who.int': 'International', 'google.com': 'US', '.gov': 'US',
                           '.edu': 'US', 'microsoft.com': 'US', 'ibm.com': 'US'}.items():
        if domain in url.lower():
            return region
    return {'en': 'US/UK', 'es': 'ES/LATAM', 'fr': 'FR', 'de': 'DE', 'zh': 'CN'}.get(language, "Unknown")
