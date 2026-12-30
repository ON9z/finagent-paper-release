# 证据 · `analyze screen` 的 PE/PB 打分方向反了（2026-09-19 修）

**一句话**：`_compute_composite_score` 里 pe / pb 两处写成 `ascending=True`，
而 pandas 的 `rank(pct=True, ascending=True)` 把 **1.0 给最大值** ⇒ **给最贵的股票加分**。
后果：`value` 预设及所有预设的排序**系统性地偏好最贵的股票**。

---

## 1. 判据：三处**互相独立**的文档都写了意图，代码实现的是反面

| # | 位置 | 原文 | 说明 |
|---|---|---|---|
| ① | `src/analysis/screening.py:152`（改前） | `# Value factors (lower is better → invert)` | 明写 lower is better |
| ② | `src/data/storage/repositories.py:159-162`（改前） | `pe_ttm=0 … rank(ascending=True) 最低 ⇒ 被当成「最便宜的盈利公司」排到第一` | 作者把「低 PE 排第一」当作**期望行为**描述 |
| ③ | `tests/test_screen_data_source.py:71` | `assert ... "PE 与 momentum 预设无关，不该因此被排到最后"` | 测试的**前提**就是 PE 不该左右排序 |

**pandas 语义实测**（命令 + 输出，不引用文档）:

```
$ python -X utf8 -c "
import pandas as pd
s=pd.Series([1.0,5.0,10.0,20.0])
print(list(s.rank(pct=True, ascending=True).round(3)))
print(list(s.rank(pct=True, ascending=False).round(3)))"
[0.25, 0.5, 0.75, 1.0]     <- ascending=True  把 1.0 给**最大值**（给贵的加分）
[1.0, 0.75, 0.5, 0.25]     <- ascending=False 把 1.0 给**最小值**（便宜的好）★要的
```

⇒ ①②③ 想要的是 `ascending=False`，代码写的是 `True`。**三者一致 ⇒ 是实现 bug，不是方向选择。**

## 2. 影响实测（真实数据 · 2026-09-18 · 全市场 6,879 行）

`value` 预设**通过过滤** 536 只（`min_pe=1 / max_pe=20 / max_pb=3 / min_market_cap=50`）。

| | 修复前（贵的好） | 修复后（便宜的好） |
|---|---|---|
| top20 平均 PE | **18.28** | **8.32** |
| top20 平均 PB | — | **1.08** |
| 通过集整体平均 PE | 13.22 | 13.22 |
| **两版 top20 交集** | — | **0 / 20** |
| top5 | 亿纬锂能(19.2) 飞南资源(19.4) 长城科技(19.8) 东方财富(19.9) | 九安医疗(6.6) 山东路桥(4.1) 宝新能源(10.5) 广发证券(8.6) |

**修复前的 top 全部贴着 `max_pe=20` 的天花板** —— 一个叫「价值」的筛选器，
**与自己的名字、自己的闸门都矛盾**。

## 3. 修复

`src/analysis/screening.py`（只动 pe / pb 两处；`change_pct` / `turnover` / `amount`
三项的 `ascending=True` 与它们自己的注释「higher is better」一致，**不动**）：

```
-        pe_rank = _rank_neutral(df["pe_ttm"], ascending=True)
+        pe_rank = _rank_neutral(df["pe_ttm"], ascending=False)
-        pb_rank = _rank_neutral(df["pb"], ascending=True)
+        pb_rank = _rank_neutral(df["pb"], ascending=False)
```

同时**订正两处会误导后人的注释**：
- `screening.py`：把「lower is better → invert」扩写成 pandas 语义的显式对照
  （哪种 ascending 把 1.0 给谁），并写入实测数字，防止再被写反。
- `repositories.py`：原文「`rank(ascending=True)` 最低 ⇒ 排到第一」是**错误的心理模型**，
  已订正；**结论不变**（伪造 `pe_ttm=0` 就是错的），但理由按实测重写。

## 4. 回归守卫（**两条**，pe / pb 各自独立）

`tests/test_screen_data_source.py::test_value_preset_prefers_lower_{pe,pb}`

**为什么拆两条**：只测「两者一起变」的话，将来**单独**把其中一个写回去就发现不了。

**为什么不用 `is_monotonic_decreasing`**：`screen_stocks` 已按 `composite_score` 降序排过，
所以那条断言**恒为真**、是装饰性的（在**修复前的代码上同样通过**，已实测）。
改用**秩相关**（方向对了必然强负）。

### 守卫自证（`work-style-guard-must-fail-on-known-bad`）

把修复前的 `screening.py` 从 git 取出（`git show HEAD:src/analysis/screening.py`）
单独加载，喂**逐字相同**的数据与断言：

```
[修复前] PE: spearman(pe,composite)=+1.000 (期望 < -0.99) · 最便宜者得分最高=False (期望 True)
[修复前] PB: spearman(pb,composite)=+1.000 (期望 < -0.99) · 最便宜者得分最高=False (期望 True)

[修复后] PE: spearman(pe,composite)=-1.000 (期望 < -0.99) · 最便宜者得分最高=True (期望 True)
[修复后] PB: spearman(pb,composite)=-1.000 (期望 < -0.99) · 最便宜者得分最高=True (期望 True)

修复前挂掉断言 = 4  (须 > 0，否则守卫是假的)
修复后挂掉断言 = 0  (须 == 0)
=> 守卫自证: 通过
```

**`+1.000` → `-1.000`**：修复前是**完美反向**，这是最干脆的证据。

## 5. 验证

```
$ pytest -q
520 passed in 44.54s          （修复前 518；+2 = 新增的两条方向回归）
```

真实代码复测（不是脚本复刻的公式）：

```
★★ 真实 screen_stocks 的 composite_score top20 平均 PE = 8.32
    真实 top20 前 5: ['002432', '000498', '000690', '000776', '600595']
    真实 top20 平均 PB = 1.08
   （修复后应 ≈8.3；≈18.3 表示方向又被写反））
```

## 6. 影响面（无遗漏）

- **消费者只有 1 个**：`src/cli/analyze_commands.py:142` 的 `analyze screen` 命令。
  **不碰交易路径、不碰因子大赛管线**（→ grep 证据见下）。
- ⚠ **但 5 个预设的输出都会变**，因为 pe/pb 的 rank 进入**所有**预设的 composite
  （权重是全局常量，见 §7）。
- ⚠ **别把它当「alpha 修复」**：项目自身审计已判定 **value = 小市值马甲**
  （`finagent-industry-prosperity-dead`），`finagent-reverify-all-factors` 说全库只有
  size + analyst_upside 活。修完选出的（山东路桥 PB 0.43 / 鲁泰A 0.51 / 浦东金桥 0.75）
  正是**便宜的银行/钢铁/地产/纺织**，在 A 股是 size 的代理。

```
$ grep -rn "screen_stocks\|SCREENER_PRESETS\|_compute_composite_score\|_rank_neutral" src/ scripts/ tests/
src/cli/analyze_commands.py:142        <- 唯一消费者
src/data/storage/repositories.py:161   <- 注释引用
src/analysis/screening.py              <- 定义
tests/test_screen_data_source.py       <- 测试
scripts/_selfproof_fix96.py            <- 自证脚本
```

**同类扫描**（全仓 `rank(` / `ascending=` / `sort_values` / `argsort`）：
`sector_rotation.py:57-58`（高收益→rank 1，与动量语义一致 ✓）、
`dividend_lowvol_selector.py:331`（score 降序 rank，与「高分优先」一致 ✓）、
`factor_backtester.py:637-638`（Spearman IC，方向无关 ✓）、
`valuation_timing_backtester.py:83`（高股息→高分 ✓）。
**未发现第二处同类方向缺陷。**

## 7. ⚠ 顺带发现（**未修**，属独立缺陷，需单独立项）

**A. 权重不随预设走** ⇒ `momentum` / `oversold_bounce` / `small_cap` **三项都没设 pe/pb 闸，
却有 40% 的分数来自 pe(.25)+pb(.15)**。一个「动量」筛选器四成权重在考便不便宜。
5 个预设的 `sort_by` **全是 `composite_score`** ⇒ 它们只有过滤条件不同，排序逻辑完全一样。

**B. 技术类过滤闸在真实路径上从未生效**（同一族：`if ... in df.columns` 静默跳过）。
`analyze_commands.py:174-194` 拼出的 df 只有
`code/close/change_pct/volume/amount/turnover/pe_ttm/pb/total_mv/circ_mv/name/market/industry_sw_l1`，
**没有 `sma_20` / `sma_60` / `rsi_14`** ⇒ 实测：

| 预设 | 静默不生效的闸 |
|---|---|
| `momentum` | `exclude_st`、**`above_ma20`**、**`rsi_min`** |
| `oversold_bounce` | `exclude_st`、**`rsi_max`** |
| `high_quality` | `exclude_st`、**`above_ma60`** |
| `value` / `small_cap` | `exclude_st` |

⇒ **`momentum` 的「站上 MA20」「RSI≥50」从来没生效过；`oversold_bounce` 的「RSI≤35」也没生效。**
（`exclude_st` 在 CLI 里走 `repo.get_all(exclude_st=...)`，而 `stocks.is_st` 在库里从不为 1
⇒ 两条路都是空操作。修 B 需要真的把 MA/RSI 算出来，属新增功能。）

**C. `_rank_neutral` 的 NaN→0.5 中性填充**在「预设根本没设该闸」时，
等于**引入了一个不存在的判据**（给「PE 未知」一个中性分，而不是不给分）。
这是 A 的直接推论，一并归 A 处理。

---

**复现命令**（只读）:
```
python -X utf8 logs/_probe_pe_direction.py          # §2 + §5 的真实数据对照
python -X utf8 logs/_verify_pe_direction_guard.py   # §4 守卫自证（含修复前版本对照）
```
