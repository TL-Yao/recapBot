# Phase 0: Twitter/X Scraping Strategy Test Results

**Date:** 2026-03-06

**Note:** The 4 original test URLs (`elikiiii/1897505059508191607`, `balaborb/1897434527932723335`, `100trillUSD/1897395076728631341`, `WuBlockchain/1897456637891625330`) are all **deleted/unavailable** -- every strategy returns 404 or "page doesn't exist." Tests below use both these (to verify failure handling) and known-existing tweets to evaluate actual scraping capability.

**Existing test tweets used:**
- T1 (pure text): `jack/status/20` -- "just setting up my twttr"
- T2 (image): `BarackObama/status/896523232098078720` -- Obama "No one is born hating..."
- T3 (reply/thread): `elonmusk/status/1519036983137509376` -- Elon free speech thread
- T4-T5 (deleted): original test URLs

---

## Comparison Table

| Strategy | Existing Tweets | Deleted Tweets | Text | Media URLs | Quote Tweet | Thread/Reply | Rate Limit Risk | Auth Required |
|---|---|---|---|---|---|---|---|---|
| **fxtwitter API** | 3/3 SUCCESS | 0/2 (404) | Full text | Yes (type + URL) | Yes (`quote` field) | Yes (`replying_to`, `replying_to_status`) | Low (public API) | No |
| **vxtwitter API** | 3/3 SUCCESS | 0/2 (scan failed) | Full text | Yes (type + URL + size) | Yes (`qrt`, `qrtURL`) | Yes (`replyingTo`, `replyingToID`, `conversationID`) | Low (public API) | No |
| **markdown.new proxy** | 0/3 FAIL | 0/2 FAIL | None | None | None | None | N/A | N/A |
| **MCP reader_scrape** | 0/3 FAIL | 0/2 FAIL | None | None | None | None | N/A | N/A |
| **Nitter instances** | 0/3 FAIL | 0/2 FAIL | None | None | None | None | N/A | N/A |
| **yt-dlp** | 0/3 FAIL | 0/2 FAIL | None | None | None | None | N/A | No |
| **Jina Reader (r.jina.ai)** | Partial (title only) | 0/2 FAIL | Title tag only | No | No | No | Low | No |
| **WebFetch** | 0/3 FAIL | 0/2 FAIL | None | None | None | None | N/A | N/A |
| **Syndication API** | 0/3 FAIL (empty JSON) | 0/2 FAIL | None | None | None | None | N/A | N/A |
| **Guest Token GraphQL** | 0/3 FAIL (404) | 0/2 FAIL | None | None | None | None | N/A | N/A |
| **Twitter oEmbed** | 0/3 FAIL (404) | 0/2 FAIL | None | None | None | None | N/A | N/A |

---

## Detailed Results by Strategy

### 1. fxtwitter API (`api.fxtwitter.com`)

**Method:** Replace `x.com` with `api.fxtwitter.com`, GET request, returns JSON.

**Result: SUCCESS (best option)**

| Tweet | Status | Details |
|---|---|---|
| T1 (text) | SUCCESS | Full text (24 chars), author info, engagement stats |
| T2 (image) | SUCCESS | Full text (108 chars), 1 photo with URL (`pbs.twimg.com`), alt text |
| T3 (thread) | SUCCESS | Full text, `replying_to: "elonmusk"`, `replying_to_status` ID |
| T4-T5 (deleted) | 404 NOT_FOUND | Clean error response |

**Response fields:** `text`, `author` (name, screen_name, avatar, followers), `media.all[]` (type, url), `quote` (nested tweet), `replying_to`, `replying_to_status`, `likes`, `retweets`, `replies`, `views`, `lang`, `created_at`, `is_note_tweet`, `community_note`

**Strengths:**
- Structured JSON with rich metadata
- Media URLs directly accessible
- Quote tweets fully nested
- Thread detection via `replying_to` + `replying_to_status`
- Community notes included
- No authentication needed

### 2. vxtwitter API (`api.vxtwitter.com`)

**Method:** Replace `x.com` with `api.vxtwitter.com`, GET request, returns JSON.

**Result: SUCCESS (strong alternative)**

| Tweet | Status | Details |
|---|---|---|
| T1 (text) | SUCCESS | Full text, user info, engagement stats |
| T2 (image) | SUCCESS | Full text, media with dimensions (`size.height/width`) |
| T3 (thread) | SUCCESS | Full text, `replyingTo`, `replyingToID`, `conversationID` |
| T4-T5 (deleted) | FAIL | Returns HTML error page (not JSON), needs error handling |

**Response fields:** `text`, `user_name`, `user_screen_name`, `mediaURLs[]`, `media_extended[]` (type, url, size, altText), `qrt` (quote tweet), `qrtURL`, `replyingTo`, `replyingToID`, `conversationID`, `likes`, `retweets`, `replies`, `lang`, `date`, `hashtags[]`, `pollData`, `communityNote`

**Strengths:**
- Includes media dimensions (useful for display)
- `conversationID` field (helpful for thread grouping)
- `hashtags` extracted separately
- `pollData` for poll tweets
- No authentication needed

**Weaknesses:**
- Error responses are HTML (not JSON) -- needs special error handling
- Slightly different field naming than fxtwitter

### 3. markdown.new Proxy

**Method:** `curl https://markdown.new/https://x.com/...`

**Result: COMPLETE FAILURE**

All requests return Twitter's JS-disabled error page: "Something went wrong, but don't fret -- let's give it another shot." Twitter requires JavaScript to render content; markdown.new only fetches static HTML.

### 4. MCP reader_scrape

**Method:** `mcp__reader__reader_scrape` tool on `x.com` URLs.

**Result: COMPLETE FAILURE**

All URLs blocked: "URL blocked by robots.txt: https://x.com/..."
Twitter's robots.txt blocks automated scraping tools.

### 5. Nitter Instances

**Tested:** `nitter.poast.org`, `nitter.privacydev.net`, `nitter.net`, `nitter.cz`, `xcancel.com`, `nitter.lucabased.xyz`, `nitter.1d4.us`, `bird.trom.tf`, `nitter.woodland.cafe`

**Result: COMPLETE FAILURE**

| Instance | Status |
|---|---|
| nitter.net | HTTP 200 but empty body (0 bytes) |
| nitter.cz | HTTP 403 |
| xcancel.com | HTTP 403 |
| nitter.lucabased.xyz | HTTP 521 (server down) |
| All others | Connection timeout / DNS failure |

Nitter instances are effectively dead as of March 2026. Twitter shut down the API access they depended on.

### 6. yt-dlp

**Method:** `yt-dlp --dump-json <URL>`

**Result: COMPLETE FAILURE for non-video tweets**

Returns "No video could be found in this tweet" for all test tweets. Only works for tweets containing video content, making it useless as a general tweet scraper.

### 7. Jina Reader (r.jina.ai) -- Bonus Test

**Method:** `curl https://r.jina.ai/https://x.com/...`

**Result: PARTIAL (title only)**

Extracts the `<title>` tag which Twitter sets to `"Author on X: \"tweet text\" / X"`. This captures the tweet text but:
- Truncated for long tweets
- No media information
- No quote tweet content
- No engagement stats
- No thread detection
- Body content is just "Don't miss what's happening" (login wall)

### 8-10. Other APIs Tested

- **Syndication API** (`cdn.syndication.twimg.com/tweet-result`): Returns empty JSON `{}` -- endpoint appears deprecated/disabled.
- **Guest Token + GraphQL API**: Guest token obtainable but GraphQL query IDs return 404 ("Query not found") -- Twitter has locked down guest access.
- **Twitter oEmbed** (`publish.twitter.com/oembed`): Returns 404 for all tested tweets.

---

## Recommendation

### Primary: fxtwitter API

```
GET https://api.fxtwitter.com/{user}/status/{id}
```

**Why:**
- Highest reliability (100% success on existing tweets)
- Clean JSON with structured error codes
- Richest metadata (text, media, quotes, threads, community notes, engagement)
- No authentication required
- Graceful 404 handling for deleted tweets

### Fallback: vxtwitter API

```
GET https://api.vxtwitter.com/{user}/status/{id}
```

**Why:**
- Same underlying data source, independent service
- Additional fields (media dimensions, conversation ID, hashtags, poll data)
- Slightly different failure mode (HTML errors need parsing)

### Implementation Notes

1. **URL parsing:** Extract `user` and `status_id` from `x.com/{user}/status/{id}` or `twitter.com/{user}/status/{id}` URLs.

2. **Thread handling:** When `replying_to` is set:
   - If `replying_to` == author's own screen_name, it's a self-thread (continuation)
   - If different, it's a reply to someone else
   - Use `replying_to_status` to fetch the parent tweet if needed

3. **Quote tweets:** The `quote` field (fxtwitter) / `qrt` field (vxtwitter) contains the full quoted tweet as a nested object.

4. **Media:** `media.all[]` (fxtwitter) / `media_extended[]` (vxtwitter) contains type (`photo`, `video`, `animated_gif`), URL, and dimensions.

5. **Error handling:**
   - fxtwitter: Check `code` field (200 = OK, 404 = deleted/unavailable)
   - vxtwitter: Try JSON parse first; if it fails, the tweet is unavailable (returns HTML error page)

6. **No other strategy works** for text-only tweet scraping without authentication as of March 2026. All server-side rendering approaches (nitter, markdown proxies, syndication API, guest tokens) have been shut down by Twitter/X.
