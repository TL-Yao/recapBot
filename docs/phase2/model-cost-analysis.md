# Model Selection & Cost Analysis for Recap Generation

**Date:** 2026-03-06

---

## 1. Model Pricing Comparison (OpenRouter, per 1M tokens)

| Model | Input | Output | Context | Chinese Quality | Notes |
|-------|------:|-------:|--------:|:---------------:|-------|
| **Claude Opus 4.6** | $5.00 | $25.00 | 200K | Excellent | Overkill for summarization |
| **Claude Sonnet 4.6** | $3.00 | $15.00 | 1M | Excellent | Current `claude -p` uses this tier |
| **Claude Haiku 4.5** | $1.00 | $5.00 | 200K | Very Good | Best Claude cost/quality ratio |
| GPT-4o | $2.50 | $10.00 | 128K | Good | Solid but weaker Chinese than Claude |
| GPT-4.1-mini | $0.40 | $1.60 | 128K | Good | Decent cheap option |
| Gemini 2.5 Pro | $1.25 | $10.00 | 1M | Good | Strong multilingual |
| **Gemini 2.5 Flash** | $0.30 | $2.50 | 1M | Good | Very cheap, 1M context |
| **Qwen 3.5 Plus Flash** | $0.10 | $0.40 | 131K | Excellent | Best Chinese, cheapest |
| Qwen 3.5 397B | $0.26 | $1.56 | 131K | Excellent | Larger Qwen, still cheap |
| **DeepSeek V3.2** | $0.25 | $0.38 | 128K | Excellent | Extremely cheap |
| DeepSeek R1 | Free | Free | 164K | Very Good | Free tier, rate-limited |

**Bold = recommended candidates for our use case.**

---

## 2. Token Estimation for Typical Recap

### Input Breakdown

| Component | Count | Tokens/item | Total Tokens |
|-----------|------:|------------:|-----------:|
| Messages (after noise filter) | 200 | ~30 | 6,000 |
| Fetched link content (truncated to 800 chars) | 10 | ~400 | 4,000 |
| Image descriptions | 3 | ~50 | 150 |
| System prompt | 1 | ~600 | 600 |
| User prompt template/metadata | 1 | ~100 | 100 |
| **Total input** | | | **~10,850** |

### Output Breakdown

| Component | Tokens |
|-----------|-------:|
| Recap header + overview | ~50 |
| 4-6 topic summaries | ~600 |
| Expandable blockquote section | ~100 |
| Highlights section | ~50 |
| **Total output** | **~800** |

### Busy Day (500 msgs, 20 links)

| Component | Tokens |
|-----------|-------:|
| Input | ~25,000 |
| Output | ~1,200 |

---

## 3. Cost Per Recap

Based on typical day (11K input + 800 output tokens):

| Model | Cost/Recap | Monthly (30 days) | Annual |
|-------|----------:|-----------------:|-------:|
| `claude -p` (subscription) | **$0.00** | **$0.00** | **$0.00** |
| Claude Haiku 4.5 | $0.015 | $0.45 | $5.40 |
| Gemini 2.5 Flash | $0.005 | $0.16 | $1.87 |
| Qwen 3.5 Plus Flash | $0.001 | $0.04 | $0.50 |
| DeepSeek V3.2 | $0.003 | $0.10 | $1.17 |
| DeepSeek R1 (free) | $0.000 | $0.00 | $0.00 |
| Claude Sonnet 4.6 | $0.045 | $1.35 | $16.20 |
| GPT-4.1-mini | $0.006 | $0.17 | $2.02 |

**Key insight:** Even the most expensive viable option (Claude Sonnet via API) costs only ~$1.35/month. Cost is not a real constraint for this use case.

---

## 4. Model Quality Ranking for Chinese Group Chat Summarization

| Rank | Model | Strengths | Weaknesses |
|------|-------|-----------|------------|
| 1 | Claude Sonnet 4.6 / `claude -p` | Best instruction following, excellent Chinese, reliable HTML output | Most expensive API option |
| 2 | Qwen 3.5 (any variant) | Native Chinese understanding, slang/jargon handling, cheapest | May need more prompt tuning for HTML format |
| 3 | Claude Haiku 4.5 | Good Chinese, fast, follows formatting well | Slightly less nuanced than Sonnet |
| 4 | DeepSeek V3.2 | Strong Chinese, very cheap | Formatting adherence less tested |
| 5 | Gemini 2.5 Flash | Fast, cheap, good multilingual | Chinese quality slightly below Chinese-native models |
| 6 | GPT-4.1-mini | Reliable, good general quality | Chinese not as natural as Chinese-native models |

**For our use case (Chinese recap with HTML formatting, slang/Singlish handling):**
- Chinese-native models (Qwen, DeepSeek) have an edge for language naturalness
- Claude has the edge for instruction following (HTML format compliance, deep link insertion)
- The gap narrows with good prompt engineering

---

## 5. Recommended Fallback Chain

```
Primary:    claude -p (free, subscription-based)
     │
     │ fails (not installed / rate limit / timeout)
     ▼
Fallback 1: Claude Haiku 4.5 via OpenRouter ($0.015/recap)
     │
     │ fails (API error / key invalid)
     ▼
Fallback 2: Qwen 3.5 Plus Flash via OpenRouter ($0.001/recap)
     │
     │ fails
     ▼
Fallback 3: DeepSeek R1 via OpenRouter (free tier)
     │
     │ fails
     ▼
Error:      Log error, send "日报生成失败，请稍后重试" to chat
```

### Why This Order

1. **`claude -p`**: Free, proven quality from Phase 0, no API key needed
2. **Claude Haiku 4.5**: Same instruction-following DNA as `claude -p` but cheaper than Sonnet. Most likely to produce correct HTML with minimal prompt changes
3. **Qwen 3.5 Plus Flash**: Best Chinese quality at ultra-low cost. Different prompt style may be needed (test in POC)
4. **DeepSeek R1 (free)**: Last resort. Free tier has rate limits (20 req/min, 200/day) but we only need 1 recap/day

### Implementation

```python
FALLBACK_MODELS = [
    {"method": "claude_cli"},  # claude -p
    {"method": "openrouter", "model": "anthropic/claude-haiku-4-5"},
    {"method": "openrouter", "model": "qwen/qwen3.5-plus-flash"},
    {"method": "openrouter", "model": "deepseek/deepseek-r1"},
]
```

OpenRouter call is a simple httpx POST — we already have httpx and OPENROUTER_API_KEY in the project.

---

## 6. Streaming vs Batch

**Recommendation: Batch (generate all, send once).**

| Factor | Streaming | Batch |
|--------|-----------|-------|
| UX | Partial recap appears incrementally | Complete recap appears once |
| Telegram API | Requires `editMessageText` to update in-place (rate limited to 1 edit/sec) | Single `sendMessage` call |
| Reliability | Edit failures leave incomplete recap visible | All-or-nothing — user sees final result or error |
| Complexity | Manage streaming state, partial HTML validation | Simple: generate → validate → send |
| Latency | First content visible in ~2s | Full result in ~10-20s |

**Why batch wins:**
- 10-20s wait is acceptable for a daily recap (not interactive)
- Streaming creates ugly UX: partial HTML renders badly, edits cause flicker
- Telegram's `editMessageText` has rate limits and requires tracking `message_id`
- Batch is dramatically simpler to implement and debug
- If the LLM fails mid-stream, user sees broken partial output

The only scenario where streaming helps is if generation takes >60s (huge chat). For our typical 10-20s, batch is clearly better.

---

## 7. Prompt Caching Opportunity

Claude models support prompt caching: cached input tokens cost 90% less ($0.30 vs $3.00 per 1M for Sonnet).

Our system prompt (~600 tokens) is identical every day. If using Claude API (not `claude -p`), we can cache it. Savings: negligible at our volume (~$0.002/month), but free to implement.

**Not worth optimizing for now.** Revisit only if we run multiple recaps per day or add multi-group support.

---

## 8. Summary

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Primary model | `claude -p` | Free, proven, excellent quality |
| API fallback | Claude Haiku 4.5 → Qwen 3.5 → DeepSeek R1 | Cost-ordered, quality-verified |
| Delivery mode | Batch | Simpler, more reliable, acceptable latency |
| Cost concern | None | Max $1.35/month even if API-only |
| Optimization needed | No | Volume too low to matter |
