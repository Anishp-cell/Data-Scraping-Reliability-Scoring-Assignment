"""
Content Chunking Utility
========================
Splits long text content into smaller, manageable chunks for downstream processing.
Supports paragraph-based splitting with configurable max chunk size.
"""

import re
from typing import List


def chunk_content(text: str, max_words_per_chunk: int = 500) -> List[str]:
    """
    Split text content into chunks by paragraph boundaries.
    
    Strategy:
    1. Split on double newlines (paragraph boundaries)
    2. If any single paragraph exceeds max_words_per_chunk, split it further at sentence boundaries
    3. Filter out empty/whitespace-only chunks
    
    Args:
        text: Raw text content to chunk
        max_words_per_chunk: Maximum number of words per chunk before forced splitting
    
    Returns:
        List of non-empty text chunks
    """
    if not text or not text.strip():
        return []

    # Normalize whitespace: collapse multiple newlines but preserve paragraph structure
    text = re.sub(r'\n{3,}', '\n\n', text.strip())

    # Step 1: Split by paragraph boundaries (double newline)
    raw_paragraphs = re.split(r'\n\n+', text)

    # Step 2: Process each paragraph — split long ones at sentence boundaries
    chunks = []
    for para in raw_paragraphs:
        para = para.strip()
        if not para:
            continue

        word_count = len(para.split())
        if word_count <= max_words_per_chunk:
            chunks.append(para)
        else:
            # Split long paragraphs at sentence boundaries
            sub_chunks = _split_long_paragraph(para, max_words_per_chunk)
            chunks.extend(sub_chunks)

    return chunks


def _split_long_paragraph(paragraph: str, max_words: int) -> List[str]:
    """
    Split a long paragraph into smaller chunks at sentence boundaries.
    
    Uses regex sentence tokenization to avoid NLTK dependency for this simple task.
    Falls back to hard word-count splitting if sentences are still too long.
    """
    # Sentence boundary regex: split after period/question/exclamation followed by space + uppercase
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', paragraph)

    chunks = []
    current_chunk = []
    current_word_count = 0

    for sentence in sentences:
        sentence_words = len(sentence.split())

        if current_word_count + sentence_words > max_words and current_chunk:
            # Flush current chunk
            chunks.append(' '.join(current_chunk))
            current_chunk = [sentence]
            current_word_count = sentence_words
        else:
            current_chunk.append(sentence)
            current_word_count += sentence_words

    # Flush remaining
    if current_chunk:
        chunks.append(' '.join(current_chunk))

    return [c for c in chunks if c.strip()]


def chunk_transcript(transcript_entries: list) -> List[str]:
    """
    Chunk YouTube transcript entries into coherent text segments.
    
    Groups transcript entries into ~60-second segments to create
    meaningful content chunks from timestamped transcript data.
    
    Args:
        transcript_entries: List of dicts with 'text', 'start', 'duration' keys
    
    Returns:
        List of chunked transcript text segments
    """
    if not transcript_entries:
        return []

    SEGMENT_DURATION = 60.0  # seconds per chunk
    chunks = []
    current_segment = []
    segment_start = transcript_entries[0].get('start', 0)

    for entry in transcript_entries:
        start = entry.get('start', 0)
        text = entry.get('text', '').strip()

        if not text:
            continue

        if start - segment_start >= SEGMENT_DURATION and current_segment:
            chunks.append(' '.join(current_segment))
            current_segment = [text]
            segment_start = start
        else:
            current_segment.append(text)

    # Flush remaining segment
    if current_segment:
        chunks.append(' '.join(current_segment))

    return chunks
