"""Generate synthetic test data for multi-topic group chat scenarios.

Usage:
    python scripts/generate_test_data.py [--db-path DATA_PATH] [--clear]

Inserts ~250 messages simulating a busy day in a tech group chat with
6-8 participants discussing 4-5 topics concurrently with interleaved messages.
"""
from __future__ import annotations

import argparse
import asyncio
import random
import sqlite3
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TEST_CHAT_ID = -1001234567890  # synthetic test chat, NOT real group
TODAY = datetime(2026, 3, 6)
DAY_START = TODAY.replace(hour=8, minute=0, second=0)
DAY_END = TODAY.replace(hour=23, minute=30, second=0)

USERS = [
    (100001, "alex_dev",    "Alex Chen"),
    (100002, "bob_coder",   "Bob Wang"),
    (100003, "cathy_pm",    "Cathy Li"),
    (100004, "david_ml",    "David Zhang"),
    (100005, "emma_data",   "Emma Liu"),
    (100006, "frank_ops",   "Frank Tan"),
    (100007, "grace_ux",    "Grace Huang"),
    (100008, "henry_sec",   "Henry Wu"),
]

# ---------------------------------------------------------------------------
# Topic message pools
# ---------------------------------------------------------------------------

TECH_DISCUSSION = [
    # Rust vs Go debate
    ("alex_dev",   "最近在看Rust，感觉ownership model真的很强"),
    ("bob_coder",  "Rust学习曲线太陡了，Go简单粗暴不香吗"),
    ("alex_dev",   "Go的error handling太啰嗦了，每两行一个if err != nil"),
    ("david_ml",   "我觉得看场景吧，系统编程用Rust，业务逻辑用Go"),
    ("bob_coder",  "对，我们后端都是Go写的，性能完全够用"),
    ("alex_dev",   "Rust的zero-cost abstractions是真的零开销吗？"),
    ("henry_sec",  "从安全角度看Rust的内存安全保证确实很有价值"),
    ("bob_coder",  "但是compile time真的太长了……"),
    ("david_ml",   "cargo build的时候可以去泡杯咖啡 ☕"),
    ("alex_dev",   "incremental compilation好很多了其实"),
    ("bob_coder",  "Go 1.24 刚出了一些新feature，大家看了吗"),
    ("alex_dev",   "range over func 终于stable了"),
    ("henry_sec",  "Go的crypto库更新也挺好的，原生支持更多算法了"),
    # React / Frontend
    ("grace_ux",   "React 19的Server Components大家用了吗"),
    ("bob_coder",  "用了，RSC配合Next.js体验不错"),
    ("grace_ux",   "感觉比以前的SSR方案优雅很多"),
    ("alex_dev",   "但是mental model变复杂了，'use client'到处都是"),
    ("grace_ux",   "习惯就好，默认server component反而更合理"),
    ("bob_coder",  "Tailwind v4 大家升级了吗？breaking changes不少"),
    ("grace_ux",   "升了，migration tool挺好用的"),
    # Docker / Infra
    ("frank_ops",  "Docker Desktop最近吃内存越来越厉害了"),
    ("bob_coder",  "可以试试OrbStack，轻量很多"),
    ("frank_ops",  "OrbStack确实快，但有些edge case不兼容"),
    ("alex_dev",   "我直接用colima了，命令行够用"),
    ("frank_ops",  "K8s 1.30 废弃了一些API，大家注意更新manifest"),
    # Database discussion
    ("david_ml",   "大家用什么做vector database？"),
    ("alex_dev",   "Postgres + pgvector，够用了"),
    ("emma_data",  "我们用Milvus，scale比较好"),
    ("david_ml",   "pgvector的HNSW index性能怎么样"),
    ("alex_dev",   "百万级数据没问题，再大就得考虑专用方案了"),
    ("bob_coder",  "Qdrant也不错，Rust写的，性能很好"),
    ("emma_data",  "embedding维度1536的话pgvector够了"),
    ("frank_ops",  "部署的话pgvector最省事，不用多维护一个service"),
    # CI/CD discussion
    ("frank_ops",  "GitHub Actions的runner又挂了"),
    ("bob_coder",  "自建runner还是用GitHub hosted的？"),
    ("frank_ops",  "hosted的，最近经常timeout"),
    ("alex_dev",   "我们之前迁移到了self-hosted，稳定多了"),
    ("frank_ops",  "self-hosted要自己维护机器，有点麻烦"),
    ("henry_sec",  "self-hosted注意安全配置，别暴露在公网"),
    ("bob_coder",  "可以考虑用Buildjet或者Namespace，第三方hosted runner"),
    ("frank_ops",  "好主意，我去调研一下"),
    # Testing practices
    ("bob_coder",  "大家写单测的覆盖率一般多少"),
    ("alex_dev",   "核心逻辑80%以上，其他看情况"),
    ("grace_ux",   "前端组件测试用React Testing Library"),
    ("david_ml",   "ML代码测试比较难，主要测pipeline不测模型"),
    ("bob_coder",  "integration test比unit test重要，尤其是API层"),
    ("henry_sec",  "安全测试也别忘了，OWASP top 10至少要覆盖"),
]

NEWS_SHARING = [
    ("david_ml",   "OpenAI发了GPT-5，大家看了吗 https://openai.com/blog/gpt-5"),
    ("emma_data",  "看了，多模态能力提升很大，特别是推理"),
    ("cathy_pm",   "对我们产品有什么影响？需要评估一下"),
    ("david_ml",   "API价格还降了，可以考虑迁移"),
    ("henry_sec",  "注意数据安全合规，别把敏感数据传上去"),
    ("emma_data",  "这篇分析不错 https://techcrunch.com/2026/03/05/gpt5-analysis"),
    ("david_ml",   "Claude的新模型也很强，function calling更稳定了"),
    ("alex_dev",   "https://github.com/trending 今天trending有个很有意思的项目"),
    ("bob_coder",  "哪个？"),
    ("alex_dev",   "一个用Rust写的SQLite替代品，兼容性很好"),
    ("emma_data",  "Hacker News上也在讨论 https://news.ycombinator.com/item?id=12345678"),
    ("cathy_pm",   "Google刚发了Gemini 2.5 https://blog.google/technology/ai/gemini-2-5"),
    ("david_ml",   "benchmark看起来很强，但实际用起来怎么样还得测"),
    ("henry_sec",  "最近这个供应链攻击的报告大家看看 https://security.blog/supply-chain-2026"),
    ("frank_ops",  "我们用了受影响的包吗？"),
    ("henry_sec",  "检查了，我们没受影响，但建议还是升级一下依赖"),
    ("emma_data",  "Meta开源了新的embedding模型 https://ai.meta.com/blog/new-embeddings"),
    ("david_ml",   "比OpenAI的ada-002怎么样？"),
    ("emma_data",  "多语言表现好很多，中文效果提升明显"),
    # Twitter/X links with discussion
    ("david_ml",   "Karpathy发了个很有意思的thread https://x.com/karpathy/status/1893847562091234567"),
    ("alex_dev",   "看了，他说LLM不应该被当作搜索引擎用，而是reasoning engine"),
    ("bob_coder",  "同意，很多人用法都错了"),
    ("emma_data",  "他的观点一直很有深度"),
    ("cathy_pm",   "Sam Altman刚发推了 https://x.com/sama/status/1893901234567890123"),
    ("david_ml",   "又在画饼？"),
    ("cathy_pm",   "这次说GPT-5是'a new paradigm'，有点意思"),
    ("alex_dev",   "每次发布都是new paradigm lol"),
    ("henry_sec",  "看到这个了吗 https://x.com/elikiachie/status/1893765432198765432"),
    ("frank_ops",  "那个AWS outage的thread？我们东南亚region没受影响"),
    ("henry_sec",  "对，但是看看他们的incident response，值得学习"),
    ("grace_ux",   "这个UI设计师的作品集太强了 https://x.com/designerx/status/1893654321987654321"),
    ("bob_coder",  "确实好看，但实际项目中这种设计很难落地"),
    ("grace_ux",   "至少可以做inspiration board"),
    # More article links
    ("alex_dev",   "Vercel刚发了v0的重大更新 https://vercel.com/blog/v0-update"),
    ("grace_ux",   "v0生成的UI质量确实越来越好了"),
    ("bob_coder",  "但还是需要人工调整，AI生成的代码有时候很冗余"),
    ("cathy_pm",   "Stripe发了新的payment API https://stripe.com/blog/payment-api-v3"),
    ("alex_dev",   "终于，老API用起来太痛苦了"),
    ("frank_ops",  "AWS re:Invent有个关于serverless的好talk https://aws.amazon.com/blogs/serverless-2026"),
    ("frank_ops",  "Lambda冷启动问题总算有了官方方案"),
    ("david_ml",   "Anthropic发了MCP协议的新版本 https://anthropic.com/blog/mcp-v2"),
    ("emma_data",  "tool use的标准化对行业影响很大"),
]

CASUAL_CHAT = [
    ("cathy_pm",   "今天午饭吃什么"),
    ("grace_ux",   "楼下新开了个面馆，还不错"),
    ("frank_ops",  "我带饭了"),
    ("bob_coder",  "外卖点起来"),
    ("cathy_pm",   "天气真好，要不要下午去露台喝杯咖啡"),
    ("grace_ux",   "好呀！三点？"),
    ("cathy_pm",   "行，到时候叫上大家"),
    ("alex_dev",   "哈哈哈"),
    ("bob_coder",  "666"),
    ("emma_data",  "👍"),
    ("frank_ops",  "🤣"),
    ("grace_ux",   "hhh"),
    ("bob_coder",  "有人看昨晚的比赛吗"),
    ("frank_ops",  "看了！最后那个绝杀太精彩了"),
    ("bob_coder",  "是吧！我看完直接失眠了"),
    ("alex_dev",   "我错过了，有回放链接吗"),
    ("bob_coder",  "YouTube上有 https://youtube.com/watch?v=abc123"),
    ("grace_ux",   "周末有人去hiking吗"),
    ("cathy_pm",   "我想去！MacRitchie那条线"),
    ("frank_ops",  "太热了吧，我选择在家吹空调"),
    ("emma_data",  "ok"),
    ("david_ml",   "lol"),
    ("henry_sec",  "哈哈"),
    ("bob_coder",  "+1"),
    ("alex_dev",   "这个梗太old了"),
    ("cathy_pm",   "下午茶有人要吗"),
    ("grace_ux",   "我要一杯拿铁"),
    ("bob_coder",  "美式，谢谢"),
    ("frank_ops",  "冰的冰的"),
    ("alex_dev",   "加一杯mocha"),
    ("emma_data",  "不用了谢谢"),
    ("cathy_pm",   "好的 帮你们点"),
    ("bob_coder",  "昨天那个debug搞到凌晨三点"),
    ("alex_dev",   "辛苦了老哥"),
    ("grace_ux",   "今天精神还好吗"),
    ("bob_coder",  "还行，靠咖啡续命"),
    ("david_ml",   "下次找我帮忙啊"),
    ("henry_sec",  "我也是，昨晚搞安全审计搞到很晚"),
    ("frank_ops",  "大家都辛苦了"),
    ("cathy_pm",   "今天早点下班吧"),
    ("bob_coder",  "老板说的？😂"),
    ("cathy_pm",   "我说的！PM权力"),
    ("grace_ux",   "哈哈哈哈哈"),
    ("alex_dev",   "支持！"),
]

EVENT_PLANNING = [
    ("cathy_pm",   "下周五team building大家有什么想法"),
    ("grace_ux",   "可以去escape room"),
    ("bob_coder",  "bowling怎么样"),
    ("frank_ops",  "上次bowling太累了"),
    ("alex_dev",   "escape room不错，之前没试过"),
    ("cathy_pm",   "那就escape room？我来订，几个人？"),
    ("emma_data",  "我参加"),
    ("david_ml",   "我也来"),
    ("henry_sec",  "加我一个"),
    ("bob_coder",  "count me in"),
    ("frank_ops",  "行吧我也去"),
    ("grace_ux",   "推荐Breakout那家，评分很高"),
    ("cathy_pm",   "好的，我看看周五晚上有没有位置"),
    ("cathy_pm",   "订好了！周五6:30PM Breakout @ Bugis，8个人"),
    ("alex_dev",   "收到👌"),
    ("grace_ux",   "之后可以一起吃饭"),
    ("cathy_pm",   "对，附近有家不错的火锅店"),
    ("bob_coder",  "火锅！必须的"),
    ("frank_ops",  "火锅+escape room，完美"),
    ("emma_data",  "期待！"),
    # Tech meetup
    ("david_ml",   "下个月SG有个AI meetup，有人要去吗"),
    ("emma_data",  "什么时候？topic是什么"),
    ("david_ml",   "3月20号，主题是LLM在production的实践"),
    ("emma_data",  "感兴趣，报名链接有吗"),
    ("david_ml",   "https://meetup.com/sg-ai-meetup/events/12345"),
    ("henry_sec",  "我也想去，可以一起"),
]

CAREER_TALK = [
    ("emma_data",  "最近在看机会，Data Engineer的市场怎么样"),
    ("david_ml",   "ML Engineer比较火，DE也还行"),
    ("cathy_pm",   "PM的话要有AI product经验比较吃香"),
    ("alex_dev",   "SWE永远缺人，但junior市场确实卷"),
    ("bob_coder",  "关键是要有differentiator，比如系统设计能力"),
    ("emma_data",  "感觉现在面试都要刷题，好累"),
    ("david_ml",   "system design更重要其实，尤其是senior level"),
    ("henry_sec",  "security方向机会也挺多的，很多公司在招"),
    ("frank_ops",  "DevOps/SRE也是，cloud native经验很加分"),
    ("grace_ux",   "UX那边AI工具改变了很多workflow"),
    ("alex_dev",   "LeetCode还是要刷的，medium难度刷个200题差不多了"),
    ("bob_coder",  "推荐NeetCode的roadmap https://neetcode.io/roadmap"),
    ("emma_data",  "多谢！我去看看"),
    ("david_ml",   "面试的时候behavioral也很重要，不要忽视"),
    ("cathy_pm",   "对，STAR method练一练"),
    ("frank_ops",  "大家觉得remote work还是hybrid好"),
    ("alex_dev",   "remote自由但容易孤立"),
    ("bob_coder",  "hybrid最好，一周去两三天office"),
    ("grace_ux",   "同意hybrid，需要面对面brainstorm的时候去"),
    ("emma_data",  "现在很多公司又开始return to office了"),
    ("henry_sec",  "我觉得看team culture，有些team fully remote也work得很好"),
    ("alex_dev",   "有没有人了解新加坡的EP政策变化"),
    ("cathy_pm",   "COMPASS框架现在40分才能过"),
    ("frank_ops",  "salary benchmark提高了不少"),
    ("emma_data",  "tech sector还好，基本都能到"),
    ("david_ml",   "startup的话可能比较难拿高薪EP了"),
    ("henry_sec",  "ONE Pass倒是不错，但要求太高了"),
    ("bob_coder",  "大公司内部transfer最稳"),
    ("alex_dev",   "面试准备的话推荐这本书 https://www.amazon.sg/dp/B08CMF2CQF"),
    ("cathy_pm",   "System Design Interview那本？"),
    ("alex_dev",   "对，Alex Xu写的，非常实用"),
    ("david_ml",   "还有Designing Data-Intensive Applications也推荐"),
    ("emma_data",  "DDIA是经典，必读"),
]

# Links metadata for link entries
LINK_DATA = [
    ("https://openai.com/blog/gpt-5", "article", "done", "GPT-5: Our Most Capable Model", "OpenAI Team",
     "Today we release GPT-5, our most capable model to date with significant improvements in reasoning..."),
    ("https://techcrunch.com/2026/03/05/gpt5-analysis", "article", "done", "GPT-5 Analysis: What It Means for Developers",
     "Sarah Chen", "OpenAI's latest model represents a significant leap in AI capability..."),
    ("https://github.com/trending", "article", "done", "Trending repositories on GitHub today", None,
     "A curated list of trending repositories including limbo-sqlite, rust-analyzer improvements..."),
    ("https://news.ycombinator.com/item?id=12345678", "article", "done", "Show HN: Limbo - SQLite rewrite in Rust",
     None, "Discussion about a new SQLite-compatible database written in Rust with async support..."),
    ("https://blog.google/technology/ai/gemini-2-5", "article", "done", "Introducing Gemini 2.5",
     "Google DeepMind", "Gemini 2.5 brings native multimodal understanding with improved reasoning..."),
    ("https://security.blog/supply-chain-2026", "article", "done", "Supply Chain Attack Report Q1 2026",
     "Security Research Team", "Analysis of recent supply chain attacks targeting npm and PyPI packages..."),
    ("https://ai.meta.com/blog/new-embeddings", "article", "done", "New Multilingual Embeddings Model",
     "Meta AI", "We are open-sourcing our latest embedding model with superior multilingual performance..."),
    ("https://youtube.com/watch?v=abc123", "video", "done", "Finals Highlights - Game Winner", None, None),
    ("https://meetup.com/sg-ai-meetup/events/12345", "article", "done",
     "LLM in Production - SG AI Meetup", None, "Monthly meetup discussing practical LLM deployment..."),
    ("https://neetcode.io/roadmap", "article", "done", "NeetCode Roadmap", "NeetCode",
     "A structured roadmap for coding interview preparation covering all major topics..."),
    ("https://x.com/karpathy/status/1893847562091234567", "twitter", "done",
     "Tweet by @karpathy", "Andrej Karpathy",
     "Hot take: LLMs should not be used as search engines. They are reasoning engines. The best use of an LLM is to give it a problem that requires multi-step reasoning, not to ask it factual questions. We need to stop evaluating them on trivia benchmarks."),
    ("https://x.com/sama/status/1893901234567890123", "twitter", "done",
     "Tweet by @sama", "Sam Altman",
     "GPT-5 represents a new paradigm in AI. Not just better benchmarks — fundamentally different capabilities. The gap between GPT-4 and GPT-5 is larger than GPT-3.5 to GPT-4. We're entering the era of reliable AI agents."),
    ("https://x.com/elikiachie/status/1893765432198765432", "twitter", "done",
     "Tweet by @elikiachie", "Eli Kiachie",
     "Thread on the AWS ap-southeast-1 outage today: 1/ Root cause was a cascading failure in the EBS control plane 2/ Recovery took 4.5 hours 3/ Their incident response was textbook — transparent updates every 15 min, clear customer communication. More companies should do this."),
    ("https://x.com/designerx/status/1893654321987654321", "twitter", "done",
     "Tweet by @designerx", "DesignerX",
     "Just shipped my new portfolio. Built with Framer Motion + Next.js 14. Every interaction is intentional. Feedback welcome! [images of a sleek portfolio with smooth animations and dark mode]"),
    ("https://vercel.com/blog/v0-update", "article", "done", "v0 Major Update: AI-Powered UI Generation",
     "Vercel Team", "The latest v0 update brings significant improvements to AI-generated UI components..."),
    ("https://stripe.com/blog/payment-api-v3", "article", "done", "Introducing Payment API v3",
     "Stripe Engineering", "A complete redesign of the Stripe Payment API with simplified integration..."),
    ("https://aws.amazon.com/blogs/serverless-2026", "article", "done",
     "Solving Lambda Cold Starts: Official Solution", "AWS", "New provisioned concurrency improvements..."),
    ("https://anthropic.com/blog/mcp-v2", "article", "done", "Model Context Protocol v2",
     "Anthropic", "MCP v2 introduces standardized tool use patterns for AI assistants..."),
    ("https://www.amazon.sg/dp/B08CMF2CQF", "article", "done",
     "System Design Interview - An Insider's Guide", "Alex Xu", None),
]

# Image entries to simulate
IMAGE_DATA = [
    ("file_id_screenshot_001", "screenshot", "Screenshot of VSCode with Rust error messages"),
    ("file_id_meme_002", "meme", "Drake meme: top panel 'writing tests', bottom panel 'console.log debugging'"),
    ("file_id_photo_003", "photo", "Group photo from last team lunch at the ramen place"),
    ("file_id_screenshot_004", "screenshot", "Grafana dashboard showing API latency spike"),
    ("file_id_sticker_005", "sticker", "Animated cat sticker"),
]

# Messages that accompany images
IMAGE_MESSAGES = [
    ("alex_dev", "看看这个Rust编译错误，谁能帮忙看看"),
    ("bob_coder", "真实.jpg"),
    ("grace_ux", "上次team lunch的照片翻到了"),
    ("frank_ops", "API延迟突然飙了，有人知道什么情况吗"),
    ("emma_data", "哈哈哈"),
]

# Pure noise messages
NOISE = [
    ("bob_coder", "..."),
    ("alex_dev", "嗯"),
    ("emma_data", "ok"),
    ("frank_ops", "👍"),
    ("grace_ux", "😂"),
    ("david_ml", "🔥"),
    ("henry_sec", "收到"),
    ("cathy_pm", "好的"),
    ("bob_coder", "是的"),
    ("alex_dev", "对"),
]


def _user_info(username: str) -> tuple[int, str, str]:
    for uid, uname, dname in USERS:
        if uname == username:
            return uid, uname, dname
    raise ValueError(f"Unknown user: {username}")


def _spread_timestamps(count: int) -> list[datetime]:
    """Generate `count` timestamps spread across the day with realistic clustering."""
    total_seconds = int((DAY_END - DAY_START).total_seconds())
    # Weighted toward work hours (10-12, 14-17) and evening (20-22)
    timestamps = []
    for _ in range(count):
        r = random.random()
        if r < 0.35:
            # Morning work hours 10-12
            offset = random.randint(2 * 3600, 4 * 3600)
        elif r < 0.65:
            # Afternoon 14-17
            offset = random.randint(6 * 3600, 9 * 3600)
        elif r < 0.85:
            # Evening 20-22
            offset = random.randint(12 * 3600, 14 * 3600)
        else:
            # Random throughout the day
            offset = random.randint(0, total_seconds)
        timestamps.append(DAY_START + timedelta(seconds=offset))
    timestamps.sort()
    # Add small random gaps between consecutive messages (5s - 3min)
    for i in range(1, len(timestamps)):
        if timestamps[i] == timestamps[i - 1]:
            timestamps[i] += timedelta(seconds=random.randint(5, 180))
    return timestamps


def generate_messages() -> list[dict]:
    """Build the full message list with interleaved topics."""
    # Collect all topic messages
    topics = {
        "tech": list(TECH_DISCUSSION),
        "news": list(NEWS_SHARING),
        "casual": list(CASUAL_CHAT),
        "event": list(EVENT_PLANNING),
        "career": list(CAREER_TALK),
    }

    # Build ordered list by interleaving topics in chunks
    ordered: list[tuple[str, str, str | None]] = []  # (username, text, topic)

    # Interleave: pick 1-4 messages from a random topic at a time
    topic_keys = list(topics.keys())
    topic_indices = {k: 0 for k in topic_keys}

    while any(topic_indices[k] < len(topics[k]) for k in topic_keys):
        available = [k for k in topic_keys if topic_indices[k] < len(topics[k])]
        if not available:
            break
        topic = random.choice(available)
        chunk_size = random.randint(1, 4)
        for _ in range(chunk_size):
            idx = topic_indices[topic]
            if idx >= len(topics[topic]):
                break
            username, text = topics[topic][idx]
            ordered.append((username, text, topic))
            topic_indices[topic] = idx + 1

    # Insert image messages at random positions
    for img_msg in IMAGE_MESSAGES:
        pos = random.randint(0, len(ordered))
        ordered.insert(pos, (img_msg[0], img_msg[1], "image"))

    # Insert noise at random positions (~40 noise messages)
    for _ in range(40):
        noise = random.choice(NOISE)
        pos = random.randint(0, len(ordered))
        ordered.insert(pos, (noise[0], noise[1], "noise"))

    # Generate timestamps
    timestamps = _spread_timestamps(len(ordered))

    # Build message dicts
    messages = []
    telegram_msg_id = 5000  # starting msg id

    for i, ((username, text, topic), ts) in enumerate(zip(ordered, timestamps)):
        uid, uname, dname = _user_info(username)
        is_noise = 1 if topic == "noise" else 0

        # Noise detection for short casual messages too
        if text in {"ok", "嗯", "对", "好的", "是的", "收到", "👍", "😂", "🔥", "...", "哈哈哈", "hhh",
                     "666", "+1", "lol", "哈哈"}:
            is_noise = 1

        messages.append({
            "telegram_msg_id": telegram_msg_id,
            "chat_id": TEST_CHAT_ID,
            "user_id": uid,
            "username": uname,
            "display_name": dname,
            "text": text,
            "date": ts.isoformat(),
            "reply_to_msg_id": None,
            "is_noise": is_noise,
            "topic": topic,
        })
        telegram_msg_id += random.randint(1, 3)  # simulate gaps in msg ids

    return messages


def add_reply_chains(messages: list[dict]) -> None:
    """Add reply_to_msg_id to create realistic threads."""
    # Group by topic
    by_topic: dict[str, list[int]] = {}
    for i, m in enumerate(messages):
        topic = m.get("topic", "")
        if topic and topic not in ("noise", "image"):
            by_topic.setdefault(topic, []).append(i)

    # Within each topic, create reply chains
    for topic, indices in by_topic.items():
        if len(indices) < 3:
            continue
        # ~40% of non-first messages reply to a previous message in the same topic
        for idx in indices[1:]:
            if random.random() < 0.4:
                # Reply to a previous message in the same topic
                prev_candidates = [j for j in indices if j < idx]
                if prev_candidates:
                    # Prefer replying to recent messages
                    reply_to_idx = random.choice(prev_candidates[-5:])
                    messages[idx]["reply_to_msg_id"] = messages[reply_to_idx]["telegram_msg_id"]


def insert_data(db_path: str, messages: list[dict], clear: bool = False) -> None:
    """Insert all test data into SQLite (sync for simplicity)."""
    import os
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")

    # Create tables if not exists
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        telegram_msg_id INTEGER NOT NULL,
        chat_id INTEGER NOT NULL,
        user_id INTEGER,
        username TEXT,
        display_name TEXT,
        text TEXT,
        date TEXT NOT NULL,
        reply_to_msg_id INTEGER,
        is_noise INTEGER DEFAULT 0,
        UNIQUE(chat_id, telegram_msg_id)
    );
    CREATE TABLE IF NOT EXISTS links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER NOT NULL REFERENCES messages(id),
        url TEXT NOT NULL,
        link_type TEXT NOT NULL,
        fetch_status TEXT DEFAULT 'pending',
        title TEXT,
        author TEXT,
        content TEXT,
        fetched_at TEXT,
        error TEXT,
        UNIQUE(message_id, url)
    );
    CREATE TABLE IF NOT EXISTS images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER NOT NULL REFERENCES messages(id),
        telegram_file_id TEXT NOT NULL,
        local_path TEXT,
        classification TEXT,
        description TEXT,
        process_status TEXT DEFAULT 'pending',
        processed_at TEXT,
        error TEXT,
        UNIQUE(message_id, telegram_file_id)
    );
    """)

    if clear:
        conn.execute("DELETE FROM images WHERE message_id IN (SELECT id FROM messages WHERE chat_id=?)",
                      (TEST_CHAT_ID,))
        conn.execute("DELETE FROM links WHERE message_id IN (SELECT id FROM messages WHERE chat_id=?)",
                      (TEST_CHAT_ID,))
        conn.execute("DELETE FROM messages WHERE chat_id=?", (TEST_CHAT_ID,))
        conn.commit()
        print(f"Cleared existing test data for chat_id={TEST_CHAT_ID}")

    # Build URL -> link_data lookup
    link_lookup = {ld[0]: ld for ld in LINK_DATA}

    # Track which URLs we've already inserted (message text -> url)
    url_msg_map: dict[str, list[str]] = {}
    for m in messages:
        urls = [w for w in (m["text"] or "").split() if w.startswith("http")]
        if urls:
            url_msg_map[m["telegram_msg_id"]] = urls

    # Insert messages
    msg_id_map: dict[int, int] = {}  # telegram_msg_id -> db id
    image_idx = 0

    for m in messages:
        cursor = conn.execute(
            """INSERT OR IGNORE INTO messages
               (telegram_msg_id, chat_id, user_id, username, display_name, text, date, reply_to_msg_id, is_noise)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (m["telegram_msg_id"], m["chat_id"], m["user_id"],
             m["username"], m["display_name"], m["text"],
             m["date"], m["reply_to_msg_id"], m["is_noise"]),
        )
        db_id = cursor.lastrowid
        if db_id == 0:
            row = conn.execute(
                "SELECT id FROM messages WHERE chat_id=? AND telegram_msg_id=?",
                (m["chat_id"], m["telegram_msg_id"])
            ).fetchone()
            db_id = row[0]
        msg_id_map[m["telegram_msg_id"]] = db_id

        # Insert links for this message
        if m["telegram_msg_id"] in url_msg_map:
            for url in url_msg_map[m["telegram_msg_id"]]:
                ld = link_lookup.get(url)
                if ld:
                    _, link_type, status, title, author, content = ld
                    conn.execute(
                        """INSERT OR IGNORE INTO links
                           (message_id, url, link_type, fetch_status, title, author, content, fetched_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (db_id, url, link_type, status, title, author, content,
                         datetime(2026, 3, 6, 12, 0).isoformat()),
                    )
                else:
                    conn.execute(
                        "INSERT OR IGNORE INTO links (message_id, url, link_type) VALUES (?, ?, ?)",
                        (db_id, url, "article"),
                    )

        # Insert image for image-topic messages
        if m.get("topic") == "image" and image_idx < len(IMAGE_DATA):
            file_id, classification, description = IMAGE_DATA[image_idx]
            conn.execute(
                """INSERT OR IGNORE INTO images
                   (message_id, telegram_file_id, classification, description, process_status, processed_at)
                   VALUES (?, ?, ?, ?, 'done', ?)""",
                (db_id, file_id, classification, description,
                 datetime(2026, 3, 6, 12, 0).isoformat()),
            )
            image_idx += 1

    conn.commit()

    # Stats
    total = conn.execute("SELECT COUNT(*) FROM messages WHERE chat_id=?", (TEST_CHAT_ID,)).fetchone()[0]
    noise = conn.execute("SELECT COUNT(*) FROM messages WHERE chat_id=? AND is_noise=1",
                         (TEST_CHAT_ID,)).fetchone()[0]
    links = conn.execute(
        "SELECT COUNT(*) FROM links WHERE message_id IN (SELECT id FROM messages WHERE chat_id=?)",
        (TEST_CHAT_ID,)
    ).fetchone()[0]
    images = conn.execute(
        "SELECT COUNT(*) FROM images WHERE message_id IN (SELECT id FROM messages WHERE chat_id=?)",
        (TEST_CHAT_ID,)
    ).fetchone()[0]
    replies = conn.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id=? AND reply_to_msg_id IS NOT NULL",
        (TEST_CHAT_ID,)
    ).fetchone()[0]

    conn.close()

    print(f"Inserted test data into {db_path}")
    print(f"  Messages: {total} ({total - noise} substantive, {noise} noise)")
    print(f"  Links:    {links}")
    print(f"  Images:   {images}")
    print(f"  Replies:  {replies}")
    print(f"  Chat ID:  {TEST_CHAT_ID}")
    print(f"  Date:     {TODAY.strftime('%Y-%m-%d')}")


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic test data")
    parser.add_argument("--db-path", default="./data/telrecap.db", help="SQLite DB path")
    parser.add_argument("--clear", action="store_true", help="Clear existing test data before inserting")
    args = parser.parse_args()

    random.seed(42)  # reproducible
    messages = generate_messages()
    add_reply_chains(messages)
    insert_data(args.db_path, messages, clear=args.clear)


if __name__ == "__main__":
    main()
