# P5 核对（LLM 月成本 ≤5 CNY）—— 2026-10-22

> **预测原文（逐字，`docs/backlog-master-20260917.md:833`）**
> 「| P5 | 未来 30 天生产 LLM 月成本 **≤5 CNY**（核对 2026-10-22） | >5 CNY/月 ⇒ 它的量级判断错，**成本优化才值得立项** |」
>
> **核对日 = 2026-10-22**（窗口取 `2026-09-22 ≤ ts < 2026-10-23`，正好 30 天；
> ⚠ `llm_calls` 表的**首行**就是 `2026-09-22 22:53:33` ⇒ 表生命周期与 P5 窗口重合，没有"表还不存在"的缺口）。

## 1 结论（先说）

| 口径 | 生产（890 次 / 30 天） | 全部已记账流量（9028 次） |
|---|---:|---:|
| repo 现价 · `get_cost` 原样 | **2.202 CNY** | 4.291 CNY |
| repo 现价 · 143 行补价（见 §4） | **2.502 CNY** | 4.641 CNY |
| output 价按 4.26（待核上界，§3.1）· 补价后 | **3.402 CNY** | 7.096 CNY |

⇒ ⭐ **P5 成立**：生产口径最坏情况 **3.40 CNY/月**，离 5 CNY 还有 **1.60 CNY** 余量。
⚠ **但它只在"生产口径"下成立**：把**实验流量**也算进去（10-21 一天就 1.94 CNY 的 mc4 探针），
一旦 output 单价按 4.26 记，全流量 = **7.10 CNY ⇒ 不成立**。判 P5 前必须先说清分母。

## 2 口径怎么定的（⛔ 不许事后挑）

1. **生产** = `origin='production'`（表自己的维度）**∪** `task ∈ {announcement_parser, briefing,
   attribution, strategist, learning_officer, reflector, weekly_summary, factor_generator, factor_researcher}`。
   ⚠ 为什么要并集：`origin` 列 2026-10-10 才加、10-12 才开始有 `production` 值 ⇒ 单靠它只有 **9 天**；
   09-22..10-11 那段**只能靠 task 名认**（共 407 次 / 0.82 CNY）。
   ⚠ 反过来，⛔ **不把 `origin='unknown'` 读成生产**（表自己的规矩：没被标注过的进程不许被读成生产）。
2. **单价**：`src/agent/llm_client.py:107-114` 的 `PRICING`（CNY / 1M tokens）。
   ⭐ 已核对 P5 的原始依据可被这张表**逐位复现**：`8744/1e6×1.0 + 2439/1e6×2.0 = 0.013622`
   = 它写的 **0.0136 CNY / 32 次** ✓。
3. **峰谷**：按**每行自己的 ts** 判是否落在 09:00–12:00 / 14:00–18:00（高峰 ×2）。
   ⇒ 本读数**比 P5 的原始口径更保守**（它那个 0.0136 是纯谷价）。实测窗口内 **3093/9028 行**在高峰段。
4. **token 来源**：`llm_calls.usage_json`（响应里的 `usage`），⛔ 不按字符估算。
   ⚠ 窗口内 **14 行** `usage_json` 缺失/不可解析 ⇒ 按 0 计（下界）。

## 3 两个未核（各自单独就能把结论推翻）

### 3.1 output 单价可能是 2.0 的 ~2.1 倍（`llm_client.py:95-100` 自己标着待核）

源码逐字：「官方页 flash 的 cache-miss 是 $0.15 in / $0.6 out（谷价）。⚠ 按 ≈7.1 的汇率折 CNY
约为 **1.07 / 4.26** —— ⭐ 输入 `1.0` 对得上，⚠ **输出 `2.0` 与 4.26 差约 2.1×**」。
⇒ 本核对**两套都报**（§1 第 1 行 vs 第 3 行）。生产口径下两套都 <5；全流量口径下两套**分属两边**。
⭐ 正确动作仍是它写的那条：**用官方账单 / 响应 `usage` 校准** —— 本件的 token 侧已经就绪，缺的只是账单侧。

### 3.2 未记账的通路（本读数**是下界，不是总额**）

`llm_calls` 只记走 `LLMClient.chat` 的调用。**直连 `api.deepseek.com` 的脚本一条都不进表**，实测至少有：
`scripts/futures_cup_feedback.py:129` · `futures_cup_llm_info_ablation.py:103` · `futures_cup_llm_regime.py:224` ·
`futures_cup_news_ab.py:110` · `futures_cup_news_llm.py:119` · `mc4_distill_v2_pilot.py:380` ·
`probe_deepseek_raw.py:26` · `_ask_advisor.py:33-37` · 以及 `logs/tmp/_mc4/` 下**全部** `_gen_*` / `_batch*` 批跑器
（含今晚 18:00 的 2543 次）。
⚠ 这些**多数是离线/实验**（`origin` 语义上也不该算生产），但它们是**真花钱**；
⭐ 若把其中任何一项算进"生产"，本件的数就要重算。

## 4 143 行「记成 0 成本」—— **⚠ 订正：这不是缺陷，是历史行的口径问题**

> ⚠ **初稿我写成「一个缺陷」，是错的。** 按缺陷闸门的四步重查后改口径：
> **设计文档已查** —— `src/agent/llm_client.py:24-32` 逐字：「用官方【规范名】`deepseek-flash`。
> ⚠ 旧名 `deepseek-v4-flash` **仍被接受**，但官方页逐字：那对应的模型**已退役**」
> ＋同笔提交（`0cf66a6a`，09-26 23:55）新增的守卫 `tests/test_llm_model_name_is_canonical.py:42-60`
> （每个云端 provider 的 model 必须有价键）· `:35-40` `_KNOWN_RETIRED`（禁止再用退役名）·
> `:107-124` `test_cloud_cost_is_not_silently_zero`（查不到价**必须出声**）。
> **记忆库已查** —— `grep -rn "deepseek-v4-flash" ~/.claude/projects/C--Users-<USER>/memory/` = **0 命中**（前人未沉淀这条）。

事实：本窗口 **143 行** `get_cost` 返回 0 —— `deepseek-v4-flash` **140 行**（announcement_parser 117 /
briefing 4 / strategist 2 / None 17）+ `deepseek-chat` 3 行。
⚠ **140 行的时间戳全部落在 `2026-09-22 22:53` ~ `2026-09-25 20:00`** = **09-26 改名之前**写的
⇒ ⭐ **现网的 `PROVIDERS` 只产出 `deepseek-flash`，不会再产生这种行**（守卫测试就是为此设的）。

⇒ 正确的表述：**「历史行的模型名与现价表不同名 ⇒ 不可用现表直接计价」**，是**记账口径**问题，
⛔ 不是"现网会漏价"。3 行 `deepseek-chat` 由 futures cup 脚本自选名产生（该 provider 查不到价时
`get_cost` **会 warning**，符合设计）。
⚠ 补价后：生产 2.202 → **2.502**（+0.30），全流量 4.291 → **4.641**（+0.35）。
⛔ 本轮**不动代码**：要不要给历史名建一张历史价表 = 改成本口径，需先定"v4-flash 与 flash 同价"。

## 5 「未核第 2 条」现在有答案了

原未核逐字：「**生产每日 LLM 真实调用总量未知**（`llm_call_log` 只写 `portfolio_2`，
猎豹/简报/学习官/公告解析都不进那张表）」。
⭐ **`llm_calls`（2026-09-22 建、09-23 加 task/account、10-10 加 origin）已经把这条补上**：
窗口内它**确实**收到了 `announcement_parser` 788 · `briefing` 29 · `learning_officer` 4 ·
`strategist` 11 · `attribution` 8 · `weekly_summary` 4 · `reflector` 2 · `factor_generator` 10 · `factor_researcher` 5
⇒ 那五个组件**都在这张表里**。⚠ 仍未覆盖的只有 §3.2 那批**直连脚本**。

## 6 复算命令（⛔ 别再写第二把尺）

```bash
python -X utf8 -c "
import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True)
print(c.execute('SELECT COUNT(*),MIN(ts),MAX(ts) FROM llm_calls').fetchone())"
```
逐条口径见本文件 §2；峰谷、补价两条开关分别是"按行 ts 判"与"「deepseek」开头且查不到价 ⇒ 按 flash 记"。
