# DeepSeek 咨询（2026-10-07）：A97 残余行落地形状（第 4 步）

- 时间：2026-10-07 20:44:19
- 模型：deepseek-chat
- 顾问回复 finish_reason=stop，4535 字符

---

# Q1 裁决

**判 (a)：`MISSING ⇔ 五值里出现 None`。** 签名不动，因为 F3 的 0 消费者意味着加参数是给不存在的调用方改接口，纯属自嗨。

**F2 的落法（唯一）**：把 `try/except` 拆成"先判 None，再判可转"两段，**None 走 MISSING，不可转走 UNKNOWN**：

```python
def money_flow_caliber(main_net, super_large, large, medium, small):
    vals = (main_net, super_large, large, medium, small)
    if any(v is None for v in vals):
        return "MISSING"
    try:
        m, s, l, md, sm = (float(v) for v in vals)
    except (TypeError, ValueError):
        return "UNKNOWN"
    ...
```

判据（一行断言）：`money_flow_caliber(None,0,0,0,0) == "MISSING" and money_flow_caliber("abc",0,0,0,0) == "UNKNOWN"`。

**"无分母 ⇔ 五列全 NULL"这个等价必须显式承认是构造出来的**：在函数 docstring 里写死一句 `MISSING 表示"分母不可得"，由上游置 NULL 保证；不是世界里的语义`。不写这句，三个月后有人拿 `MISSING` 当"数据缺失"用，等价就变成事实。

# Q2 裁决

**对，Q1 与 Q2 是同一个问题。** 纯函数看不见分母（F1），所以任何带"有分母"修饰语的判据在函数里都不可实现——"有分母 且 三列0形状"是**调用方**的判据，不是纯函数的判据。

**`EXOTIC` 的正确判据（只按形状，不靠 None）**：

```python
# 在 None 已排除、float 已成功之后
if (m == int(m) and s == int(s) and l == int(l)
        and md == 0 and sm == 0 and m == s + l):
    return "LEGACY"
if any(v != int(v) for v in (m, s, l, md, sm)):
    return "DECIMAL"
return "EXOTIC"
```

判据：`money_flow_caliber(1.5, 0, 0, 0, 0) == "DECIMAL"`；`money_flow_caliber(1, 2, 3, 0, 0) == "EXOTIC"`（整数、非 LEGACY 形状）。

`EXOTIC` 的语义 = **"形状对不上任何已知口径"**，与分母无关。分母的事归 `MISSING`，两者正交。

# Q3 裁决

**你判"照做会出事"——对。你倾向的替代——不够。**

- 恒假：对（F7 结构性 miss）。
- 无处可放：对（F4）。
- 重演 08-27：对（F6）。

**不够的地方**：`merged["symbol"].notna()` 区分"没 join 上"和"join 上了但 NULL"——**这个区分在 left-join 后不成立**。left-join 后 `symbol` 来自左表，永远 notna；右表没 join 上的行，五列才是 NaN。正确判据是**右表主键**：

```python
joined = merged["date"].notna() & merged["symbol"].notna()  # 若右表带 date/symbol
# 更稳：merge 时加 indicator=True，用 _merge == "both" 判
```

**替代形状（修正版）**：

```python
# merge 时 indicator=True
merged = stock.merge(mf, on=["symbol","date"], how="left", indicator=True)
joined = merged["_merge"] == "both"

# 只对"没 join 上"的行填 0（结构性 miss，语义是"该股当日无资金流数据"）
for c in FLOW_COLS:
    merged.loc[~joined, c] = merged.loc[~joined, c].fillna(0.0)

# 对"join 上了但值是 NULL"的行：不填，保持 NaN
# 断言只压后者
assert not merged.loc[joined, FLOW_COLS].isna().any().any(), \
    "join 上的行出现 NULL：上游置 NULL 逻辑或 join 键有问题"
```

`_missing` 改 `isna() | (col == 0)`：**对**。F8 的 `(col == 0)` 单独用会把 NaN 标成"不缺"，必须 `isna()` 兜底。

# Q4 裁决

**判 `raise`。** 理由不是"assert 会消失"（F12 说本仓 0 处用 `-O`，这条证据在本仓是死的），而是**F4 已经证明这个断言无处可放**——一个放不下的断言，讨论 assert/raise 是空转。放得下的地方（`trainer.py` 出口、`predictor.py` 入口）是**生产路径**，生产路径的契约用 `raise ValueError`，与 F12 的 76 处惯例一致。

**什么输入会红**：

```python
if joined.any():
    bad = merged.loc[joined, FLOW_COLS].isna().any()
    if bad.any():
        raise ValueError(f"joined 行出现 NULL: {bad[bad].index.tolist()}")
```

触发输入：任何 `_merge == "both"` 且五列任一为 NULL 的行。构造：手工把某行 `main_net` 置 NULL 但保留 join 键，跑 `trainer.py:406` 前。

# Q5 裁决

**判 (iii)：改 F5 + F10，且把 F9 的不可达写成到期判据。**

- 只改 F5 = 半个修复（F10 的 `np.nan_to_num(X, 0)` 在模型口把 NaN 变 0，改了个寂寞）。
- 不动 = 错。F9 说今天不可达，但 `DAILY_MODEL_ENABLED` 是**一个布尔常量**，改回 `True` 是一行 diff。本仓准则"仍可达才是保留守卫的理由"——这里守卫的对象是**未来可达**的代码路径，不是死代码。
- 到期判据（写进代码注释 + 一条测试）：

```python
# 到期判据：当 DAILY_MODEL_ENABLED 改为 True 时，
# 本测试必须已存在且通过，否则 CI 红。
def test_daily_model_enabled_requires_nan_contract():
    from src.ml.predictor import DAILY_MODEL_ENABLED
    if DAILY_MODEL_ENABLED:
        assert _nan_contract_holds(), "日线模型启用前必须先修 F5+F10 的 NaN 通路"
```

F10 的改法：`np.nan_to_num(X, 0)` 换成 `np.nan_to_num(X, nan=0.0)` 不够——**0 是合法值**，NaN 和 0 在资金流语义里不同（0% 净流入 vs 无数据）。正确做法是**在 `nan_to_num` 之前插 `MissingIndicator`**（E4），把 NaN 位置显式编码成特征列，再 `nan_to_num`。否则 F10 只是把"静默 0"从一处搬到另一处。

# Q6 裁决

**枚举判据（能跑，不是名单）**：用 SQLite 的 `sqlite_master` + `PRAGMA table_info` 反查所有引用这五列的对象，再对每个对象跑一次"NULL 敏感性"探针。

```sql
-- 步骤 1：找出所有引用 money_flow_daily 五列的对象
SELECT type, name, sql
FROM sqlite_master
WHERE sql LIKE '%main_net%' OR sql LIKE '%super_large%'
   OR sql LIKE '%large%' OR sql LIKE '%medium%' OR sql LIKE '%small%';
```

```python
# 步骤 2：对每个命中对象，构造 NULL 探针
# 取该对象 SQL，把 money_flow_daily 换成一份"五列全 NULL"的临时表，
# 跑一次，记录 (a) 是否报错 (b) 输出行数 (c) 聚合列的值
# 判据：输出行数变化 > 0 或聚合值变化 > 0 ⇒ 该对象对 NULL 敏感，进爆炸半径
```

**Python 侧**（E2 的归约跳过 NaN 意味着 `SUM/AVG/COUNT` 行为变）：

```bash
grep -rn --include="*.py" -E "(main_net|super_large|large|medium|small)" src/ \
  | grep -E "(sum|mean|avg|count|groupby|agg|describe|dropna|fillna|isna|notna)"
```

**判据**：上面两条命令的输出**并集**就是爆炸半径，不是"我猜的名单"。任何不在并集里的读者，要么不读这五列，要么读法对 NULL 不敏感（如 `SELECT *` 后原样透传）。

**额外一条**：`ORDER BY` 在 SQLite 里 NULL 排最前（默认 ASC），F7 的 0.74% 行排序位置会变。判据：`SELECT main_net FROM money_flow_daily ORDER BY main_net LIMIT 5` 改动前后对比，若首行从数值变成 NULL，排序敏感读者进半径。
