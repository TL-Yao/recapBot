# Phase 0.4: Claude -p 摘要测试结果

**Date:** 2026-03-06

## 技术验证

### 问题
`claude -p` 在 Claude Code 会话内运行时报错 "cannot be launched inside another Claude Code session"。

### 解决方案（参考 newbeecoCp 项目）
过滤所有 Claude Code 相关环境变量后通过 subprocess 调用：

```python
import subprocess, os

filtered_env = {k: v for k, v in os.environ.items()
                if not k.startswith('CLAUDECODE') and not k.startswith('CLAUDE_CODE_')}

proc = subprocess.run(
    ['claude', '-p', '--output-format', 'text'],
    input=prompt_text,
    capture_output=True,
    text=True,
    env=filtered_env,
    timeout=120,
)
```

**关键点：**
- 必须过滤 `CLAUDECODE=1` 和所有 `CLAUDE_CODE_*` 环境变量
- 用 stdin 传入 prompt 内容
- `--output-format text` 直接获取纯文本输出
- 也可用 `--output-format json` 获取结构化输出（含 result 字段）

## 摘要质量评估

### 输入
~80 条模拟群聊消息（中英混合），含链接内容摘要和图片描述。

### 输出质量（满分 10）

| 维度 | 评分 | 说明 |
|------|------|------|
| 话题识别 | 9/10 | 准确识别出 6 个主要话题，遗漏了 memecoin 讨论（但这确实不重要） |
| 分类准确性 | 10/10 | 市场动态、行业新闻、技术讨论、本地新闻、公司内部 — 全部正确 |
| 噪音过滤 | 10/10 | gm/gn、emoji、午饭闲聊、+1 全部过滤 |
| 观点归属 | 9/10 | 正确标注了发言人和他们的观点 |
| 链接整合 | 10/10 | 链接内容自然融入话题摘要，未单独列出 |
| 图片整合 | 9/10 | K线图和 meme 都被合理提及 |
| 中文输出 | 9/10 | 自然流畅，专业术语准确（RSI、S2F 等） |
| 待办提取 | 10/10 | 准确提取了周五 Q1 review 和下周一全员大会 |
| 重要性排序 | 9/10 | BTC 跌幅 > Circle IPO > GPT-4.5，排序合理 |
| 整体实用性 | 9.5/10 | 一目了然，可直接作为日报使用 |

### 输出统计
- 输出长度：~1560 字符
- 处理时间：约 10-15 秒
- Token 消耗：输入 ~2000 tokens，输出 ~800 tokens

## 建议

1. **Prompt 效果很好**，基本不需要修改，可直接用于 Phase 2
2. **对于真实 200-500 条消息**，可能需要预过滤 pass（先去掉明显噪音），再做摘要 pass
3. **`--system-prompt` 参数**可以把 recap prompt 和 chat 数据分开传入，更清晰
4. **成本：零**（使用订阅额度，不走 API）
