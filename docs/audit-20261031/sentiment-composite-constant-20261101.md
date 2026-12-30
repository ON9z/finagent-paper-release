# 「市场情绪」这一维在编排器里**恒等于同一个常数** —— 因为它的唯一调用点一个仓储都没传

- 写本件时刻：2026-11-01 09:16:15（`date` 实读，与本文件同一次写入）
- 怎么发现的：查 `news_articles` 235 行坏日期时，顺手核 `NewsRepo.get_recent` 的调用点，
  读到 `src/analysis/sentiment.py:130` 的 `days=1` 窗口 ⇒ 追问「那这 235 行凭什么 100% 已分析」⇒ 追到调用点
- 性质：**测量 + 判定**（⛔ 未改代码 · ⛔ 未写库 · 未跑任何会改变状态的命令）

---

## 1. 读数（实跑，逐字粘）

```
$ python -c "from src.analysis.sentiment import compute_sentiment_from_db; print(compute_sentiment_from_db(target_date=None))"
{'composite_score': 0.0, 'label': 'neutral', 'confidence': 0.0,
 'components': {'news': 0.0, 'northbound': 0.0, 'northbound_trend': 0.0,
                'margin': 0.0, 'price_volume': 0.0}}

两次调用是否逐字相同 ⇒ True
```

⭐ 注意它**不是异常、不是 `None`、不是空** —— 它是一个形状完全合法的读数
（`label="neutral"`、`composite_score=0.0`），唯一可疑的是 `confidence=0.0`，
而全仓**没有任何代码读 `sentiment["confidence"]`**（`grep` 实测 0 处；其余 `confidence` 命中全是信号对象的同名字段）。

## 2. 机制：调用点传了**零个**仓储（逐字）

`src/agent/orchestrator.py:878-884`：

```python
        # Sentiment aggregation
        try:
            from src.analysis.sentiment import compute_sentiment_from_db
            sentiment = compute_sentiment_from_db(target_date=target_date)
            result["sentiment"] = sentiment
        except Exception as e:
            logger.warning("Sentiment aggregation failed", error=str(e))
```

而函数签名是（`src/analysis/sentiment.py:102-107`）：

```python
def compute_sentiment_from_db(
    news_repo=None,
    northbound_repo=None,
    margin_repo=None,
    target_date: Optional[date] = None,
) -> dict:
```

体内三段各带一道门：`if news_repo:`（`:128`）· `if northbound_repo:`（`:143`）· `if margin_repo:`（`:155`）。
**三个都是 `None` ⇒ 三段全跳过 ⇒ 三路输入恒为 `0.0`** ⇒ 末尾
`compute_composite_sentiment(0.0, 0.0, 0.0, 0.0)`。

⭐ `compute_composite_sentiment` 的**第四个**输入 `price_volume_score` 在**任何路径**上都没被赋值 ——
它是形参默认值 `0.0`，而权重仍占 **0.25**（`sentiment.py:73`）。
⇒ 即使把三个仓储补齐，这一维**仍然恒为 0**，只是从「全 0」变成「0.75 有值」。

## 3. 连锁（这是本件的分量）：这个常数进了**三条**下游

| # | 位置 | 形态 | 后果 |
|---|---|---|---|
| 1 | `orchestrator.py:2905` | prompt 行 `市场情绪: neutral (score=0.000)` | **每一天**都用同一句喂给决策 LLM |
| 2 | `orchestrator.py:2642` | 简报行 `情绪: neutral` | 人读到的市场状态里，情绪那一格是常数 |
| 3 | `orchestrator.py:2136` | `reflector.reflect_daily(market_data={"sentiment": "neutral", ...})` | **反思/经验学习**拿到的是常数 ⇒ 写回记忆的「当日市场情绪」没有信息量 |

⭐ 第 3 条最重：`reflector` 的产出会进 `lesson_learned` 记忆并被后续决策召回
⇒ 一条**恒为 neutral 的输入**在闭环里被反复"学习"，而它长得像观测。

## 4. 为什么至今没被发现（三个"看起来正常"叠在一起）

1. **输出形状合法** —— 不是崩溃、不是空、不是异常，`label` 是个合法枚举值；
2. **`try/except` 兜住了所有真错**（`:883`），而"没传参数"**不是异常**；
3. **同日同形** —— 它每天都一样，而「每天都一样」在单日视角里**看不出来**；
   ⚠ 这正是 `work-style-constant-evidence-cannot-decide-the-change` 说的形状：
   **一个不随输入变化的量，在变化前后读数相同，判不了任何事**。

## 5. 边界：本件⛔ 不断言的部分（准则 08）

| 我**不**断言 | 为什么 | 怎么才能判 |
|---|---|---|
| 「决策质量因此下降」 | 我没做对照；LLM 有不看这行、或看 `panic_extreme` 那行真实信号的可能 | 做一次「注入真情绪 vs 注入常数」的配对决策实验 |
| 「反射学到的经验是错的」 | 常数输入只是**信息量为零**，⛔ 不等于**学会错的东西** | 读 `lesson_learned` 里提到情绪的条目，看它是否复述 neutral |
| 「235 行坏日期导致了这个」 | **两件事无因果**：这个调用点**一个仓储都没传**，与日期值无关 | 本件与 235 行是**独立**缺陷（⚠ 别合并计数） |

⭐ 反向的**已成立**边界：`panic_extreme`（`:2908`）用的是**真数据**，所以 prompt 里并非完全没有情绪信息 ——
**受影响的是「综合情绪」这一条，不是全部情绪面**。⛔ 不许把它写成「情绪模块全坏了」。

## 6. 修法（⛔ 未施加 —— 生产面只判该不该做）

| 方案 | 做法 | 可证伪判据 | 风险 |
|---|---|---|---|
| **A** | 调用点传仓储：`compute_sentiment_from_db(news_repo=NewsRepo(), northbound_repo=NorthboundRepo(), margin_repo=MarginRepo(), target_date=…)` | 同一天跑出的 `composite_score` **必须 ≠ 0.0**，且**不同交易日必须不同**（连跑两天比一比） | ⚠ 会**同时激活** 235 行坏日期那个窗（`days=1`，实际不受影响）与 `policy` 无关；主要风险是**决策行为改变** |
| **B** | 三个仓储全 `None` 时 **raise**（或返回 `{"available": False}`），让第 1/2/3 三个消费点显式处理「情绪不可用」 | 拿「零仓储」这个已知坏样本喂一遍，必须**红**（准则 10） | 显式降级会改变 prompt 文本 |
| C | 不动 | 无 | 常数继续被当成观测，且**没人会知道** |

⭐ **A 与 B 不互斥**：B 保证「不可用不伪装成 0」，A 保证「可用时真的有值」。
⇒ **先 B 再 A**（与哨兵那条同一个次序：先把沉默变成响亮的沉默，再补内容）。
⚠ 但 B 单独做会让 prompt 少一行 ⇒ 必须先看 `_stage_analyze` 的三个消费点能否接受缺省。

## 7. 怎么算我错（双向）

| 我可能错在 | 怎么查 | 不成立意味着什么 |
|---|---|---|
| 另有调用点传了真仓储 | `grep -rn "compute_sentiment_from_db" --include=*.py` 全仓 = **2 处**（定义 + 这一个调用） | 若存在第三处 ⇒ 本件的「唯一调用点」撤，但**编排器这条仍死** |
| `_stage_analyze` 不在生产通路上 | 它在 `:505`（`stages` 含 `analyze` 时）与 `:662` 被调用 | 若生产 `stages` 从不含 `analyze` ⇒ 影响面塌到 0，**这条要撤** |
| 常数在 prompt 里其实被别的行覆盖 | 读 `:2640-2649` 与 `:2897-2915` 全文 | 若确有真情绪行覆盖 ⇒ 后果要降级 |

⚠ **模块自述与代码已漂**：`sentiment.py:3-7` 的 docstring 写「News 40% / Northbound 25% / Margin 20% / Price-volume 15%」，
而代码 `:70-74` 是 **News 0.50 / Margin 0.25 / Price-volume 0.25**（北向权重自 2024-08-19 起降为 0，`components` 里却仍保留该键）。
⇒ 引用权重时**以代码为准**，docstring 那组数**已过期**（准则 19）。


---

## 8. 同族第二例（同一段代码里）：**北向资金那一行，先被 NULL 喂了 ~2 年，然后整行消失**

> ⚠ 本节是**追加**的（`2026-11-01 09:19:32` 实读写入）。§1–§7 的对象是「市场情绪」；本节是同一段
> `_stage_analyze` 里紧挨着的另一行 —— 两件**共享同一个失效形态**：**输出形状合法，但内容不随输入变化**。
> 它们**是两个独立的缺陷**（⛔ 别合并计数），只是同一个根。

### 8.1 读数（只读 `mode=ro` + 真调函数，2026-11-01）

```
northbound_flow  rows = 2,743
  2020-01-01 ~ 2024-08-18   1,073 行   net_flow_rmb 非空 1,073（真实披露期）
  2024-08-19 ~ 2024-12-31      85 行   net_flow_rmb 100% NULL
  2025-01-01 ~ 2025-12-31     237 行   net_flow_rmb 100% NULL
  2026-01-01 ~ 2026-09-01     157 行   net_flow_rmb 100% NULL
  2026-09-02 ~ 2026-12-31       0 行
  max(date) = 2026-09-01   （stock_daily max(date) = 2026-10-30 ⇒ 落后 37 个交易日）
northbound_stock   rows = 0
```

### 8.2 于是这一段有两个阶段，**两个都是坏的**，而且坏法不同

`orchestrator.py:861-874` 逐字：

```python
        try:
            from src.analysis.northbound_analyzer import analyze_northbound_flow
            with NorthboundRepo() as repo:
                start = target_date - timedelta(days=30)
                flows = repo.get_flow(start, target_date)
            if flows:
                ...
                nb_result = analyze_northbound_flow(flow_df)
                result["northbound"] = nb_result
```

| 阶段 | `get_flow` 返回 | `if flows:` | prompt `:2898` 打印什么 |
|---|---|---|---|
| 2024-08-19 ~ 2026-09-01 | **N 行，`net_flow_rmb` 全 NULL** | 真 | `北向资金: neutral趋势, 连续0天` |
| 2026-09-02 起 | **0 行** | 假 | **整行消失**（静默） |

⭐ **第一阶段比第二阶段更坏**。实测（真调 `analyze_northbound_flow`）：

```
2026-09-15  行数=12  net_flow_rmb 全 NULL=True
   ⇒ {'trend': 'neutral', 'strength': 0, 'consecutive_days': 0,
      'ma5': 0.0, 'ma20': 0.0, 'anomaly': False, 'cumulative_trend': 'stable'}
2025-06-02  行数=19  net_flow_rmb 全 NULL=True
   ⇒ 同上，逐字相同
```

⇒ 它把 **100% NULL** 变成了一个**形状完整**的判断：`trend='neutral'`、`cumulative_trend='stable'`。
⭐ **`stable` 是一句断言**（「北向资金流向平稳」），而它**一个数都没有**。
⚠ 这与 §1 的情绪常数是**同一个病**：`0.0 → "neutral"`。

### 8.3 ⭐ 与哨兵的口径冲突（这才是真正值得记的一条）

哨兵**看得见**这张表（它有 `date` 列），并且已经把它判成：

```
{'table': 'northbound_flow', 'col': 'date', 'max': '2026-09-01', 'lag': 37, 'severity': 'INFO',
 'note': '写者全是 backfill_*.py, **无任何调度/bat/ps1 入口**（源表: 已验写者+invoker）',
 'producer': '(无每日生产者 · 设计如此)', 'cadence': 'DORMANT_BY_DESIGN'}
```

⇒ 哨兵说「**设计如此、无每日生产者**」；而编排器**每一天**都还在按 30 天窗去取它。
⭐ 两者**各自都对**，合起来才是缺陷：**一个被判定为「故意不生产」的表，仍有一个按日的消费方在按日读它。**
⚠ 这正是 `work-style-a-rule-not-on-a-path-is-not-a-rule` 的镜像：分类写在哨兵里，
**而没有任何东西把「DORMANT_BY_DESIGN」传给消费方** —— 消费方只看到 `if flows:`。

### 8.4 公平地说：`sentiment.py:68` 那条注释是**对的**

```python
    # 北向净流入数据自 2024/8/19 起停止披露 → 权重降为 0
```

实测支持它：2024-08-19 起 **479 行 100% NULL**。⇒ **把北向权重降为 0 是对的**，✅ 不是缺陷。
⭐ 所以本节的缺陷**不在权重**，在：**表里仍按交易日写 NULL 占位行，而消费方把「有行」当成「有数据」**。
⚠ 反向的诚实边界：`northbound_flow` 的**占位行**自 2026-09-02 也停了 —— 那一段反倒**不再产生假读数**
（因为它连行都没有了）⇒ 「更坏」只指 2024-08-19~2026-09-01 那 ~2 年。

### 8.5 边界：⛔ 不断言

| 我**不**断言 | 为什么 |
|---|---|
| 「LLM 因此判断错」 | 没做配对实验；且 prompt 里同段还有真数据（`panic_extreme`、`daily_breadth`） |
| 「2024-08-19 之后上游真的没有数据」 | 我只测了本库；⚠ 上游有没有另一个源，**未核** |
| 「哨兵的 DORMANT_BY_DESIGN 是错的」 | 它给了写者证据（`backfill_*.py`、无调度入口），**它的判是对的**；错的是**没人把这个判传给消费方** |

### 8.6 修法（⛔ 未施加）

| 方案 | 做法 | 可证伪判据 |
|---|---|---|
| **D** | `if flows:` 改成「**有非 NULL 的 `net_flow_rmb`** 才算有数据」 | 拿 2026-09-15 那 12 行 NULL 喂一遍 ⇒ 必须**不产生** prompt 行（准则 10） |
| **E** | `analyze_northbound_flow` 在全 NULL 时返回 `{'available': False}` 而不是 `neutral/stable` | 全 NULL 样本必须**不**返回 `trend` 键 |
| **F** | 哨兵的 `DORMANT_BY_DESIGN` 变成**消费方可见**（例如注册表里带上 cadence，消费方据此跳过并记一条 INFO） | 若置 DORMANT，则任何消费方再读它应**留下可见记录** |

⭐ **D 与 E 是同一个病的两端**：D 管「没数据别进」，E 管「进来了别编」。
⚠ **E 更根本**：`analyze_northbound_flow` 对全 NULL 输入返回 `stable`，**任何**调用方都会被它骗。


---

## 9. 同一段链上的第三、第四例：**两个 `confidence` 只有写者、没有读者**；`detect_regime` 在**全 NaN** 上给出置信 0.55

> ⚠ 追加（`2026-11-01 09:20:05` 实读）。本节两条都是**受限结论**（一条 latent、一条 dead-output），
> ⚠ **都不是今天造成实际损失的缺陷** —— 但它们决定了「这条链上的『置信度』能不能被引用」。

### 9.1 两个 confidence：写进去，没人读

| 量 | 写 | 读 |
|---|---|---|
| `sentiment["confidence"]` | `sentiment.py:92,97` | 全仓 **0 处**（正则扫 `sentiment*.get('confidence'` / `['confidence']`，实测 0 命中） |
| `result["regime_confidence"]` | `orchestrator.py:855` | 全仓 **0 处**（`grep -rn regime_confidence --include=*.py src/` 只有这一行） |

⇒ ⭐ 判据：**「系统对市场状态有多确信」这句话，目前没有代码能支撑** ——
两个 confidence 都只是被算出来、打印进 dict、然后丢掉。
⚠ 别把它们读成「置信度低所以不交易」：`_stage_analyze` 的两个消费点（`:2642` / `:2905`）**只读 `label`**。

### 9.2 `detect_regime` 拿**全 NaN** 能给出 `confidence=0.55`（latent）

喂三个已知样本（准则 10：拿已知会失败的样本喂一遍）：

```
detect_regime(空 df)        ⇒ {'regime': 'RANGING', 'confidence': 0.0,  'score': 0.0,  'indicators': {}}
detect_regime(全 NaN 30 行) ⇒ {'regime': 'RANGING', 'confidence': 0.55, 'score': -0.5,
                              'indicators': {'volume_score': -1.0, ... 其余 0.0}}
```

⭐ **空 df 给 0.0（对）· 全 NaN 给 0.55（错）** —— 两条**必须分开说**：
这说明它的守卫**认「没有行」，不认「行里没有值」**（与哨兵 `:1193` 只查
`WHERE col IS NOT NULL LIMIT 1` 是**同一个形状**：有行就算有数据）。

⚠ **实测今天不可达**（准则 20：隐患被一个默认值挡着）：

```
index_daily code=000001  rows=8,753   close NULL=0 · volume NULL=0 · change_pct NULL=1
最近 5 行全部有值（2026-10-30 close=3599.02）
```

⇒ 编排器那条路取的是 `IndexRepo.get_daily("000001")`，只要库干净就拿不到 NaN。
⇒ ⛔ **别把它写成「现在的 regime 是假的」** —— 它今天是**用真数据算的**；
⚠ 但「库里出现一行 NULL close」就足以让 regime 变成一个 **0.55 置信的假读数**，而没有任何东西会红。

### 9.3 边界

| 我**不**断言 | 为什么 |
|---|---|
| 「regime 标签今天是错的」 | 数据干净、`detect_regime` 用真值算；我只测了**坏输入**下的行为 |
| 「confidence 未读 ⇒ 系统不置信」 | 未读只说明**没人用**，不说明没人该用 |
| 「`volume_score=-1.0` 有业务含义」 | 在 NaN 输入下它是 NaN 的比较结果，⛔ 不是「缩量」 |

---

## 10. 复核队友的四条补充（`2026-11-01` 追加）—— 三条成立，**另掉出第四个缺陷**

### 10.1 三条复核（我自己重跑，⛔ 不是转述）

| 队友说 | 我实测 | 结论 |
|---|---|---|
| 北向权重也是 0 | `:70-74` 只计 `news*0.50 + margin*0.25 + price_volume*0.25`；注释在 **`:68-69`** | ✅ 成立（⚠ 队友给的行号 `:66-67` 是注释上方两行，实为 `:68-69`） |
| 修完上限 **0.75**，不是「三路补齐」 | `price_volume_score` 全仓**零调用点**（只有 `:26` 形参 / `:35` docstring / `:65` 内部使用）⇒ 恒 `0.0` ⇒ 值域 **[-0.75, +0.75]** | ✅ 成立 |
| `confidence` = 非零分量的一致性，全 0 ⇒ 0 | `:87-92` 逐字 `signs = [np.sign(v) for v in components.values() if v != 0]`；空 ⇒ `agreement = 0.0` | ✅ 成立 |
| 文档「没人读 `sentiment['confidence']`」要加半句 | `pipeline.py:1306` 的 `sentiment_result` 来自 **`:1206`** 的 `src.data.news.sentiment.analyze_sentiment_rule`（**逐篇**情感），不是本 composite | ✅ **引用必须带这半句**，否则下一个人会拿 `1306` 反驳 |

### 10.2 ⭐⭐ 第四个缺陷（两条消息都没提到，我读全函数时掉出来的）：**`confidence` 与 `composite_score` 用了不同的分母**

```
components 写入 5 个键：  :49 news · :56 northbound · :59 northbound_trend · :62 margin · :65 price_volume
composite 只读 3 个：    :71-73  news(.50) + margin(.25) + price_volume(.25)
confidence 读 5 个：     :87     components.values()   ← 全部
```

⇒ **`northbound` 与 `northbound_trend` 权重是 0、对分数毫无贡献，却各有一票去算信心。**
⇒ 即使把三个仓储全接上，`confidence` 仍会被两个零权分量拉偏（它们可在 `news`/`margin` 同号时投反票，
把 `agreement` 从 1.0 压到 0.6）。
⚠ 这与 §9.1 的「两个 `confidence` 只有写者没有读者」是**两件事**：那条讲读者，这条讲**分母不一致**。
⭐ 机制与 [[work-style-two-denominators-both-correct]] 同族：
两句「看起来都对」的话（「信心是分量一致性」「分数是加权和」）作用在**不同集合**上。

### 10.3 顺带：`compute_price_volume_sentiment` 是个孤儿

`:172` 定义，**全仓零调用点**（`src/` `scripts/` `tests/` 全扫）。
⇒ `price_volume` 那 **0.25** 权重**没有任何生产者**。修法的落点就是它 —— ⛔ 不需要新写函数。

### 10.4 怎么算我错（双向）

| 我的断言 | 怎么被证伪 | 若不成立 |
|---|---|---|
| 「`confidence` 的分母 = 5，`composite` 的分母 = 3」 | 数 `components["` 的写入行（`:49/:56/:59/:62/:65` = 5）与 `:70-74` 的读取行（3） | 若某处还有第 6 个分量或第 4 个权重项 ⇒ 本段撤回 |
| 「`price_volume_score` 恒 0」 | `grep -rn price_volume_score src/ scripts/` 只看 `.py` 调用点 | 若任何调用点传了实参 ⇒ 值域重新算 |
| 「`compute_price_volume_sentiment` 零调用」 | 全仓 `grep`（已跑，只有 `:172` 定义行） | 若有动态调用（`getattr`）⇒ 本段撤回 |

### 10.5 边界

- 本节**只读代码 + 只读 DB**，⛔ 未改 `sentiment.py` / `orchestrator.py`（生产面只判不做）。
- ⭐ **已插入总账行 `A178`**（用户 2026-11-01 逐字「要 insert-row」后执行，
  经 `scripts/_ledger_edit.py insert-row`，rc=0，插在 `A177` 之后，判定 `open`）。
  立条依据 = `finagent-triage-bucket-needs-ledger-crosscheck` 判据 ⑼ 的两条通路：
  `grep compute_sentiment_from_db` = **0 命中** · `grep sentiment.py` = **8 行**（A129 / 116 / #163 / A131 / #206 / C8 / obs-layer-guard / W7），逐行读过**无一**是此缺陷 ⇒ **「台账零覆盖」成立**。
  计数变化：**621 → 622** · `open` **85 → 86** · `done` 404 与第三态 132 **不变** · 闭合式 `404+86+132=622` ✓ · `pytest -k "ledger or backlog"` = **95 passed, 1 skipped**。
