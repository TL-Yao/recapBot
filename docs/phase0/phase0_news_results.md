# Phase 0: News/Article Scraping Strategy Comparison

**Date:** 2026-03-06
**Test Environment:** macOS, Python 3.9, trafilatura 2.0.0

## Test URLs

Since the originally requested URLs (from March 2025) returned 404s on all sites, tests were run against real, accessible articles discovered from each site's homepage:

| Site | Test URL |
|------|----------|
| CoinDesk | `https://www.coindesk.com/policy/2026/03/05/sec-justin-sun-reach-settlement-over-tron-lawsuit` |
| The Block | `https://www.theblock.co/post/392506/fed-clarifies-rules-tokenized-securities-framework-technology-neutral` |
| TechCrunch | `https://techcrunch.com/2026/03/05/cluely-ceo-roy-lee-admits-to-publicly-lying-about-revenue-numbers-last-year/` |
| Medium | `https://medium.com/@LouCove/grandaddy-purple-and-the-healing-power-of-a-friends-playlist-9e50d6d80108` |

---

## Comparison Table

### Strategy 1: trafilatura (Python library)

| Site | Status | Word Count | Title | Author | Date | Content Quality |
|------|--------|-----------|-------|--------|------|-----------------|
| CoinDesk | SUCCESS | 666 | Yes (via `extract_metadata`) | Yes (Nikhilesh De) | 2026-03-05 | Clean article text, no ads/nav. Includes inline "We'd love your feedback" but otherwise excellent |
| The Block | SUCCESS | 398 | Yes | Yes (Kyle Baird) | 2026-03-05 | Clean text, includes "We'd love your feedback" prompt, otherwise good |
| TechCrunch | SUCCESS | 606 | Yes | Yes (Julie Bort) | 2026-03-05 | Very clean extraction, article body only |
| Medium (free) | SUCCESS | 1766 | Yes | Yes (Lou Cove) | 2026-03-03 | Full article text extracted cleanly |

**Notes:**
- `trafilatura.extract()` with `output_format='json'` did NOT include metadata fields (title/author/date returned N/A)
- `trafilatura.extract_metadata()` called separately works perfectly for title, author, date, sitename
- Best strategy: call `extract_metadata()` separately, then `extract()` for body text
- Medium member-only articles will likely fail (paywall blocks content in HTML)
- Fast: all 4 URLs processed in ~10s total

### Strategy 2: markdown.new (Cloudflare proxy)

| Site | Status | Word Count | Title | Author | Date | Content Quality |
|------|--------|-----------|-------|--------|------|-----------------|
| CoinDesk | SUCCESS | 1081 | Yes (in markdown heading) | Not parsed | Not parsed | Good markdown with frontmatter metadata, includes some nav/footer noise |
| The Block | FAIL | - | - | - | - | Error: "All conversion methods failed" |
| TechCrunch | SUCCESS | 1162 | Yes | Not parsed | Not parsed | Good markdown with frontmatter, includes some boilerplate |
| Medium (free) | FAIL | - | - | - | - | Error: "All conversion methods failed" |

**Notes:**
- 50% failure rate (2/4 URLs failed completely)
- Returns raw markdown with YAML frontmatter (title, description, image URL)
- No structured metadata extraction -- would need custom parsing
- Higher word counts because output includes some nav/boilerplate
- Unreliable -- different sites trigger different failures

### Strategy 3: MCP reader_scrape

| Site | Status | Word Count | Title | Author | Date | Content Quality |
|------|--------|-----------|-------|--------|------|-----------------|
| CoinDesk | SUCCESS | ~800 (article) + significant noise | Yes (page title) | Yes (in byline) | Yes (in text) | Article text present but mixed with "More For You", related articles, ads, tags, and footer content |
| The Block | SUCCESS | ~300 (article) + noise | Yes | Not clearly extracted | In text | Article text present, includes ratings section, disclaimer, footer |
| TechCrunch | SUCCESS | ~600 (article) + event promos | Yes | Not clearly extracted | In text | Article text present, includes inline event promotions (Disrupt 2026), but mostly clean |
| Medium (free) | SUCCESS | ~1800 + massive noise | Yes | Yes | Yes | Full article BUT also includes all comments, "More from author", "Recommended" articles, related posts -- enormous output |

**Notes:**
- 100% success rate on fetching
- `onlyMainContent=true` still returns significant noise (sidebars, related articles, comments)
- No structured metadata -- title/author/date embedded in unstructured markdown
- Very fast for CoinDesk/TechCrunch (94ms-614ms), slower for Medium (5.5s)
- Output is markdown format with links preserved
- Highest raw output volume but lowest signal-to-noise ratio

---

## Summary Scores

| Criteria | trafilatura | markdown.new | MCP reader_scrape |
|----------|-------------|--------------|-------------------|
| **Reliability** | 4/4 (100%) | 2/4 (50%) | 4/4 (100%) |
| **Content Cleanliness** | 9/10 | 7/10 | 5/10 |
| **Metadata Extraction** | 9/10 (separate call) | 4/10 (frontmatter only) | 2/10 (unstructured) |
| **Speed** | Fast (~2-3s/URL) | Medium (~5s/URL) | Fast (0.1-6s/URL) |
| **Ads/Nav Removal** | Excellent | Good | Poor |
| **Structured Output** | Yes (text + metadata obj) | Semi (markdown + YAML) | No (raw markdown) |
| **Paywall Handling** | Cannot bypass | Cannot bypass | Cannot bypass |
| **Dependencies** | pip install (local) | External API | MCP server |

---

## Recommendation

### Primary Strategy: trafilatura

**Why:**
- Highest content quality with cleanest extraction
- Structured metadata via `extract_metadata()` (title, author, date, sitename)
- 100% success rate across all tested site types
- No external API dependency -- runs locally
- Lightweight and fast
- Best signal-to-noise ratio

**Implementation pattern:**
```python
import trafilatura

def scrape_article(url: str) -> dict:
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return None

    text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
    meta = trafilatura.extract_metadata(downloaded)

    return {
        "title": meta.title if meta else None,
        "author": meta.author if meta else None,
        "date": meta.date if meta else None,
        "site": meta.sitename if meta else None,
        "text": text,
        "word_count": len(text.split()) if text else 0,
    }
```

### Fallback Strategy: MCP reader_scrape

**Why:**
- 100% success rate as backup
- Can batch multiple URLs in one call
- Handles JS-rendered pages better than trafilatura in some cases
- Different request origin may bypass blocks that hit trafilatura

**When to use fallback:**
- trafilatura `fetch_url()` returns `None` (blocked/timeout)
- trafilatura `extract()` returns `None` or very short text (<50 words)

**Post-processing needed for MCP reader:**
- Strip markdown links/formatting to get plain text
- Parse title from first `# heading`
- Remove "More For You", "Related", footer sections
- Extract author/date from byline text with regex

### NOT Recommended: markdown.new

**Why not:**
- 50% failure rate is unacceptable for production
- External dependency with no SLA
- No structured metadata
- When it works, output quality is decent but not better than trafilatura

---

## Key Findings

1. **Medium paywall**: Free articles work with all strategies. Member-only articles will need special handling (none of these strategies can bypass the paywall).

2. **trafilatura metadata quirk**: Use `extract_metadata()` as a separate call. The `output_format='json'` parameter on `extract()` did NOT reliably include metadata fields.

3. **All original test URLs were 404**: News articles from March 2025 were no longer available on any of the four sites. The bot should handle 404s gracefully.

4. **MCP reader noise**: Even with `onlyMainContent=true`, the reader tool returns related articles, comments, and promotional content. Would need significant post-processing for use as primary strategy.

5. **Site-specific behaviors**:
   - CoinDesk: Works well with all strategies, returns full articles
   - The Block: Blocked by markdown.new, works with trafilatura and MCP
   - TechCrunch: Works well with all strategies
   - Medium: Blocked by markdown.new, trafilatura gets clean text for free articles, MCP returns massive noisy output
