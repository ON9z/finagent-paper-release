# Token 路由与成本优化（Track E）

日期 2026-09-07　依据：`full-roadmap-20260906.md` Track E + `src/agent/llm_client.py` 现状。

定位：把 token 花在刀刃上。**不是换更贵的模型**（见 `what-to-learn-avoid.md` 别学 #4——旗舰模型
救不了一个被证伪的策略），而是三件「快赢」：**错峰（高峰 ×2 省一半）+ 路由表（末位杠杆）+ 缓存前缀**。

---

## 一、路由表（`src/agent/llm_router.py`）

`route_model(task: str) -> str` 返回 provider 名，可直接喂 `LLMClient(provider=...)`。
key 条件化：解析到 `qwen` 但无 `DASHSCOPE_API_KEY` 时回退 `deepseek`（回退安全，不静默失败）。

| task | tier | provider | 为什么 |
|---|---|---|---|
| `factor_researcher` | T2 旗舰 | deepseek-v4-flash | 假设生成/证伪推理，质量优先 |
| `deep_thinker` | T2 旗舰 | deepseek-v4-flash | 交易质疑，需严格逻辑 |
| `strategist` | T2 旗舰 | deepseek-v4-flash | 策略投票/综合推理，决策核心 |
| `briefing` | T1 便宜 | qwen-turbo | 简报正文合成，模板化 |
| `attribution` | T1 便宜 | qwen-turbo | 复盘归因合成 |
| `review_system` | T1 便宜 | qwen-turbo | 复盘教练点评 |
| `learning_officer` | T1 便宜 | qwen-turbo | 学习官日复盘，量大 |
| `reflector` | T1 便宜 | qwen-turbo | 经验教训总结，盘后 |
| `weekly_summary` | T1 便宜 | qwen-turbo | 周总结 consolidate_weekly |
| `fact_checker` | T0 规则 | 本地 | 已规则实现，无 LLM |
| `classify_extract` | T0 规则 | 本地 | 分类/提取，已规则 |

**诚实边界（写死在这里，防止夸大）**：qwen-turbo 输入 0.8 vs deepseek 1.0，只省 **~20% 输入**，
且输出同为 2.0（不省）。真正的大头是：

1. **错峰**：DeepSeek 高峰（北京 09:00-12:00 / 14:00-18:00）价格 ×2，把非实时任务挪离峰 = 省一半。
2. **T0 规则**：分类/提取/fact_checker 已经规则化 = 0 成本（本轮不审计，保持现状）。

模型互换是**末位杠杆**，不是主力。当前 `DASHSCOPE_API_KEY` 未配，T1 全部回退 deepseek——所以
路由表的即时收益为 0，它的价值在「把决策显式化 + 为将来配 key 铺路」。

---

## 二、错峰调度

- `llm_client.is_deepseek_peak(dt)`：判断是否落在高峰计费窗口（×(9,0,12,0)、×(14,0,18,0)）。
- `llm_router.require_off_peak(task, dt)`：非实时任务守卫——高峰时段调用则 warn（成本 ×2），
  返回是否离峰。**只 warn 不硬阻断**（硬阻断会打断流水线）。
- 已挂守卫的调用点（都是「只 warn」的安全改动）：
  - `orchestrator.py`：`consolidate_weekly`（周总结）、`reflect_daily`（反思轨）。
  - `web_server.py`：周总结、`LearningOfficer.run_evening_session`。
- 为什么它们本就在离峰：evening 20:00 / 周总结 / 学习官都跑在盘后（18:00 后），天然离峰。
  守卫的价值是**防未来回归**——防止有人把这些任务挪进盘后 15:05 高峰段。
- 实时任务（盘中排雷、信号生成）无法错峰，**不套此守卫**。

---

## 三、缓存前缀铁律（cache-miss 是隐性成本大头）

DeepSeek 上下文缓存：命中价约为未命中的 **1/10**。缓存命中要求 prompt **前缀**（system message）
逐字节一致。因此：

> **铁律：system prompt 必须是模块级常量（或固定字面量），禁止在 `system=` 位置做任何 per-call
> 动态插值（`f"..."` / `.format()` / 字符串拼接）。** 一旦 system 每次调用都在变，缓存永久 miss。

审计结论（2026-09-07）：**全部安全**，`system=` 位置无一处动态插值。

| 模块 | system prompt 形态 | 是否安全 |
|---|---|---|
| `briefing.py:66` | 模块常量 `BRIEFING_SYSTEM_PROMPT` | ✅ |
| `factor_researcher.py:425` | 模块常量 `SYSTEM_PROMPT` | ✅ |
| `attribution.py:715` | 模块常量 `_REVIEW_SYSTEM` | ✅ |
| `deep_thinker.py:234` / `review_system.py:398` / `learning_officer.py:143,167` / `reflector.py:274` / `strategist.py:241` / `memory.py:870` | 内联固定字面量 | ✅（固定串，缓存安全；但非具名常量，**改这些模块时顺手提为常量**） |

**改这些模块时**：把内联 system 字面量提为模块常量，并确认不引入动态插值（否则 cache-miss）。

---

## 四、验证

- `python -m src.agent.llm_router` 打印任务→档位映射 + key 状态 + 峰谷。
- `route_model("briefing")` 无 `DASHSCOPE_API_KEY` 时返回 `"deepseek"`（回退），配 key 后返回 `"qwen"`。
- `require_off_peak("weekly_summary")` 在高峰时段会 warn，离峰静默。

---

## 五、逐调用点接线 + T0 审计（2026-09-07 补，Track E 继续推）

**问题**：路由表最初只接了 1 个调用点（`factor_researcher.py:440`），其余 7 个任务全走裸
`LLMClient(provider="deepseek")` —— 路由表是「装饰」而非「约束」。

**本轮接线（全部落地）**：
- `orchestrator.py` 新增 `_task_llm(task)`（按 provider 缓存的 `route_model` 工厂），接线：
  `strategist`(T2) / `reflector`(T1) / `briefing`(T1)。
- `web_server.py` 早盘/午盘简报（`pre_market`/`mid_day`）改走 `route_model("briefing")`。
- `llm_router.py` 补上缺的 `strategist`（T2，原本漏登）。
- `orchestrator.self.llm`（共享 deepseek）保留给 orchestrator 自身推理 + 工具调用（T2 核心决策，
  不套 T1）；`web_server._get_llm()`（共享 deepseek）保留给 review_system/learning_officer ——
  两者都是 T1 且无 qwen key 时本就回退 deepseek，无行为变化。

**诚实结论**：无 `DASHSCOPE_API_KEY` 时 `route_model` 对 T1 全部回退 deepseek，即时收益仍为 0；
本次价值 = 把路由表从「1/8 接线」变成「全量接线」，配 key 后 T1 任务自动切 qwen，不再有漏网。

**T0 规则替代审计（原「留作后续」项，现已闭环）**：
- `fact_checker`：已规则实现（`FactChecker()` 无 llm 入参），0 成本，✅ 无 LLM。
- `classify_extract`：已规则实现，0 成本，✅ 无 LLM。
- 其余 8 个调用点（strategist/deep_thinker/briefing/attribution/review_system/learning_officer/
  reflector/memory 合并）全是**真合成/推理**（策略投票、简报正文、复盘归因、记忆抽象摘要），
  无机械分类/提取可替换 —— **无新增规则化收益**。
- 附带发现：`trading_daemon.py:1362` 的 `DeepThinker()` 无 llm 入参（`self._llm=None`），
  盘中 deep_thinker 实际是空转（`if self._llm` 守卫跳过）。属历史遗留，非本轮问题，未动。

