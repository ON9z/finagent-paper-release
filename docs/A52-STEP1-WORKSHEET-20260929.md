# `A52` **Step 1** 施工图（2026-09-29）—— ⭐ 接 `fact_checker` 进 LLM 路径

> ⚠ 外部复核第二十一轮**改了步序**：**Step 1 → Step 0 → Step 2**（⚠ 原账本写 0 → 1 → 2）
> ⭐ 它的判据：⭐ **Step 1 的判据不依赖 Step 0，且更小、判据更硬、方向是【安全】** ✓
> ⚠ 且：**若先做 Step 0 而核查未接入，Step 0 会先落入编造代码，而 Step 2 将消费这些污染数据** ✓

---

## ⭐ 判据（⚠ 已写死，⛔ 不改）

> ⭐ **喂一个编造的代码（🌰 `688999` / `future_return(close, 1)`）⇒ 必须在 LLM 路径变红**，
> ⭐ **且该红进入【自动判定】，⛔ 不是只写旁白** ✓

---

## ⭐ 两处的真实现状（⚠ 本笔当场核过）

### ① `FactChecker`（`src/agent/fact_checker.py`）

```python
def check(self, text, target_date=None) -> tuple[str, list[str]]
```
- ⭐ **返回 `(validated_text, warnings_list)`** —— ⛔ **不是 `(verdict, issues)`**
- ⚠ 逐字：「`validated_text` has hallucination markers **removed/commented**」
  ⇒ ⭐ **它做的是【删 / 注释】，⛔ 不是【拒绝】** ⇒ ⭐ **「红」根本不是它现在给的** ✓
- ⭐ 结构：`check()` 里依次调 `_check_prices` · **`_check_stock_codes`** · `_check_freshness` ·
  `_check_vagueness` · `_check_confidence` · `_check_sector_claims` ✓
- ⚠ **`_check_stock_codes`（`:215`）就是「编造代码」应该命中的那条** ⇒ ⭐ **Step 1 前先喂它一条真样本**

### ② `_stage_ai_select`（`src/agent/orchestrator.py`）

```python
def _stage_ai_select(self, context: dict, regime: str) -> list[dict]
```
- ⭐ 它**已经**做了 Step 2 的一半：⭐ **`score_source: AI_SELECT_FALLBACK_TAG`** + ⭐ **落 `logger.info`**
  （⚠ 注释逐字：「让下游/探针能区分『LLM 赋分』与『兜底常量』」）✓
- ⚠⚠ **它里面【没有任何】`fact_checker` 调用** ⇒ ⭐ **这就是 Step 1 要补的洞** ✓
- ⚠ 它返回 `signals`（`symbol/name/direction/strategy_name/confidence/source/score_source/reason/combined_score`）✓
- ⚠ 它**通篇 `try/except`**，异常 ⇒ `logger.warning` + **返回 `[]`** ✓（⭐ 所以「红」要落在一个**不会被吞**的地方）

---

## ⭐ Step 1 的形状（⚠ 外部复核给的）

```python
raw = llm(...)
fc = fact_check(raw)          # ⚠ 不再只是 lazy property —— 必须【在 LLM 路径里被调用】
if fc.red:
    reject_llm_output(raw)
    log_red(fc)
    # ⭐ 自动通路里必须红，不能只写旁白
```

⚠ **落到本仓的实际形状**（⚠ 因 `check()` 返回的是 `(text, warnings)`）：
```python
_validated, _warnings = self.fact_checker.check(raw_text, target_date)
if _warnings:
    # ⭐ 不能只 logger.warning —— 那正是「只写旁白」
    # ⭐ 必须让【自动判定】看得见：候选之一是把 warnings 放进 signals 的 score_source
    #   （⚠ 但那是【设计】，见下面未解点）
```

---

## ⚠⚠ **未解点（⭐ 这是下一步真正要问/要定的东西）**

1. ⭐⭐ **「自动判定」在本仓具体是哪一个？**
   ⚠ 外部复核逐字要求「**该红进入自动判定，⛔ 不是旁白**」⇒ ⚠ 而**我没找到那个通路**
   （⚠ 已查：`fact_checker.py` 全文 grep `red`/`gate`/`_violations` **零命中**）⇒
   ⭐ **下一步必须先把它找出来**（🌰 是那个 `forward_shadow_gate`？还是 `constraint_judge`？
   还是要**新建**？）⚠ **⛔ 不许猜** ✓
2. ⚠ **「拒绝」的粒度**：⭐ `_stage_ai_select` 返回的是**一个列表** ⇒
   ⚠ 是「**整批拒绝**（返回 `[]`）」还是「**逐只剔除**」？⚠ **那是一个设计决定** ✓
3. ⚠ **`_check_stock_codes` 对 `688999` 会命中吗？** ⇒ ⭐ **先喂一条真样本**（⛔ 不假设）✓

---

## ⭐ 进度（2026-09-29 14:43 更新）

| 项 | 状态 |
|---|---|
| ⭐ **未解点 #1「自动判定在哪」** | ✅ **解了** —— ⭐ **= 策略师投票**（`:48` 逐字：「经 `_tick` 会**直接并入策略师投票的信号列表**」）⇒ ⭐ **「进自动判定」= 【不让它进投票】** ✓ |
| ⭐ **未解点 #3「核查会不会命中」** | ✅ **喂了四条真样本** ⇒ ⭐ **在【真实形状（JSON 字符串）】上会命中**，且**双向都对、无假阳性** ✓ |
| ⭐⭐ **未解点 #2「拒绝粒度」** | ✅ **外部复核裁了**：⭐ **整批拒绝可以，但必须可区分** —— ⚠ `accepted=[]` 若与「正常无候选」**不可区分就是静默 0 只** ⇒ ⭐ **必须返回 `empty_reason="fact_check_all_rejected"` 并进 `NO_TRADE_FACT_CHECK_BLOCK`** ✓ |
| ⭐ **日期参数** | ✅ **裁了：不传** —— ⚠ **但结果里必须显式记 `freshness="not_requested"`**（⛔ 不能把「未检查」记成「通过」）✓ |
| ⭐⭐ **一处真修复（已提交 `e843331`）** | ⭐ **`_check_stock_codes` 的异常原先只 `debug` + 返回空警告** ⇒ ⚠ **「无警告」与「没检查」同形** ⇒ ⭐ **已改成产出一条「未能执行」警告** ✓ ⭐ **双向喂靶过**（⚠ 还原成静默 ⇒ **精确变红**；还原后 2 passed）✓ |

### ⚠ 还剩（⭐ 下一步直接做）

1. ⭐ **在 `_stage_ai_select` 里接 `fact_checker`**（⚠ 主修复；⚠ `out` 送检 ⇒ 有警告 ⇒ 不让进投票）✓
2. ⭐ **`empty_reason="fact_check_all_rejected"`** + **`NO_TRADE_FACT_CHECK_BLOCK`**（⚠ 外部复核点名）✓
3. ⚠ **`freshness="not_requested"`** 显式记录 ✓
4. ⭐ **端到端测试**（⚠ 外部复核的假条件 #1：**喂 `688999` ⇒ 不得进入策略师投票 / paper 订单**）✓

---

## ⚠ 边界（⚠ 不可越）

⛔ **Step 4（开 `AI_SELECT_ENABLED`）= 交易路径** ⇒ ⭐ **外部复核明确判：留给人**
> ⭐ 它逐字：「**授权的是【流程裁决】，⛔ 不是【风险偏好变更】**」✓
⭐ 我可执行的：**准备 kill switch / 回滚脚本 / 预注册口径 / 前向影子监控**，
⭐ **把状态做成「只差翻开关」** ✓
