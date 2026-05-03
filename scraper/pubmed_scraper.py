"""
PubMed Scraper
===============
Extracts article metadata and abstracts from PubMed using NCBI E-utilities API.
No API key required for low-volume requests (<=3 req/s).
"""

import logging
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

import requests

from utils.chunking import chunk_content
from utils.tagging import extract_topic_tags

logger = logging.getLogger(__name__)

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

# Target PMID: "The Impact of AI on Healthcare" (Jan 2025, Health Sci Rep)
DEFAULT_PMID = "39763580"

HEADERS = {
    'User-Agent': 'DataScrapingProject/1.0 (Academic Assignment)',
}


def _fetch_article_xml(pmid: str) -> Optional[str]:
    """Fetch article XML from PubMed E-utilities efetch endpoint."""
    params = {
        'db': 'pubmed',
        'id': pmid,
        'retmode': 'xml',
        'rettype': 'abstract',
    }
    try:
        response = requests.get(EFETCH_URL, params=params, headers=HEADERS, timeout=30)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        logger.error(f"Failed to fetch PubMed article {pmid}: {e}")
        return None


def _parse_article_xml(xml_text: str) -> Optional[Dict]:
    """Parse PubMed XML to extract structured article data."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        logger.error(f"XML parse error: {e}")
        return None

    article = root.find('.//PubmedArticle')
    if article is None:
        logger.error("No PubmedArticle element found in XML")
        return None

    medline = article.find('.//MedlineCitation')
    art_elem = medline.find('.//Article') if medline is not None else None

    if art_elem is None:
        logger.error("No Article element found")
        return None

    # Title
    title_elem = art_elem.find('.//ArticleTitle')
    title = _get_element_text(title_elem) if title_elem is not None else "Untitled"

    # Authors
    authors = []
    author_list = art_elem.find('.//AuthorList')
    if author_list is not None:
        for author in author_list.findall('Author'):
            last = author.find('LastName')
            first = author.find('ForeName')
            if last is not None:
                name = last.text or ""
                if first is not None and first.text:
                    name = f"{first.text} {name}"
                authors.append(name.strip())

    # Journal
    journal_elem = art_elem.find('.//Journal/Title')
    journal = journal_elem.text if journal_elem is not None else "Unknown Journal"

    # Publication Date
    pub_date = _extract_pub_date(art_elem)

    # Abstract
    abstract_elem = art_elem.find('.//Abstract')
    abstract_parts = []
    if abstract_elem is not None:
        for abs_text in abstract_elem.findall('AbstractText'):
            label = abs_text.get('Label', '')
            text = _get_element_text(abs_text)
            if text:
                if label:
                    abstract_parts.append(f"{label}: {text}")
                else:
                    abstract_parts.append(text)

    abstract = '\n\n'.join(abstract_parts)

    # MeSH Terms (for topic tagging enrichment)
    mesh_terms = []
    mesh_list = medline.find('.//MeshHeadingList') if medline is not None else None
    if mesh_list is not None:
        for mesh in mesh_list.findall('.//DescriptorName'):
            if mesh.text:
                mesh_terms.append(mesh.text)

    # Keywords
    keyword_list = medline.find('.//KeywordList') if medline is not None else None
    keywords = []
    if keyword_list is not None:
        for kw in keyword_list.findall('Keyword'):
            if kw.text:
                keywords.append(kw.text)

    return {
        'title': title,
        'authors': authors,
        'journal': journal,
        'pub_date': pub_date,
        'abstract': abstract,
        'mesh_terms': mesh_terms,
        'keywords': keywords,
    }


def _get_element_text(elem) -> str:
    """Get all text content from an XML element, including mixed content."""
    return ''.join(elem.itertext()).strip() if elem is not None else ""


def _extract_pub_date(art_elem) -> str:
    """Extract publication date from Article element."""
    # Try ArticleDate first (electronic publication)
    art_date = art_elem.find('.//ArticleDate')
    if art_date is not None:
        year = art_date.find('Year')
        month = art_date.find('Month')
        day = art_date.find('Day')
        if year is not None:
            parts = [year.text]
            if month is not None: parts.append(month.text.zfill(2))
            if day is not None: parts.append(day.text.zfill(2))
            return '-'.join(parts)

    # Fallback: Journal PubDate
    pub_date = art_elem.find('.//Journal/JournalIssue/PubDate')
    if pub_date is not None:
        year = pub_date.find('Year')
        month = pub_date.find('Month')
        if year is not None:
            date_str = year.text
            if month is not None:
                date_str += f"-{month.text}"
            return date_str

    return "Unknown"


def scrape_pubmed(pmid: str = None) -> Optional[Dict]:
    """
    Scrape a PubMed article by PMID and return structured data.
    
    Args:
        pmid: PubMed article ID. Uses default if not provided.
    
    Returns:
        Structured dict matching the output schema, or None on failure.
    """
    pmid = pmid or DEFAULT_PMID
    logger.info(f"Scraping PubMed article: PMID {pmid}")

    xml_text = _fetch_article_xml(pmid)
    if not xml_text:
        return None

    parsed = _parse_article_xml(xml_text)
    if not parsed:
        return None

    # Build author string
    authors = parsed['authors']
    if len(authors) > 3:
        author_str = f"{authors[0]}, {authors[1]}, {authors[2]} et al."
    elif authors:
        author_str = ', '.join(authors)
    else:
        author_str = "Unknown"

    # Content chunks from abstract
    abstract = parsed['abstract']
    content_chunks = chunk_content(abstract) if abstract else ["Abstract not available"]

    # Topic tags: combine RAKE extraction with MeSH terms and keywords
    topic_tags = extract_topic_tags(abstract, title=parsed['title'])

    # Enrich with MeSH terms and article keywords
    existing_lower = {t.lower() for t in topic_tags}
    for term in (parsed.get('mesh_terms', []) + parsed.get('keywords', []))[:10]:
        if term.lower() not in existing_lower and len(topic_tags) < 10:
            topic_tags.append(term)
            existing_lower.add(term.lower())

    source_url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"

    return {
        "source_url": source_url,
        "source_type": "pubmed",
        "title": parsed['title'],
        "description": abstract[:300] + "..." if len(abstract) > 300 else abstract,
        "author": author_str,
        "published_date": parsed['pub_date'],
        "language": "en",
        "region": "International",
        "topic_tags": topic_tags[:10],
        "trust_score": 0.0,
        "content_chunks": content_chunks,
        "metadata": {
            "journal": parsed['journal'],
            "all_authors": authors,
            "mesh_terms": parsed.get('mesh_terms', []),
            "pmid": pmid,
        }
    }


def scrape_all_pubmed(pmids: Optional[List[str]] = None) -> List[Dict]:
    """Scrape one or more PubMed articles."""
    target_pmids = pmids or [DEFAULT_PMID]
    results = []
    for pmid in target_pmids:
        result = scrape_pubmed(pmid)
        if result:
            results.append(result)
    logger.info(f"Scraped {len(results)} PubMed articles total")
    return results
