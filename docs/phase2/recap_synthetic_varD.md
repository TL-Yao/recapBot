<!-- Variation: D | Chat: recapTestGroup | API: claude-cli | Generated: 2026-03-06T20:52:36.826943 -->
<!-- Messages: 188 | Links: 19 | Images: 4 | Length: 4644 -->

<b>📋 群聊日报 - 2026-03-06</b>

📊 活跃成员 <b>8</b> 人 | 话题 <b>7</b> 个

━━━━━━━━━━━━━━━

<b>1. [行业新闻] AI 模型发布潮：GPT-5、Gemini 2.5、Meta Embeddings、MCP v2</b>

今天 AI 领域集中放消息：

• <b>GPT-5 正式发布</b> — reasoning 和多模态能力大幅提升，API 价格同步下调，David Zhang 建议评估迁移 (<a href="https://t.me/c/1234567890/5008">查看</a>)。Cathy Li 提出需要评估对产品的影响；Henry Wu 提醒注意数据安全合规，勿将敏感数据上传。Sam Altman 称其为 "a new paradigm"，表示与 GPT-4 的差距超过 GPT-3.5→4，正式进入"可靠 AI Agent"时代 (<a href="https://t.me/c/1234567890/5266">查看</a>)。David Zhang 表示怀疑"又在画饼？"，Alex Chen 调侃"每次发布都是 new paradigm"。

• <b>Gemini 2.5 发布</b> — David Zhang：benchmark 看起来强，实际效果还需自己测。

• <b>Meta 开源多语言 Embedding 模型</b> — Emma Liu 分享，中文效果比 OpenAI ada-002 提升明显 (<a href="https://t.me/c/1234567890/5221">查看</a>)。David Zhang 追问对比结果，Emma 确认多语言全面占优。

• <b>Anthropic MCP v2</b> — 发布新版协议，标准化 AI tool use 模式。Emma Liu：对行业影响很大 (<a href="https://t.me/c/1234567890/5430">查看</a>)。

━━━━━━━━━━━━━━━

<b>2. [行业观点] Karpathy：LLM 是 Reasoning Engine，不是搜索引擎</b>

David Zhang 分享 Karpathy 的 thread (<a href="https://t.me/c/1234567890/5228">查看</a>)：LLM 不应当作搜索引擎，而应作为 reasoning engine——最佳使用场景是多步推理，而非问事实性问题；用 trivia benchmark 评估 LLM 本身方向就错了。Alex Chen 总结："很多人用法都错了"，Bob Wang、Emma Liu 均表示认同。

━━━━━━━━━━━━━━━

<b>3. [安全] 供应链攻击报告 + AWS 东南亚区故障</b>

• <b>供应链攻击 Q1 2026 报告</b> — Henry Wu 分享：npm 和 PyPI 包遭受定向攻击 (<a href="https://t.me/c/1234567890/5203">查看</a>)。Henry Wu 检查后确认团队不受影响，但建议仍需升级依赖；Grace Huang 已完成升级。

• <b>AWS ap-southeast-1 故障</b> — EBS control plane 级联故障，恢复耗时 4.5 小时，本群 region 未受影响。Henry Wu 特别点赞其 incident response：每 15 分钟透明更新，"值得学习"。

━━━━━━━━━━━━━━━

<b>4. [技术讨论] Vector Database 选型</b>

David Zhang 发起讨论，各方意见汇总 (<a href="https://t.me/c/1234567890/5362">查看</a>)：

• Alex Chen：<b>pgvector</b> — HNSW index，百万级数据无压力，部署最省事，不用维护额外 service
• Emma Liu：<b>Milvus</b> — 规模更大时 scale 更好
• Bob Wang：<b>Qdrant</b> — Rust 实现，性能强
• 共识：1536 维 embedding 用 pgvector 足够；超大规模再考虑专用方案

━━━━━━━━━━━━━━━

<b>5. [行业新闻] 新加坡 EP 政策 & 求职市场</b>

COMPASS 框架门槛升至 40 分，salary benchmark 同步上调（Alex Chen、Cathy Li、Frank Tan）。Tech sector 整体还好，startup 拿高薪 EP 较难，大公司内部 transfer 最稳；ONE Pass 要求过高适合少数人。

求职准备资源推荐：
• 刷题：NeetCode Roadmap（Bob Wang）；medium 难度刷 200 题（Alex Chen）
• 系统设计：<i>System Design Interview</i>（Alex Xu）+ <i>Designing Data-Intensive Applications</i>（Emma Liu："经典，必读"）
• Behavioral：STAR method 练起来（Cathy Li）；Senior 级别 system design 比 leetcode 更重要（David Zhang）

━━━━━━━━━━━━━━━

<b>6. [公司内部] 团建确认 + SG AI Meetup 组队</b>

• <b>团建</b>：Cathy Li 已订好 — 周五 6:30PM，Breakout Escape Room @ Bugis，8 人，之后附近火锅（Grace Huang 推荐） (<a href="https://t.me/c/1234567890/5309">查看</a>)

• <b>SG AI Meetup</b>：3月20日，主题「LLM in Production 实践」，David Zhang 分享了报名链接，Henry Wu 和 Emma Liu 均感兴趣，可组队 (<a href="https://t.me/c/1234567890/5364">查看</a>)

━━━━━━━━━━━━━━━

<b>7. [技术讨论] GitHub Actions Runner 频繁超时</b>

Frank Tan 反映 GitHub hosted runner 最近经常 timeout (<a href="https://t.me/c/1234567890/5432">查看</a>)。讨论结论：self-hosted 更稳定但需自维护，且注意安全配置不要暴露公网（Henry Wu）；Bob Wang 推荐第三方方案 <b>Buildjet / Namespace</b>，Frank Tan 表示会去调研。

━━━━━━━━━━━━━━━

<blockquote expandable>📌 次要话题

<b>[技术讨论] Rust vs Go</b> — Alex Chen 推 Rust 的 zero-cost abstractions 和内存安全，Bob Wang 认为 Go 简单粗暴够用，David Zhang 主张看场景：系统编程 Rust，业务逻辑 Go。各方吐槽：Go 的 <code>if err != nil</code> 太啰嗦，Rust 的 compile time 太长。

<b>[开源项目] Limbo：Rust 重写的 SQLite</b> — Alex Chen 在 GitHub trending 发现，支持 async，兼容性好，Hacker News 同步热议。

<b>[前端] React 19 RSC + Tailwind v4</b> — Grace Huang 和 Bob Wang 认为 RSC 比旧 SSR 方案优雅，但 <code>'use client'</code> 到处都是（Alex Chen：习惯就好）。Tailwind v4 breaking changes 较多，已有 migration tool。

<b>[工具] Vercel v0 重大更新</b> — AI 生成 UI 质量提升，Grace Huang 认可，Bob Wang 提醒 AI 代码仍需人工调整，有时冗余。

<b>[工具] Docker 替代方案</b> — Frank Tan 吐槽 Docker Desktop 越来越吃内存，Bob Wang 推荐 OrbStack（有部分 edge case），Alex Chen 直接用 colima 命令行。

<b>[技术] Lambda 冷启动官方方案 & K8s 1.30</b> — Frank Tan 分享 AWS re:Invent talk，provisioned concurrency 终于有官方解法。K8s 1.30 废弃了部分 API，Frank Tan 提醒需要更新 manifest。

<b>[技术] Stripe Payment API v3</b> — Cathy Li 分享，完全重新设计，集成流程大幅简化。

<b>[测试] 单测覆盖率讨论</b> — 核心逻辑 80%+（Alex Chen），integration test 比 unit test 更重要（Bob Wang），前端用 React Testing Library（Grace Huang），ML 代码主要测 pipeline（David Zhang），安全别忘 OWASP Top 10（Henry Wu）。

<b>[闲聊] 球赛 / 午饭 / 下午茶 / 周末 hiking</b> — Bob Wang 昨晚看球绝杀失眠，Cathy Li 组织下午茶帮众人点单，Grace Huang 提议 MacRitchie hiking，被 Frank Tan 以"太热"为由拒绝。

<b>[内部] 通宵 debug</b> — Bob Wang 搞到凌晨三点，Henry Wu 做安全审计也很晚，靠咖啡续命。
</blockquote>

━━━━━━━━━━━━━━━

💡 <b>值得关注</b>
• 🔐 供应链攻击报告出炉 — 建议检查并升级 npm/PyPI 依赖（Henry Wu 已确认团队暂无影响）
• 🤖 GPT-5 / Gemini 2.5 接连发布 — Cathy Li 提出需评估对产品影响，待跟进
• ⚙️ GitHub Actions runner 超时问题 — Frank Tan 负责调研 Buildjet/Namespace
• 📅 <b>本周五</b>：团建 Breakout @ Bugis 6:30PM + 火锅，全员参与
• 📅 <b>3月20日</b>：SG AI Meetup「LLM in Production」，有兴趣的联系 David Zhang 报名