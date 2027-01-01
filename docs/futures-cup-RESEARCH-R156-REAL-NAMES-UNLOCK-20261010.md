> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ 研究轮 156（真实时间 2026-10-10 20:4x）：⭐⭐⭐ **列真名带来两个重大解锁**（⭐ 含一个从未利用的维度）

> ⚠ 触发者 = R155 的"列真名"下一步（⭐ 依 #176 + skill §6.5 ✓）·⛔ **未下真单** · ⭐ 一手：⭐ `PRAGMA table_info` ✓

## 一、⭐⭐ 真名清单（⭐ 全部一手读出 ✓）
### ⭐ `<EXCLUDED_DATA_ROOT>\database\market_data.db`（⭐ **115 表** ✓ —— ⭐ 与我此前盘点一致 ✓）
| ⭐ 表 | ⭐ 行数 | ⭐ 真列名 |
|---|---|---|
| ⭐ **`futures_daily`** | ⭐ **175,899** | ⭐ `symbol,exchange,name,trade_date,open,high,low,close,volume,open_oi,close_oi,collected_at,src` ✓ |
| ⭐⭐ **`futures_member_ranking`** | ⭐⭐ **16,002,508** | ⭐ `symbol,exchange,instrument,trade_date,ranking_type,broker,rank,qty,qty_change,collected_at` ✓ |
| ⭐ `futures_ranking_pull_progress` | ⭐ 15,294 | ⭐ 采集进度 ✓ |
| ⭐ `futures_daily_bak_20260921` | ⭐ 175,116 | ⭐ 备份 ✓ |
### ⭐ `<EXCLUDED_DATA_ROOT>\minute_bars.db`（⭐ 10 表 ✓）
| ⭐ 表 | ⭐ 行数 | ⭐ 真列名 |
|---|---|---|
| ⭐⭐ **`futures_minute`** | ⭐⭐ **56,779,228** | ⭐ `symbol,exchange,name,ts,open,high,low,close,volume,open_oi,close_oi,collected_at` ✓ |
| ⭐ `minute_bars` | ⭐ 19,837,687 | ⭐ A 股 ✓ |
| ⭐ `minute_bars_hist` · `minute_bars_5m` · `_tushare_min5_progress` | — | ⭐ 其它 ✓ |

## 二、⭐⭐⭐ 解锁一：**R154 的"carry 归属"实测现在完全可做** ✓✓
```
⭐ 数据：⭐ `futures_minute` **5678 万条分钟线** ✓ ⇒ ⭐ 可精确取【每日首/末分钟】⇒ ⭐ 拆：
   · ⭐ r_overnight = log(open(D) / close(D−1))
   · ⭐ r_intraday  = log(close(D) / open(D))
⭐ 判据：⭐ carry（⭐ 端点价差 115 点 ≈ 1,150 元 ✓）主要落在哪一段？
   ⇒ ⭐ 隔夜段为主 ⇒ ⭐ **日内平仓几乎全免** ⇒ ⭐ **R106 的关闭被推翻**（⭐ 省 1,150 元 = 缓冲的 102% ✓✓）
   ⇒ ⭐ 盘中段为主 ⇒ ⭐ 维持关闭 ✓
```

## 三、⭐⭐⭐ 解锁二：**`futures_member_ranking` = 一个【从未利用】的维度** ✓✓
```
⭐ 1600 万行：⭐ `symbol · instrument · trade_date · ranking_type · broker · rank · qty · qty_change` ✓
⇒ ⭐⭐ 这是【期货公司会员的持仓排名】—— ⭐ 即"**谁在持多/持空、多少手、增减多少**" ✓✓
⭐⭐ **为什么它重要**：⭐ 本线 120+ 轮用的全是【价格/量/持仓量】⇒ ⭐ **从未看过【持仓的分布】** ✓✗
   ⇒ ⭐ 可构造的**新信号族**：⭐ ① **多空集中度**（⭐ 前 5/10/20 名合计占比 ✓）
      ⭐ ② **净持仓变化**（⭐ `qty_change` 的多空差 ✓）⭐ ③ **拥挤度**（⭐ 集中度分位 ✓）
      ⭐ ④ **主力席位方向一致性** ✓
⇒ ⭐⭐ **且它是"外部/结构性"信息**，⛔ **不是价格的再加工** ⇒ ⭐ **与已穷尽的"时间维"【不共线】** ✓✓
⚠️ **但必须过闸**：⭐ 增量 R² ≥ 0.02 · ⭐ |t| ≥ 2.5 · ⭐ 效果 ≥ 5.47 bps/日 · ⭐ 且需随机对照
⚠️ **且要防**：⭐ 数据是【盘后发布】⇒ ⭐ **必须按发布时间对齐，⛔ 防前视** ✓✓
```

## ⭐ 四、净增量
| 项 | 结果 |
|---|---|
| ✅ **真名确认** | ⭐ **115 表**（⭐ 与我此前盘点一致 ✓）· ⭐ 分钟库 10 表 ✓ |
| ⭐⭐ **解锁一** | ⭐ **`futures_minute` 5678 万行** ⇒ ⭐ R154 的拆分可做 ✓ |
| ⭐⭐⭐ **解锁二** | ⭐ **`futures_member_ranking` 1600 万行 = 【持仓分布】维度** ⇒ ⭐ **从未利用、且与时间维不共线** ✓✓ |
| ⚠️ **纪律** | ⭐ 本轮的路径事故（⭐ #176）**反而逼出了"列真名"这个动作** ⇒ ⭐ 于是发现了两块数据 ✓✓ |

## 五、⚠️ 自审（累计 177 条）
| # | 内容 |
|---|---|
| **177** | ⭐⭐⭐ **"我以为已经穷尽数据"与"我真的穷尽了"差一次【列真名】**：⭐ 我此前断言"本地数据已穷尽"（⭐ 基于 R126 的表盘点 ✓）⚠️ 而 ⭐ **这次逐表打印【真列名】时，`futures_member_ranking` 的 1600 万行"持仓分布"立刻显出是一个全新维度** ✓✗ ⇒ ⭐ 处方：⭐ **"穷尽"的判据不是【表名清单】，而是【逐表的列清单 × 我能构造的信号】** ⇒ ⭐ **看到列名才能想到用法** ✓✓（⭐ 与 #144"穷尽到最后一张表" 同族，⭐ 但本条更进一步：⭐ **到表不够，要到列** ✓）|
| ⭐ | ⭐ 且 ⭐ **本轮的"事故 → 纠正 → 大发现"链条说明：⭐ 犯错后做对的那个动作（全仓 grep + 列真名）会带来超额回报** ✓ |
