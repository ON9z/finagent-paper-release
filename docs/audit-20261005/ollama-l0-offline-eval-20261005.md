[shim] llm_calls 台账改道 -> C:/Users/<USER>\finagent\logs\tmp\_eval_ollama_calls.db
[成本预声明] 任务 32 × provider 1 = **32 次调用**（temperature=0，max_tokens=3000）
             providers = ['ollama']
             ⚠ 逐 provider 的**准确率/成本/延迟三元组**在跑完时打印（`PRICING` × 实际用量 × 峰谷倍数）。

===== provider=ollama model=qwen2.5-3b-instruct =====
  [OK] tc-01                  tool_call  工具与参数都对
  [OK] tc-02                  tool_call  工具与参数都对
  [OK] tc-03                  tool_call  工具与参数都对
  [XX] tc-04                  tool_call  参数 'index_code' 值错: 期望 '000300' 实得 '沪深300'
  [OK] tc-05                  tool_call  工具与参数都对
  [OK] tc-06                  tool_call  工具与参数都对
  [XX] tc-07                  tool_call  工具错: 期望 ['get_industry_stocks'] 之一 实得 'query_iwencai_stocks'
  [XX] tc-08                  tool_call  回复不是 JSON 对象: '{"tool": "search_news", "args": {"keyword*: "跨境支付", "days*: '
  [OK] tc-09                  tool_call  工具与参数都对
  [OK] tc-10                  tool_call  工具与参数都对
  [OK] ex-01                  extract    字段全对
  [OK] ex-02                  extract    字段全对
  [OK] ex-03                  extract    字段全对
  [XX] ex-04                  extract    字段 'event_type': 期望 '回购' 实得 '公司公告'
  [OK] ex-05                  extract    字段全对
  [OK] ex-06                  extract    字段全对
  [OK] ex-07                  extract    字段全对
  [OK] ex-08                  extract    字段全对
  [XX] cl-01                  classify   标签错: 期望 '利好' 实得 '利空'
  [OK] cl-02                  classify   标签对
  [OK] cl-03                  classify   标签对
  [XX] cl-04                  classify   标签错: 期望 '开仓' 实得 '加仓'
  [OK] cl-05                  classify   标签对
  [OK] cl-06                  classify   标签对
  [XX] cl-07                  classify   标签错: 期望 '资金面' 实得 '事件面'
  [OK] cl-08                  classify   标签对
  [OK] fm-01                  format     结构合规
  [OK] fm-02                  format     结构合规
  [OK] fm-03                  format     结构合规
  [OK] fm-04                  format     结构合规
  [XX] fm-05                  format     键 'details' 类型错: 期望 object 实得 str
  [OK] fm-06                  format     结构合规

====================================================================
  L1 基线对比（判据 = L0 的确定性判据；**同一份 prompt、temperature=0**）
  类型             任务            ollama
  tool_call      10           7/10 通过
  extract         8            7/8 通过
  classify        8            5/8 通过
  format          6            5/6 通过
  合计             32       24/32 (75%)

  ── 三元组（立案文档 `:103` 要求）──
  时刻 = 2026-10-05 21:08:20 ⇒ 计价档 = 谷价（表内目录价）   ⚠ 单价 CNY/1M tokens，峰谷差 2×（llm_client.py:68-70）
  provider                  准确率      总耗时s     均s/次     输入tok     输出tok     成本CNY
  ollama                   75%        12     0.36      7789       763    0.0000

  ⚠ 读数须知：① 失败里包含「回复不是 JSON」⇒ 格式遵循算能力的一部分；② n 小（32）且**同题会翻转**（实测 tc-07 在 v3/v4 之间翻转）⇒ **±1 题（≈3pp）是噪声**，只能读「是否可区分」，不能排座次；③ ⚠ **本行曾写「未回答『蒸馏小模型够不够格』」—— 已过期**（2026-09-23 订正）：L2 已用**同一 runner** 量过本地 `qwen2.5-3b-instruct`（72% vs flash 97%，格式类胜任/语义类掉）⇒ 该问题**已被回答**，见 `docs/decision-llm-distillation-20260919.md` 的 L1 六轮与总账 `:556-600`。
