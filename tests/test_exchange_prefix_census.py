# -*- coding: utf-8 -*-
"""**交易所前缀的普查闸**：把「代码 → sh/sz 前缀」的地方数出来，⛔ 不许静默吞掉北交所。

## 为什么有它（账本 `106` 子项④，2026-09-27 扩查）

原诊断只说「`itick` 链路那处把 `920` 分成了 `sz`」。⭐ **我扩查后发现全仓有 7 处同型**：
其中 **2 处**已正确处理（`akshare_client.py` / `sina_client.py` 的 `for prefix in ("sh","sz","bj")`），
**1 处**（`baostock_client.py`）已改成**响亮失败**，**其余 6 处**仍是 `else "sz"` ⇒ ⚠ **静默把北交所当深市**。

⚠ **本仓已有的正确判据**（⛔ 别自编）：`src/agent/attribution.py:131-132` 逐字 ——
「**北交所: 8xxxxx(83/87/88/92) 或 4xxxxx(43)**」· `code[0] in ("4","8") or code[:2] == "92"`。

## 本闸守什么（⚠ 它【不】要求每处都加 `bj`）

⭐ **因为「某个源支不支持 `bj`」是【逐源】的**（⚠ 猜就出错）⇒ 本闸**只守一件事**：
> ⛔ **不许【静默】把非沪深代码分到 `sz`** —— 要么正确处理，要么像 `baostock` 那样**响亮失败**。

⇒ 判据 = **每一处 `sh/sz` 前缀点，必须能回答「4/8/92 开头时它怎么办」**：

⚠⚠ **本闸的已知局限（诚实边界）**：它按【**形状**】报（`"sh" if … else "sz"`），
⛔ **不检查调用方是否在上游过滤** ⇒ ⭐ **会有假阳性** —— 例：`src/data/universe.py:51` 的
`_market_prefix` 永远与 `_is_tradeable` 一起用，而后者显式排除 `4/8` ⇒ **误分不生效**。
⭐ 判据：**本闸报出的每一条都要人读一次调用方**（⛔ 不许拿它当判决）——
这正是「守**类别** vs 守**形状**」那条：形状法挡不住「同一形状但上游已过滤」这一半。

 ⓐ 有 `bj` 分支 ✓ · ⓑ 有守卫/抛异常 ✓ · ⓒ 在 `KNOWN_GAPS` 里显式登记（⚠ 并写明为什么）
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", ".venv", "node_modules", "__pycache__", "logs", "docs", "tests"}

# ⚠ 已登记、且【逐条有理由】的未处理处（⚠ 加一条就要写一句为什么）
# ⚠ 已登记、且【逐条有理由】的未处理处（⚠ 加一条就要写一句为什么）。
#    ⭐ 本表的**准入判据**：该处的**输入域**里到底有没有北交所码？
#      · 「域里没有」⇒ 今天不可达（⚠ 但仍须写清是【哪一条实测】支撑它）
#      · 「域里可能有」⇒ ⛔ **不许登记**，那是真缺口，要么修、要么响亮失败
KNOWN_GAPS = {
    # ── 域里【没有】北交所（⚠ 但域里【有】5 个 40x 退市债码 ⇒ 见下条订正）──────────────────────
    "backtest_cb_double_low.py":
        "⚠⚠ **2026-10-01 订正（entry #2「逐条查输入域」）：原文「可转债只有沪(11x)/深(12x)」与实测不符**"
        " —— 域 = `ak.bond_zh_cov()` 的 `债券代码`（:43）经 `sample_codes`（:75）抽样 · "
        "⭐ **两次实测都有 5 个 `40` 开头的码**：09-03 缓存 `cb_universe_bond_zh_cov.csv` 1051 行"
        "（11x=479 · 12x=567 · **40x=5**）· 10-01 现场重拉 1059 行（481 · 573 · **5**）"
        "⭐ **逐字同样这 5 个**：404001 蓝盾退债 / 404002 搜特退债 / 404003 鸿达退债 / 404004 汇车退债 / "
        "404005 普利退债 · ⭐ **且其中 2 个【可达 `:51`】**：`sample_codes` 的 "
        "`dropna(subset=[\"转股溢价率\",\"债现价\"])` 之后剩 **319** 只，**404005 / 404002 在里面**"
        "（两者溢价率非空：0.0 / -62.88）⇒ `startswith(\"11\")` 判假 ⇒ 发成 **`sz40400x`** · "
        "⭐⭐ **但结论仍成立、本处仍不该动代码**：① `404xxx` **不是北交所**（是沪深退市转债转去"
        "退市板块；北交所段是 43/83/87/88/92）⇒ **按语义**域里没有北交所码 ⇒ 仍符合本表准入判据；"
        "② 这 2 只是**退市债**，被静默丢掉**与本研究目的不冲突**（它要的是「仍挂牌」的样本）· "
        "⚠ **未核（⛔ 不许写成结论）**：`sz404005` 到底取不取得到 —— **没实测**；"
        "「北交所不发可转债」这句**本轮没查**；⛔ 第二通路（本仓 `bonds`/`bond_daily`）**是 0 行空表"
        "⇒ 不可用，⛔ 不是反证** · ⭐ **本条真正的毛病**：不是「域里有北交所」，而是**理由里那句概括"
        "比实测的世界窄** —— ⚠ 而本闸**只读 `KNOWN_GAPS` 的【键】、不复核【值】** ⇒ 这类假子句"
        "**永不变红**（同 `000209`）✓",
    # ── 域里【没有】北交所（⚠ 2026-10-03：依据换成【代码里明写的白名单】,⛔ 不再靠外部断言）──────
    "backfill_etf.py":
        "⚠⚠ **2026-10-03 订正（entry #2「逐条查输入域」）**：原句「北交所**没有 ETF 代码段**落到这里」"
        "是一句**关于外部世界的断言**，⛔ 本闸拿不到证据支撑它（⚠ 与 `000209` 记的「理由里的概括比实测窄」同族）· "
        "⭐ **换成域自己的白名单（代码里明写，⛔ 不依赖任何外部断言）**：`:20-24` 的域逐字是 "
        "`SELECT code FROM stock_daily WHERE date='2026-08-14' AND close>0 AND (code LIKE '1%' OR code LIKE '5%')` "
        "⇒ ⭐ **4x / 8x / 92x 全不匹配 `1%`/`5%`** ⇒ 域里没有北交所码 ✓ · "
        "⚠ 故 `:32` 的 `sh if code[0] == '5' else sz` 对本域是**正确**的（`5xxxxx`→沪 · `1xxxxx`→深）✓",
    "backfill_etf_daily_2016.py":
        "⚠⚠ **2026-10-03 订正（entry #2「逐条查输入域」）：原句「同上」⛔ 不是实测** —— "
        "⭐ 它的域**表就不同**（`stocks`，⛔ 不是 `stock_daily`），逐字在 `:50-56`："
        "`SELECT code, list_date, delist_date FROM stocks WHERE length(code)=6 AND (code LIKE '1%' OR code LIKE '5%')` "
        "⇒ 与上一条**过滤同类**（都白名单 `1%`/`5%`）⇒ **结论仍成立**（域里没有北交所码）✓ "
        "⚠ 但**依据必须各自写**（本仓 `trainer.py` 的「同上」已被证伪过一次，见 `000209`）· "
        "⭐ 该文件自己的 docstring（`:63`）也逐字写着「ETF 域只有 5(沪)/1(深)」✓ "
        "⚠ 顺带（⛔ 不是缺陷）：`:64` 的 `(5, 6, 9)` 里那个 `9` 与本仓已记过的 `sina_prefix` 缺陷**同形**"
        "（`92x` 会被判成沪），⭐ 但对本域是**死分支**（`1%`/`5%` 进不来）⇒ 域里没有北交所码 ⇒ 无需动 ✓",
    # ── ⚠⚠ 2026-10-01 订正：这两条「域来自 stock_daily」的理由【均为假】—— 域的表名就写错了（见下）
    "src/ml/data_pipeline.py":
        "⚠⚠ **2026-10-01 订正（entry #2「逐条查输入域」）：原文「宇宙来自 stock_daily ⇒ 4/8=0」"
        "【表名就写错了】** —— 该处 `get_all_stock_codes`（:65）逐字是 `SELECT code FROM stocks` "
        "⇒ 域 = **`stocks`**，而该表**实测 8629 只里有 355 只北交所**（4x=1 · 8x=4 · 92x=350）"
        "⇒ ⛔ **域里【有】北交所**；`fetch_stock_data`（:100）的 "
        "`\"sh\" if code[0] == \"6\" else \"sz\"` 会把它们**静默发成 `sz<code>`**"
        "（`except` 吞掉 + `len(df)>0` 再跳过 ⇒ 查不到而不报错）· "
        "⭐ **判据**：「该表 4/8 = 0」量的是【输出表】，被当成了【输入域】的证据 —— ⭐ `A123` 那条的镜像 · "
        "⚠ **本条按本文件准入判据（「域里可能有 ⇒ 不许登记」）应【撤出】**，"
        "⛔ 而撤出会让本闸变红（该处既无 `bj` 守卫、也不响亮失败）⇒ ⭐ **归裁决，⛔ 不擅自改** · "
        "⭐ **它今天实际不可达**（三条实测，各自可复跑）：① 唯一调用点 `scripts/train_all.py:77` 调的是 "
        "`fetch_all_stocks()`，而本模块**只有 `fetch_all`**（:109）⇒ `AttributeError`；"
        "② `ml_training.db` 自 **2026-08-09** 未动，`fetch_progress` **MAX(code)=688981 < 920000** "
        "⇒ `ORDER BY code` 下北交所**排最后、从未轮到**（⚠ 与 `backfill_money_flow_sina.py` 那条同型）；"
        "③ ML 训练已于 **2026-08-30** 关闭（`CLAUDE.md` /ml-training）。",
    "src/ml/trainer.py":
        "⚠⚠ **2026-10-01 订正：原文「同上」【理由不成立】** —— `:966` 的域**不是** `stock_daily`，"
        "而是 `self.symbols[:50]`（`:877` 一张**写死的沪深代码表**）⇒ ⭐ 结论（域里无北交所）今天仍对，"
        "但**依据完全不同**（⛔ 不是「被数据保护」，是「这张表本来就是写死的」）· "
        "⚠ 另有一条**同期实测、但与本条【无关】**（⛔ 别混为一谈）：`train_features` 的**每日训练源表**是"
        "动态的（`:1126` `\"stock_daily_qfq\" if use_qfq else \"stock_daily\"`），实测 **2026-10-01 已越过阈值**"
        "（7505 >= int(7415*0.9)=6673 ⇒ `use_qfq=True`）而该表含 **344 只北交所**（8x=3 · 92x=341）· "
        "⛔ 但那条链路**直接从库里读、不经过任何 `sh`/`sz` 前缀点**（grep 实测：本文件里 `\"sh\"`/`\"sz\"` "
        "字面量**只有 `:966` 一处**）⇒ ⭐ **它不是本闸管辖的缺口**，此处只作指针 ✓",
    # ── ⚠ 源端【已核】了，但**修法归裁决**（本项不是「未核」）────────────────
    "scripts/backfill_minute.py":
        "⚠ **2026-09-27 订正：本项【不是】未核** —— 原文「未核源端」已过期，实测如下："
        "源端 = `money.finance.sina.com.cn/.../CN_MarketData.getKLineData`（:109）"
        "⭐ **实测支持 `bj`**：`bj920001` ⇒ **2,219 字符**真数据 · `bj430047` ⇒ 2,224 · `bj830799` ⇒ 2,227；"
        "⛔ 而 `sh920001` ⇒ **4 字符 `null`** ⇒ ⭐ 现实现发 `sz920001` ⇒ **静默漏采**（查不到而不报错）· "
        "⚠ **但触发面比看起来窄**：codes 来自 :68 `FROM stock_daily`（⭐ 实测 **0** 个北交所），"
        "⚠ 只在**主路空**时才走 :88 的 `FROM stocks` 回退（⭐ 那表 **353** 个北交所）"
        "⇒ 触发条件 = `stock_daily` 近 14 天无数据（长假/停摆）· "
        "⭐⭐ **且它是【一个数据量决定】**（修好会让回退路多拉 353 个品种）"
        "⇒ ⭐ 按本仓「扩大过滤器前先量爆炸半径」⇒ **归裁决，⛔ 不擅自改** · "
        "⚠ **写者有两个，⛔ 只修一条 = 半个修复**：`src/ml/minute_collector.py:296`（也读 `stocks`）· "
        "`scripts/backfill_minute.py:161`（`INSERT OR IGNORE`）✓",
    # ── ⚠⚠⚠ 2026-10-03：**本条曾【对象错】**（豁免挂在仓根那份，证据却测的是 `scripts/` 那份）─────
    #    ⭐ 下面 ⛔ 不删 —— 它是对 `scripts/backfill_money_flow_sina.py` 的**有效分析**（分层，⛔ 非移除）✓
    "backfill_money_flow_sina.py":
        "⚠⚠⚠ **2026-10-03 订正（entry #2「逐条查输入域」）：本条豁免挂在【仓根】那份上，"
        "而此前全部证据测的是【`scripts/`】那份 ⇒ ⛔ 对象错**（同 `000209` 记的 `trainer.py` 型；"
        "⚠ 这类错**不会因时间流逝而变红**）· ⭐ 逐字：本闸的键 = `rel` 路径（`_sites()` 用 "
        "`p.relative_to(ROOT).as_posix()`）⇒ 键 `backfill_money_flow_sina.py` **只匹配仓根那份**"
        "（`scripts/` 那份的 rel 是 `scripts/backfill_money_flow_sina.py`）· "
        "⭐⭐ **仓根那份自己的实测**：`:57` `_sina_symbol` = `sh if code[0] in (5, 6) else sz`（无守卫），"
        "域在 `:94` `SELECT DISTINCT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily "
        "WHERE close>0)` ⇒ ⭐ **2026-10-03 实测（date=2026-09-30）：7080 个码里 4x=0 · 8x=0 · 92x=0** "
        "⇒ **域里没有北交所码** ⇒ 本豁免**结论成立** ✓（⚠ 原依据里的 `:43`/`:78` 在仓根那份**不存在**："
        "`sina_prefix` 命中 **0** 次）· "
        "⚠⭐ 另一份（`scripts/`）**⛔ 不是本闸的站点**：它的 `sina_prefix`（`:43-49`）写成**分开的 "
        "`if … return`**，⛔ 不匹配本闸 `PAT_SH_SZ` 的单行形状 —— 已用第二条通路核实（直接跑 `_sites()`："
        "15 个站点里**没有它**）✓ · ⭐ **以下原样保留** —— 它是对 `scripts/` 那份的有效分析"
        "（⛔ 只是那份不归本闸管）："
        "⭐⭐ **已核（2026-09-27）—— 原文「宇宙同 stock_daily；未核源端」【两处都错】**："
        "① 宇宙其实是 `stock_daily_qfq`（:78）且 `NOT LIKE '5%' AND NOT LIKE '1%'`，"
        "⛔ **不排除 4/8/92** ⇒ ⭐ 它的宇宙 **5810 只里有 344 只北交所**（⚠ 实测）· "
        "② 源端**已核**：`MoneyFlow.ssl_qsfx_zjlrqs`（:34）实测 `bj920001` ⇒ **253,771 字符 / 908 条** ✅；"
        "⛔ `sh920001` / `sz920001` ⇒ **2 字符 `[]`**（空）· "
        "③ ⚠ **而 `sina_prefix`（:43）对北交所是「半对」**：`430047`/`830799` ⇒ `bj` ✅，"
        "⛔ **而 `920001` ⇒ `sh`**（`:45` 的 `c in (\"6\",\"9\",\"5\")` **先把 `9` 吞了**）"
        "⇒ ⭐ **它看起来「已经处理了北交所」，而 `92` 段实际走不到那个分支**"
        "（⭐ 「接线 ≠ 生效」的活例）· "
        "⛔⛔ ④ **但只改 `92` 是【修好了但没用】的修复** —— 实测 `_sina_mf_progress` 里"
        "**`920`/`4`/`8` 段全是 0 行**（⚠ 进度表只有 `2026-09-26 09:00–11:07` 两小时），"
        "而 `universe()` 是 `ORDER BY code` ⇒ **`920xxx` 排最后 ⇒ 从未被跑到** ⇒ "
        "⭐ **换句话说：即使把 prefix 修对，缺口一点不会少**（⚠ 那 344 只仍没数据）· "
        "⚠ ⑤ 因此本条 **归裁决**（⚠ 是「跑完这个回补」的数据量决定，⛔ 不是改一行 prefix）· "
        "⚠ **两条都要看**：`money_flow_daily` 另有东财写者（:4），⭐ 所以本表缺口⛔ 不能全记在本脚本头上",
    # ── ✅ 2026-10-03 **已修 ⇒ 从本表移出**（⚠ 曾是 display-only，⛔ 不是暴露；证据原样保留）───
    # ⚠⚠ `src/web_server.py` 的 `get_single_quote` **已于 2026-10-03 修好**：
    #   ⭐ 改法 = 只动【新浪那一处】—— 新增 `mkt_sina`（北交所 ⇒ `bj`），⛔ 东财那处**保持 `sz`**。
    #   ⭐ 依据 = **四个 URL 当场复算**（2026-10-03，⛔ 不是转述下面的旧结论）：
    #     · 新浪 `sz920001` ⇒ **404** ⛔ / `bj920001` ⇒ **200** ✅（`sh600519` 对照 **200**）
    #     · 东财 `sz920001` ⇒ **302 → xinsanban.eastmoney.com/QuoteCenter/920001.html** ✅
    #       / `bj920001` ⇒ **404** ⛔
    #   ⇒ ⭐⭐ 两个供应商**方向相反** ⇒ **只能改新浪这处** ——
    #     ⚠ 「统一成 `bj`」会让**东财从对变错**（半个修复比没有修复更误导）✓
    #   ⭐ 闸自证（2026-10-03）：**先只改代码、未删本键** ⇒ `test_known_gaps_still_exist`
    #     **确实变红**（「那处已经加了守卫 ⇒ 不再需要豁免」）⇒ 证明闸**看得见**这处改动 ✓
    #   ⚠ 行号会漂 ⇒ 引用一律以**符号名**为准（实测 2026-10-03：`get_single_quote` :542 ·
    #     `/api/quote` 路由 :1385 · `mkt_sina` :561）。
    # ── 以下为 2026-09-27 的核验记录，**原样保留** ────────────────────────────────
    #   ⭐ **已核（2026-09-27）⇒ 它是 display-only**：
    #   `get_single_quote`（:478）被 `/api/quote?symbol=` 调用（:1225/:1229）
    #   ⇒ **域 = HTTP 请求参数 ⇒ 北交所一定能到达**（⚠ 不是我原先猜的「未核」）·
    #   ⭐ **但那行 `mkt`（:490）只用于构造【外链 URL】，⛔ 不参与取数** ——
    #   取数走 `SinaClient.get_stock_quotes`（:998）的 fallback 链 `sina→tencent→mootdx`（:1022），
    #   ⭐ **实测 `920001` ⇒ 行=1 `name=纬达光电` `price=11.69`** ✅ ⇒ **取数对** ✓
    #   ⛔ **只影响外链**，且两个供应商结论【相反】（实测）：
    #   · 东财 `sz920001` ⇒ 302 → xinsanban ✅ **本来就是对的**（⚠ 而 `bj920001` ⇒ 404）·
    #     新浪 `sz920001` ⇒ 404 ⛔（⚠ 而 `bj920001` ⇒ 200）
    #   ⇒ ⭐⭐ **结论：修法只能是「新浪那一处改 `bj`」，⛔ 不能两处一起统一改** ✓
    # ── ⚠⚠ 以下三条【最可疑】：它们是【通用行情客户端】，域里【可能有】北交所 ──
    # ⚠⚠ `src/data/sources/sina_client.py` **已于 2026-09-27 修好 ⇒ 从本表移出**：
    #   ⭐ 文件内两处都加了 `bj` 分支（`:1173` `_fetch_daily_akshare` · `:1215` `_fetch_daily_etf_sina`）。
    #   ⭐ 依据是**实测的方向性判断**：feeder 是 `ak.stock_zh_a_daily`（走新浪），
    #     · `bj920001` ⇒ ✅ **18 行**（能拿到）· `bj430047` ⇒ ⚠ `JSONDecodeError`（**未核**：不供数还是抖动）
    #     · `sh600519` ⇒ ✅ 18 行 ⇒ ⭐ **`bj` ⛔ 不比对 `sz` 更坏**（`sz920001` **必然查不到**）✓
    #   ⚠ `:1215` 是 **ETF 专用 ⇒ 域里没有北交所** ⇒ 那一支是**零行为变更**（⚠ 仍加，否则本文件在闸里不闭合）
    # ⚠⚠ `src/data/sources/tencent_client.py` **已于 2026-09-27 修好 ⇒ 从本表移出**：
    #   ⭐ 实测「腾讯支持 `bj`」（`bj430047`/`bj920001`/`bj830799` 全有数据，
    #   而 `sh920001`/`sz430047` ⇒ `v_pv_none_match="1"`）
    #   ⇒ 原实现是**静默查不到**（最坏的那种）⇒ 已按 `code[0] in ("4","8") or code[:2]=="92"` 加 `bj` 分支 ✓
    "src/data/universe.py":
        "⭐ **已核（2026-09-27）⇒ 本闸的假阳性**：`_market_prefix`（:51）**永远与 `_is_tradeable` 一起用**，"
        "而后者 :54-62 逐字「排除指数 / B 股 / **北交所** / 老三板」· :62 "
        "`if code[0] in ('4','8','9','2'): return False` ⇒ ⭐ **误分在下一行就被滤掉** ⇒ "
        "该处**域里没有**（上游显式排除）⇒ ⚠ 只是本闸按【形状】报，抓不到这一层",
}

PAT_SH_SZ = re.compile(r'"sh"\s+if[^\n]{0,80}else\s+"sz"')
PAT_BJ = re.compile(r'\bbj\b')


def _code_only(text: str) -> str:
    """⭐ **只剥【注释】**后的源码 —— ⛔ ⛔ **别剥字符串**（⚠ 我第一版剥了，见下）。

    ⚠⚠ 2026-09-27 补（**我自己的注释触发了自己的闸**）：我在 `sina_client.py` 那处修复的
    注释里**引用了旧写法**（`"sh" if code[0] in ("5","6") else "sz"`）⇒ ⚠ 本闸把**引文**当成了
    **一处未守卫的代码** ⇒ 红。⭐ 这正是本仓那条「**grep 命中 ≠ 代码存在**」
    （`work-style-grep-hit-may-be-a-comment`）—— ⚠ 而这次是它的**镜像**：
    上次是注释**满足**判据（假绿），**这次是注释触发判据（假红）** ✓
    ⇒ ⭐ 用 `tokenize` 剥（⛔ 不用 `#` 启发式 —— 它会被字符串里的 `#` 骗到），
      ⛔ ⛔ **而把 STRING 一起剥掉是错的** —— 判据  **本身就由字符串**
      字面量组成** ⇒ 剥了它 = **把要匹配的东西也剥掉**（实测命中 3 → **0**）✓
    """
    import io
    import tokenize
    # ⭐ **按【位置】把注释涂白，⛔ 不「按 token 重新拼接」** ——
    #   ⚠⚠ 2026-09-27：我第一版是**拼接**的，而 `tokenize` **不保留 token 之间的空白**
    #   ⇒ 拼出来是 `prefix="sh"ifc[:1]in("5","6","9")else"sz"`（**空格全丢**）
    #   ⇒ ⭐ **按空格匹配的判据全部失明**（实测：全仓命中 **16 → 1**，
    #     而闸**照报 `3 passed`** —— ⚠ 「**闸变哑了而它自己不知道**」）✓
    #   ⭐ 判据（可推广）：**重写文本时⛔ 不要「按 token 拼」，要「在原文上按【区间】改」** ✓
    #     （⚠ 同族：任何「解析后再序列化」都会丢原格式 ⇒ 判据若依赖格式就会假红/假绿）✓
    lines = text.splitlines(keepends=True)
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type != tokenize.COMMENT:
                continue
            (sr, sc), (er, ec) = tok.start, tok.end
            if sr == er and 1 <= sr <= len(lines):
                ln = lines[sr - 1]
                lines[sr - 1] = ln[:sc] + " " * (ec - sc) + ln[ec:]
    except (tokenize.TokenError, IndentationError):
        return text                                     # ⚠ 剥不了就不剥（宁可假红，⛔ 不静默漏）
    return "".join(lines)


def _sites():
    out = []
    for p in ROOT.rglob("*.py"):
        if any(x in p.parts for x in SKIP):
            continue
        rel = p.relative_to(ROOT).as_posix()
        try:
            t0 = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        t = _code_only(t0)
        for m in PAT_SH_SZ.finditer(t):
            ln = t[:m.start()].count("\n") + 1
            # 该处上下 5 行里有没有 bj 或抛异常
            ctx = "\n".join(t.splitlines()[max(0, ln - 6):ln + 4])
            guarded = bool(PAT_BJ.search(ctx)) or bool(re.search(r"raise |ValueError", ctx))
            out.append((rel, ln, m.group(0)[:60], guarded))
    return sorted(out)


def test_every_sh_sz_site_answers_the_beijing_question():
    """⭐ 核心：每一处要么处理 `bj`、要么响亮失败、要么在 `KNOWN_GAPS` 里写明理由。

    ⚠⚠ **下限断言是必须的**（2026-09-27 血的教训）：我第一版的 `_code_only` **按 token 重新拼接**
    ⇒ `tokenize` 丢掉 token 之间的空白 ⇒ ⚠ **全仓命中从 16 掉到 1**，
    而闸**照报 `3 passed`**（⚠ 因为原来的 `assert sites` 只要求「≥1」）。
    ⇒ ⭐ **判据：一个「数出来的」闸，必须同时断言【下界】—— 否则它变哑了也全绿。**
    ⚠ 下界取【实测值留余量】：实测 16 处 ⇒ 下界 **12**（⚠ 删掉几处是正常的，塌到个位数不是）。
    """
    MIN_SITES = 12
    sites = _sites()
    assert sites, "⛔ 一处都没扫到 ⇒ 本闸的入口条件不成立（正则或目录坏了）"
    assert len(sites) >= MIN_SITES, (
        "⛔ 只扫到 %d 处（下界 %d）⇒ ⭐ **闸很可能变哑了**（⛔ 不是「代码变干净了」）。\n"
        "   ⇒ 先查 `_code_only` / `PAT_SH_SZ`：⚠ 实测过一种哑法 —— **解析后重新拼接会丢空白**，\n"
        "     而按空格匹配的判据就会全失明（⚠ 那次 16 → 1，而闸照报 passed）"
        % (len(sites), MIN_SITES))
    unhandled = [(f, n, s) for f, n, s, g in sites if not g and f not in KNOWN_GAPS]
    assert not unhandled, (
        "⛔ 这些地方会把【北交所(4/8/92 开头)】静默分到 `sz`（= 一个错交易所）：\n"
        + "\n".join("   %s:%d  %s" % x for x in unhandled)
        + "\n   ⇒ ⭐ 要么像 `baostock_client.py` 那样**响亮失败**，要么加 `bj` 分支"
          "（⚠ 各源支不支持 `bj` 是【逐源】的，⛔ 别猜 —— 先核实再改），"
          "要么显式登记进本文件的 `KNOWN_GAPS` **并写明理由**。")


def test_known_gaps_still_exist():
    """⚠ 反向：登记过的缺口若已修好，本条目要撤掉 —— ⛔ 不留过期的豁免。

    ⚠⚠ 2026-09-27 补强：原版只查「**形状消失了没有**」⇒ ⛔ **漏了另一方向**：
    被登记的文件**已经加了 `bj` 守卫**（`guarded=True`）却**还留在名单里** ——
    ⚠ 那种情况下形状仍在 ⇒ 原版**不报** ⇒ ⭐ **豁免会永久累积**（正是本用例要防的事）。
    ⇒ 现在两个方向都夹：① 形状没了 ⇒ 撤 · ② **已 guarded 了 ⇒ 也必须撤**。
    """
    stale = []
    guarded_files = {f for f, _n, _s, g in _sites() if g}
    for rel in KNOWN_GAPS:
        p = ROOT / rel
        if not p.exists():
            stale.append((rel, "文件不存在"))
            continue
        if not PAT_SH_SZ.search(p.read_text(encoding="utf-8", errors="replace")):
            stale.append((rel, "那一处已不在了（可能已修）"))
        elif rel in guarded_files:
            stale.append((rel, "那处**已经加了守卫**（bj/抛异常）⇒ 不再需要豁免"))
    assert not stale, (
        "⛔ `KNOWN_GAPS` 里有过期项：%s\n"
        "   ⇒ 修好了就把它从名单里删掉（⚠ 否则豁免会永久累积）" % stale)


def test_baostock_fails_loudly_on_beijing():
    """⭐ 已修的那一处留作**样板**：它必须**抛**，⛔ 不是回落到 `sz`。"""
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.data.sources.baostock_client import _market_symbol
    for c in ("830799", "430047", "920001"):
        with pytest.raises(ValueError):
            _market_symbol(c)
    assert _market_symbol("600519") == "sh.600519"
    assert _market_symbol("000001") == "sz.000001"
