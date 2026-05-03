"""
Trust Score System
===================
Calculates content reliability scores based on multiple credibility factors.
Score range: 0.0 (unreliable) to 1.0 (highly trustworthy).

Formula:
    Trust Score = (
        0.25 × author_credibility +
        0.20 × citation_score +
        0.25 × domain_authority +
        0.15 × recency_score +
        0.15 × medical_disclaimer_score
    )
"""

import logging
import math
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# ─── Configuration ───────────────────────────────────────────────────────────

WEIGHTS = {
    'author_credibility': 0.25,
    'citation_score': 0.20,
    'domain_authority': 0.25,
    'recency': 0.15,
    'medical_disclaimer': 0.15,
}

# Known credible organizations and authors
KNOWN_ORGANIZATIONS = frozenset({
    'who', 'world health organization', 'nih', 'national institutes of health',
    'cdc', 'centers for disease control', 'fda', 'google', 'google health',
    'microsoft', 'ibm', 'stanford', 'mit', 'harvard', 'mayo clinic',
    'johns hopkins', 'nature', 'the lancet', 'nejm', 'bmj', 'pubmed',
    'ncbi', 'ieee', 'acm', 'ted', 'tedx',
})

# Domain authority tiers
DOMAIN_TIERS = {
    # Tier 1: Government and academic (.gov, .edu, WHO)
    'tier1': {
        'domains': ['.gov', '.edu', 'who.int', 'nih.gov', 'cdc.gov', 'fda.gov',
                    'ncbi.nlm.nih.gov', 'pubmed.ncbi.nlm.nih.gov'],
        'score': 1.0,
    },
    # Tier 2: Major tech companies and established institutions
    'tier2': {
        'domains': ['google.com', 'blog.google', 'microsoft.com', 'ibm.com',
                    'stanford.edu', 'mit.edu', 'harvard.edu', 'mayoclinic.org',
                    'nature.com', 'thelancet.com', 'nejm.org', 'bmj.com',
                    'ieee.org', 'acm.org', 'ted.com'],
        'score': 0.85,
    },
    # Tier 3: Known tech/health media
    'tier3': {
        'domains': ['healthitanalytics.com', 'healthcareitnews.com', 'statnews.com',
                    'wired.com', 'arstechnica.com', 'techcrunch.com', 'youtube.com',
                    'medium.com', 'towardsdatascience.com', 'forbes.com'],
        'score': 0.65,
    },
}

# Medical disclaimer keywords
DISCLAIMER_KEYWORDS = [
    'medical disclaimer', 'not medical advice', 'consult your doctor',
    'consult a healthcare', 'professional medical advice', 'disclaimer',
    'for informational purposes only', 'not a substitute for',
    'seek professional', 'medical professional', 'health disclaimer',
]

# Health-related topic keywords that trigger disclaimer checking
HEALTH_TOPIC_KEYWORDS = [
    'health', 'medical', 'clinical', 'patient', 'disease', 'treatment',
    'diagnosis', 'therapy', 'drug', 'medicine', 'healthcare', 'hospital',
    'symptom', 'prescription', 'pharmaceutical', 'surgery', 'cancer',
    'diabetes', 'cardiac', 'mental health', 'nutrition', 'wellness',
]


def calculate_trust_score(source_data: Dict) -> Dict:
    """
    Calculate the trust score for a scraped source and return detailed breakdown.

    Args:
        source_data: Structured dict from a scraper (must have source_url,
                     source_type, author, published_date, content_chunks, etc.)

    Returns:
        Dict with 'trust_score' (float) and 'score_breakdown' (dict of sub-scores)
    """
    url = source_data.get('source_url', '')
    source_type = source_data.get('source_type', '')
    author = source_data.get('author', 'Unknown')
    published_date = source_data.get('published_date', 'Unknown')
    content = ' '.join(source_data.get('content_chunks', []))
    topic_tags = source_data.get('topic_tags', [])

    # Calculate each sub-score
    auth_score = _author_credibility_score(author, source_type)
    cite_score = _citation_score(source_data)
    domain_score = _domain_authority_score(url)
    recency = _recency_score(published_date)
    disclaimer = _medical_disclaimer_score(content, topic_tags, source_type)

    # Weighted combination
    trust_score = (
        WEIGHTS['author_credibility'] * auth_score +
        WEIGHTS['citation_score'] * cite_score +
        WEIGHTS['domain_authority'] * domain_score +
        WEIGHTS['recency'] * recency +
        WEIGHTS['medical_disclaimer'] * disclaimer
    )

    # Clamp to [0, 1]
    trust_score = max(0.0, min(1.0, round(trust_score, 3)))

    breakdown = {
        'author_credibility': round(auth_score, 3),
        'citation_score': round(cite_score, 3),
        'domain_authority': round(domain_score, 3),
        'recency': round(recency, 3),
        'medical_disclaimer': round(disclaimer, 3),
        'weights': WEIGHTS,
    }

    logger.info(f"Trust score for {url}: {trust_score} | Breakdown: {breakdown}")

    return {
        'trust_score': trust_score,
        'score_breakdown': breakdown,
    }


# ─── Sub-Score Calculators ───────────────────────────────────────────────────


def _author_credibility_score(author: str, source_type: str) -> float:
    """
    Score author credibility based on recognition and source type.

    Rules:
    - Known organization → 1.0
    - Named author on PubMed → 0.85 (peer-reviewed context)
    - Named author on other sources → 0.7
    - Anonymous/Unknown → 0.3
    """
    if not author or author.strip().lower() in ('unknown', 'anonymous', ''):
        return 0.3

    author_lower = author.lower().strip()

    # Check against known organizations
    for org in KNOWN_ORGANIZATIONS:
        if org in author_lower:
            return 1.0

    # Named author in peer-reviewed context
    if source_type == 'pubmed':
        return 0.85

    # Named author on other platforms
    return 0.7


def _citation_score(source_data: Dict) -> float:
    """
    Score based on citation count or engagement metrics.

    - PubMed: Use citation count if available, otherwise default based on journal
    - YouTube: Use view count as a proxy for credibility (logarithmic scale)
    - Blogs: Default score (no citation data available without external API)
    """
    source_type = source_data.get('source_type', '')
    metadata = source_data.get('metadata', {})

    if source_type == 'pubmed':
        # PubMed articles inherently have peer-review citations
        # Without citation API, assign high base score for being peer-reviewed
        return 0.8

    elif source_type == 'youtube':
        view_count = metadata.get('view_count', 0)
        if view_count > 0:
            # Logarithmic mapping: 1K views → 0.4, 100K → 0.6, 1M → 0.8, 10M → 1.0
            log_views = math.log10(max(view_count, 1))
            return min(1.0, max(0.2, log_views / 7.0))
        return 0.3

    elif source_type == 'blog':
        # No citation data; assign moderate default
        return 0.5

    return 0.5


def _domain_authority_score(url: str) -> float:
    """
    Score domain authority based on tiered domain classification.

    Abuse prevention: Unknown domains are penalized to prevent
    SEO spam blogs from getting high scores.
    """
    if not url:
        return 0.3

    url_lower = url.lower()

    # Check each tier
    for tier_name, tier_data in DOMAIN_TIERS.items():
        for domain in tier_data['domains']:
            if domain in url_lower:
                return tier_data['score']

    # Unknown domain — penalized
    return 0.35


def _recency_score(published_date: str) -> float:
    """
    Score content recency with exponential decay for older content.

    Abuse prevention: Strongly penalizes outdated information to
    prevent stale content from ranking highly.

    Scale:
    - < 6 months → 1.0
    - 6-12 months → 0.9
    - 1-2 years → 0.75
    - 2-3 years → 0.55
    - 3-5 years → 0.35
    - > 5 years → 0.2
    - Unknown date → 0.4
    """
    if not published_date or published_date == 'Unknown':
        return 0.4

    try:
        # Try various date formats
        for fmt in ['%Y-%m-%d', '%Y-%m', '%Y', '%Y/%m/%d', '%d-%m-%Y']:
            try:
                pub_dt = datetime.strptime(published_date[:10], fmt)
                break
            except ValueError:
                continue
        else:
            return 0.4

        days_old = (datetime.now() - pub_dt).days

        if days_old < 0:
            return 1.0  # Future date (pre-publication)
        elif days_old <= 180:
            return 1.0
        elif days_old <= 365:
            return 0.9
        elif days_old <= 730:
            return 0.75
        elif days_old <= 1095:
            return 0.55
        elif days_old <= 1825:
            return 0.35
        else:
            return 0.2

    except Exception:
        return 0.4


def _medical_disclaimer_score(content: str, topic_tags: List[str], source_type: str) -> float:
    """
    Score based on presence of medical disclaimers in health-related content.

    Abuse prevention: Penalizes health/medical content that lacks proper
    disclaimers, which is a red flag for misleading information.

    Rules:
    - Non-health content → 0.7 (neutral, not penalized)
    - Health content WITH disclaimer → 1.0
    - Health content WITHOUT disclaimer on pubmed → 0.9 (peer-reviewed exempt)
    - Health content WITHOUT disclaimer → 0.3 (penalized)
    """
    # Check if content is health-related
    content_lower = content.lower()
    tags_lower = ' '.join(t.lower() for t in topic_tags)
    combined = content_lower + ' ' + tags_lower

    is_health_related = any(kw in combined for kw in HEALTH_TOPIC_KEYWORDS)

    if not is_health_related:
        return 0.7  # Neutral score for non-health content

    # Check for disclaimer presence
    has_disclaimer = any(dk in content_lower for dk in DISCLAIMER_KEYWORDS)

    if has_disclaimer:
        return 1.0

    # PubMed articles are peer-reviewed, less need for explicit disclaimer
    if source_type == 'pubmed':
        return 0.9

    # Health content without disclaimer — penalized
    return 0.3


# ─── Abuse Prevention Analysis ──────────────────────────────────────────────


def detect_abuse_flags(source_data: Dict) -> List[str]:
    """
    Analyze a source for potential abuse/manipulation indicators.

    Returns a list of warning flags for manual review.
    """
    flags = []
    url = source_data.get('source_url', '')
    author = source_data.get('author', '')
    content = ' '.join(source_data.get('content_chunks', []))
    topic_tags = source_data.get('topic_tags', [])

    # Flag 1: Anonymous author on health content
    if author.lower() in ('unknown', 'anonymous', ''):
        is_health = any(kw in ' '.join(topic_tags).lower() for kw in HEALTH_TOPIC_KEYWORDS)
        if is_health:
            flags.append("ANONYMOUS_HEALTH_AUTHOR: Health content with no identifiable author")

    # Flag 2: Unknown/low-authority domain
    domain_score = _domain_authority_score(url)
    if domain_score < 0.5:
        flags.append(f"LOW_DOMAIN_AUTHORITY: Domain scored {domain_score:.2f}")

    # Flag 3: Missing date on health content
    pub_date = source_data.get('published_date', 'Unknown')
    if pub_date == 'Unknown':
        flags.append("MISSING_DATE: No publication date detected")

    # Flag 4: SEO spam indicators
    if content:
        word_count = len(content.split())
        unique_words = len(set(content.lower().split()))
        if word_count > 100 and unique_words / word_count < 0.3:
            flags.append("LOW_VOCABULARY_DIVERSITY: Possible SEO spam content")

    # Flag 5: Excessive keyword repetition
    if topic_tags and content:
        tag_str = ' '.join(topic_tags).lower()
        for tag in topic_tags:
            tag_lower = tag.lower()
            if len(tag_lower) > 3:
                count = content.lower().count(tag_lower)
                word_count = len(content.split())
                density = count / max(word_count, 1) * 100
                if density > 5:
                    flags.append(f"KEYWORD_STUFFING: '{tag}' appears at {density:.1f}% density")
                    break

    return flags


def apply_trust_scores(sources: List[Dict]) -> List[Dict]:
    """
    Apply trust scores and abuse detection to a list of scraped sources.
    Modifies sources in-place and returns them.
    """
    for source in sources:
        result = calculate_trust_score(source)
        source['trust_score'] = result['trust_score']
        source['score_breakdown'] = result['score_breakdown']
        source['abuse_flags'] = detect_abuse_flags(source)

    return sources
