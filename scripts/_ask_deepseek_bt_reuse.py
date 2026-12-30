# -*- coding: utf-8 -*-
"""问 DeepSeek：**回测器/数据面板该不该在 44 因子的循环里复用**（⚠ 按用户新规**给全**）。

⭐ 用户 2026-09-28 新规（永久）逐字：「以后都要包完整详细内容（切勿断章取义）问 deep seek，
最后结合你的深度思考得出最优并执行（我授权）」⇒ ⚠ 本文件**不做抽象化**：真实代码逐字、
真实数字、真实因果链、我的完整推荐与反面 —— 全部给全。⛔ 唯一不给的 = 凭据值。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**Python 性能 / 科学计算工程师**。请**只给结论，不超过 1600 字**，⛔ 不展示推理过程。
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
"""


def main() -> int:
    env = dict(re.findall(r"^\s*([A-Z_]+)\s*=\s*(.*)\s*$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 16000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-bt-reuse-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**回测器/数据面板该不该在 44 因子的循环里复用**\n\n"
        "> ⭐ 用户 2026-09-28 新规（永久）逐字：「**以后都要包完整详细内容（切勿断章取义）"
        "问 deep seek，最后结合你的深度思考得出最优并执行（我授权）**」\n"
        "> ⇒ ⚠ **本份提问【不做抽象化】**：真实代码逐字（含 file:line）、真实数字、"
        "真实因果链、我的完整推荐与反面 —— 全部给全。\n"
        "> ⛔ **唯一不给的 = 凭据值** ✓\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-3000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
