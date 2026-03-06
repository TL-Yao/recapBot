# Phase 0.3: 图片分类测试结果

**Date:** 2026-03-06
**Model:** google/gemini-2.0-flash-001 via OpenRouter

## 测试结果

| 图片 | 预期分类 | 实际分类 | 描述 | 正确? |
|------|---------|---------|------|------|
| meme_test.jpg (指环王 meme) | meme | meme | 《指环王》片段，常被用作网络迷因表达讽刺或反讽 | YES |
| chart_test.jpg (picsum 随机图) | meaningful | meaningful | 人们用手机拍照城市景观 | YES |
| photo_test.jpg (picsum 随机图) | meaningful | meaningful | 海滩上有一张冲浪板，背景是日落 | YES |

**注意:** chart_test 实际是随机图片（picsum），不是真正的K线图，所以分类为 meaningful 是正确的。真实测试需要实际群聊中的图片。

## 成本分析

| 图片 | Prompt Tokens | Completion Tokens | 费用 (USD) |
|------|-------------|-----------------|-----------|
| chart_test.jpg (23KB) | 2,441 | 14 | $0.000250 |
| meme_test.jpg (31KB) | 1,925 | 27 | $0.000203 |
| photo_test.jpg (56KB) | 1,409 | 20 | $0.000149 |

**平均每张图:** ~$0.0002 (约 0.02 美分)

**按每天 20-50 张图片估算:**
- 日均成本: $0.004 - $0.01
- 月均成本: $0.12 - $0.30
- **几乎可以忽略不计**

## 质量评估

- Meme 识别准确，能认出具体来源（指环王）
- 描述自然的中文输出
- 响应格式稳定，TYPE/DESC 格式 100% 遵循
- 响应速度快（每张 1-2 秒）

## 建议

1. **Prompt 可直接用于 Phase 1**，格式输出稳定
2. 需要用真实群聊图片做更多测试（K线截图、新闻截图等）
3. 成本极低，完全可以对所有图片调用分类
4. 可考虑跳过 < 5KB 的小图（多为 emoji/sticker 缩略图）
