# DeepSeek 咨询（2026-10-06）：`AI_SELECT_ENABLED` 开关的**执行形状**

> ⚠ 提问**不含**账本正文、⛔ 不含凭据、⛔ 不含用户数据；只含**机制形状 + 计数 + 键名**。
> ⭐ 计数**当场跑**（只读库/账本），⛔ 不转述旧产物。

## 我的提问（全文）

> # 背景
> 
> 一个 A 股 paper-trading 系统，两个账户：**猎豹/main_paper**（5 万，盘中，走 TradingDaemon）· **鳄鱼/portfolio_2**（50 万，盘后，走 AgentOrchestrator）。
> `LLM` 选股路径住在 `AgentOrchestrator`（= 鳄鱼）。
> 
> ## 1. 那道 kill switch 的**自声明前置条件**（源码逐字）
> 
> ```python
> # 从 `_stage_ai_select` 产出的 BUY 候选，经 `_tick` 会**直接并入策略师投票的信号列表**
> # ⇒ 也就是 **LLM 的输出本来在交易决策路径上**。
> # ⚠ 在这道常量之前，这条路径**唯一的保险丝是「`.env` 里恰好没有 IWENCAI_API_KEY`」** ——
> #   即 `query_iwencai_stocks` 优雅返回空 ⇒ 没有信号。**那是巧合，不是设计**：
> #   补一个 key 是部署时的常规动作，一补就得到一个**不可审计**的交易信号源。
> #   （不可审计的理由：`llm_call_log` 的写者把账户**硬编码成 portfolio_2**，
> #     猎豹账户的 LLM 调用根本不落库；且写失败只 `logger.debug` = 静默失败。）
> # ⇒ `docs/decision-llm-distillation-20260919.md` 的 L4 明写：
> #   「小模型只做**非决策**角色；一旦参与交易相关判断，需可解释/可审计」
> # ⚠ 与 `paper_broker.FAST_TRACK_READ_ONLY` 同模式：**故意不放 config**。
> #   要重新启用必须**改代码**，并在改之前先补上 L0 评估集与双账户审计
> AI_SELECT_ENABLED = False
> ```
> 
> ## 2. 我实测的两个前置条件
> 
> - **L0 评估集** ✅：`evals/tasks.jsonl` = 注释 3 行 + **32 条** JSON 任务（tool_call 10 / extract 8 / classify 8 / format 6），
>   `evals/run.py` 是确定性打分器（判据**无 LLM 当裁判**），`evals/README.md` 8.9 KB。
> - **双账户审计** ❌：表 `llm_calls`（每**次**调用一行）**已有 `account` 列**（2026-09-23 加），
>   但 **810/810 行 account 全为 NULL**。原因：`LLMClient.__init__(..., account=None)` 有这个形参、
>   `_record_llm_call` 也确实读 `getattr(client, "account", None)`，**但没有任何一个调用点传 `account=`**。
>   （同表 `task` 列则有值：516 NULL / 277 `announcement_parser` / 10 `briefing` / 4 `strategist` / 3 `a129_evidence`。）
>   另一张表 `llm_call_log`（每**日**一行，鳄鱼专用）**硬编码** `LLM_CALL_LOG_ACCOUNT = "portfolio_2"`（21 行，猎豹 0 行），
>   且它的写失败路径是 `logger.debug(...)` = **静默**。
>   猎豹侧（`src/agent/trading_daemon.py`）**全文不含 `llm`/`LLM`** ⇒ 猎豹当前**不调 LLM**。
> 
> ## 3. ⭐ 我新测出的第二把开关（决定性的）
> 
> `.env` 里 **`IWENCAI_API_KEY` 不存在**（我只看键是否在场与长度，⛔ 不读值）。
> `query_iwencai_stocks` 在无 key 时**优雅返回 `[]`** ⇒ `_stage_ai_select` 返回 `[]` ⇒ `signals + []` ⇒ **零行为变化**。
> 
> ⇒ ⭐ **`AI_SELECT_ENABLED` 与 `IWENCAI_API_KEY` 是两把相互独立的开关，此刻【两把都是关的】。**
> ⇒ 只翻 `AI_SELECT_ENABLED` = 「已开」的**外观** + 零行为 ⇒ **正是本项目一直在治的「看起来在工作」那一族**。
> ⚠ 而且它**把独立保险丝从两根减到一根**：剩的那根恰是注释所斥的「**巧合，不是设计**」。
> ⚠ 补 key 是**采购/部署**动作（付费 API），我无授权。
> 
> ## 4. 该条目自己的**分步计划**（逐字，来自账本状态格）
> 
> > **Step 0 影子通道**：LLM **同时**产出 ①股票名单 ②**因子表达式**，两者都落**新表**；判据 = 新表有行 **且** `recommendations_json` **逐字节不变**。
> > **Step 1**：接 `fact_checker` 进 LLM 路径；判据 = **喂编造代码 `999999` 必须红**。 ← ✅ 已做
> > **Step 2**：**干掉 0.5 常量**；判据 = **不同 prompt 必须产出不同的分数向量**。⚠ **这是「共同选股」成立的前提**。
> > **Step 3**：B 线因子表达式走**既有审判台**（六关 + family_wise + backtest_overfit + IC/PBO）—— **不新造评判机制**。
> > **Step 3.5 合并口径**：LLM 名单×因子分数怎么合？⚠ **默认应是「LLM 名单作为【一个信号】进既有池」，不是旁路加权** —— 因为既有池有闸门、旁路没有。**此处需定口径**（属 A38 本体）。
> > **Step 4** 🔴：开开关 = **交易路径** ⇒ 仍需你点头。
> > ⚠ **评估口径（③ 的约束）**：**全程不能用历史回测评估**（知识窗内）⇒ 走**前向影子 + 预注册**。
> 
> 并且另一条（A38）逐字：「⚠ **两者要么一起动、要么都不动**（⚠ 单开开关而不改架构 = 让 LLM 的候选走老路）」。
> 
> **当前实现**（Step 2 只做了「最小改正」）：每只候选 `confidence = combined_score = 0.5`（具名常量 `AI_SELECT_FALLBACK_SCORE`），
> 带标签 `score_source = "fallback_no_llm_score"`，并 `logger.info` 打出实际值与来源。
> 源码注释逐字：「⚠ **真正的"给 LLM 赋分"是另一步**（需先定义 LLM 输出的分数 schema），**不在本次**」。
> 调用点：`signals = (signals or []) + ai_sigs`（追加进池，由下游 `SignalEngine` 4 层管线过滤）。
> 
> **风险面**：`paper_broker.FAST_TRACK_READ_ONLY = True` ⇒ 两账户**只产信号、不下单** ⇒ 风险是**决策记录/重放一致性**，⛔ 不是资金。
> 
> ## 5. 用户刚给的授权（逐字）
> 
> 我问「`AI_SELECT_ENABLED` 硬编码默认 False … 开它 = 交易路径行为变更。开不开？」；用户答：**「开」**。
> （更早的裁决：Step 0–3.5 纯增量可逆 ⇒ 「可做」；只有 Step 4 需点名 —— 现已点名。）
> 
> # 请你判（逐条，⛔ 不要泛泛而谈）
> 
> - **Q1** 在上面 §3 那条实测（补 key 之前翻开关 = 零行为 + 少一根保险丝）之下，「开」的**最优执行**是什么？
>   请明确选一种并说为什么：**(a)** 直接翻 `AI_SELECT_ENABLED = True`（接受今天惰性）；
>   **(b)** **不翻**，先做 Step 0–3.5，把状态做成「只差补 key + 翻开关」；
>   **(c)** 翻，但**同时**加一道「key 不在场 ⇒ 启动即显式告警/落地一条 record」的**可见性**，⚠ 使「已开但惰性」不再与「未开」同形；
>   **(d)** 别的。
> - **Q2** 双账户审计：把 `llm_calls.account` 做成**真值**的**最小正确形状**是什么？
>   ⚠ 我倾向在**构造点**传 `account=`（`AgentOrchestrator.llm` 与 `_task_llm` 两处，值取既有单一源 `LLM_CALL_LOG_ACCOUNT`）。
>   请判：够不够？还是要 `account` 也支持**按次覆盖**（像 `task` 那样）？⚠ 以及 `llm_call_log` 的 `logger.debug` **静默失败**该不该在本笔一并治（它自己声明「绝不阻断 daily cycle」）？
> - **Q3** Step 2 的分数 schema：在**补 key 之前**能不能先定义并落地（让 LLM 输出 per-stock 分），
>   还是必须等真实工具返回才能定？⚠ 判据是「不同 prompt ⇒ 不同分数向量」——
>   ⚠ 这判据**在无 key 时结构性无法满足**（返回恒空）⇒ 请给出**无 key 时也能跑的等价判据**（若有）。
> - **Q4** Step 3.5 的合并口径：直接采纳格内那个默认（「LLM 名单作为**一个信号**进既有池」）吗？
>   ⚠ 而既有池里**其它信号的分数分布**是什么样的量级（`combined_score` 一般取值域）——
>   若 LLM 一律 0.5 而规则分常在 0.6–0.9，那 LLM 信号会被**系统性排在后面**；这是可接受的默认，还是该另定？
> - **Q5** 若我最终选 (c)：那道「已开但惰性」的**可见性**该长什么样才**不会**变成又一条「看起来在工作」的守卫？
>   ⚠ 请给一个**能被复跑验证**的形状（一个 SELECT / 一条断言），⛔ 不要「加个日志」这种描述。

### 结论（`content`）

## Q1 — 「开」的最优执行

**我判：(b)。不翻 `AI_SELECT_ENABLED` 本身；先把 Step 0–3.5 和双账户审计做完，做成「只差补 key + 翻开关」的状态。**

理由：

- §3 已证明：今天翻 `AI_SELECT_ENABLED=True`，因为 `IWENCAI_API_KEY` 不在场，`query_iwencai_stocks` 返回 `[]`，`_stage_ai_select` 返回 `[]`，`signals + []`，**零行为变化**。
- 这会把独立保险丝从两根降到一根，而且剩下那根正是注释里骂的「`.env` 里恰好没有 key」——**巧合，不是设计**。
- 更危险的是：今天翻成 `True` 后，将来补 key 是常规部署动作。一补 key，LLM 候选就会进入交易路径，而 `llm_calls.account` 仍是 810/810 NULL，双账户审计没落地，Step 3.5 合并口径也没落地。这等于绕过 `AI_SELECT_ENABLED` 注释自声明的前置条件。
- A38 也明说：**单开开关而不改架构 = 让 LLM 候选走老路**。所以不能单独翻。

因此：

- **(a) 直接翻**：不可接受。
- **(c) 翻 + 可见性**：比 (a) 好，但若只是「告警/落 record」，它不构成保险丝。将来补 key 后，告警消失，路径自动激活，仍然绕开审计。**单独 (c) 不够。**
- **(b) 不翻，先做 Step 0–3.5 + Q2 双账户审计**：这是正确执行。用户说的「开」应记录为 `approved_step4=true`，但 `step4_ready=false`；等 ready 后，在一个 commit 里同时翻开关、接上新合并口径、启用 account 审计。
- **(d) 若运营上必须今天让 flag 字面为 True**：唯一可接受的变体是「硬门闩」：
  - `AI_SELECT_ENABLED = True`
  - 但真正发射候选的条件是：`AI_SELECT_ENABLED && IWENCAI_API_KEY present && AI_SELECT_AUDIT_READY`
  - `AI_SELECT_AUDIT_READY` 在双账户审计和 Step 3.5 落地前硬编码 `False`
  - 任一条件不满足，返回 `[]`，并写一条 `ai_select_inert` 状态记录。
  
  这不是 (c) 的「仅告警」，而是把第二根保险丝设计化。**但我仍首选 (b)**，因为没必要先制造一个「enabled but inert」的新状态。

---

## Q2 — `llm_calls.account` 的最小正确形状

**构造点传 `account=` 是够当前拓扑的，但正确形状应同时支持按次覆盖，并且禁止再写 NULL。**

最小正确形状：

1. **构造点默认 account**
   ```python
   AgentOrchestrator.llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)
   _task_llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)
   ```
   值用既有单一源 `LLM_CALL_LOG_ACCOUNT`，当前即 `"portfolio_2"`。

2. **按次覆盖**
   `_record_llm_call` 里做成：
   ```python
   acct = account or getattr(client, "account", None)
   if acct is None:
       raise ValueError("llm_calls.account missing")
   ```
   优先级：显式按次 `account` > `client.account` > 报错。
   
   为什么还要按次？因为 `task` 已经按次覆盖，说明同一个 client 可以按调用变化。account 当前虽然基本是 client 级，但将来若出现共享 client、meta-orchestrator、或一个 daemon 代不同账户调用，构造点默认不够。加这个成本极低。

3. **历史 810 行**
   先跑：
   ```bash
   rg 'LLMClient\('
   ```
   如果证明生产构造器只有 `AgentOrchestrator.llm` 和 `_task_llm`，且猎豹侧确实不调 LLM，那么：
   ```sql
   UPDATE llm_calls SET account = 'portfolio_2' WHERE account IS NULL;
   ALTER TABLE llm_calls ALTER COLUMN account SET NOT NULL;
   ```
   如果不能证明，不要硬 backfill 成假真值。至少写 `legacy_unknown`，但双账户审计就不能宣称完成。

4. **`llm_call_log` 的 `logger.debug` 静默失败**
   该一并治。它声明「绝不阻断 daily cycle」，所以不要改成抛异常阻断。正确做法：
   ```python
   except Exception:
       logger.warning("llm_call_log write failed account=%s task=%s", account, task, exc_info=True)
       AUDIT_INCOMPLETE.set()
   ```
   再加一个可测试的 health flag / counter。测试里 monkeypatch insert 抛异常，断言：
   - daily cycle 不炸
   - warning 出现
   - `AUDIT_INCOMPLETE` 为真
   
   静默失败是审计表的大忌。可以不阻断业务，但必须让审计状态可见。

---

## Q3 — Step 2 分数 schema 能否在补 key 前落地

**可以定义并落地 schema/parser/fallback，但不能宣称 Step 2 完成。**

Step 2 的真实判据「不同 prompt ⇒ 不同分数向量」需要真实 LLM 返回。无 key 时 `query_iwencai_stocks` 恒空，这个判据**结构性无法满足**。

可以先落地 schema v1：

```json
{
  "version": 1,
  "stocks": [
    {
      "code": "600000",
      "score": 0.73,
      "confidence": 0.8,
      "reason": "optional",
      "factor_expression": "optional"
    }
  ]
}
```

校验：

- `score ∈ [0,1]`
- `code` 归一化
- 无重复 code
- 非法/缺字段 → 解析失败，走 fallback
- `score_source = "llm"` 只在真实 LLM 分数进入时打
- 无 LLM 分时：`combined_score = AI_SELECT_FALLBACK_SCORE`，`score_source = "fallback_no_llm_score"`

无 key 时也能跑的等价判据，拆成三条：

1. **Parser/fixture 判据**
   ```python
   a = parse_llm_scores('{"stocks":[{"code":"600000","score":0.9}]}')
   b = parse_llm_scores('{"stocks":[{"code":"600000","score":0.1}]}')
   assert vector(a) != vector(b)
   ```
   证明解析器没有硬编码 0.5。

2. **Fallback 判据**
   ```python
   monkeypatch.delenv("IWENCAI_API_KEY", raising=False)
   out = _stage_ai_select(...)
   assert out == []
   # 或注入 fake candidates 时：
   assert all(x["score_source"] == "fallback_no_llm_score" for x in out)
   assert not any(x["score_source"] == "llm" for x in out)
   ```

3. **Prompt 传递判据**
   用 mock LLM：不同 context 构造出的 prompt 必须不同；mock 按 prompt 返回不同 fixture，解析后分数向量必须不同。
   这验证的是 pipeline，不是真实模型。

真实 prompt-sensitivity 测试保留为：
```python
@pytest.mark.requires_llm
@pytest.mark.requires_iwencai
```
在无 key 时 skip。**不要用 mock 通过后把 Step 2 标成完成。**

---

## Q4 — Step 3.5 合并口径

**架构默认可以采纳：LLM 名单作为「一个信号」进既有池，不是旁路加权。但 0.5 不能作为最终合并分数。**

先说数据：你给的资料里没有 `combined_score` 的真实分布，不能靠猜。应该先跑类似：

```sql
SELECT
  source,
  count(*) AS n,
  min(combined_score) AS min,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY combined_score) AS p50,
  percentile_cont(0.9) WITHIN GROUP (ORDER BY combined_score) AS p90,
  max(combined_score) AS max
FROM signals
WHERE created_at > now() - interval '30 days'
GROUP BY source
ORDER BY n DESC;
```

如果结果真如你假设：规则分常在 `0.6–0.9`，而 LLM 一律 `0.5`，那么 LLM 信号会被系统性排在后面，甚至被阈值直接过滤。

这个结果分两种解释：

- **作为影子/保守默认：可接受。** LLM 先不影响选股，只记录、只审计。
- **作为「共同选股」：不可接受。** 因为 LLM 信号永远低分，等于没参与。

所以 Step 3.5 的正确口径应是：

1. LLM 是独立 source：`source = "llm_ai_select"`。
2. 走既有 `SignalEngine` 同一套 4 层闸门，不旁路。
3. 不用硬编码 0.5 当最终合并分。
4. Step 2 完成前：LLM 信号进池但标 `dry_run` 或贡献权重 0，避免 0.5 假装参与排名。
5. Step 2 完成后：用真实 `llm_score`。若 LLM 分数分布与规则分不同，用源内归一化/分位数映射/rank-based 合并，**不要直接把 LLM score 加到规则 `combined_score` 上**。
6. 合并权重必须能解释、能复跑、能审计。

结论：默认的「一个信号进既有池」是对的；但「一律 0.5」只能当占位符，不能当合并策略。

---

## Q5 — 若最终选 (c)，可见性该长什么样

**不能只是「加个日志」。必须是 fail-closed、可查询、可复跑验证的状态。**

建议形状：一张状态表/视图，记录每次 `_stage_ai_select` 入口的实际有效状态。

```sql
CREATE TABLE ai_select_state (
  observed_at timestamptz NOT NULL DEFAULT now(),
  run_id text NOT NULL,
  ai_select_enabled boolean NOT NULL,
  iwencai_key_present boolean NOT NULL,
  dual_account_audit_ready boolean NOT NULL,
  effective boolean GENERATED ALWAYS AS (
    ai_select_enabled AND iwencai_key_present AND dual_account_audit_ready
  ) STORED,
  reason text NOT NULL
);
```

`_stage_ai_select` 入口写一行：

- 无 key：`reason = 'missing_iwencai_key'`
- key 有但审计未就绪：`reason = 'dual_account_audit_not_ready'`
- 都满足：`reason = 'active'`

复跑验证的 SELECT：

```sql
SELECT *
FROM ai_select_state
WHERE ai_select_enabled = true
  AND effective = false;
```

只要返回行，就说明「已开但惰性」。这不是「看起来在工作」，而是明确报告「请求开启，但实际无效，原因是 X」。

再配一条断言/测试：

```python
def test_enabled_without_key_is_visible(db):
    with env(AI_SELECT_ENABLED=True, IWENCAI_API_KEY=None):
        assert _stage_ai_select(...) == []

    row = db.fetchone("""
        SELECT reason, effective
        FROM ai_select_state
        WHERE ai_select_enabled = true
        ORDER BY observed_at DESC
        LIMIT 1
    """)
    assert row.effective is False
    assert row.reason == "missing_iwencai_key"
```

关键点：如果这条状态记录写失败，不能继续静默。应当把 health 置为 degraded，或在该路径直接 raise。否则它又会变成下一条「看起来在工作」的守卫。

### 推理链（`reasoning_content`）

We need answer in Chinese likely. Need judge each question concretely, no generalities. Need inspect given context. We need reason about paper-trading system. Need provide optimal execution etc. We have no files but detailed. Need answer Q1-Q5. Need be precise. We can propose minimal changes. Need maybe mention cannot actually edit? We're advisor.

Need parse whole problem. It asks "请你判（逐条）". Need answer each.

Important constraints:
- Two accounts: main_paper (cheetah) 50k intraday TradingDaemon; portfolio_2 (croc) 500k after-hours AgentOrchestrator. LLM selection path in AgentOrchestrator = crocodile.
- AI_SELECT_ENABLED constant False in _stage_ai_select. It gates LLM candidate selection? If enabled, _stage_ai_select produces BUY candidates via query_iwencai_stocks? Actually it uses IWENCAI API key. Without key returns [].
- There is also IWENCAI_API_KEY absent. Thus two switches both off. Turning AI_SELECT_ENABLED True with no key = no behavior change, reduces independent fuses from 2 to 1 because only key absence remains. And that remaining is "coincidence not design".
- User authorized "开" after asking open AI_SELECT_ENABLED? They said "开". Need decide best execution given §3. Options (a)-(d).
- Q2 audit: llm_calls.account all NULL. Minimal correct shape. User leaning pass account at construction points AgentOrchestrator.llm and _task_llm, value from LLM_CALL_LOG_ACCOUNT. Is it enough? Or need per-call override like task? And llm_call_log silent failure logger.debug should be fixed? It declares doesn't block daily cycle.
- Q3 Step2 score schema before key? Can define/land? Need no-key equivalent criterion for "different prompt => different score vector" since returns always empty. Need if possible.
- Q4 Step3.5 merge: adopt default "LLM list as one signal into existing pool"? Need know other signal combined_score distribution. If LLM 0.5 and rules 0.6-0.9, systematically lower. Acceptable default or define? Need answer.
- Q5 If choose (c), visibility shape not "looks working", reproducible SELECT/assertion.

Need formulate. Let's dig deeper.

We need perhaps infer architecture. AI_SELECT_ENABLED False constant in _stage_ai_select. It likely has comment. Step 0-3.5 plan. Step 4 open switch. User authorized Step 4. But due to §3, direct open has zero behavior. The optimal execution likely (c) maybe? Or (b)? Need decide. User asks "在上面 §3 那条实测...之下，「开」的最优执行是什么？请明确选一种并说为什么". Since user authorized "开". We should not ignore. Maybe best is (c): flip but add visibility that key absent means enabled but inert. But need ensure doesn't reduce fuses? Wait if flip AI_SELECT_ENABLED True while key absent, independent fuses from 2 to 1. But if add explicit startup warning/record, does that restore safety? It doesn't prevent accidental later key addition. It only makes state visible. Need maybe also add a second designed guard: require explicit `AI_SELECT_REQUIRE_KEY` or `AI_SELECT_KEY_REQUIRED`? But if key absent, enabled but no behavior. If later key added, behavior activates without code change? Wait key addition is .env change, not code. If AI_SELECT_ENABLED True and key later added, then LLM path activates. The original comment wanted re-enable requires code change and L0 + dual audit. If we flip True now, later adding key (deployment routine) will activate path. But we have L0, but dual audit not ready. So dangerous. Option (c) only adds warning, not block. If key later added, warning disappears and path activates. That's not safe. Maybe we should choose (b): do not flip until Step 0-3.5 and dual audit done. User said "开" but "开" under wrong assumption? We need maybe judge: given new measurement, "开"的最优执行 is not direct flip. We can interpret authorization for Step 4, but due to §3, the correct execution is (b) or (c) depending. The question asks "在 §3 ... 之下，「开」的最优执行是什么？ 请明确选一种...". We need maybe choose (b) because opening now = zero behavior + reduces fuse + violates comment's precondition (dual audit missing). But user authorized "开". Can we say the best execution of "开" is (b) "不翻，先做 Step 0-3.5，把状态做成只差补 key + 翻开关"?? That's not opening. But maybe "开" command should be reinterpreted as "go ahead with Step 4? But Step 4 requires after Step 0-3.5. Since Step 0-3.5 not done. Hmm.

Let's read user: "用户刚给的授权（逐字） 我问「AI_SELECT_ENABLED 硬编码默认 False … 开它 = 交易路径行为变更。开不开？」；用户答：「开」。（更早的裁决：Step 0–3.5 纯增量可逆 ⇒ 「可做」；只有 Step 4 需点名 —— 现已点名。）"

They ask Q1: "在上面 §3 那条实测（补 key 之前翻开关 = 零行为 + 少一根保险丝）之下，「开」的最优执行是什么？ 请明确选一种并说为什么： (a)... (b)... (c)... (d)..."

We need maybe say the authorization "开" is insufficient/ambiguous because it was obtained under model that opening changes trading path;实测 says it doesn't. Thus "开" cannot be executed as (a). Best is (c)? Let's evaluate.

Option (b) "不翻，先做 Step 0–3.5，把状态做成「只差补 key + 翻开关」". But user said open; if we don't flip, we're not following. However maybe we can execute Step 0-3.5 first and then Step4 flip after dual audit? But Step4 needs open. Yet Step 0-3.5 are prerequisites. The plan itself says Step 4 after Step 0-3.5. The earlier ruling: Step0-3.5 can do; Step4 needs point. Now pointed. But Step0-3.5 not done? The prompt says "当前实现（Step 2 只做了「最小改正」）". So Step2 not fully done. Step1 done. Step0? Not mentioned. Step3/3.5 not done. So opening now is premature. If we interpret "开" as go ahead with Step4, we still need prerequisites? Maybe Step4 = open after steps. The user asks optimal under §3. We can say: choose (b) for now, but with explicit staging: do Step0-3.5 and dual account audit; then flip in same commit as a designed second fuse? Wait Q1 options include (c) flip now + visibility. But if we choose (b), we aren't opening. The user's authorization remains but deferred? We need justify: "开" is not an atomic action; given §3, the only safe way to honor "开" is to turn it into a conditional: first make opening meaningful and auditable; then flip. But Q1 asks "最优执行" maybe answer (b) plus condition. Hmm.

Let's analyze safety. Current state:
- AI_SELECT_ENABLED False.
- IWENCAI_API_KEY absent.
- If flip True now: no behavior. Later adding key (routine) would enable LLM candidates into signals. Dual audit not ready. L0 ready. Step0-3.5 not done. So risk: future accidental activation. The constant comment says re-enable must change code and before that L0 + dual audit. We have L0, not dual audit. So flipping violates self-declared precondition. The user authorization to open might override? But as engineer, we should not silently violate. We can say: the "开" authorization was for Step4, but Step4's own gate includes Step0-3.5 + dual audit. The right execution is not (a). (b) is correct if we interpret "开" as "approve the eventual opening once prerequisites are met" but not now. But the question likely expects choosing (c) maybe? Let's see Q5: "若我最终选 (c)：..." They ask Q5 conditional. So they expect possible (c). Need answer Q1 maybe recommend (c)? Let's think.

The user is likely the operator. They ask "请你判". We can say best is (c) modified: flip but add hard guard that if key absent, startup records `AI_SELECT_ENABLED=true` with `inert_reason=missing_iwencai_key`; and if key present but account audit incomplete, refuse to enable? Wait that changes. Could choose (d): "翻，但加一道编译期/启动期硬条件：必须 `IWENCAI_API_KEY` 存在且双账户审计 true 才允许交易路径；否则启动即 fail closed 或显式 record." But user options only. Could be (d) else. Need decide.

Let's revisit the comment: "⚠ 与 paper_broker.FAST_TRACK_READ_ONLY 同模式：故意不放 config。要重新启用必须改代码，并在改之前先补上 L0 评估集与双账户审计". So to re-enable, need L0 and dual audit. L0 done, dual audit not. Therefore we cannot enable. The user authorization "开" does not fulfill dual audit. So the optimal execution is (b): don't flip; do Step 0-3.5 and dual audit; then flip. But the question asks "在 §3 之下，开的最优执行". Maybe answer: The "开" is not executable today as (a). The best execution is (b) with a concrete gate: implement dual audit and Step0-3.5, then turn True in a separate commit whose diff includes `account=` and a startup assertion that key present. If forced to flip now, choose (c) plus a hard guard? But we can say (b) is correct; if the user insists on a visible "已开" state now, then (c) is only acceptable if it is not just warning but a fail-closed guard that prevents later key addition from activating until dual audit is true. Hmm.

Question wording: "请明确选一种并说为什么". We can pick one. Maybe pick (c) because user already said "开", and (c) addresses the issue of "已开但惰性" not same as "未开". But does it violate dual audit? It flips enabled while dual audit not done. But since key absent, no behavior. However later key addition would activate without dual audit. To prevent that, need more than visibility. Option (c) only says "加一道「key 不在场 ⇒ 启动即显式告警/落地一条 record」的可见性". It doesn't block later key addition. If key added, warning gone and path active. That's dangerous. But if we also implement dual audit before key added, maybe okay. But Q1 asks under §3; maybe the best is (c) because it honors "开" while making inert state visible. But I as safety engineer would choose (b) or (d) modified.

Let's see Q2: They ask about dual account audit. If Q1 (b), we need Q2 as first step. If Q1 (c), still need Q2. Q5 asks if ultimately choose (c), visibility shape. They likely expect Q1 maybe (c) because user authorized open and wants not just leave off. But also Q5 conditional. Let's not assume.

We need provide robust answer: Q1: No, don't choose (a). Choose (b) as the only safe execution of the authorization, because "开" is Step 4 and Step 4's own precondition is dual audit; §3 shows flipping now doesn't even exercise the path. If you demand a visible enabled flag now, then the acceptable variant is (c)+hard guard = (d), but I don't recommend. Wait the prompt asks "请明确选一种". We can say "我选 (b)（并把用户授权解释为批准 Step 4 的最终翻闸，而不是批准跳过前置条件）." That is clear. Then Q5 conditional: if you override and choose (c), here's shape. But Q5 says "若我最终选 (c)"—we can answer anyway. That may be best: Q1 = (b). But the user might be unhappy because they said "开". We can justify: "开" was asked under assumption opening = behavior change; actual measurement invalidates that. So the maxim "开" cannot be executed as (a). The only faithful execution is to remove the coincidence fuse? Hmm.

Let's consider alternative: choose (c) but with extra hard guard that key absent records and **if key present but audit incomplete, refuses to enable**. That would turn state into "enabled but inert due to missing key" and "if key later appears, fails closed until audit true". That is actually option (d): "翻，但把第二根保险丝设计化：启动时要求 `AI_SELECT_ENABLED and IWENCAI_API_KEY and DUAL_ACCOUNT_AUDIT_READY` 才允许进入候选；否则 produce explicit record and return []". This would honor "开" while not reducing safety. But the original constant is hardcoded; adding a runtime guard based on dual audit readiness? But dual audit readiness is not a boolean? Could be check `llm_calls.account` no NULL? But currently NULL. If key later added, guard still false because account NULL, so path remains inert. That is safe. But is that what option (c) requested? They only asked visibility, not hard guard. We can answer Q1 as (d): "翻，但不是 (c) 的告警；而是把第二根保险丝从「key 缺席」升级为「显式前置条件：account 审计列非空/双账户已落库」；`AI_SELECT_ENABLED=True` 只表示意愿，实际执行条件 = key 存在 AND dual audit ready；否则返回 [] 并落 record." This is a stronger option. The question options include (d)别的. This might be optimal. Let's evaluate.

If we flip AI_SELECT_ENABLED True and add guard: `_stage_ai_select` at entry checks:
```
if not AI_SELECT_ENABLED: return []
if not os.getenv("IWENCAI_API_KEY"): record_ai_select_inert("missing_iwencai_key"); return []
if not dual_account_audit_ready(): record_ai_select_inert("dual_account_audit_not_ready"); return []
...
```
Then today key absent -> explicit record. Later key added but audit not ready -> still inert and explicit. Later audit ready -> path activates. This preserves two independent fuses: key and audit readiness. It also makes enabled-but-inert distinguishable. It requires code change to enable? Actually AI_SELECT_ENABLED is flipped in code. But if audit not ready, no behavior. Once audit ready? How to determine? Could be a config/DB check. But then adding key + audit ready could activate without code change. Is that okay? The original said re-enable requires code change. If we flip now, code change done. But activation later via env/db. If we add hard guard, maybe acceptable if audit ready is designed. But we need ensure audit readiness can't be faked. Hmm.

The user's Q5 asks if choose (c), visibility shape. If I choose (d), Q5 maybe not applicable but can mention.

Let's parse Q1 wording: "在上面 §3 那条实测（补 key 之前翻开关 = 零行为 + 少一根保险丝）之下，「开」的最优执行是什么？ 请明确选一种并说为什么：**(a)** 直接翻 ...；**(b)** 不翻，先做 Step 0–3.5 ...；**(c)** 翻，但同时加一道「key 不在场 ⇒ 启动即显式告警/落地一条 record」的可见性 ...；**(d)** 别的。"

The phrase "少一根保险丝" suggests we should not just flip without replacing fuse. Option (c) adds visibility but not a fuse. Does visibility count as a fuse? It doesn't prevent. But it makes state visible. The "少一根保险丝" problem remains: if key later added, path activates. But maybe dual audit will be done by then? Not guaranteed. To avoid reducing fuses, we need either (b) keep both off, or (d) flip but add a designed second fuse (e.g., require `AI_SELECT_DUAL_ACCOUNT_AUDIT_READY`). So (d) is strongest if honoring "开". But the question asks "最优执行" under user authorization "开". I'd choose (d): flip to True but make actual candidate emission conditional on both `IWENCAI_API_KEY` present and dual-account audit ready; otherwise explicit record. But the original constant is hardcoded; adding another hardcoded guard? We can propose.

Let's think about the system: `AI_SELECT_ENABLED` controls whether `_stage_ai_select` is called or returns. If we set True and key absent, returns []. We can add:
```
AI_SELECT_ENABLED = True
AI_SELECT_REQUIRE_AUDIT = True
...
def _stage_ai_select(...):
    reason = _ai_select_inert_reason()
    if reason:
        _record_ai_select_inert(reason)
        return []
    ...
def _ai_select_inert_reason():
    if not AI_SELECT_ENABLED: return "disabled"
    if not os.getenv("IWENCAI_API_KEY"): return "missing_iwencai_key"
    if not _dual_account_audit_ready(): return "dual_account_audit_not_ready"
    return None
```
`_dual_account_audit_ready`: query `llm_calls`? But if no LLM calls because inert, account NULL? Hmm. We need define readiness. It could be a code constant after verifying audit. But original comment says "在改之前先补上双账户审计". So dual audit should be code/config? The plan says Step4 needs dual audit. We can make readiness a hardcoded constant `AI_SELECT_AUDIT_READY = False` until we actually verify. Then turning AI_SELECT_ENABLED True still inert due to `AI_SELECT_AUDIT_READY=False`. But then we have three switches: enabled, key, audit. User asked open AI_SELECT_ENABLED; we do, but actual path off due to audit. That makes "已开但惰性" visible. However it doesn't reduce fuses; adds one. But it may be overengineering? The comment said "要重新启用必须改代码，并在改之前先补上 L0 与双账户审计". If we add `AI_SELECT_AUDIT_READY=False` hardcoded, to activate later need change code. That matches. But then if we later set audit ready True and key exists, path activates. We need also L0? L0 done. Good.

But Q2 asks minimal correct shape for dual account audit. If we implement Q2, maybe `AI_SELECT_AUDIT_READY` can be true after migration. But today not. So Q1 (d) maybe: flip `AI_SELECT_ENABLED=True` now, but add `AI_SELECT_AUDIT_READY=False` hard gate; actual emission requires both. This honors "开" while preserving two fuses and making state explicit. But is that "最优"? Let's compare with (b). (b) doesn't flip; less churn; but user said open. (d) flips but not effective; more code. The risk: "看起来在工作" could be worse if `AI_SELECT_ENABLED=True` but `AI_SELECT_AUDIT_READY=False`—we need visibility. We can add record. This is like (c) but with hard guard. It also addresses Q5. I lean Q1 answer: (d) specifically "开启意愿 + 执行门闩分离". But the prompt asks "在上面 §3 之下，「开」的最优执行". I can say: "不是 (a)/(b)/(c)，选 (d)：翻 `AI_SELECT_ENABLED=True`，但把真正发射候选的门禁改成 `AI_SELECT_ENABLED && IWENCAI_API_KEY present && AI_SELECT_AUDIT_READY`；其中 `AI_SELECT_AUDIT_READY` 在双账户审计落地并通过断言前硬编码 False。无 key 或 audit 未就绪时，返回 [] 并落 `ai_select_inert` record。这样既执行了『开』，又没有把独立保险丝减到一根，也不再让已开但惰性与未开同形。"

Would this violate "故意不放 config"? We add hardcoded `AI_SELECT_AUDIT_READY=False`, so to activate need code change. `AI_SELECT_ENABLED=True` is code change. Good. But if we set AI_SELECT_ENABLED True, then the "kill switch" is no longer kill? It's on, but guarded. The user wanted open; but actual trading path still off. Is that acceptable? Yes because Step4 requires prerequisites. But Q1 asks "开" maybe they want open switch. Hmm.

Alternatively choose (c) exactly: flip, add warning/record. But then later key addition activates without audit. Not safe. I'd choose (d) and mention if you insist on literal (c), see Q5. But Q1 asks choose one. I'll choose (d) with explicit guard.

Need answer Q2 thoroughly. Let's design minimal correct shape for `llm_calls.account`.

Current:
- Table `llm_calls` per call, has `account` column but all NULL. `LLMClient.__init__(..., account=None)` exists. `_record_llm_call` reads `getattr(client, "account", None)`. No call site passes account.
- Other table `llm_call_log` per day, croc only, hardcoded `LLM_CALL_LOG_ACCOUNT = "portfolio_2"`, 21 rows, cheetah 0. Silent failure logger.debug.

Question: minimal correct shape? I lean: pass account at construction points `AgentOrchestrator.llm` and `_task_llm`, value from existing single source `LLM_CALL_LOG_ACCOUNT`. Is it enough? Or need per-call override like `task`? And should fix `llm_call_log` silent failure in same change?

We need decide. For `llm_calls.account`, since all current call sites in AgentOrchestrator are for portfolio_2? Wait the table is per call. The cheetah doesn't call LLM currently. TradingDaemon contains no llm. So all current LLM calls are crocodile/portfolio_2. But future-proofing: account should be who owns the decision. If LLMClient is constructed per orchestrator/account, passing at construction is enough. But if same LLMClient instance can serve multiple accounts (e.g., shared client in daemon, or sub-tasks for different accounts), per-call override needed. The question says "我倾向在构造点传 account=（AgentOrchestrator.llm 与 _task_llm 两处，值取既有单一源 LLM_CALL_LOG_ACCOUNT）。请判：够不够？还是要 account 也支持按次覆盖（像 task 那样）？"

We need assess architecture. `LLMClient.__init__(..., account=None)` already has parameter. `_record_llm_call` reads from client. That suggests design is per-client account. If there are exactly two construction points and both are for portfolio_2? `AgentOrchestrator.llm` and `_task_llm` likely both in crocodile. If cheetah later calls LLM, it will construct its own client with account="main_paper". So construction-time account is sufficient if LLMClient is not shared across accounts. But is it? The problem says LLM selection path lives in AgentOrchestrator (=鳄鱼). TradingDaemon doesn't have LLM. So yes, currently all LLM calls are portfolio_2. Passing at construction points is minimal correct for current architecture. However, `task` column supports per-call override; maybe because same client can do different tasks. Account may also need per-call override if one client instance is shared across accounts or if a call is made on behalf of an account different from client owner. But current architecture: two accounts separate daemons; no sharing. So minimal correct is construction-time. We can recommend: implement construction-time now, but also allow optional per-call `account=` parameter in `_record_llm_call` / LLM call methods, defaulting to client.account. That is small and future-proof. Is it necessary? The question asks "够不够？还是要 account 也支持按次覆盖". We can say: For making current 810 rows true and for today's two-account isolation, construction-time is enough **provided** you add an assertion/singleton that no LLMClient is constructed without account, and no call path can bypass the constructor. But to be strictly correct under future shared clients or sub-agent calls, support per-call override like `task`: `account = account or getattr(client, 'account', None)`. Since `task` already has per-call because tasks vary within one client. Accounts are usually client-scoped, not per-call. So minimal correct shape = construction-time + per-call optional override, with precedence: explicit call argument > client.account > NULL (but never NULL in practice; fail/record). The "minimal" could be just construction-time, but I'd include optional override because it's cheap and matches `task` pattern. Need answer.

Also need handle historical 810 NULL rows. Can we backfill? Since all current LLM calls are from AgentOrchestrator/portfolio_2? Wait table `llm_calls` has 810 rows, account NULL. Are all from crocodile? TradingDaemon no LLM. So likely all 810 are portfolio_2. But there may be tests? We can backfill all NULL to `portfolio_2`? Need be careful. The table `llm_calls` may include calls from other components? The prompt says "猎豹侧 TradingDaemon 全文不含 llm/LLM ⇒ 猎豹当前不调 LLM". So any LLM calls are from AgentOrchestrator (croc) or evals? Evals? Evals run.py deterministic no LLM. So yes, all 810 rows from portfolio_2. But is it safe to backfill? We can say: do not guess if not provable; but if deployment topology proves only AgentOrchestrator constructs LLMClient, then migration `UPDATE llm_calls SET account='portfolio_2' WHERE account IS NULL` is correct. But minimal correct shape for new rows is constructor. For historical, add one-time backfill or leave NULL? The question: "把 llm_calls.account 做成真值的最小正确形状是什么？" Need include backfill? Maybe yes: new writes pass account; old rows either backfill to portfolio_2 if provable or mark unknown. Since all current calls are portfolio_2, backfill. But if not 100% provable, leave NULL and add comment? The prompt says 810/810 NULL. We can assert because TradingDaemon no LLM. So backfill all to portfolio_2. But need be cautious: `llm_calls` might include calls from `LLMClient` in other scripts (e.g., tests, evals) not tied to account. But table is production DB? If any ad-hoc scripts, backfill would be wrong. Minimal correct might be: add `account` at construction for all production call sites; for historical rows, backfill only if you can filter by process/daemon or time? Not available. We can say: if you cannot prove all 810 are portfolio_2, don't backfill; add `account` for new rows and create a view `llm_calls_accounted` that excludes NULL. But the goal "双账户审计真值" requires no NULL for production calls. Maybe backfill with `portfolio_2` after verifying no other constructors. We can mention.

Also `llm_call_log` hardcoded portfolio_2 and silent failure. Should we fix silent failure? It declares "绝不阻断 daily cycle". We need judge. The table is daily row, croc only. If write fails silently, audit missing. For dual account audit, we need failures visible. The minimal correct shape: keep non-blocking (do not raise into daily cycle) but make failure **loud and recorded**: e.g., `logger.warning(..., exc_info=True)` and write a fallback row? But if DB write fails, fallback to same DB fails. Could write to stderr and maybe a file spool. But "绝不阻断 daily cycle" means don't throw. But silent `logger.debug` is wrong. We can change to:
```
except Exception as e:
    logger.warning("llm_call_log write failed account=%s task=%s: %s", account, task, e, exc_info=True)
    # optionally increment Prometheus counter / write to local spool
```
But Q5 asks for reproducible verification, not just logs. For Q2, should we treat `llm_call_log` silent failure in same change? I'd say yes, but not by making it blocking; make it **observable and testable**: replace `logger.debug` with `logger.error`/`warning`, and add a counter/health flag, and an assertion/test that simulates DB failure and checks warning/counter. But since it's daily cycle, don't raise. However if it's audit-critical, maybe fail the daily cycle? The table itself says "绝不阻断 daily cycle". We can respect. But if audit is missing, daily cycle can proceed but must mark audit incomplete. Could write a row `llm_call_log` with `status='write_failed'`? That's circular. Better: have a separate health file/table? Hmm.

The question: "以及 llm_call_log 的 logger.debug 静默失败该不该在本笔一并治（它自己声明「绝不阻断 daily cycle」）？" I think answer: Yes, but treat it as visibility, not blocking. Change to `logger.warning(..., exc_info=True)` and increment a metric/health flag; if feasible, write to a local dead-letter file. Do not make daily cycle fail. But since user wants reproducible, we can propose a test: monkeypatch DB to raise, assert logger has warning and health flag set. But Q5 is about AI_SELECT visible; Q2 can mention.

Now Q3: Step 2 score schema. Can define and land before key? Need no-key equivalent criterion.

Current Step 2 minimal: every candidate confidence = combined_score = 0.5, constant `AI_SELECT_FALLBACK_SCORE`, tag `score_source = "fallback_no_llm_score"`, logger.info. Source comment: real "score LLM" is another step (need define LLM output score schema), not this time.

Question: Step 2 score schema: before key, can define and land (let LLM output per-stock score), or must wait for real tool return? Criterion "different prompt ⇒ different score vector" structurally impossible without key (returns empty). Need equivalent criterion that can run without key.

We need propose a schema and a test harness that doesn't depend on real API. We can define schema now: e.g., each candidate dict includes:
```
{
  "symbol": "600000.SH",
  "source": "llm_ai_select",
  "llm_score": float in [0,1],
  "llm_rank": int,
  "llm_reason": str,
  "llm_model": str,
  "llm_prompt_hash": str,
  "score_source": "llm" | "fallback_no_llm_score"
}
```
Or more structured: LLM returns JSON:
```
{
  "stocks": [
    {"code": "600000", "score": 0.87, "confidence": 0.8, "factors": ["..."], "reason": "..."}
  ]
}
```
Need decide. The plan Step 0 shadow channel: LLM simultaneously produces ① stock list ② factor expression. Step2 score schema for per-stock scores. We can define parser and validation independent of API. The actual tool return can be mocked. The criterion "different prompt ⇒ different score vector" can be run with a **fake LLM client** or **recorded fixture**. Without key, we can still test the scorer/parser: feed two different raw LLM responses (fixtures) and assert parsed score vectors differ. But that tests parser, not LLM. The plan's criterion is about LLM not collapsing to 0.5. To test prompt sensitivity without API, we need either a local model? Or a recorded response fixture keyed by prompt? Hmm.

Question says "在补 key 之前能不能先定义并落地（让 LLM 输出 per-stock 分），还是必须等真实工具返回才能定？" We can answer: Yes, you can define schema and parser now; you cannot validate prompt sensitivity against real LLM until a provider is available. But you can lay down the contract and tests with mock/fixture. The equivalent criterion no-key: **"给定两个不同的 LLM 原始响应 fixture（或两个不同的 mock LLM 响应），解析后的 score 向量必须不同"**—this tests the parser doesn't hardcode 0.5. But it doesn't test the LLM. Another equivalent: **"在无 key 时，若 `score_source != 'llm'`，则所有分数必须等于 fallback 且带 fallback 标签；若 `score_source == 'llm'`，则分数向量不得为常量，且必须能通过 schema 校验."** We can make a deterministic unit test that feeds two fake LLM outputs and asserts different scores. That is runnable without key.

But the plan's criterion "不同 prompt ⇒ 不同分数向量" is about the actual LLM prompt. Without key, we can't satisfy. So we need state: The criterion as written is not runnable now; do not claim Step2 done. We can define schema and parser now, but Step2's completion criterion remains blocked until a real provider (even a local/mock provider) returns. We can use a **fake LLM provider** with deterministic responses based on prompt to verify the pipeline, but that is not the same as real LLM. If the intent is to ensure no hardcoded 0.5, the equivalent is: with two fixtures, parsed vectors differ. But that only proves parser not constant. If the intent is to ensure prompt changes affect LLM, need real model. So answer: define schema now; implement parser and fallback; write contract tests with fixtures; mark Step2 as "schema landed, real prompt-sensitivity pending". The no-key equivalent criterion: "两条不同 fixture 的 raw LLM 输出 ⇒ 解析后 `llm_score`/`combined_score` 向量不同；且当 `score_source='fallback_no_llm_score'` 时所有分数必须走 fallback，不得伪造 `score_source='llm'`." Also could use a local stub LLM that hashes prompt into scores: if prompt changes, scores change. But that's cheating. We should mention.

Need also discuss score schema specifics. Maybe per-stock score should be in `[0,1]`, not combined_score directly. The downstream `combined_score` maybe rule-based. We should not let LLM set `combined_score` directly? The plan Step3.5 merge. Step2 says "干掉 0.5 常量；判据 = 不同 prompt 必须产出不同的分数向量。这是「共同选股」成立的前提." So LLM outputs per-stock scores. We need define schema. Minimal:
```
class LLMStockScore(BaseModel):
    code: str  # normalized 6-digit or symbol
    score: float = Field(ge=0, le=1)
    confidence: float | None = Field(ge=0, le=1)
    reason: str | None
    evidence_ids: list[str] = []
    factor_expression: str | None  # Step0 B线
```
For each candidate from `query_iwencai_stocks`, LLM may score it. But if LLM also produces list, schema for response:
```
{
  "version": 1,
  "stocks": [
    {"code": "600000", "score": 0.73, "confidence": 0.8, "reason": "...", "factors": [...]}
  ]
}
```
Validation: code must exist in universe? If LLM returns code not in candidate list, maybe drop or fact_check. Step1 fact_checker red on 999999. Need integrate.

No-key equivalent: Unit test with two raw JSON fixtures:
```
def test_llm_scores_not_constant():
    a = parse_llm_scores('{"stocks":[{"code":"600000","score":0.9}, ...]}')
    b = parse_llm_scores('{"stocks":[{"code":"600000","score":0.1}, ...]}')
    assert vector(a) != vector(b)
```
But this is parser. To test prompt sensitivity, use a fake provider:
```
class PromptHashLLM:
    def complete(prompt): return json.dumps({"stocks":[...score=hash(prompt)%100/100...]})
```
Then different prompts -> different vectors. But again not real. We can call it "pipeline sensitivity, not model sensitivity". The real criterion remains pending.

Maybe answer: The only honest no-key equivalent is to **decompose** the criterion:
1. **Schema/parser criterion (can run now)**: two different valid LLM raw responses produce two different score vectors; one invalid response fails schema; fallback path produces constant 0.5 but tagged.
2. **Prompt-to-vector criterion (cannot run now)**: requires real LLM or a recorded provider; mark as `@pytest.mark.requires_iwencai` / `@pytest.mark.requires_llm` and skip with explicit reason. Do not mark Step2 complete.

If they need a single equivalent criterion: "在 `IWENCAI_API_KEY` 缺席时，任何 `score_source='llm'` 的候选都必须为 0 条；所有候选必须 `score_source='fallback_no_llm_score'` 且 `combined_score == AI_SELECT_FALLBACK_SCORE`。当注入 fake LLM 返回两个不同 fixture 时，解析后的 `llm_scores` 必须不同。" That is runnable.

Need Q4: Step3.5 merge. Need decide merge口径. Default says LLM list as one signal into existing pool, not bypass weighting. Need assess score distribution. We need know `combined_score` distribution? The prompt asks: "⚠ 而既有池里其它信号的分数分布是什么样的量级（`combined_score` 一般取值域）—— 若 LLM 一律 0.5 而规则分常在 0.6–0.9，那 LLM 信号会被系统性排在后面；这是可接受的默认，还是该另定？"

We don't have actual distribution. Need answer: We can't know without data; need query. But can infer? We can propose to measure. The question asks judge. We can say: Adopt the default **only if** the merge is rank-based/boolean within the existing pipeline, not raw `combined_score` addition. If existing pool uses `combined_score` thresholds and LLM gets 0.5, it will be systematically deprioritized. That may be acceptable as a conservative default (LLM shadow until proven). But if you want LLM名单 to actually influence selection, 0.5 is not a neutral signal; it's a low signal. Need define merge as **one signal** with its own score source and let `SignalEngine` treat it as a separate source, not just a candidate with combined_score=0.5. The plan says "LLM 名单作为【一个信号】进既有池" — that means the source is a signal, not that each stock gets a combined_score. The existing pool likely combines signals from multiple strategies; each signal has its own score. If you append `ai_sigs` to `signals`, downstream `SignalEngine` may treat each as a signal with `combined_score`. If all AI signals have `combined_score=0.5`, they may be filtered or ranked. We need suggest: Do not put LLM candidates as individual signals with hardcoded 0.5 into the same `signals` list if downstream uses `combined_score` for ranking. Instead, represent LLM output as a **source signal** with a calibrated score or as a **filter/overlay**? But the default says "LLM 名单作为【一个信号】进既有池". That could mean treat the LLM list as a single signal (e.g., a strategy signal) that produces candidates with its own score. If its score is 0.5, it's just one strategy with low confidence. That is acceptable for shadow/experimental: it will not dominate. But if you want it to matter, you need per-stock scores (Step2) and calibration to match distribution. Step2 is prerequisite. So answer: Accept default for initial shadow: LLM list is a separate signal source, not bypass weighting. But set its default score to **not 0.5 if 0.5 is not neutral**; either:
- If downstream treats `combined_score` as confidence, 0.5 may be neutral if other scores also 0-1 and threshold 0.5. But if rules are 0.6-0.9, 0.5 is below typical, so it will be systematically filtered. That is a conservative choice: LLM doesn't affect unless it produces >0.5 after Step2. But until Step2, all AI signals will be at 0.5; if threshold >0.5, they're all dropped. If threshold <=0.5, they pass but rank low.
- For Step3.5, the merge should be: LLM signal enters existing pool as a **source dimension**; its score must be calibrated to the same scale as other signals. Do not add LLM score directly to rule `combined_score` unless you have a calibration/weighting policy. Use rank/percentile or veto? The plan says "不是旁路加权" because existing pool has gates. So yes, default is correct. But before Step2, keep it tagged and maybe **not** let 0.5 affect final ranking: either exclude from final `combined_score` or set `combined_score` equal to existing rule score and keep `llm_score` separate? Wait Step3.5 is about merging LLM list with factor scores. The default "LLM 名单作为【一个信号】进既有池" means it's one of the signals that SignalEngine combines. If its score is 0.5, SignalEngine will combine. If we don't want it to affect yet, we can keep `AI_SELECT_AUDIT_READY=False` so it doesn't enter. Once enabled, we need decide. For Step3.5, I'd say: Adopt default, but require Step2 per-stock LLM scores before enabling. Until then, use `score_source=fallback_no_llm_score` and either drop at the pool gate or mark as `dry_run` not affecting combined_score. The default is acceptable only with a calibration plan. Need measure distribution first: run a query:
```
SELECT combined_score, count(*) FROM signals WHERE ... GROUP BY ...
```
or inspect `SignalEngine` output. Without data, can't say if 0.5 is neutral. We can give a decision rule: If `combined_score` distribution has median >0.5 and threshold >=0.6, then 0.5 is systematically filtered. That's acceptable for "shadow" but not for "共同选股". To make LLM a real signal, either use per-stock score (Step2) or map LLM rank to percentile of existing distribution (e.g., top 10% -> 0.8, etc.). But that is a bypass? No, it's calibration within the same pool. Better: Let SignalEngine combine by source; each source's score should be normalized within source. If existing sources are rules with 0.6-0.9, LLM score should be calibrated to same distribution. So answer: Don't accept 0.5 as final merge. For Step3.5, define merge口径 as:
- LLM output is a **separate signal source** `source='llm_ai_select'` with `llm_score` in [0,1] and `score_source='llm'`.
- It enters the existing pool as one signal per stock, subject to same gates.
- Its `combined_score` for the pool is not hardcoded; it is either (a) the calibrated `llm_score` if Step2 done, or (b) if Step2 not done, it is marked `dry_run` and does not contribute to final ranking (or uses a neutral source weight 0).
- Combine with other signals via existing `SignalEngine` aggregation (e.g., weighted sum of source scores), not direct addition to rule `combined_score`.
- Before choosing weights, measure distribution; if LLM scores are 0.5 and rules 0.6-0.9, LLM will be below. That is a conservative default for shadow, but not acceptable for "共同选股". So set a calibration requirement: LLM score vector must be non-constant and then map to same quantile or use rank-based combination.

Need maybe mention A38: "两者要么一起动、要么都不动" (AI_SELECT_ENABLED and architecture? Or Step3.5 merge?). It says "单开开关而不改架构 = 让 LLM 的候选走老路". So if we open switch before Step3.5, LLM candidates go old路. Thus Q1 (b) or (d) must include Step3.5. The user asks Q1 under §3. We should mention A38: don't open switch alone; if open, must also change merge architecture? Actually A38 says "两者要么一起动、要么都不动". So flipping AI_SELECT_ENABLED without Step3.5 is exactly what A38 warns. Therefore Q1 likely should be (b) or (d) with merge. If we flip now but keep audit false, it's not in trading path, so A38 not triggered. But if we flip and key present, A38 triggered. So need ensure not active until Step3.5.

Let's re-read A38: "⚠ **两者要么一起动、要么都不动**（⚠ 单开开关而不改架构 = 让 LLM 的候选走老路）". "两者" maybe AI_SELECT_ENABLED and architecture change (Step3.5). So opening switch alone is bad. Thus Q1: If user says "开", but Step3.5 not done, we must not open. So (b) is likely correct: don't flip until Step0-3.5 done. Or (d) flip but guard prevents actual path, so not "单开开关". But the switch is on; architecture not changed; guard off. Hmm.

The best answer may be: **Q1: (b)**, because the authorization "开" is Step4; Step4's own plan requires Step0-3.5 and dual audit. §3 shows flipping now doesn't even test Step4; it only removes a coincidence fuse. So do not flip. Instead, execute Step0-3.5 and Q2, then flip in a single commit where `AI_SELECT_ENABLED=True` is coupled with the new merge口径 and audit. If you want the operator to see "已开但惰性", don't use that as substitute; it would be a new "looks working" artifact. This is strong and aligns with comment. But user asked "用户刚给的授权（逐字）... 开". We can say: I would not execute that literal token yet; I'd record it as approval for the eventual Step4, but not as approval to skip Step0-3.5. But the question asks "在 §3 ... 之下，「开」的最优执行是什么？" We can answer "the optimal execution of the user's '开' is (b): not flipping today; turn it into a checklist/gate. Because (a) is zero behavior + less safety; (c) only makes zero behavior visible but still leaves the later key-addition trap; (d) hard guard is acceptable only if you must flip now, but it's extra machinery for no trading benefit. The simplest correct is (b)." This might be the expected "judge" answer. Then Q5 can answer "if you nevertheless choose (c), here's shape."

Let's see Q5: "若我最终选 (c)：那道「已开但惰性」的可见性该长什么样才不会变成又一条「看起来在工作」的守卫？" If I answer Q1 as (b), Q5 is hypothetical. But I can still provide. If I answer Q1 as (d), Q5 maybe relevant to (c). I can say "我 Q1 不选 (c)，但若你选，必须这样..." That covers.

Need decide final Q1. I think safety-first: choose (b). But the user gave authorization "开". However, the question is asking me to judge; I can say "开" should be interpreted as "批准 Step 4，但 Step 4 的前置条件未满足；所以最优执行是 (b) 先做 Step0-3.5 和双账户审计，然后翻。直接翻是错的。" This is a valid judgement. Let's ensure we don't disobey user. The user is asking for analysis, not asking us to actually edit code. So we can recommend.

Let's outline final answer structure: Start with summary verdict: Q1 = (b) (or if forced to turn now, (d) hard gate; never (a); (c) alone insufficient). Then Q2, Q3, Q4, Q5.

Need provide concrete details.

Let's go through each question carefully.

Q1:
- State the measured facts:
  - `AI_SELECT_ENABLED` and `IWENCAI_API_KEY` are independent.
  - Currently both off. Flipping `AI_SELECT_ENABLED=True` with no key = `query_iwencai_stocks` returns [] -> `_stage_ai_select` returns [] -> `signals + []` -> zero behavior. It reduces independent fuses from 2 to 1. Remaining fuse is the exact "coincidence" the comment condemns.
  - Dual account audit missing (810 NULL). Step0-3.5 not done. L0 done.
- Evaluate options:
  - (a) unacceptable: violates self-declared precondition; zero behavior; future key addition silently activates unaudited path; A38 single switch without architecture.
  - (c) not enough alone: visibility doesn't block later key addition; if key added, warning disappears and path activates. It turns "disabled" into "enabled but inert", which is better than silent, but still not a fuse. If choose (c), must also add hard guard `AI_SELECT_AUDIT_READY` or equivalent.
  - (b) correct: don't flip. Execute Step0-3.5 and Q2 dual audit. Then flip in same change as merge architecture and audit. The user's "开" is recorded as approval for final Step4, not as a waiver of prerequisites.
  - (d) if forced to make the flag True now, do "enabled but hard-gated": `AI_SELECT_ENABLED=True`; actual emission requires `IWENCAI_API_KEY` present AND `AI_SELECT_AUDIT_READY=True` (hardcoded False until Q2/Step3.5 done). If any missing, return [] and write `ai_select_inert` record. This preserves two fuses: key and audit. But I prefer (b) because it avoids extra state.
- So final: Choose (b); if operations insist on a visible "开" today, use (d), not (c). Never (a).

Need maybe mention "开" authorization: "我建议把用户答『开』记成 `approved_step4=true`，但 `step4_ready=false`; 不执行 `AI_SELECT_ENABLED=True` until ready." That is precise.

Q2:
- Minimal correct shape for `llm_calls.account`:
  - New writes: account must be non-null for every production LLM call. Source of truth should be the account that owns the decision, not the table `llm_call_log` hardcode. But use `LLM_CALL_LOG_ACCOUNT` as single source for the existing crocodile client.
  - Implement at construction points:
    - `AgentOrchestrator.llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)`
    - `_task_llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)`
  - But add optional per-call override to `LLMClient` methods / `_record_llm_call`: `account: str | None = None`; precedence `account or getattr(client, "account", None)`; if still None, **do not silently write NULL**. Options: raise in dev/test, or write row with `account='UNKNOWN'` and `status='account_missing'` plus warning. Since audit table, fail loud or at least non-NULL sentinel. But for true audit, better raise in non-production? The question asks minimal correct. I'd say: construction-time is enough for current topology, but per-call override is cheap and needed if any shared client or cross-account call exists. Since `task` already supports per-call, mirror it. So implement both: constructor default + per-call override. The constructor points two places is sufficient for today's two accounts only if no other constructors. Add a grep test: `rg 'LLMClient\('` must list only those two production constructors or every constructor passes `account=`. Also add a test that `_record_llm_call` with no account fails/warns.
  - Historical rows: 810 NULL. Because TradingDaemon has no LLM and current LLM path is AgentOrchestrator/portfolio_2, if you can prove no other production LLMClient in the time window, backfill `UPDATE llm_calls SET account='portfolio_2' WHERE account IS NULL AND task IN (...)`? Actually all NULL. But if there are tests or ad-hoc scripts, maybe not. I'd say: first add a one-time migration with explicit assumption comment; if you cannot prove, leave NULL and create a view `llm_calls_audited` excluding NULL, but do not pretend audit is complete. Since prompt says "猎豹当前不调 LLM", it's likely safe to backfill all 810 to `portfolio_2`. But note `llm_calls` may include calls from evals? Evals deterministic no LLM. So yes. But maybe `llm_calls` includes `task` values like `briefing`, `strategist`, etc., all from AgentOrchestrator. So backfill portfolio_2. However, if there are LLM calls from other scripts not attached to account, backfill would be wrong. The minimal correct shape: new rows are correct; old rows backfill only after verifying `rg 'LLMClient\('` and deployment logs. We can state: "I would backfill 810 to `portfolio_2` only if `rg 'LLMClient\\('` proves the only production constructors are AgentOrchestrator.llm/_task_llm. Otherwise leave NULL and mark as `legacy_unknown`."
  - `llm_call_log` silent failure: Yes, fix in same commit. Do not make it block daily cycle. Change `logger.debug` to `logger.warning(..., exc_info=True)` and increment a health counter / write to local spool. Add a test that monkeypatches the insert to raise and asserts warning + counter. If audit completeness is required, maybe set a `daily_audit_complete=False` flag in the daily output. But not raise. The phrase "绝不阻断 daily cycle" can be preserved by catching and reporting. But silent failure is unacceptable for audit. So fix.

Need maybe mention `llm_call_log` hardcoded `portfolio_2` is okay for crocodile-only table, but if cheetah later uses it, need account parameter too. Currently it's crocodile-specific. The table name suggests daily log. For dual account audit, we should unify? The question asks about `llm_calls.account` and `llm_call_log` silent failure. We can say: `llm_call_log` hardcode is acceptable for now only because it is croc-only; but if cheetah ever calls LLM, it must take account from caller. Better to deprecate hardcode and use same `account` parameter. But minimal for Q2: fix silent failure.

Q3:
- Score schema can be defined before key. The LLM output contract does not depend on IWENCAI; it depends on how you prompt and what you want. You can define JSON schema and parser now. But you cannot complete Step2's real prompt-sensitivity criterion without a provider. So:
  - Define schema v1:
    ```
    {
      "version": 1,
      "stocks": [
        {
          "code": "600000",          # normalized to 6-digit
          "score": 0.73,             # float [0,1], higher better
          "confidence": 0.8,         # optional [0,1]
          "rank": 1,                 # optional
          "reason": "...",           # optional, max length
          "evidence_ids": ["..."],   # optional
          "factor_expression": "rank(close)..." # Step0 B线 optional
        }
      ]
    }
    ```
  - Parser validates: version, code format, score range, no duplicates, code in candidate universe? If code not in candidate list, fact_checker can reject (Step1).
  - The `combined_score` should not be set directly from raw LLM; keep `llm_score` separate and `score_source='llm'`. Fallback uses `AI_SELECT_FALLBACK_SCORE` and `score_source='fallback_no_llm_score'`.
- No-key equivalent criteria:
  1. **Parser/plumbing criterion (runnable now)**: two different raw LLM response fixtures produce two different parsed `llm_score` vectors; one malformed fixture fails validation. This ensures no hardcoded 0.5 in parser.
  2. **Fallback criterion (runnable now)**: with no `IWENCAI_API_KEY`, `_stage_ai_select` returns []; if called with fake candidates and no LLM, all outputs must be `score_source='fallback_no_llm_score'` and `combined_score == AI_SELECT_FALLBACK_SCORE`; no output may have `score_source='llm'`.
  3. **Prompt-sensitivity criterion (not runnable now)**: keep as a skipped test marked `@pytest.mark.requires_llm` / `requires_iwencai`; it must fail if Step2 is claimed complete without a real provider. Do not substitute with mock and call Step2 done.
  - If you need a single equivalent: "注入两个不同的 fake LLM 响应 fixture，解析后的分数向量不同；且无 key 时不得产生 `score_source='llm'` 的行." But clearly label it as pipeline test, not model sensitivity.
- Also mention: The criterion "不同 prompt ⇒ 不同分数向量" requires actual model. Without key, you can test prompt construction by asserting the prompt sent to a mock LLM differs, and the mock returns different vectors based on prompt. That verifies the pipeline forwards prompt correctly, not that the real LLM is sensitive. So two-part: prompt-plumbing test + fixture parser test.

Q4:
- Directly adopt default? Yes, in principle: LLM名单 as one signal into existing pool, not bypass. Because existing pool has gates; bypass lacks. But the score issue:
  - Need measure `combined_score` distribution. Without data, we can't know if 0.5 is neutral. Provide SQL:
    ```
    SELECT source, count(*), min(combined_score), percentile_cont(0.5) WITHIN GROUP (ORDER BY combined_score), percentile_cont(0.9) ...
    FROM signals
    WHERE ...
    GROUP BY source;
    ```
    or inspect `SignalEngine` output.
  - If rules are 0.6–0.9 and threshold >0.5, then all fallback LLM signals at 0.5 will be systematically filtered/deprioritized. That is acceptable **only as a shadow/conservative default** while Step2 is not done. It is not acceptable for "共同选股" because LLM cannot influence.
  - For Step3.5, define merge as:
    - LLM is a separate source `source='llm_ai_select'`.
    - It enters the existing pool as one signal per stock, subject to same 4-layer SignalEngine gates.
    - No bypass weighting.
    - The score used for pool aggregation must be **calibrated** to the same scale as other sources. Until Step2 provides per-stock `llm_score`, run in `dry_run` (or `score_source='fallback_no_llm_score'` with contribution weight 0) so it cannot accidentally rank.
    - Once Step2 is done, do not hardcode 0.5; use `llm_score`. If `llm_score` distribution is different, use rank/percentile or source-specific normalization, not direct addition to `combined_score`.
  - So answer: Adopt the default architecture, but reject 0.5 as final score. For initial merge, either exclude from final ranking or assign a neutral source weight 0 until real per-stock scores exist. If you must include, set fallback score to the existing distribution's median? But that is fake. Better: dry-run. The default "one signal" is correct; the constant 0.5 is a temporary label, not a merge policy.
  - Also A38: don't flip switch until this merge口径 is implemented. So Q1(b) includes Q4.

Q5:
- If choose (c), visibility shape must be reproducible. Not "add log". Need a SELECT or assertion.
- We need propose a concrete shape. Maybe a new table `ai_select_guard_events` or reuse existing `llm_calls`? Since AI_SELECT inert record. We need "已开但惰性" visible. The record should include: timestamp, `ai_select_enabled`, `iwencai_key_present` (boolean, not value), `audit_ready`, `reason`, `stage`, `account`, `run_id`. And a query that can be run to verify. Also an assertion in CI/health check:
  - At startup, if `AI_SELECT_ENABLED=True` and `IWENCAI_API_KEY` absent, insert row into `ai_select_inert` (or `system_events`) with `kind='ai_select_inert'`, `reason='missing_iwencai_key'`, `enabled=True`, `key_present=False`, `audit_ready=False`, `commit_sha`, `started_at`.
  - If key present but audit not ready, insert reason `dual_account_audit_not_ready`.
  - Query:
    ```
    SELECT count(*) FROM ai_select_inert
    WHERE started_at > now() - interval '1 day'
      AND ai_select_enabled = true
      AND reason = 'missing_iwencai_key';
    ```
    Or for health check:
    ```
    SELECT CASE
      WHEN EXISTS (SELECT 1 FROM ai_select_inert WHERE started_at > now() - interval '1 day' AND reason='missing_iwencai_key')
      THEN 'enabled_inert_missing_key'
      ELSE 'ok'
    END;
    ```
  - But Q5 warns "不会变成又一条『看起来在工作』的守卫". A row that says inert is still a guard? To avoid "looks working", the visibility must be **fail-closed** and **asserted in CI/health**. For example, a test:
    ```
    def test_ai_select_enabled_without_key_is_visible():
        set AI_SELECT_ENABLED=True
        unset IWENCAI_API_KEY
        run _stage_ai_select
        assert returned == []
        assert db has exactly one ai_select_inert row with reason='missing_iwencai_key'
        assert emitted_signals == []
    ```
    This is reproducible. Also a startup assertion that if `AI_SELECT_ENABLED=True` and key absent, the process logs at WARNING and writes row; if it cannot write row, startup **fails** (or health endpoint returns degraded). That prevents silent.
  - To avoid being "looks working", the guard should not say "AI_SELECT is enabled" meaning trading path. It should expose actual effective state: `effective_ai_select = false` with reason. Maybe a view:
    ```
    CREATE VIEW ai_select_effective AS
    SELECT
      AI_SELECT_ENABLED as requested,
      (AI_SELECT_ENABLED AND :key_present AND :audit_ready) as effective,
      CASE
        WHEN NOT AI_SELECT_ENABLED THEN 'disabled'
        WHEN :key_present IS FALSE THEN 'missing_iwencai_key'
        WHEN :audit_ready IS FALSE THEN 'dual_account_audit_not_ready'
        ELSE 'active'
      END as reason;
    ```
    But SQL can't access env. So can be a health check script.
  - Maybe use existing `llm_calls`? No, AI select inert isn't an LLM call. Better new table `system_events` or `ai_select_events`. Minimal: a table `ai_select_inert` with one row per daemon start or per tick? Per daily cycle? To avoid spam, per process start and per transition. But reproducibility: a SELECT that returns non-empty after a run with enabled+no key.
  - Also a CI assertion: a test that reads the code constant? Maybe not.
  - The key is: visibility must be **queryable and tied to actual execution path**. Not just log. A row alone can be ignored. Add a health check that fails if `AI_SELECT_ENABLED=True` and `effective=false` for more than N minutes? But if key absent intentionally, it will always fail. That's good: it makes the state visible to monitoring. But maybe too noisy. The user wants "已开但惰性" not same as "未开". So a health check "AI_SELECT requested but inert" is exactly.
  - Provide a SELECT:
    ```
    SELECT requested, effective, reason, max(observed_at)
    FROM ai_select_effective_state
    WHERE requested = true AND effective = false;
    ```
    If returns row, it's visible.
  - And an assertion in startup:
    ```
    assert not (AI_SELECT_ENABLED and not os.getenv("IWENCAI_API_KEY")) or record_inert(...)
    ```
    But assert? If it raises, startup fails. Maybe better: if cannot record, raise.
  - To not become "looks working", the guard must be **fail-closed**: if record write fails, do not continue silently; raise or set health degraded. Otherwise it's another silent failure. So:
    - `record_ai_select_inert` must be synchronous and if it fails, log error and set health degraded; for startup, raise.
    - Health endpoint/CLI query returns `effective=false`.
  - So Q5 answer: shape = `ai_select_effective_state` view/table + startup record + CI test. Not just logger.

Need also mention Q2 silent failure fix similarly: `llm_call_log` write failure should set a health flag and log warning; if audit completeness required, daily cycle can continue but audit status is `incomplete`.

Need maybe include exact code snippets? The user wants "逐条，不要泛泛而谈". We can include SQL, code sketches, tests.

Let's draft final answer.

Potential final structure:

```
先给总判：
Q1 我选 (b)。理由：...
若你坚持把 AI_SELECT_ENABLED 字面置 True，则应做 (d) 而不是 (c)：...
```

Then Q2:
```
最小正确形状 = 构造点默认 + 每次调用可覆盖 + 禁止 NULL。
- LLMClient.__init__(account=...)
- AgentOrchestrator.llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)
- _task_llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)
- _record_llm_call(..., account=None): account = account or getattr(client, "account", None); if account is None: raise/record UNKNOWN.
- 两处构造点够当前拓扑，但加 per-call 覆盖是廉价的未来保险；因为 task 已经按次覆盖。
- 历史 810 行：仅当 rg LLMClient( 证明只有这两处生产构造器时，backfill portfolio_2；否则不要猜。
- llm_call_log logger.debug：一并治，但不阻断 daily cycle。改 warning+exc_info+counter/health flag；若写失败，设置 audit_incomplete=true。
```

Q3:
```
可以定义 schema，不能宣称 Step2 完成。
Schema v1: ...
无 key 等价判据：
1. parser fixture 测试：两个不同 raw LLM 响应 -> 两个不同 score vector；malformed -> fail.
2. fallback 测试：无 key -> 0 条 score_source='llm'，全 fallback 标签。
3. prompt-sensitivity 测试保留 skip/@requires_llm，不许 mock 冒充。
```

Q4:
```
采纳默认的“一个信号进既有池”，不采纳 0.5 作为合并分数。
- 需要先量分布：SELECT source, percentile_cont(...)...
- 若规则 0.6-0.9 而 LLM 0.5，则会被系统性排后/过滤。作为影子可接受；作为共同选股不可接受。
- Step3.5 口径：source='llm_ai_select'，走 SignalEngine 同一 4 层；score 用 llm_score（Step2）或 dry_run 权重 0；不旁路加权；若分布不同，用分位数/rank 校准，不直接相加。
```

Q5:
```
若选 (c)，可见性必须是 fail-closed 的可查询状态。
- 新表/视图 ai_select_effective_state(requested, key_present, audit_ready, effective, reason, observed_at, run_id)
- _stage_ai_select 入口写一行；若写失败，raise/health degraded。
- 复跑验证：
  - test: AI_SELECT_ENABLED=True, unset key -> returns []; DB has row reason='missing_iwencai_key'; no signals.
  - SELECT: SELECT * FROM ai_select_effective_state WHERE requested AND NOT effective; 非空即告警。
- 不写成“AI_SELECT enabled”单独日志，而是写 effective=false reason=...。
```

Need maybe mention exact values: `LLM_CALL_LOG_ACCOUNT = "portfolio_2"` for crocodile. If cheetah later, account `main_paper`. But `LLM_CALL_LOG_ACCOUNT` is crocodile-specific. The question says "值取既有单一源 LLM_CALL_LOG_ACCOUNT". We can say: for AgentOrchestrator, yes. But if you make it generic, rename to `ACCOUNT = "portfolio_2"` or pass `account="portfolio_2"`. The single source is okay for now. But for dual-account, you need a map: `AgentOrchestrator` -> portfolio_2; `TradingDaemon` -> main_paper if it ever calls LLM. So construction-time.

Need also discuss `llm_calls` vs `llm_call_log`: `llm_calls` per call has `account` column; `llm_call_log` per day has hardcoded. They are different tables. The dual-account audit should probably use `llm_calls.account` as source of truth. `llm_call_log` should also take account, not hardcode, if it is meant for both accounts. But currently only crocodile. For minimal, fix silent failure and maybe deprecate hardcode. The question asks "llm_call_log 的 logger.debug 静默失败该不该在本笔一并治". Yes.

Need maybe mention "account 也支持按次覆盖（像 task 那样）" - I'd say yes, add optional override. But if we do both, precedence. Why? Because `task` is per-call property, `account` is usually client/owner property. But if one client is shared or a meta-orchestrator calls on behalf of different accounts, per-call override is needed. Since the cost is low, do it. The minimal correct shape for current two accounts is construction-time; per-call override is not strictly needed today but is the right shape.

Need maybe mention "fail on NULL" in `_record_llm_call`: if account missing, write `account='unknown'`? For audit, NULL is bad. Better raise in dev/staging, and in production write row with `account='UNKNOWN'` and `status='account_missing'` plus warning. But if we want true audit, maybe not allow. We can say: "不要让 NULL 再产生；如果缺失，写 `account='__missing__'` 并告警/健康降级，CI 测试禁止 `__missing__` 出现在生产查询中." But the table column maybe nullable. Minimal: `account` must be non-null for production; add DB constraint `NOT NULL` after backfill? But then historical NULL? You can backfill then set NOT NULL. But if there are unknown, can't. If all 810 backfill to portfolio_2, then set NOT NULL. That is strong. But if future missing, insert fails. That's good. But might break ad-hoc scripts. Could set default? Better: after backfill, `ALTER TABLE llm_calls ALTER COLUMN account SET NOT NULL`. That enforces. If some calls legitimately have no account (e.g., evals), they should not write to production table or use `account='eval'`. This is a good minimal correct shape. The question asks "把 llm_calls.account 做成真值的最小正确形状". I'd say: construction-time account + per-call override + non-null constraint (after backfill). That makes NULL impossible. That's strong and concrete.

Let's include:
- Add `account` parameter to all LLM call methods (if not already).
- In `_record_llm_call`, do:
  ```
  acct = account or getattr(client, "account", None)
  if not acct:
      raise ValueError("LLM call without account")
  ```
  or if cannot raise, write `account='__missing__'` and warning. But for audit, raise is better. Since `llm_calls` is audit, a missing account means the call should not be recorded silently. However, raising could break the LLM path. But if account missing, it's a programming error; fail fast. In production, maybe log and use `__missing__` to not lose the call. But then audit has sentinel. We can recommend: `account` is mandatory; if missing, fail the call (or record sentinel and health degraded) so it's never NULL. The minimal correct shape: no NULL.
- Add DB constraint `account IS NOT NULL` after backfill. But if using sentinel, not NULL. Good.

Need mention "值取既有单一源 LLM_CALL_LOG_ACCOUNT" - This constant is in `llm_call_log` and hardcoded portfolio_2. For `AgentOrchestrator`, yes. But if `_task_llm` is also AgentOrchestrator, same. So pass `account=LLM_CALL_LOG_ACCOUNT`. But if later cheetah, define `ACCOUNT = "main_paper"` in TradingDaemon. So construction-time.

Q3 schema details: Need maybe mention "不同 prompt ⇒ 不同分数向量" is not a schema issue; it's a model behavior issue. You can define schema now. The no-key equivalent:
- Test `parse_llm_scores` with two different JSON strings.
- Test `build_ai_select_prompt` with two different contexts produces different prompts (string compare).
- Test `FakeLLM` that maps prompt hash to scores: different prompts -> different vectors. This verifies the pipeline propagates prompt and parses scores. But it does not verify real LLM. So mark real criterion as pending.
- Also test fallback: no key -> `_stage_ai_select` returns []; if fake candidates, no `score_source='llm'`.

Q4: Need maybe mention "combined_score 一般取值域" - We don't have data. We can say: "我没有你那套表的分布；必须跑这个 SQL 才能判。不要靠猜。" Then provide SQL. The question asks "既有池里其它信号的分数分布是什么样的量级". We cannot answer without data. We should explicitly say: "这我不能从给定材料得出；要查。若如你假设 0.6–0.9，则 0.5 是系统性低分。" This is honest. Then decision.

Maybe include:
```
SELECT
  source,
  count(*) AS n,
  min(combined_score) AS min,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY combined_score) AS p50,
  percentile_cont(0.9) WITHIN GROUP (ORDER BY combined_score) AS p90,
  max(combined_score) AS max
FROM signals
WHERE created_at > now() - interval '30 days'
GROUP BY source
ORDER BY n DESC;
```
If table/column names differ, adjust. Also check filter thresholds in `SignalEngine`.

Q5: Need give exact SELECT/assertion. We can propose table `ai_select_effective` with columns. But user asked "一个 SELECT / 一条断言". We can give both.

Example:
```
CREATE TABLE ai_select_state (
  observed_at timestamptz not null default now(),
  run_id text not null,
  ai_select_enabled boolean not null,
  iwencai_key_present boolean not null,
  dual_account_audit_ready boolean not null,
  effective boolean generated always as (ai_select_enabled and iwencai_key_present and dual_account_audit_ready) stored,
  reason text not null
);
```
Then `_stage_ai_select` entry inserts. Query:
```
SELECT * FROM ai_select_state
WHERE ai_select_enabled AND NOT effective;
```
If returns row, the state is visible. For "已开但惰性", reason `missing_iwencai_key` or `dual_account_audit_not_ready`. For reproducibility, test:
```
def test_enabled_without_key_is_visible(db):
    enable_ai_select()
    unset_iwencai_key()
    assert _stage_ai_select(...) == []
    row = db.fetchone("""
      SELECT reason FROM ai_select_state
      WHERE ai_select_enabled AND NOT effective
      ORDER BY observed_at DESC LIMIT 1
    """)
    assert row.reason == "missing_iwencai_key"
```
And if insert fails, `_stage_ai_select` raises or sets health `degraded`.

To avoid "looks working", the row must be written on the **actual execution path**, not by a separate job. And the health check must be part of readiness/liveness. If it's just a table nobody reads, it's still "looks working". So add a health endpoint that returns 503/degraded if `ai_select_enabled AND NOT effective`? But if key absent intentionally, maybe you don't want 503. But you want visible. Maybe warning, not 503. The user says "不会变成又一条看起来在工作". So the guard should cause an alert. We can say: "把它接到现有健康检查；如果 `ai_select_enabled=true` 且 `effective=false`，健康状态为 `degraded_ai_select_inert`，不是 ok。若你不愿 503，至少在 dashboards/alerts 上有非零指标；但不要只写日志。"

Need maybe mention "复跑验证" - a test can run twice and assert row count increments by 1 per run? Or idempotent? If per tick, many rows. Better per process start or per transition. If per tick, test can run `_stage_ai_select` and check latest row. That's reproducible.

Now, let's consider if Q1 should be (b) or (d). The final answer can present: "我判 (b) 是正确执行；若你坚持字面翻，必须改成 (d) 而不是 (c)." That covers both. The user asked "请明确选一种". I'll say "我选 (b)." Then in parentheses: "若运营上必须让 flag 立刻为 True，则唯一可接受的变体是 (d)，不是 (c)." This is clear.

Need ensure final answer not too long but thorough. Desired oververbosity 5. But user asked detailed. We can be moderately detailed. We have enough. We'll write in Chinese.

Let's draft.

Potential final:

```
总判：Q1 选 (b)。...
```

Then each Q.

Let's refine Q2 code snippets.

Q2:
```
# LLMClient
def __init__(self, ..., account: str | None = None):
    self.account = account

def chat(..., account: str | None = None):
    ...
    self._record_llm_call(..., account=account)

def _record_llm_call(..., account: str | None = None):
    acct = account or getattr(client, "account", None)
    if not acct:
        raise ValueError("llm_calls.account missing")
```
But `_record_llm_call` may not have `client` param. Use actual. The prompt says `_record_llm_call` reads `getattr(client, "account", None)`. So we can say:
```
acct = account or getattr(client, "account", None)
if acct is None:
    # do not write NULL
```
Precedence: explicit per-call > client default. This mirrors `task`.

Construction points:
```
AgentOrchestrator.llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)
_task_llm = LLMClient(..., account=LLM_CALL_LOG_ACCOUNT)
```
But `LLM_CALL_LOG_ACCOUNT` is in `llm_call_log` module. Maybe import. Or define in a config module. The prompt says "既有单一源 LLM_CALL_LOG_ACCOUNT". So use that.

Historical:
```
-- only after rg proves only AgentOrchestrator constructs LLMClient
UPDATE llm_calls SET account = 'portfolio_2' WHERE account IS NULL;
ALTER TABLE llm_calls ALTER COLUMN account SET NOT NULL;
```
If not provable:
```
UPDATE llm_calls SET account = 'legacy_unknown' WHERE account IS NULL;
```
But then audit not true. Better: leave NULL and exclude? Hmm. The question asks "做成真值". I'd say: if you can prove, backfill portfolio_2. The prompt already says TradingDaemon no LLM, so likely provable. But there could be other scripts. So say: "先 `rg 'LLMClient\\('`；如果只有这两处生产构造器，backfill 810 到 portfolio_2 并加 NOT NULL。否则不要 backfill 成假真值。"

`llm_call_log`:
```
except Exception:
    logger.warning("llm_call_log write failed account=%s task=%s", account, task, exc_info=True)
    AUDIT_INCOMPLETE.set()
```
Add test.

Q3 schema snippet:
```
{
  "version": 1,
  "stocks": [
    {"code": "600000", "score": 0.73, "confidence": 0.8, "reason": "...", "factor_expression": "..."}
  ]
}
```
Validation: `score ∈ [0,1]`, `code` normalized, no duplicate, `factor_expression` optional. `score_source='llm'`.

No-key criteria:
```
def test_parser_not_constant():
    a = parse_llm_scores('{"stocks":[{"code":"600000","score":0.9}]}')
    b = parse_llm_scores('{"stocks":[{"code":"600000","score":0.1}]}')
    assert vector(a) != vector(b)

def test_no_key_fallback(monkeypatch):
    monkeypatch.delenv("IWENCAI_API_KEY", raising=False)
    out = _stage_ai_select(...)
    assert out == []
    # or if fake candidates, all score_source == "fallback_no_llm_score"
```
Real prompt test:
```
@pytest.mark.requires_llm
def test_prompt_changes_scores():
    ...
```
Do not mark Step2 complete until this passes with real provider.

Q4 SQL:
```
SELECT source,
       count(*) n,
       min(combined_score) min,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY combined_score) p50,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY combined_score) p90,
       max(combined_score) max
FROM signals
WHERE created_at > now() - interval '30 days'
GROUP BY source;
```
Then decision:
- If p50 > 0.5 and threshold ≥ 0.6, 0.5 is systematic low. Acceptable only for shadow/dry-run.
- Step3.5: source tag, same gates, no bypass. Use `llm_score` after Step2. Before Step2, contribution weight 0 or dry-run. Do not hardcode 0.5 as final.
- If you want LLM to matter, calibrate to existing distribution (e.g., percentile mapping) or use rank-based combination. But keep in existing pool.

Q5:
```
CREATE TABLE ai_select_state (...);
```
Query:
```
SELECT observed_at, run_id, reason, ai_select_enabled, iwencai_key_present, dual_account_audit_ready, effective
FROM ai_select_state
WHERE ai_select_enabled AND NOT effective;
```
Assertion:
```
def test_enabled_without_key_is_visible():
    with env(AI_SELECT_ENABLED=True, IWENCAI_API_KEY=None):
        assert _stage_ai_select(...) == []
    row = db.query("SELECT reason FROM ai_select_state ORDER BY observed_at DESC LIMIT 1")
    assert row.reason == "missing_iwencai_key"
    assert row.effective is False
```
If insert fails, raise. Health check returns degraded if query non-empty. This is not just log.

Need maybe mention "不要写 `AI_SELECT_ENABLED=True` 然后 log 'enabled'"; log the effective state.

Now, let's consider if there is any other nuance: The user mentions `AI_SELECT_FALLBACK_SCORE = 0.5` and `score_source = "fallback_no_llm_score"`. In Q4, if LLM score is 0.5 and rules 0.6-0.9, LLM signals will be systematically behind. We can say: The default "one signal" is correct, but the fallback score 0.5 should not be used as a real merge score. If you need a neutral default, it should be the **source-specific neutral** for the pool (e.g., median of existing signals? But that's fake). Better: mark as dry-run and exclude from ranking until real scores. Or set `combined_score` to existing rule score and keep `llm_score` separate? Wait Step3.5 is about merging LLM list with factor scores. If LLM list has no score, it's just a boolean filter. In existing pool, a signal might be a set of stocks with score. If LLM list is a signal, its score could be 1 for included, 0 otherwise. But then combined_score? Hmm.

Maybe clarify: If LLM list is a signal, it doesn't need a per-stock `combined_score` equal to 0.5. It can be a binary signal: `llm_selected=1`. The existing SignalEngine might combine signals by summing weighted scores. If so, you need a weight. A binary signal with weight 0.5 might be neutral. But the prompt says `confidence = combined_score = 0.5`. So each candidate gets 0.5. In a pool where other scores 0.6-0.9, it's lower. So yes.

We can suggest: For Step3.5, define `llm_score` and `llm_weight` separately. The pool aggregation should not just compare `combined_score`; it should combine sources. If the existing engine uses `combined_score` as the final score, then LLM source must be calibrated. So the default is acceptable only if you want conservative. If you want influence, need calibration.

Also mention A38: "单开开关而不改架构 = 让 LLM 的候选走老路" — so Q1(b) or (d) must include Step3.5 merge. If you open switch and append `ai_sigs` with 0.5, they go through old path and likely filtered. That's exactly A38. So don't open until Step3.5.

Let's now plan final answer wording.

Start:

```
先判 Q1：我选 (b)。不是 (a)，(c) 单独也不够。
```

Then maybe a table:

| 选项 | 判 |
| (a) | 不可 |
| (b) | 选 |
| (c) | 仅可见性，不构成保险丝 |
| (d) | 若必须字面开，则用硬门闩，不是仅告警 |

Then explain.

Then Q2 etc.

Need maintain "逐条" so use headings Q1-Q5.

Let's write final in Chinese. Ensure not too verbose but detailed. We can include code snippets.

Potential final answer:

```
Q1 我判 (b)。理由：...
```

For Q2, maybe use bullet points.

For Q3, maybe use bullet points.

For Q4, include SQL.

For Q5, include SQL and test.

Let's ensure no contradictions. In Q1, I say select (b). In Q5, "若你最终选 (c)". Good.

Need mention "用户授权" in Q1: "把『开』记为 Step4 的 approved，但 Step4 的 ready gate 未满足。现在执行 Step0-3.5 + Q2，然后在一个 commit 里翻。若必须今天翻，做 (d) 硬门闩。"

Let's write.

Double-check Q2: "account 也支持按次覆盖（像 task 那样）？" I say yes, optional. "够不够？" I say construction-time enough for current topology, but add per-call override. "llm_call_log 的 logger.debug 静默失败该不该在本笔一并治" I say yes, but non-blocking.

Q3: "在补 key 之前能不能先定义并落地" I say yes schema/parser, no real prompt sensitivity. "无 key 时也能跑的等价判据" I give parser fixture + fallback + prompt construction. Good.

Q4: "直接采纳格内那个默认吗？" I say adopt architecture default, but not 0.5 as final score. "既有池分布" I say need query; if 0.6-0.9, 0.5 is systematic low; acceptable for shadow only. Good.

Q5: "visibility shape" I give table + SELECT + test. Good.

Let's now produce final.
