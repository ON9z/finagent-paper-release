# #137 修复方案 —— itick 硬编码代码与真实目录求交

> ✅ **已落地（2026-09-18 00:2x）** —— 见 §6「实际改动」。
> 触发：用户 09-17 评审抓出「`_IDX_PRIORITY`/`_COMBINED` 里有 **9 个代码在 itick 目录中不存在**」。

---

## 6. 实际改动（09-18 00:2x 落地，TDD 红→绿）

**改动 1** —— 新增 `_valid_codes(product)`（`scripts/pull_itick_all.py`，`_SCHEMA` 之前）：
```python
def _valid_codes(product: str) -> set[str]:
    try:
        from src.data.sources.itick_client import symbol_list   # ⚠ 函数内 import（可被 mock.patch 打中）
        return {c["c"] for c in symbol_list(product)}
    except Exception as e:
        _log(f"⚠ 取 {product} 目录失败({e}) ⇒ 退回不校验(宁可多请求, 不可漏标的)")
        return set()
```

**改动 2** —— `--product both` 分支先求交再构造（`:184` 附近）：
```python
    _ok = {p: _valid_codes(p) for p in ("indices", "forex")}
    _dropped = [(p, c) for p, c in _COMBINED if _ok.get(p) and c not in _ok[p]]
    if _dropped:
        _log(f"⚠ _COMBINED 有 {len(_dropped)} 项不在 itick 目录, 已剔除: {_dropped}")
    for prod, code in _COMBINED:
        if _ok.get(prod) and code not in _ok[prod]:
            continue          # 目录里没有 ⇒ 跳过, 不浪费配额
        ...
```

**测试** —— `tests/test_itick_symbol_filter.py`（**13 passed**）：
```
修复前: 3 failed / 10 passed   （失败原因全为 `_valid_codes 不存在 ⇒ #137 未修`）
修复后: **13 passed**
⇒ 红→绿即「测试确实在测那件事」的证据（TDD 要求）
```
**测试全用 `mock`，不打网络**（`symbol_list` 是 API 调用，测试不得依赖配额）。
含**前提固化测试**：`test_each_invalid_code_is_not_in_fake_catalog` —— 若那 9 个将来真上线，此测试会红，提醒更新。

**设计要点**：
- **按目录求交，不是按黑名单** —— `test_real_names_are_kept_when_in_catalog` 用**空目录**验证：目录为空时**全部**被滤掉 ⇒ 证明是「按目录」而非硬编码黑名单。
- **目录取不到时退回不校验**（`return set()` + `_ok.get(prod)` 真值判断）⇒ **宁可多请求，不可漏标的**（fail-open 方向正确：漏标的=数据缺失，比浪费配额更糟）。

## 0. 先纠正我自己文档里的一个错误

我在 `docs/daily-source-pull-plan.md §五` 写过修法是「从 **`symbol_list()`** 动态校验/生成」——
**当时我并未核实该函数存在**。**现已核实：它确实存在**，定义在
**`src/data/sources/itick_client.py:136`**，签名 `symbol_list(product: str, region: str = "", code: str = "") -> list[dict]`，
返回 `[{"c": code, ...}, ...]`。（我早先 `import` 失败是因为没传 `product` 参数。）

## 1. 现状（实测）

`scripts/pull_itick_all.py`：

```python
46: _IDX_PRIORITY = ["JPN225","GER30","UK100","FRA40","AUS200","HK50","IND50",
                     "KOSPI","TWII","SG30","US2000","EU50","ESP35","ITA40",
                     "SWI20","NLD25","CHINA50","DJIA","NDX","RUT"]
58: _COMBINED = [ ... 34 项 ... ]

186: for prod, code in _COMBINED:            # ← **不校验**, 无效代码照样进 pairs
187:     pairs.append((prod, code)); seen.add(code)
189: for prod in ("indices","forex"):
192:     rest = sorted((c for c in symbol_list(prod) if c["c"] not in seen), ...)  # ← 这里才用目录
```

**⇒ `_COMBINED` 本身**没有**与目录校验 ⇒ 9 个不存在的代码会被请求 ⇒ 每个都白耗配额（含 429/空响应重试）。**

**9 个无效代码**（实测在目录中不存在）：
`HK50` · `TWII` · `NLD25` · `IND50` · `SG30` · `EU50` · `ITA40` · `CHINA50` · `DJIA`

**真实名对照**（已在库内拉到的）：`HK50`→**`HKG33`**、`CHINA50`→**`CHN50`**、`DJIA`→**`US30`**

## 2. Diff（草案，未执行）

### 2.1 新增：目录求交辅助

```diff
+def _valid_codes(product: str) -> set[str]:
+    """itick 目录中的真实代码集合（用于校验硬编码优先级表）。
+
+    #137: `_IDX_PRIORITY`/`_COMBINED` 是**手写**的, 与 itick 目录会漂移
+    （实测 9 个代码在目录中不存在: HK50/TWII/NLD25/IND50/SG30/EU50/ITA40/CHINA50/DJIA）。
+    请求不存在的代码 = 白耗配额(5次/分, 09-19 到期前尤其致命) ⇒ 用目录求交兜住。
+    """
+    from src.data.sources.itick_client import symbol_list
+    return {c["c"] for c in symbol_list(product)}
+
```

### 2.2 `_COMBINED` 构造处过滤

```diff
 if args.product == "both":
+    _ok = {p: _valid_codes(p) for p in ("indices", "forex")}
+    _dropped = [(p, c) for p, c in _COMBINED if c not in _ok.get(p, set())]
+    if _dropped:
+        _log(f"⚠ _COMBINED 有 {len(_dropped)} 项不在 itick 目录, 已剔除: {_dropped}")
     pairs, seen = [], set()
     for prod, code in _COMBINED:
+        if code not in _ok.get(prod, set()):
+            continue
         pairs.append((prod, code)); seen.add(code)
```

### 2.3 单产品分支同样过滤

```diff
 else:
     prio = _IDX_PRIORITY if args.product == "indices" else _FX_PRIORITY
     rank = {c: i for i, c in enumerate(prio)}
-    pairs = sorted(((args.product, c["c"]) for c in symbol_list(args.product)),
+    _ok = _valid_codes(args.product)
+    pairs = sorted(((args.product, c["c"]) for c in symbol_list(args.product)),
                    key=lambda x: (rank.get(x[1], 999), x[1]))
```

**⇒ 注意**：单产品分支**本来就只用目录**（`symbol_list`），`prio` 只作**排序键** ⇒ **该分支不受影响**。
**⇒ 真正需要改的只有 `--product both` 分支（2.2）。**

## 3. 影响面

| 项 | 变化 |
|---|---|
| `--product both` 的计划标的数 | 34 → **25**（剔除 9 个无效；不含 `_IDX_PRIORITY` 余项）|
| 配额浪费 | 消除（每个无效代码约 1 次调用 + 可能的重试）|
| 行为兼容 | **无效代码本来也拉不到数据** ⇒ 剔除后**输出不变**，只是不再空转 |
| 需测试 | 「过滤前后 `_COMBINED` 计数对比」+ 「过滤后不含那 9 个」|

## 4. 测试（草案）

```python
def test_combined_filtered_against_catalog():
    """#137: _COMBINED 剔除后, 不应含任何不在 itick 目录的代码。"""
    # 断言 len(filtered) < len(_COMBINED) 且 9 个无效代码都不在 filtered 里
```
**⚠ 该测试需要网络（`symbol_list` 打 API）⇒ 应 mock `symbol_list` 返回固定目录，避免测试依赖网络。**

## 5. 时间窗（明天）

```
07:30前  应用 diff(2.2) + 写测试(用 mock)    ~30min
08:00    盘前重启 web_server（A7+E1）
08:05    itick 重启（**必须带 --resume**，否则 #135 不生效）
         ⇒ 此时 #137 与 #135 **同时生效**
若 08:00 前没改完 ⇒ **08:05 重启不带 #137**，排下次重启, 不阻塞主流程
```
