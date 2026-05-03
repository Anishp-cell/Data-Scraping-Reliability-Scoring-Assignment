"""
Automatic Topic Tagging Utility
================================
Extracts topic keywords from text content using RAKE (Rapid Automatic Keyword Extraction).
Runs entirely offline — no external API calls required.
"""

import re
import string
from collections import Counter
from typing import List


# Common English stop words for RAKE filtering
STOP_WORDS = frozenset({
    'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', 'your',
    'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself', 'she', 'her',
    'hers', 'herself', 'it', 'its', 'itself', 'they', 'them', 'their', 'theirs',
    'themselves', 'what', 'which', 'who', 'whom', 'this', 'that', 'these', 'those',
    'am', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
    'having', 'do', 'does', 'did', 'doing', 'a', 'an', 'the', 'and', 'but', 'if',
    'or', 'because', 'as', 'until', 'while', 'of', 'at', 'by', 'for', 'with',
    'about', 'against', 'between', 'through', 'during', 'before', 'after', 'above',
    'below', 'to', 'from', 'up', 'down', 'in', 'out', 'on', 'off', 'over', 'under',
    'again', 'further', 'then', 'once', 'here', 'there', 'when', 'where', 'why',
    'how', 'all', 'both', 'each', 'few', 'more', 'most', 'other', 'some', 'such',
    'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 's',
    't', 'can', 'will', 'just', 'don', 'should', 'now', 'd', 'll', 'm', 'o', 're',
    've', 'y', 'ain', 'aren', 'couldn', 'didn', 'doesn', 'hadn', 'hasn', 'haven',
    'isn', 'ma', 'mightn', 'mustn', 'needn', 'shan', 'shouldn', 'wasn', 'weren',
    'won', 'wouldn', 'also', 'could', 'would', 'may', 'might', 'shall', 'must',
    'need', 'use', 'used', 'using', 'one', 'two', 'new', 'first', 'last', 'well',
    'like', 'even', 'many', 'much', 'still', 'way', 'take', 'come', 'make', 'get',
    'go', 'see', 'know', 'say', 'said', 'also', 'however', 'since', 'therefore',
    'thus', 'although', 'though', 'yet', 'already', 'always', 'never', 'often',
    'sometimes', 'usually', 'rather', 'quite', 'really', 'perhaps', 'within',
    'without', 'into', 'upon', 'another', 'every', 'either', 'neither', 'whether',
    'among', 'along', 'around', 'across', 'toward', 'towards', 'throughout',
    'despite', 'according', 'include', 'including', 'included', 'includes',
    'provide', 'provided', 'provides', 'based', 'given', 'found', 'made',
    'show', 'shown', 'shows', 'showed', 'results', 'result', 'study', 'studies',
    'article', 'paper', 'review', 'research', 'approach', 'method', 'methods',
    'et', 'al', 'fig', 'table', 'figure', 'section', 'chapter', 'page', 'vol',
    'pp', 'doi', 'http', 'https', 'www', 'com', 'org', 'net', 'edu', 'gov'
})


def extract_topic_tags(text: str, title: str = "", max_tags: int = 8) -> List[str]:
    """
    Extract topic tags from text content using a simplified RAKE algorithm.
    
    Combines title and body text, extracts candidate keyword phrases,
    scores them by word frequency and co-occurrence, and returns the
    top-scoring unique keywords.
    
    Args:
        text: Main body text content
        title: Optional title text (weighted 3x for importance)
        max_tags: Maximum number of tags to return (default: 8)
    
    Returns:
        List of lowercase topic tag strings, ordered by relevance
    """
    if not text and not title:
        return []

    # Weight title text more heavily by repeating it
    combined = f"{title} {title} {title} {text}" if title else text
    combined = combined.lower()

    # Extract candidate phrases using RAKE-style splitting
    phrases = _extract_candidate_phrases(combined)

    # Score phrases
    word_scores = _calculate_word_scores(phrases)
    phrase_scores = _score_phrases(phrases, word_scores)

    # Get unique top tags, cleaned up
    seen = set()
    tags = []
    for phrase, score in sorted(phrase_scores.items(), key=lambda x: -x[1]):
        # Clean up the phrase
        cleaned = _clean_tag(phrase)
        if cleaned and cleaned not in seen and len(cleaned) > 2:
            seen.add(cleaned)
            tags.append(cleaned)
            if len(tags) >= max_tags:
                break

    return tags


def _extract_candidate_phrases(text: str) -> List[List[str]]:
    """
    Split text into candidate keyword phrases by using stop words as delimiters.
    This is the core RAKE approach — phrases are sequences of content words
    bounded by stop words or punctuation.
    """
    # Remove URLs
    text = re.sub(r'https?://\S+', '', text)
    # Remove digits-only tokens but keep alphanumeric
    text = re.sub(r'\b\d+\b', ' ', text)
    # Replace punctuation with spaces (they act as phrase delimiters)
    text = re.sub(r'[^\w\s-]', ' ', text)
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    words = text.split()
    phrases = []
    current_phrase = []

    for word in words:
        word_clean = word.strip('-').lower()
        if word_clean in STOP_WORDS or len(word_clean) <= 1:
            if current_phrase:
                phrases.append(current_phrase)
                current_phrase = []
        else:
            current_phrase.append(word_clean)

    if current_phrase:
        phrases.append(current_phrase)

    # Filter: keep phrases with 1-4 words
    return [p for p in phrases if 1 <= len(p) <= 4]


def _calculate_word_scores(phrases: List[List[str]]) -> dict:
    """
    Calculate RAKE word scores: score(w) = degree(w) / frequency(w).
    
    - degree(w) = sum of lengths of all phrases containing w
    - frequency(w) = number of times w appears across all phrases
    """
    word_freq = Counter()
    word_degree = Counter()

    for phrase in phrases:
        degree = len(phrase)
        for word in phrase:
            word_freq[word] += 1
            word_degree[word] += degree

    word_scores = {}
    for word in word_freq:
        word_scores[word] = word_degree[word] / word_freq[word]

    return word_scores


def _score_phrases(phrases: List[List[str]], word_scores: dict) -> dict:
    """
    Score each unique phrase by summing its constituent word scores.
    """
    phrase_scores = {}
    for phrase in phrases:
        phrase_key = ' '.join(phrase)
        if phrase_key not in phrase_scores:
            phrase_scores[phrase_key] = sum(word_scores.get(w, 0) for w in phrase)

    return phrase_scores


def _clean_tag(tag: str) -> str:
    """
    Clean and normalize a tag string.
    Remove leading/trailing punctuation, normalize whitespace.
    """
    tag = tag.strip()
    tag = tag.strip(string.punctuation)
    tag = re.sub(r'\s+', ' ', tag)

    # Title case for readability
    words = tag.split()
    if len(words) <= 3:
        tag = ' '.join(w.capitalize() if len(w) > 3 else w for w in words)
    else:
        tag = ' '.join(w.capitalize() for w in words)

    return tag.strip()
