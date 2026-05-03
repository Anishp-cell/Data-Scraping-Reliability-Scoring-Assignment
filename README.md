# Multi-Source Data Scraper & Trust Score System

A robust Python pipeline that scrapes structured content from multiple web sources (blogs, YouTube, PubMed), automatically generates topic tags, chunks content for downstream processing, and assigns trust scores using a custom credibility algorithm.

## 📋 Features

- **Multi-Source Scraping**: Extracts data from 3 blog posts, 2 YouTube videos, and 1 PubMed article
- **Structured JSON Output**: Consistent schema across all source types
- **Automatic Topic Tagging**: RAKE-based keyword extraction (fully offline, no API needed)
- **Content Chunking**: Intelligent paragraph/transcript segmentation
- **Trust Scoring**: Multi-factor credibility algorithm with abuse prevention
- **Fallback Handling**: Backup URLs and graceful degradation on failures

## 🏗️ Project Structure

```
project/
├── scraper/
│   ├── __init__.py
│   ├── blog_scraper.py          # Trafilatura-based blog scraper
│   ├── youtube_scraper.py       # yt-dlp + transcript extraction
│   └── pubmed_scraper.py        # NCBI E-utilities API scraper
├── scoring/
│   ├── __init__.py
│   └── trust_score.py           # Trust score algorithm + abuse detection
├── utils/
│   ├── __init__.py
│   ├── tagging.py               # RAKE keyword extraction
│   └── chunking.py              # Content chunking utilities
├── output/                      # Generated JSON output files
│   ├── scraped_data.json        # Combined 6-source output
│   ├── blogs.json
│   ├── youtube.json
│   └── pubmed.json
├── main.py                      # Pipeline orchestrator
├── requirements.txt
└── README.md
```

## 🚀 Setup & Usage

### Prerequisites

- Python 3.9+
- pip

### Installation

```bash
# Clone the repository
git clone https://github.com/Anishp-cell/Data-Scraping-Reliability-Scoring-Assignment.git
cd Data-Scraping-Reliability-Scoring-Assignment

# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

### Running the Pipeline

```bash
python main.py
```

This will:
1. Scrape 3 blog posts (Google Health, WHO, HealthIT Analytics)
2. Scrape 2 YouTube videos (AI in Healthcare)
3. Scrape 1 PubMed article (PMID: 39763580)
4. Auto-generate topic tags for each source
5. Calculate trust scores
6. Save results to `output/` directory

## 📊 Output Schema

Each scraped source follows this JSON structure:

```json
{
  "source_url": "https://example.com/article",
  "source_type": "blog | youtube | pubmed",
  "title": "Article Title",
  "description": "Brief description or abstract",
  "author": "Author Name",
  "published_date": "2025-01-15",
  "language": "en",
  "region": "US",
  "topic_tags": ["AI", "Healthcare", "Machine Learning"],
  "trust_score": 0.782,
  "content_chunks": ["Paragraph 1...", "Paragraph 2..."],
  "score_breakdown": {
    "author_credibility": 0.85,
    "citation_score": 0.80,
    "domain_authority": 1.0,
    "recency": 0.90,
    "medical_disclaimer": 0.70
  },
  "abuse_flags": []
}
```

## 🔒 Trust Score Algorithm

### Formula

```
Trust Score = (
    0.25 × author_credibility +
    0.20 × citation_score +
    0.25 × domain_authority +
    0.15 × recency_score +
    0.15 × medical_disclaimer_score
)
```

### Factor Details

| Factor | Weight | Description |
|--------|--------|-------------|
| Author Credibility | 25% | Known org → 1.0, Named author → 0.7, Unknown → 0.3 |
| Citation Score | 20% | PubMed peer-review → 0.8, YouTube views (log scale), Blogs → 0.5 |
| Domain Authority | 25% | .gov/.edu → 1.0, Major orgs → 0.85, Known media → 0.65, Unknown → 0.35 |
| Recency | 15% | <6mo → 1.0, 6-12mo → 0.9, 1-2yr → 0.75, 2-3yr → 0.55, >5yr → 0.2 |
| Medical Disclaimer | 15% | Present → 1.0, PubMed exempt → 0.9, Missing on health content → 0.3 |

### Edge Cases Handled

| Scenario | Handling |
|----------|----------|
| Missing author | Default credibility score = 0.3 |
| Missing publish date | Default recency score = 0.4 |
| Multiple authors (PubMed) | Average credibility across all authors |
| Non-English content | Auto-detected via `langdetect`, flagged but not penalized |
| Transcript unavailable | Falls back to video description for content chunks |
| Long articles | Paragraph-based chunking with sentence-boundary fallback at 500 words |

### Abuse Prevention

| Threat | Prevention |
|--------|------------|
| **Fake Authors** | Cross-check against curated known-organizations list |
| **SEO Spam Blogs** | Unknown domains penalized (score ≤ 0.35) |
| **Misleading Medical Content** | Scan for disclaimer keywords; penalize absence |
| **Outdated Information** | Exponential recency decay for content >3 years old |
| **Keyword Stuffing** | Flag content with >5% keyword density |
| **Low Vocabulary Diversity** | Flag content with <30% unique word ratio |

## 🛠️ Technical Stack

| Component | Library | Purpose |
|-----------|---------|---------|
| Blog Scraping | `trafilatura` | Best-in-class article content extraction |
| HTML Parsing | `BeautifulSoup` + `lxml` | Metadata fallback extraction |
| YouTube Metadata | `yt-dlp` | No-API-key video metadata |
| YouTube Transcripts | `youtube-transcript-api` | Caption/subtitle extraction |
| PubMed | NCBI E-utilities (HTTP) | Free article metadata API |
| Topic Tagging | Custom RAKE | Offline keyword extraction |
| Language Detection | `langdetect` | Auto language identification |

## 📁 Git Commands

To create a new repository and push everything:

```bash
# Initialize git repository
git init

# Add all files
git add .

# Create initial commit
git commit -m "feat: multi-source data scraper with trust scoring system"

# Create a new repo on GitHub (via browser or GitHub CLI)
# Then add the remote:
git remote add origin https://github.com/<your-username>/data-scraper-trust-score.git

# Push to main branch
git branch -M main
git push -u origin main
```

### Using GitHub CLI (Alternative)

```bash
# Install GitHub CLI: https://cli.github.com/
gh auth login
gh repo create data-scraper-trust-score --public --source=. --push
```

## 📄 License

This project is for academic/educational purposes.
