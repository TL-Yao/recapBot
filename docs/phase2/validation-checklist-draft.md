# Recap Validation Checklist (Draft)

This checklist defines how to evaluate the quality of generated recaps.
Based on Phase 0 benchmarks (9-10/10 across dimensions) and the recap prompt in `docs/phase0/phase0_recap_prompt.txt`.

---

## 1. Topic Coverage (Completeness)

- [ ] All major discussion topics from input messages appear in the recap
- [ ] No important information is lost or omitted
- [ ] Minor/tangential topics can be omitted, but nothing with 3+ messages of substance should be missing
- [ ] Linked content (articles, tweets) is summarized within relevant topics, not listed separately
- [ ] Image descriptions are mentioned in context where relevant

**How to test**: Compare input message topics against recap output. Create a "topic inventory" from raw messages, then check each one off against the recap.

---

## 2. Noise Filtering

- [ ] Pure greetings (gm/gn/bye) are excluded from recap
- [ ] Pure emoji messages are excluded
- [ ] Short noise (+1, ok, lol, haha) is excluded
- [ ] Lunch/meal chatter is excluded (unless it contains substantive info)
- [ ] **No false positives**: meaningful short messages are NOT incorrectly filtered
  - e.g., "BTC 85k" (short but informative) should survive
  - e.g., Chinese messages < 5 chars that carry meaning (current `is_noise` uses char count, not semantic analysis)

**How to test**:
- Count noise messages in input, verify none appear in recap
- Identify borderline messages (short but meaningful), verify they're included
- Check `is_noise=1` flags in DB against expected classifications

---

## 3. Multi-Topic Separation

- [ ] When 3+ unrelated topics are discussed simultaneously (interleaved messages), each gets its own section
- [ ] Topics are correctly grouped even when messages are interleaved in time
- [ ] Each topic section is self-contained and coherent
- [ ] Topics are sorted by importance/relevance, not chronological order
- [ ] Category labels are accurate ([market], [tech], [news], etc.)

**How to test**: Create synthetic data with deliberately interleaved topics (e.g., BTC price + company announcement + tech discussion all happening at the same time). Verify the recap separates them cleanly.

---

## 4. Telegram Formatting & Readability

- [ ] Output renders correctly in Telegram (HTML or Markdown parse mode)
- [ ] Headers/sections are visually distinct
- [ ] No broken formatting (unclosed tags, malformed markdown)
- [ ] Length is appropriate (not too long for a Telegram message — target < 4096 chars for single message, or properly split if longer)
- [ ] Chinese text reads naturally and fluently
- [ ] Technical terms (RSI, S2F, ETF, etc.) are used correctly

**How to test**: Send actual recap output to `recapTestGroup` via Telegram MCP and visually inspect rendering.

---

## 5. Message Deep Links

- [ ] Deep links point to correct messages in the group chat
- [ ] Link format is correct: `https://t.me/c/{chat_id}/{msg_id}` (for private groups)
- [ ] Links are clickable and navigate to the right message
- [ ] Links are used judiciously (not every sentence, but for key claims/sources)

**How to test**: Click deep links in the rendered recap, verify they navigate to the correct message.

---

## 6. Attribution & Accuracy

- [ ] Key opinions are attributed to the correct user (display_name or @username)
- [ ] No hallucinated information (claims not present in source messages)
- [ ] Numbers, dates, and facts match the source messages exactly
- [ ] Linked content summaries are accurate to the fetched content

**How to test**: Cross-reference each claim in the recap against the source messages and fetched link content in the DB.

---

## 7. Volume Scaling

Test with different message volumes to assess quality degradation:

| Volume | Expected Behavior |
|--------|-------------------|
| 0 messages | Graceful handling — "No messages today" or similar |
| 1-10 messages | Brief recap, no forced topic grouping |
| ~80 messages | Baseline (Phase 0 tested this) — full topic breakdown |
| 200-300 messages | Should still capture all major topics; may need pre-filtering pass |
| 500+ messages | Stress test — check for token limit issues, topic omission |

**How to test**: Use synthetic data generator to produce datasets at each volume level. Run recap on each and score using the same rubric.

---

## 8. Edge Cases

- [ ] Messages in mixed languages (Chinese + English) — both should be represented in Chinese recap
- [ ] Messages with only links (no text) — link content should still appear
- [ ] Messages with only images — image descriptions should appear
- [ ] All messages are noise — recap should indicate no substantive discussion
- [ ] Reply chains — context from replied-to messages should inform topic grouping
- [ ] Very long individual messages (2000+ chars) — should be summarized, not truncated badly
- [ ] Unicode edge cases (emoji in usernames, special characters in messages)

---

## 9. Comparison: Real vs Synthetic Data

- [ ] Run recap on real data from `cdc young talent sg` group (read-only)
- [ ] Run recap on synthetic data with similar characteristics
- [ ] Compare quality dimensions — are there systematic differences?
- [ ] Real data may have patterns synthetic data misses (inside jokes, recurring topics, contextual references)

---

## Scoring Rubric

Each dimension scored 1-10:

| Score | Meaning |
|-------|---------|
| 9-10 | Excellent — meets or exceeds Phase 0 benchmark |
| 7-8 | Good — minor issues, acceptable for production |
| 5-6 | Needs work — noticeable quality gaps |
| 3-4 | Poor — significant information loss or errors |
| 1-2 | Broken — unusable output |

**Minimum bar for POC acceptance**: All dimensions >= 7, with topic coverage and accuracy >= 8.

---

## Test Execution Plan

1. **Pre-check**: Verify DB has clean test data (no residual from prior runs)
2. **Baseline test**: Run on Phase 0 mock chat data (~80 messages), compare to Phase 0 results
3. **Multi-topic test**: Run on synthetic interleaved-topic data
4. **Volume tests**: Run on 10, 200, 500 message datasets
5. **Edge case tests**: Run each edge case scenario
6. **Real data test**: Run on actual group history (read-only)
7. **Formatting test**: Send to recapTestGroup, visually verify
8. **Deep link test**: Click links in rendered output
9. **Write report**: Compile results into `docs/phase2/validation-report.md`
