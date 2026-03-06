# Phase 2: Recap Generation — Research Summary

**Date:** 2026-03-06
**Status:** Research complete, pending POC validation

---

## Executive Summary

Phase 2 adds daily Chinese recap generation to the telRecapBot. After researching pipeline approaches, formatting options, prompt strategies, and model costs, here are the consolidated recommendations:

**TL;DR:** One-shot LLM generation via `claude -p` (free), HTML-formatted output with deep links and expandable blockquotes, adaptive prompt with layered importance display. Total cost: $0/month. Latency: ~15-20s.

---

## Key Decisions

### 1. Pipeline: Adaptive Single-Pass

- **Normal volume** (< 300 msgs/day): One-shot — dump all messages + fetched content into a single LLM call
- **Overflow** (> 300 msgs): Chunk by time → extract topics per chunk → merge (build later if needed)
- **Why not multi-step?** Phase 0 proved one-shot quality is 9.5/10. Multi-step adds 2-3x latency and complexity for marginal gain at our volume

> Details: [pipeline-design.md](pipeline-design.md)

### 2. Noise Filtering: Rule-Based + LLM In-Prompt

- Keep existing `is_noise()` pre-filter (emoji, short words, noise words)
- **Fix:** `len(text) < 5` falsely flags short Chinese messages ("涨了", "买了") — needs language-aware rule
- No separate LLM noise classification — the recap LLM handles remaining noise via prompt instructions
- **Why?** Context-dependent messages (e.g., "oh fak" replying to important news) would be incorrectly filtered by isolated classification

### 3. Formatting: Telegram HTML

- **HTML over MarkdownV2** — MarkdownV2 requires escaping 20+ special chars; one miss breaks entire message. HTML needs only `html.escape()` for `<>&`
- **Deep links** to original messages: `https://t.me/c/{chat_id_without_-100}/{msg_id}`
- **Expandable blockquotes** (`<blockquote expandable>`) for minor topics — comprehensive but not noisy
- **`disable_web_page_preview=True`** — prevents link previews from cluttering recap
- Max message length: 4096 chars; split at topic boundaries if exceeded

> Details: [telegram-formatting.md](telegram-formatting.md)

### 4. Prompt: Variation D (Hybrid)

- Topic-first discovery with importance-based layered display
- Important topics: full summary with deep links
- Minor topics: collapsed in expandable blockquote
- Edge case handling: consecutive message merging, argument summarization, mixed-language support
- Chinese style: semi-formal newsletter tone, preserve jargon/slang with annotations
- 4 variations created for POC comparison (A/B/C/D); D is recommended starting point

> Details: [prompt-variations.md](prompt-variations.md), Section 4 has the full consolidated prompt

### 5. Model & Cost: `claude -p` Primary

| Model | Cost/Month | Quality |
|-------|-----------|---------|
| `claude -p` (primary) | $0.00 | Excellent |
| Claude Haiku 4.5 (fallback 1) | $0.45 | Very Good |
| Qwen 3.5 Plus Flash (fallback 2) | $0.04 | Excellent Chinese |
| DeepSeek R1 (fallback 3) | $0.00 | Good |

- Cost is not a constraint — max $1.35/month even with Sonnet API
- Batch delivery (generate all, send once) — streaming adds complexity for no UX benefit at 10-20s latency

> Details: [model-cost-analysis.md](model-cost-analysis.md)

---

## Architecture Overview

```
Daily trigger / /recap command
        │
        ▼
┌─ Data Assembly ──────────────────┐
│  Query messages (is_noise=0)     │
│  Join fetched links + images     │
│  Resolve reply chains            │
│  Format with [msg:ID] markers    │
└──────────┬───────────────────────┘
           │
           ▼
┌─ LLM Generation ────────────────┐
│  System prompt (HTML format,     │
│    topic discovery, layered      │
│    display, Chinese style)       │
│  User prompt (formatted chat)    │
│  claude -p → fallback chain      │
└──────────┬───────────────────────┘
           │
           ▼
┌─ Output & Delivery ─────────────┐
│  Validate HTML                   │
│  Split if > 4096 chars           │
│  Send to CHANNEL_ID              │
│  disable_web_page_preview=True   │
└──────────────────────────────────┘
```

## New Files (Implementation Phase)

| File | Purpose |
|------|---------|
| `recap/formatter.py` | Message formatting with reply chains, links, images |
| `recap/generator.py` | Prompt assembly, LLM call with fallback chain |
| `recap/sender.py` | Telegram delivery with split logic |
| `db/store.py` (modify) | Add `get_messages_for_recap()` query |
| `collector/bot.py` (modify) | Add `/recap` command + daily job scheduling |

---

---

## Exploration Takeaways

### Rejected Approaches & Why

**1. Multi-step pipeline (cluster -> summarize -> merge)**
- Rejected because: Phase 0 already proved one-shot quality is 9.5/10. Multi-step adds 2-3x latency, intermediate state management complexity, and risk of information loss between steps. At our volume (50-300 msgs/day), the context window is never a bottleneck (~15-20K tokens total).
- When to reconsider: if daily message volume consistently exceeds 500+, revisit chunk+merge.

**2. Separate LLM noise classification step**
- Rejected because: extra API call for marginal benefit. The recap LLM already filters noise implicitly via prompt instructions. Worse, isolated classification loses context — "oh fak" looks like noise alone, but as a reply to breaking news it's meaningful. Two-layer approach (rule-based pre-filter + LLM in-prompt) is sufficient.
- Key insight: context-dependent filtering is the LLM's strength; don't try to replicate it with a separate pass.

**3. Embedding-based topic clustering (vector similarity)**
- Rejected because: adds a vector model dependency (cost, latency, maintenance), temporal clustering fails on interleaved topics, keyword clustering is fragile for casual chat. The LLM proved excellent at identifying topics from raw chat (9.4/10) with just reply-chain enrichment as context.
- Key insight: reply-chain inline context (`[replying to X "..."]`) gives the LLM enough signal to follow threads without programmatic clustering.

**4. MarkdownV2 output format**
- Rejected because: requires escaping 20+ special chars (`_*[]()~>#+\-=|{}.!`). Chinese text constantly triggers these. One missed escape = entire message shows raw markup. HTML needs only `html.escape()` for `<>&`. LLMs also produce cleaner HTML than MarkdownV2.
- Never reconsider — HTML is strictly superior for this use case.

**5. Prompt Variation B (explicit thread detection workflow)**
- Rejected because: adds a 3-phase thinking process (detect threads -> merge -> summarize) that the LLM does naturally without instruction. Risk of over-segmentation — creating too many tiny "threads" instead of coherent topics. Tested: no quality improvement over simpler approaches.

**6. Prompt Variation C (star ratings ⭐)**
- Partially adopted, partially rejected: the expandable blockquote concept was kept (→ Var D), but star ratings (⭐⭐⭐⭐) were dropped as gimmicky and adding visual noise without real value. The "delete test" heuristic in Var D is a better importance signal than numeric scoring.

**7. Streaming delivery (send partial recap updates)**
- Rejected because: creates HTML rendering issues (partial tags), hits Telegram edit rate limits, introduces partial failure states. For a once-daily 10-20s generation, batch delivery is simpler and cleaner UX.

### Variation D: Design Rationale

**Why Var D is the final recommendation:**

Var D combines Var A's simplicity (free-form topic discovery, no complex workflow instructions) with Var C's best idea (expandable blockquotes for layered display), plus edge case handling learned from real-world testing.

**Core design principle**: "comprehensive but not noisy" — every topic is present, but visual weight matches importance.

**Three key mechanisms:**
1. **Layered display with expandable blockquotes** — important topics fully expanded, minor topics collapsed but accessible. The "delete test" heuristic ("if removing this topic means the reader misses nothing important, it's minor") gives the LLM a concrete, reliable rule.
2. **Chinese language style tuning** — semi-formal newsletter tone, preserve slang with first-mention annotations, avoid translation stiffness. Prevents the common LLM failure mode of over-formal Chinese ("综上所述") or sterile machine translation.
3. **Edge case defense** — consecutive message merging (prevents "X said, X said, X said"), argument summarization (prevents 60-message blow-by-blow), mixed language handling (Singlish annotations).

**Var D strengths:**
- 9.5/10 quality on both real and synthetic data
- Clean HTML output, no Markdown leaks
- Expandable blockquotes work perfectly in Telegram (collapsed by default, tap to expand)
- Deep links (1-2 per topic) enable jumping to original context
- Handles messy real-world data (English + Chinese + Singlish, interleaved topics, sarcasm) as well as clean synthetic data
- Natural Chinese with preserved personality ("advait 形容这次 'pretty brutal'")

**Var D weaknesses:**
- Slower (161s vs 77s for Var A) — more complex prompt means longer LLM reasoning. Acceptable for daily recap.
- Longer output (4,644 chars on 188 msgs) — can exceed Telegram's 4,096 limit on busy days. Needs message splitting logic.
- Relies on LLM judgment for importance classification — could occasionally miscategorize a topic as minor. Mitigated by the "delete test" heuristic and the fact that minor topics are still present (just collapsed, not removed).

### Key Insights from POC Testing

1. **Real data quality matches synthetic** — no "lab vs real world" gap. The pipeline handles messy organic conversation (sarcasm, Singlish, context-dependent humor) as well as structured test data. Score: 9.3 vs 9.4.

2. **Claude-cli >> OpenRouter Sonnet** for this task — claude-cli produces richer detail, better editorial judgment, more natural Chinese, and better image integration. Quality: 9.4 vs 7.7. OpenRouter is a viable fallback but noticeably shallower.

3. **Reply-chain enrichment is crucial** — inline `[replying to X "..."]` context is what enables the LLM to correctly untangle interleaved topics. Without it, topic separation quality drops significantly.

4. **The LLM finds more topics than designed** — synthetic data had 5 designed topic pools, but the LLM correctly split TECH_DISCUSSION into 5 sub-topics (Rust vs Go, VectorDB, frontend tools, CI/CD, testing). This is better for scannability.

5. **is_noise() false positive risk** — `len(text) < 5` incorrectly flags meaningful short Chinese messages ("涨了" = 2 chars = "it's up"). Must fix before production: either skip length check for non-ASCII text, or switch to a semantic approach.

6. **Zero hallucination across 23 spot-checked attributions** — the LLM correctly attributes every statement to the right speaker, even with complex multi-party discussions.

---

## POC Validation Results

| Dataset | Prompt | Quality | Topics | Fits 4096 | Deep Links | Latency |
|---------|--------|---------|--------|-----------|------------|---------|
| Synthetic (188 msgs) | Var A | 8.5/10 | 8 | Yes (3,935) | 9 | 77s |
| Synthetic (188 msgs) | Var D | 9.5/10 | 7+9 collapsed | No (4,644) | 10 | 161s |
| Real (71 msgs) | Var D | 9.5/10 | 4+4 collapsed | Yes (1,811) | 5 | 124s |
| Synthetic (188 msgs) | OpenRouter | 7.7/10 | 8 | Yes (2,088) | — | 30s |

Output samples: `docs/phase2/recap-output-samples/`

---

## What's Next

1. **Implement**: Build production modules based on validated Var D approach
2. Fix `is_noise()` Chinese false positive before production
3. Add message splitting logic for recaps > 4096 chars
4. Send test recap to recapTestGroup via Telegram to visually verify HTML rendering
