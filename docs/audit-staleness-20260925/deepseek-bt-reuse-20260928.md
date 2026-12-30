# DeepSeek 咨询（2026-09-28）：**回测器/数据面板该不该在 44 因子的循环里复用**

> ⭐ 用户 2026-09-28 新规（永久）逐字：「**以后都要包完整详细内容（切勿断章取义）问 deep seek，最后结合你的深度思考得出最优并执行（我授权）**」
> ⇒ ⚠ **本份提问【不做抽象化】**：真实代码逐字（含 file:line）、真实数字、真实因果链、我的完整推荐与反面 —— 全部给全。
> ⛔ **唯一不给的 = 凭据值** ✓

## 我的提问

```
你是资深的**Python 性能 / 科学计算工程师**。请**只给结论，不超过 1600 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

========== 背景（⚠ 给全，别当成"大概是个数据脚本"）==========

一个 A 股量化系统的**因子调参模块**。它要对约 **44 个因子**逐个做回测扫参。
实测症状：`python -m src.agent.factor_env_map run` **9 分钟涨到 ~5GB 内存且仍在涨**，
我主动中止（3 次采样：40 秒内 4.83 → 4.86 → 4.99 GB）。
连它自己的 selftest 在 **150 秒**内都跑不完（`timeout 150` 退出码 = 124）。

========== 相关代码（⚠ **逐字**，含 file:line）==========

**(1) 主循环**（`src/agent/param_tuner.py`）
```python
def run(factors: list, directions: dict, h: int = 20, n: int = 9, ...) -> dict:
    market = _load_market()
    per_factor = {}
    for f in factors:
        net, dates, _, static = _backtest_factor(f, directions[f], h)   # :677
        ...
```
⚠ 注意：**`h` 是整个循环共用的一个值**（默认 20），⛔ 不是每因子不同。

**(2) `_backtest_factor`**（同文件 `:163`，以下为关键片段逐字）
```python
def _backtest_factor(factor: str, direction: str, h: int, refresh: bool = False,
                     with_tail: bool = False):
    cache = f"{CACHE_DIR}/_rawseries_{factor}_{direction}_h{h}_r{_recipe_suffix()}.npz"
    if os.path.exists(cache) and not refresh:
        z = np.load(cache, allow_pickle=True)
        if "static" in z.files:
            ... return net, dates, market, json.loads(str(z["static"]))    # ⭐ 命中即早返回
    bt = FactorBacktester(horizon=h)        # :187  ⚠ 每个因子都【新建一个实例】
    df = bt._data()["df"]                   # :188  ⚠ 这里是重活
    market = _load_market()
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
    ...
```

**(3) `FactorBacktester._data()`**（`src/agent/factor_backtester.py:1264-1268` 逐字语义）
```python
def _data(self):
    if "df" in self._cache:
        return self._cache                       # ⭐ 缓存挂在【实例】上
    ...  # miss ⇒ 载全表
```
+ 实测：**载入那个面板一次 = 319.6 秒**，面板 **11,191,176 行 × 58 列**，
  RSS **0.56 GB**，而回测那一步需要一次 **4.88 GiB 的单次分配**（峰值 ~9.76 GB）。

**(4) `_backtest_series` 对传入 `df` 的改动**（同文件）：
```python
:1315   df["f"] = fv.values
:1317   df = df[df["date"] >= since].copy()          # ⭐ 之后开始 copy
:1321   df["fwd_close"] = _sellable_exit_close(df, h)
:1322   df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
```
+ 它内部还会调 `_add_calendar_aligned_forward(df, h, entry_lag)`，那里有 `:758  df["pos"] = df["date"].map(pos)`。
⚠ ⇒ **传入的 `df` 会被写入 `f` 与 `pos` 两列**（⚠ 而它又被传回来了，见下）。

**(5) 一个我已实测的坑**（⚠ 说明这个接口对"传什么"敏感）：
`_backtest_series(df, ...)` **内部自己会再做一次 `_add_calendar_aligned_forward`**
⇒ 若我传一个**已经对齐过**的 `df` ⇒ pandas 会给重复列加后缀 ⇒ `KeyError: 'entry_open'`。

**(6) 缓存粒度**（`param_tuner.py:87` 的注释逐字）：「缓存粒度是**每 (factor, direction, h)**」
⇒ ⭐ **冷启动时 44 个键全 miss** ⇒ 每个因子都走到 `:187` 新建实例 ⇒ 每个因子都 `_load_qfq` 重载全表
⇒ ⭐ **44 × 319.6 秒 ≈ 3.9 小时**（⚠ 这就是"9 分钟仍在涨"的上游）。

========== 我的完整推荐（⚠ 请攻击它）==========

⭐ **我认为最小且安全的修法是「复用一个 `FactorBacktester`」**，理由是：
1. ⭐ **`h` 在整个循环里是同一个值** ⇒ 「按 `h` 缓存」这个设计问题**塌缩成「循环外建一次」**，
   ⛔ 不需要引入模块级全局缓存（⚠ 那会带来"跨调用残留"的新语义）。
2. ⭐ `_data()` 的实例级缓存**本来就是对的**（同一实例内只载一次）⇒
   我**不改它的语义**，只是**不让实例被反复重建** ⇒ 44 次载入 → **1 次**。
3. ⚠ 传同一个 `df` 给 44 个因子：`df["f"]` 与 `df["pos"]` 会被**覆盖重写**，
   ⚠ 而同一个 `h` ⇒ 重算出的 `pos` **相同**、`f` **每个因子本就不同且每次都重设**
   ⇒ ⭐ **幂等** ⇒ 我认为**不引入正确性风险**。
4. ⚠ 峰值内存**不变**（无论复用与否，同时只有一个面板活着；不复用时那个 `bt` 出作用域即被回收）。

========== 请只给结论，逐条回答 ==========

**(1)** ⭐ 我的推荐（循环外建一个 `FactorBacktester` 复用）**成立吗**？
⚠ 特别是**第 3 点「幂等」**：⚠ **有没有我没想到的、会被"跨因子污染"的状态**？
（⚠ 我最担心的是 `_backtest_series` 里 **没被 `.copy()` 覆盖到**的那些改动 —— 上面标了 `:1317` 之后才 copy。）

**(2)** ⚠ **有没有更小的改法**？⭐ 例如：只缓存 `_data()` 的返回值（⛔ 不碰 `FactorBacktester`），
或者把 `bt._data()` 的结果作为参数传进 `_backtest_factor`。⚠ 哪种**改动面最小且不动现有语义**？

**(3)** ⚠⚠ **那 ~5GB 且"仍在涨"**：⭐ 按上面的代码，**复用一个实例会不会让内存【更糟】**
（⚠ 因为那个面板本来该在使用后释放，而复用会让它**整个循环期间都活着**）？
⚠ 请给判断依据：**峰值**与**总驻留时间**哪个才是这里的风险？

**(4)** ⭐ **319.6 秒载入 1119 万行 × 58 列**：⚠ 这个量级本身正常吗？
⭐ 有没有**不改语义**就能把它降下来的常见手段（⚠ 例如 dtype 收窄 / 只读需要的列 /
`read_sql` 的 chunksize）？⚠ 请给**优先级**，⛔ 不要列一堆让我自己挑。

**(5)** ⚠ 我**该不该**把它做成"模块级缓存"（⚠ 有别的调用方也能受益）？
⭐ 请给一条**判据**：什么条件下"循环外建一次"够用，什么条件下必须上模块级/进程级缓存。

**(6)** ⭐ 一个我**没想到**的维度（一句话）。

```

### 结论（`content`）

(1) **不成立，至少不安全。**  
循环外复用一个 `FactorBacktester` 只能复用 `_data()`；但你的第 3 点“幂等”错了。`_backtest_series` 会把传入 `df` 写坏/对齐，第二次再传同一个 `_data()["df"]` 原对象，会撞你已实测的“已对齐 df ⇒ 重复列后缀 ⇒ `KeyError: entry_open`”。`f` 每因子重设、同 `h` 下 `pos` 相同，都不保证 `entry_open/fwd_close/fwd_ret`、列顺序、索引、dtype、后缀不残留。结论：**复用 bt 实例可以；复用同一个 df 原对象不行。**

(2) **只缓存 `_data()` 返回值：改动最小，但语义不安全。**  
把 `bt._data()` 结果传进 `_backtest_factor`：也不安全，只要下游还写回同一 df。最小且安全的是二选一：  
- 改 `_backtest_series`，让它不在传入 `df` 上写回；或  
- 循环外建 bt，但每次 `_backtest_series` 前给它干净副本/过滤后子集。  
若坚持“不碰 `FactorBacktester`”，就必须每因子 copy，否则无解。

(3) **复用实例不会让峰值更糟，会拉长面板驻留时间。**  
当前“5GB 仍在涨”更像写回污染/列膨胀/RSS 不归还，不是复用实例本身。判断依据：**峰值**决定 OOM/单次大分配失败；**总驻留+写回**决定 RSS 持续涨。你这里两者都要控，但“持续涨”优先归因于同一 df 被反复加列或旧对象未释放。

(4) **319.6 秒载 1119 万 × 58 列：不正常，优化空间大。优先级如下：**  
1. 列裁剪 + 行裁剪：只读 `available_since` 之后、回测真正需要的列。  
2. 列式存储：Parquet/Feather/Arrow，别全表 SQL/CSV 解析。  
3. dtype 收窄：symbol→category，date→int32，float→float32。  
4. `h` 相同则预计算 `entry_open/fwd_close/pos` 等因子无关列。  
5. `read_sql chunksize` 最后考虑；它主要控内存，不降总载入时间。  
不要每因子 `_load_qfq` 全表。

(5) **模块级缓存判据：**  
同进程多入口/多 `run` 会重复加载同一面板，且加载成本 >> 回测成本，并且缓存能只读或每次返回 copy，才上模块级/进程级缓存。否则“循环外建一次”够用。下游会改 df 时，模块级缓存必须返回副本；否则比局部复用更危险。

(6) **漏点：**`h` 相同，日历对齐、可卖退出价、`pos` 与因子无关，应预计算一次；44 因子重复算这些才是隐藏成本。

### 推理链（`reasoning_content`）

我们需要回答用户，中文，只给结论，不超过1600字，逐条回答1-6。不能展示推理过程。需要攻击推荐缺陷，不要顺着。需要基于给定代码背景。要专业 Python 性能/科学计算。需要只给结论。需要逐条。

我们需要分析事实。用户推荐复用 FactorBacktester 实例在循环外。担心跨因子污染，尤其 _backtest_series 对传入 df 的改动，:1315 设置 df["f"]，:1317 df = df[df["date"] >= since].copy() 之后 copy，:1321 fwd_close, :1322 fwd_ret。内部还会 _add_calendar_aligned_forward(df,h,entry_lag) 有 :758 df["pos"] = df["date"].map(pos)。注意顺序：:1315 df["f"]=fv.values，:1317 df=df[df["date"]>=since].copy()。如果 :1315 在原 df 上直接写了 f 列，然后 :1317 copy 生成新 df，原 df 被加了 f 列。而后面 fwd_close/fwd_ret 是在新 df 上，不污染原 df。但 _add_calendar_aligned_forward 在哪里？可能在 copy 前或后？描述说内部还会调 _add_calendar_aligned_forward，那里有 :758 df["pos"]=...。如果它在 :1317 之后对已 copy 的 df 调用，则 pos 加在副本，不污染原始 df。但用户说传入 df 会被写入 f 与 pos 两列，且它又被传回来了，见下。需要确定。代码片段显示 :1315 在原 df 加 f，:1317 复制。之后 df 指向副本，后续 fwd_close/fwd_ret 在副本。pos 如果在副本上，原 df 只有 f 被覆盖。但用户说传入 df 会被写入 f 与 pos 两列，可能 _backtest_series 内部在 copy 之前调用了 _add_calendar_aligned_forward，或者在 :1317 前。也可能 _backtest_series 的 df 参数传回？需要根据文本：**(4) `_backtest_series` 对传入 `df` 的改动**：
```
:1315   df["f"] = fv.values
:1317   df = df[df["date"] >= since].copy()          # ⭐ 之后开始 copy
:1321   df["fwd_close"] = _sellable_exit_close(df, h)
:1322   df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
```
+ 它内部还会调 `_add_calendar_aligned_forward(df, h, entry_lag)`，那里有 `:758  df["pos"] = df["date"].map(pos)`。
⚠ ⇒ **传入的 `df` 会被写入 `f` 与 `pos` 两列**（⚠ 而它又被传回来了，见下）。
这说明 pos 写到了传入 df，可能 _add_calendar_aligned_forward 在 :1317 之前调用了？但片段没显示。或者 _add_calendar_aligned_forward 被调用的 df 是传入的原始 df，不是副本？而 _backtest_series 返回的 df 可能又带 pos？需要回答第3点幂等：跨因子污染状态。复用同一个 bt 实例，则 bt._data()["df"] 返回同一个 df 对象（实例缓存）。每个 _backtest_factor 调用 bt._data() 得到同一 df，然后 compute_factor 得到 fv，调用 bt._backtest_series(df, fv,...)。如果 _backtest_series 在传入 df 上写 f 和 pos，则下一次因子会看到上一次的 f/pos 列。f 会被重设，没问题。pos 如果 h 相同且 entry_lag 相同，则值相同，覆盖相同，幂等。但要注意如果 pos 的映射依赖 df 的索引或已有列？如果已有 pos 列，_add_calendar_aligned_forward 可能不覆盖？需要看实现。如果它检查 if "pos" not in df: df["pos"]=...，则第二次不会重算，但值相同，OK。如果先 merge 或 join 导致重复列后缀，可能不是幂等。用户第5点实测坑：_backtest_series 内部自己会再做一次 _add_calendar_aligned_forward；若传已经对齐过的 df，pandas 会给重复列加后缀，KeyError entry_open。这说明如果传入的 df 已经包含 entry_open 或 pos 等列，再次调用 _add_calendar_aligned_forward 可能导致重复列后缀。关键：复用同一个 df 后，前一次 _backtest_series 可能已经在原始 df 上写了 pos，或写了 entry_open? 如果 _add_calendar_aligned_forward 在传入 df 上 merge 了新列 entry_open, exit_close, pos 等，那么第二次调用时 df 已经有 entry_open，内部再 merge 同名列，pandas 会加 _x/_y 后缀，随后 df["entry_open"] KeyError。用户第5点已证实：传已经对齐过的 df 会导致重复列后缀 => KeyError 'entry_open'。这就是跨因子污染！如果 _backtest_series 会把对齐结果写回传入的 df（至少 pos），并且可能 entry_open 等列也在传入 df 上，那么复用同一 df 会导致第二个因子失败，不是幂等。需要判断：第5点说 "若我传一个已经对齐过的 df ⇒ pandas 会给重复列加后缀 ⇒ KeyError: 'entry_open'"。这说明如果 df 已经包含 entry_open 等对齐列，再次调用 _backtest_series 会失败。而 _backtest_series 内部自己会再做一次 _add_calendar_aligned_forward。如果 _backtest_series 在传入 df 上调用 _add_calendar_aligned_forward 并 merge entry_open 回传入 df，那么第一次后 df 已对齐。复用同一 df 第二次调用就会触发这个坑。所以用户推荐不成立，除非每因子在传给 _backtest_series 前 copy 或传未对齐的副本。但若 copy 整个面板每因子，内存/时间爆炸。或者只 copy 需要的列？需要给结论。

但注意片段：:1315 df["f"] = fv.values; :1317 df = df[df["date"] >= since].copy()。如果 _add_calendar_aligned_forward 在 :1317 之后对副本调用，则原始 df 只被加了 f 列，pos 没加到原始。但用户明确说传入 df 会被写入 f 与 pos 两列。可能 _add_calendar_aligned_forward 在 :1317 之前对传入 df 调用。或者 _backtest_series 返回的 df 又传回？需要根据用户描述：`_backtest_series` 对传入 df 的改动：:1315 df["f"]=...; :1317 df=df[df["date"]>=since].copy(); :1321 ...; :1322 ...。它内部还会调 `_add_calendar_aligned_forward(df, h, entry_lag)`，那里有 :758 df["pos"]=...。⚠ ⇒ 传入的 df 会被写入 f 与 pos 两列（⚠ 而它又被传回来了，见下）。可能他们看到了实际行为，pos 写到了传入 df。所以复用会污染。

但第3点用户认为 pos 相同、f 重设，幂等。但第5点已经证伪：如果 df 已经有 entry_open 等对齐列，再调用 _backtest_series 会 KeyError。而 _add_calendar_aligned_forward 可能不仅写 pos，还 merge entry_open。即使它只写 pos，如果 pos 列已存在，map 赋值相同没问题。但第5点说的是“已经对齐过”意味着 entry_open 等列存在。第一次 _backtest_series 后，传入的 df 是否已经包含 entry_open？如果 _add_calendar_aligned_forward 在传入 df 上 merge entry_open，那么是。用户说“传入的 df 会被写入 f 与 pos 两列”，没有提 entry_open。但第5点说“传一个已经对齐过的 df”会 KeyError: entry_open，意味着对齐过就是有 entry_open。可能 _backtest_series 内部在 :1317 copy 前调用了 _add_calendar_aligned_forward，把 entry_open 合并到传入 df。所以第一次后传入 df 有 entry_open。那么复用同一 df 第二个因子会 KeyError。因此用户推荐有缺陷。

需要逐条：

(1) 不成立/有风险。循环外复用一个 FactorBacktester 只能复用 _data() 缓存，但如果 _backtest_factor 内把 bt._data() 返回的同一个 df 直接传给 _backtest_series，而 _backtest_series 会写回/对齐，第二次因子就会遇到已对齐 df，触发重复列/KeyError。第3点“幂等”错：f 幂等不代表 df schema 幂等；pos 也许幂等，但 entry_open/fwd_* 等新增列、列顺序、索引、dtype/缓存、列名后缀、view/copy 语义不是。尤其 :1315 写在 copy 前，:1317 copy 后返回/内部对齐可能污染原 df。结论：复用 bt 实例可以，但不能复用同一个 _data() 返回的 df 原对象；必须每因子传入未污染副本或让 _backtest_series 不写回。若不改 _backtest_series，循环外复用实例仍会在第二个因子炸/污染。

(2) 更小改法：缓存 _data() 返回值，不碰 FactorBacktester？可以做一个局部变量 panel = bt._data() 或 market = _load_market()? 但 _backtest_factor 内部新建 bt 和 bt._data()。最小改：在 run 中先一次性构造 bt = FactorBacktester(horizon=h)，然后修改 _backtest_factor 接受可选 bt 或 df 参数，内部不新建。但关键仍需确保每次 _backtest_series 收到的是干净/未对齐的 df。如果 _backtest_series 会污染传入 df，则必须传 df.copy(deep=False?) 或只读？但 copy 大面板开销大。更好的最小安全改：让 _backtest_factor 内部从 bt._data() 取 df 后，先 copy 仅所需列/行？但 compute_factor 需要全表？需要分析。或者缓存 _load_market()？但 _data() 是重活。可传一个“factory”/缓存装载结果，然后每因子在 _backtest_factor 内 copy 一份 df 再传给 _backtest_series？但 copy 1119万×58 每因子会内存和时间？也许 copy 是浅拷贝？不行。更小改动：把 _data() 结果作为参数传入 _backtest_factor，并在 _backtest_factor 内每因子 `df = bt._data()["df"].copy()`? 44 次 copy 大表，时间/内存可能不可接受。但如果不 copy，污染。可以只复制需要的列和过滤后的行？但 compute_factor 需要 df。也许 _backtest_series 只需要 df 的某些列，且 :1317 会过滤 since。可以在进入 _backtest_series 前先过滤到 since 并 copy 一个子集，避免污染全表。但改 _backtest_factor 语义？需要给优先级。结论：改动面最小且安全的是“缓存装载结果 + 每因子传给 _backtest_series 前只读副本/视图”，但若 _backtest_series 写原对象，copy 不可避免。模块级 lru_cache 对 _data() 更小？但会跨调用残留，且返回可变对象，危险。局部复用实例并每因子 `df = bt._data()["df"].copy()` 安全但可能更慢/内存。或者改 _backtest_series 只在副本上写，不污染传入 df：把 :1315 前先 `df = df.copy()` 或确保后面 copy 覆盖所有写。这是根本修复。用户问哪种改动面最小且不动现有语义？答案：在 _backtest_factor 里缓存 `_load_market()` 和/或 `_data()` 的结果，并保留每次调用 _backtest_series 前的复制语义；不改 FactorBacktester。但“只缓存 _data() 的返回值”如果返回同一 df 且被污染，则不安全。所以不建议只缓存 _data() 返回值。最小且安全：在 run 中复用 bt，同时在 _backtest_factor 内对 `bt._data()["df"]` 做一次浅/深拷贝？但大表 copy 成本。或许可以在 _backtest_factor 内把 `df = bt._data()["df"].copy()` 放在 compute_factor 前？44 次 copy 1119万×58 很大。需要权衡。

(3) 内存：复用一个实例会让面板整个循环期间活着，总驻留时间增加，但峰值不一定更糟。当前症状“9分钟涨到5GB且仍在涨”说明冷启动每个因子新建实例，但旧实例是否被回收？如果每个因子新建 bt，bt 出作用域后 df 应可回收，但 Python 内存分配器/缓存/引用可能不释放 RSS。同时每个因子会 _load_market() 又一份 market？第(2) _backtest_factor 里 `df = bt._data()["df"]` 然后 `market = _load_market()`。注意 bt._data() 返回 df，_load_market() 可能又加载 market？如果 _load_market() 缓存？不确定。用户说峰值 ~9.76GB 单次分配 4.88GiB。复用一个实例：面板 0.56GB 常驻；但之前每个因子新建时，旧面板可能因引用被清除，但 RSS 不降。更糟吗？峰值：复用实例不会让同时多个面板共存，因为循环串行且旧实例被新实例覆盖，但 Python 可能延迟释放。复用实例反而减少重复加载和内存碎片，峰值通常更低或不变。风险是总驻留时间：面板 0.56GB 整个循环活着，且如果 _backtest_series 往上面加列，会持续膨胀（f、pos、fwd_close、fwd_ret、entry_open等），因为原 df 不被释放且被污染。那才是内存越来越大的原因。判断依据：峰值决定 OOM/单次分配失败；总驻留决定 RSS 水位和后续碎片。这里“仍在涨”更像总驻留/污染性写回导致 DataFrame 列持续增加，不是单次峰值。结论：复用实例本身不使峰值更糟；但如果不阻止 _backtest_series 写回/每因子往同一 df 加列，会让驻留和列数更糟。

(4) 319.6 秒载入 1119万×58 量级：慢但不算完全离谱，取决于存储（SQL/CSV/parquet）和引擎。11M×58≈650M cells，如果 float64 约 5.2GB？但实测 RSS 0.56GB 说明可能 dtype 窄/压缩/稀疏？或者 58 列很多 object? 0.56GB 很小，可能 int/float32。319秒约 35k行/s×58? 慢。不改语义手段优先级：
1. 改用 Parquet/Feather/Arrow 列式存储，只读需要的列，避免 SQL/CSV 全表解析。
2. 下推过滤：只读 `available_since` 之后的日期、需要的 symbol/date/entry_open/exit_close 等列；不要载全历史全 58 列。
3. dtype 收窄：date 用 int32/date32，symbol 用 category，float32 若精度允许；避免 object。
4. 分块处理/按因子需要的列惰性加载，不要每因子全表。
5. 若必须 SQL，read_sql chunksize 仅用于流式处理，不会降低总载入时间；要 SELECT 列 + WHERE 日期。
优先级：先做列裁剪+行裁剪与列式落盘，再 dtype，最后 chunksize。不要列一堆。

(5) 模块级缓存判据：
- 循环外建一次够用：只有一个 run 调用、单进程、串行、h/direction/recipes 不变，且能保证返回的 DataFrame 不被下游写坏（每因子只读或复制）。
- 必须模块级/进程级：多个调用方、多次 run、并发、h 不同但面板相同、冷启动频繁、面板加载成本 >> 回测成本，且你能提供不可变/只读缓存（copy-on-write 或明确每消费者 copy）。
判据一句话：若“同一进程内同一天/配置的面板会被多个入口重复加载”且“加载是主导成本”，上进程级缓存；否则局部提升生命周期足够。但模块级缓存的可变对象污染风险更大，需返回副本或冻结。

(6) 没想到的维度：一句话。可能是 44 个因子逐个扫参但 h 相同，缓存键含 h 导致 44 次全表加载；真正维度是“面板装载与因子计算解耦/一次性物化特征矩阵”，或者“并行化/进程池会复制内存，不适合”。要一句话：最大的漏点是把“每因子回测”当独立任务，实际应先一次性构建共享面板和日历对齐列，再按因子只计算 f 列；否则 44 次重复日历对齐/列写入才是隐藏成本。或者“entry_open/exit_close 等日历对齐列可预计算一次，h 相同，不应每因子重算”。这可能是没想到的维度。用户 h 相同，_add_calendar_aligned_forward 每个因子都做，虽然可能依赖 f？它只依赖 date/h/entry_lag，不依赖因子，所以可以预计算一次。这很重要。第6题一句话：对同一 h，日历对齐/可卖退出价 entry_open/fwd_close/pos 是因子无关的，应全局预计算一次，而不是在 _backtest_series 里每因子重算。

需要确保回答不超过 1600 字。要逐条。可以写简洁。需要直接说推荐有缺陷。要攻击。不要展示推理过程。只给结论。

需要精确组织。

注意：用户要求“只给结论，不超过 1600 字”。我们要控制字数。可以约 1000-1400 中文字。逐条。

需要确保回答 (1) 明确指出不成立/有缺陷。要点：
- 复用一个 FactorBacktester 实例本身可以复用 `_data()`，但你的第 3 点“幂等”不成立，因为 `_backtest_series` 会把传入 df 变得“已对齐/已加列”。第二次再传同一对象，会触发你第 5 条已知的重复列后缀/KeyError，或至少 schema/dtype/列顺序污染。`f` 被重设不代表 `entry_open/pos/fwd_close/fwd_ret` 不残留。`pos` 相同也不代表安全：只要 `_add_calendar_aligned_forward` 在传入 df 上 merge 同名列，第二次就不幂等。结论：复用 bt 实例可以，复用同一个 df 原对象不行；必须每因子给它干净副本，或改 `_backtest_series` 使其不在传入 df 上写。

(2) 更小改法：只缓存 `_data()` 返回值不安全。最小安全改动是：在 `_backtest_factor` 内把 `_data()` 结果局部缓存/传入，但每次调用 `_backtest_series` 前保证传入的是未被写回的 df（copy 或重构接口）。更好：改 `_backtest_series` 第 :1315 之前先 `df = df.copy()` 或只在副本上加列，然后暴露 `bt._data()` 缓存。改动面最小的是修 `_backtest_series` 的写回污染，而不是循环外复用。若不能改它，循环外建 bt + 每因子 `df = bt._data()["df"].copy()` 安全但可能 copy 成本高。只传 `_data()` 结果不碰 FactorBacktester 不解决污染。

(3) 内存：复用实例不会让峰值更糟；会延长面板驻留。当前“仍在涨”更像每因子把列写回同一/旧 df 或 Python RSS 不还。峰值风险是单次 4.88GiB 分配；总驻留风险是 0.56GB 面板 + 累积列/碎片。复用一个实例若阻止写回，通常更好；若允许写回，则更糟（列膨胀、旧列残留）。判断依据：OOM 看峰值，RSS 持续涨看总驻留/泄漏。

(4) 319.6s 不正常/有优化空间。优先级：
1 列裁剪+行裁剪，只读 available_since 后、回测需要列。
2 列式格式 Parquet/Feather/Arrow，禁 CSV/SQL 全表解析。
3 dtype 收窄：symbol category、date int32、float32。
4 一次性物化日历对齐列（h 相同因子无关）。
5 chunksize 最后，只帮助流式，不降总时间。
不要每因子 `_load_qfq` 全表。

(5) 模块级缓存判据：若同进程/多入口/多次 run 会重复加载同一面板，且加载成本 >> 回测成本，且能返回只读/每消费者副本，才上模块级/进程级缓存。否则循环外建一次够。判据一句话：缓存对象是否可变且下游会写？会写就别模块级，或返回 copy；不会写且跨调用复用才上。

(6) 没想到的维度：同一 h 下，日历对齐/entry_open/fwd_close/pos 与因子无关，应预计算一次；44 因子重复算这些才是隐藏成本。

需要再检查是否有遗漏：用户问 (1) 特别是第3点幂等：有没有没想到的跨因子污染状态？回答要具体：`df` 上残留列、重复列后缀、索引、`_cache` 中其他键、`FactorBacktester` 实例其他状态如 `horizon` 相同但 `_cache` 里可能有 `df` 被写回；如果 `_backtest_factor` 里 `market = _load_market()` 每个因子又加载，复用 bt 不影响 market；`bt._data()["df"]` 返回同一对象，被 `_backtest_series` 写入，下一次 `compute_factor` 可能在已有 `f` 列上计算？有可能 `compute_factor` 依赖列名，如果已有 `f` 列，会不会冲突？虽然 `df["f"]=fv.values` 会覆盖，但 `compute_factor` 可能在计算时看到额外列，影响？不确定。但重点已够。

需要确保“只给结论”不展示推理。可以用“结论：”开头。

字数控制。最终中文。可以 6 条，每条简短。大约 1200 字。不要代码块太多。可以引用行号。

需要强调“你的推荐成立吗？” 答案：部分成立但不安全。循环外复用 bt 实例成立；直接复用 `df` 原对象不成立。更准确：如果只是循环外建一个 `FactorBacktester`，但 `_backtest_factor` 内部仍然 `df = bt._data()["df"]` 然后传给 `_backtest_series`，则会污染。因此推荐有缺陷。

(2) 更小改法：只缓存 `_data()` 返回值：不安全，除非 `_backtest_series` 不写回。把 `bt._data()` 结果作为参数传进 `_backtest_factor`：也不安全，除非每因子副本。最小安全：修 `_backtest_series` 写回，或每因子传干净副本。若必须不改 `_backtest_series`，循环外建 bt + 每因子在 `_backtest_series` 前 `df = bt._data()["df"].copy()` 是安全但可能性能差；但可只 copy 过滤后子集。需要给一个明确推荐：优先改 `_backtest_series`：在 :1315 前 `df = df.copy()` 或禁止写回；然后循环外复用 bt。改动面最小且语义安全。这个可能比只缓存 `_data()` 更好。但用户问“只缓存 `_data()` 的返回值（不碰 FactorBacktester）或者把 `bt._data()` 的结果作为参数传进 `_backtest_factor`。哪种改动面最小且不动现有语义？” 结论：只缓存 `_data()` 返回值最小但语义不安全；把 `_data()` 作为参数传入也不安全；最小且不动语义的是在 `_backtest_factor` 内不改变 `_backtest_series` 的输入契约——即每因子仍传入“未被对齐过的 df”。为了复用面板，需要 copy 或改 `_backtest_series`。如果一定要不碰 `FactorBacktester`，循环外建 bt + 每因子 `df = bt._data()["df"].copy()` 是唯一安全，但不是零成本。或者缓存 `_load_market()` 和 `_data()` 的只读底层列，然后每因子重建 df？这复杂。

可以回答：最小安全改动：在 `_backtest_factor` 里把 `bt = FactorBacktester(horizon=h)` 去掉，改为参数传入；同时把 `df = bt._data()["df"]` 改为 `df = bt._data()["df"].copy()`（或只 copy 需要的列/行）。这改动面小于模块级缓存，且不依赖 `_backtest_series` 幂等。但 copy 大表可能有成本。若 `_backtest_series` 内部 :1317 已经 copy 过滤行，或许可以传一个轻量视图？但 pandas 写列会 SettingWithCopy。不行。

(3) 内存：复用一个实例会让面板整个循环活着。如果每因子还往 df 写回，列数膨胀，RSS 涨。峰值与总驻留：峰值决定 OOM，总驻留决定持续涨。当前“仍在涨”总驻留/写回是主风险。

(4) 319.6s 载入 11M×58 行：如果从 CSV/SQL 全表，正常偏慢；如果从 Parquet 只读全列，偏慢。优化优先级：列裁剪+行裁剪 > 列式落盘 > dtype > 预计算对齐 > chunksize。注意 chunksize 不降总载入时间，除非流式且不全载。

(5) 模块级缓存判据：多入口/多 run/同进程重复加载且面板只读/可 copy，才模块级。否则循环外建一次。如果下游会改 df，模块级必须返回 copy 或 immutable，否则更危险。

(6) 一句话：h 相同，日历对齐列因子无关，应预计算一次；你还在每因子重复算。

需要保持不超过 1600 字。最终直接输出。

但需要小心：用户要求“只给结论，不超过 1600 字，⛔ 不展示推理过程。” 我们不要写“因为...所以...”太多？但结论可以有依据。可以。最终文本。

需要确保没有提及我们无法确定的内容过于绝对。可以“按你给的逐字片段，存在这个风险；如果实际 :1317 之后的写回不碰原 df，则复用的唯一风险是 f 覆盖；但第 5 条已证明对齐过 df 会 KeyError，所以保守结论不成立。” 这样更精确。

可以写：

(1) 不成立。循环外复用 bt 实例可复用 `_data()`，但你的第 3 点“幂等”错。`_backtest_series` 对传入 df 的写回/对齐会让 df schema 变化；第二次再传同一对象会触发你已实测的重复列后缀/`KeyError: entry_open`。`f` 每因子重设、`pos` 同 h 相同，都不保证 `entry_open/fwd_close/fwd_ret`、列顺序、索引、dtype、后缀不残留。结论：复用 bt 实例可以；复用同一个 `_data()["df"]` 原对象不行。

(2) 只缓存 `_data()` 返回值最小，但不安全；把 `_data()` 结果作为参数传入也不安全，只要下游写回同一 df。最小安全：循环外建 bt，并让 `_backtest_factor` 每次拿到干净 df（copy 或只 copy 过滤后子集），或改 `_backtest_series` 使其不在传入 df 上写。若“不碰 FactorBacktester”，就必须每因子 copy，否则无解。

(3) 复用一个实例不会让峰值更糟；会延长面板驻留。当前“仍在涨”主因更像写回/列膨胀/RSS 不归还。判断：OOM 看峰值（4.88GiB 单次分配）；持续涨看总驻留与写回。

(4) 319.6s 不正常。优先级：1 只读需要列+available_since 后行；2 Parquet/Feather 列式；3 dtype 收窄；4 h 相同则预计算 entry_open/fwd_close/pos；5 chunksize 最后，且它不降总载入时间。

(5) 判据：同进程多入口/多 run 会重复加载同一面板，且加载成本>>回测，且缓存只读/可返回 copy，才上模块级/进程级。否则循环外建一次够。下游会写 df 时，模块级缓存必须返回副本，否则别上。

(6) 漏点：h 相同，日历对齐/可卖退出价/pos 与因子无关，应全局预计算一次；44 因子重复算这些是隐藏成本。

这样大约 500 字。很好。但需要再详细一点？用户要资深。可以加一些具体行号。但字数限制 1600，可 800-1000。可以。

需要确保“只给结论”。最终输出。
