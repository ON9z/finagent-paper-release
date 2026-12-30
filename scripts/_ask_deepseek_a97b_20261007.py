# -*- coding: utf-8 -*-
"""A97 残余行【落地形状】—— 第 4 步顾问。用户明令流程：我的思考→外网→二次思考→顾问→终思考。

落盘：docs/audit-20261007/deepseek-a97b-landing-20261007.md
⚠ 只打印 key 长度，⛔ 不打印值；提问不含凭据、不含账本正文。
⚠ 喂进去的每条事实都在本仓当天实测过（含我【自己推翻自己】的两条）。
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ENV = {}
for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")

Q = r"""# 0. 角色与禁令

资深量化数据工程顾问。**只裁下面 6 条**，逐条给**唯一**结论。
⛔ 不复述我的话 · ⛔ 不客套 · ⛔ 不给选项菜单让我挑 · ⛔ 不说"建议先调研" · ⛔ 不说"视情况"。
每条结论要能被**一行断言/一条 SQL** 验证。
⚠ 我**已经查过外部面**（Python/pandas/scikit-learn 官方文档 + sklearn 源码），原文贴在 §3，你**不必再查**。
⚠ 我**已经推翻了自己两条结论**（§2 的 F9/F10），它们改变了问题的形状。

# 1. 背景（一句话）

单人 A 股量化仓（SQLite）。表 `money_flow_daily(symbol,date,main_net,super_large,large,medium,small)`，
**五列都是"占成交额的百分比(%)"**；分母取自 `stock_daily.amount`。
用户已批准三项改动：(1) 算不出分母的 **996 行**五列 `0.0` → **NULL**；(2) 口径纯函数加两态 `MISSING`/`EXOTIC`；
(3) 删 `_fetch_real_money_flow_values` 的 `fillna(0)` + 出口断言（"保证落在代码路径上"）。

# 2. 今天一手实测的事实（全部可复跑）

**F1** 口径纯函数签名 = `money_flow_caliber(main_net, super_large, large, medium, small)` ——
**5 个参数，没有分母**。判据：三列整数 ∧ `medium=small=0` ∧ `main==super+large` ⇒ LEGACY；带真实小数 ⇒ DECIMAL；其余 ⇒ UNKNOWN。

**F2** 它头部有 `try: float(...) except (TypeError, ValueError): return UNKNOWN`
⇒ **今天把 `None` 传进去，返回的是 `UNKNOWN`**（不是缺失）。

**F3** **生产源码里它的调用点 = 0**（`grep -rn` 全仓；只有 tests + 我的临时探针）。

**F4** 用户第 3 项里那个断言写的是 `assert not df[FLOW_COLS].isna().any().any()`。
⚠ **`FLOW_COLS` 这个名字在全仓 0 命中**（`grep -rn FLOW_COLS` ⇒ rc=1）。
⚠ 而那个函数**返回的是两个 Series，不是 df** ⇒ **"函数出口断言 df"无处可放**。

**F5** 真正在填的地方是 `merged["main_net"].fillna(0)` / `merged["super_large"].fillna(0)`
（`src/ml/trainer.py:406-407`）。

**F6** ⚠ 那两行 `fillna(0)` 上方**逐字记着一次实伤**：
「merge 会把 index 重置为 RangeIndex … **08-27 实锤: main_net_ratio 96% NaN → dropna 把训练集从 150 万行削到 244 行**」。

**F7** 2026-05-01 起 `stock_daily` 有 **0.74%（5,214 行）join 不到** `money_flow_daily`
⇒ **left-join 的 miss 是结构性的**，不可能消灭。

**F8** `main_net_ratio` 的缺失指示器 = `df[f"{col}_missing"] = (df[col] == 0).astype(float)`
⇒ 若放进 NaN，`NaN == 0` 为 **False** ⇒ **NaN 会被标成"不缺"**。

**F9** ⭐⭐ **这条通路今天不可达**：`_fetch_real_money_flow_values` 唯一被调处 =
`FeatureEngineer.compute_all`（`trainer.py:348`）；而 `compute_all` 唯一被调处 =
**`src/ml/predictor.py:142`，在 `predict_daily` 里**；`predict_daily` 第一行
`if not self.daily_ready …: return None`，而 `daily_ready` 的前提 = 日线模型加载 = 硬编码
**`DAILY_MODEL_ENABLED = False`**（`predictor.py:38`；`web_server.py:2942-2943` 逐字注释
「日线模型已下线(2026-09-03 方向预测关闭 AUC 0.496) → 跳过重训」）。

**F10** ⭐⭐ **下游还有第二个静默 0 转换**：`predictor.py:147` 与 `:185` 各有
**`np.nan_to_num(X, 0)`** —— 就在特征进模型之前。⇒ 就算把 F5 的 `fillna(0)` 删干净，**NaN 到模型口还是变 0**。

**F11** Python 官方文档逐字（我直连取的）：
「Assert statements are a convenient way to insert **debugging** assertions into a program」；
「These equivalences assume that `__debug__` …」（⇒ `-O` 下 assert 整条消失）。

**F12** 本仓实测：`src/` 里 `assert` **75** 处 / `raise ValueError` **76** 处；
**全仓 0 处使用 `python -O` 或 `PYTHONOPTIMIZE`**。惯例例：`src/agent/constraint.py:247` `assert len(reg) == 19`。

**F13** 通路记录：wigolo 搜索池 **healthy 1/5（pool_collapsed）**、`research` 工具返回**词典页**
⇒ 搜索与研究**两条通路都坏**；改用**本机直连**（4/4 权威源成功）。⛔ 所以"查不到"不等于"没有"。

**F14** 口径纯函数**没有分母入参**这件事，与我实测的"计不出来"其实是**同一件事的两面**：
分母若不存在的行，其五列值在世界里**根本不该有**（停牌无成交）。

# 3. 我已查到的外部原文（你不必再查，直接用）

- E1 = F11（Python：assert 是调试题材）
- E2 pandas 官方：`Missing values **propagate** through arithmetic operations`；
  `An exception … are **reductions (such as the mean or the sum of an empty Series)**`
  ⇒ **归约运算跳过 NaN**（不是当 0）。
- E3 sklearn 官方用户指南：`many real world datasets contain missing values, often **encoded as blanks, NaNs or other placeholders**. Such datasets however are **incompatible with scikit-learn estimators which assume that all values in an array are numerical, and that all have and hold meaning**.`
- E4 sklearn `MissingIndicator`：文档 `transform a dataset into corresponding **binary indicators**`；
  源码 `missing_values=np.nan` 默认，docstring 明说可设 `np.nan` 或 `pd.NA`。

# 4. 我要你裁的六条

**Q1（最关键）：`MISSING` 怎么进一个看不见分母的五参数函数？** 三条候选，判一条：
(a) `MISSING ⇔ 五值里出现 None`（正好接上改动 1：置 NULL 后读出来就是 None，函数不用改签名）
(b) 加第 6 个参数（如 `has_denominator: Optional[bool] = None`）⇒ 签名变（F3 的 0 消费者使代价低）
(c) 不动纯函数，另写包装函数。
⚠ 选 (a) 的后果：**"无分母"与"五列恰好都 NULL"变成等价** —— 而这个等价是**我们置 NULL 造出来的**，不是世界里的。
⚠ 若选 (a)，F2 的 `except (TypeError, ValueError)` 必须显式区分"值是 None"与"值是不可转类型"，
否则 `money_flow_caliber("abc", ...)` 会被判成 `MISSING`（= 把"我传错了"伪装成"数据缺了"）。**这条要怎么落？**

**Q2：`EXOTIC` 的判据要不要"有分母"这个修饰语？** 若纯函数看不见分母（F1），
"有分母 且 命中三列0形状"这个描述**在函数里无法实现**。我判：**Q1 与 Q2 是同一个问题，不是两个**——对吗？
若对，`EXOTIC` 的正确判据是什么（只按形状？还是也必须靠 None 区分）？

**Q3：第 3 项的字面形状，我判"照做会出事"，对吗？我的替代形状对吗？**
- 我判它**恒假**（F7 的 0.74% 结构性 miss）+ **无处可放**（F4）+ **会重演 08-27**（F6）。
- 我倾向的替代：`fillna(0)` **只对"没 join 上"的行保留**（用 `merged["symbol"].notna()` 区分），
  **对"join 上了但值是 NULL"的行不许填 0**；断言只压后者；并把 F8 的 `_missing` 改成 `isna() | (col==0)`。
  判：对/错/不够。

**Q4：`assert` 还是 `raise`？** F11（官方：assert 是**调试**构造，`-O` 下消失）
vs F12（本仓 75 处 assert 当契约、0 处用 `-O`）。**两条证据方向相反**，判一条，并给"什么输入会红"的断言。

**Q5（我最新挖到的，可能推翻用户第 3 项的前提）：F9 + F10 ⇒ 这条改动是不是"半个修复"？**
- F9：它**今天不可达**（`DAILY_MODEL_ENABLED = False`）。
- F10：**下游还有第二个 `np.nan_to_num(X, 0)`**，删了 F5 的 `fillna(0)`，NaN 到模型口**照样变 0**。
⇒ 判：**(i)** 只改 F5 就是**半个修复**（本仓准则：半个修复比没有修复更误导），必须连 F10 一起改；
**(ii)** 还是既然 F9 不可达，**就不该动**（本仓准则：找到真缺陷 ≠ 修它有收益；"新鲜"不是保留守卫的理由，"仍可达"才是）；
**(iii)** 还是两者都要（改 F5+F10 且同时把 F9 的不可达写成**到期判据**）？给唯一一条。

**Q6：改动 1（置 NULL）的爆炸半径，枚举判据怎么写才不是"我猜的名单"？**
E2 说当归约会**跳过** NaN ⇒ 读者不止"直接 SELECT 这五列的人"，还包括**一切 SUM/AVG/COUNT/排序**。
给我一条**能跑出来**的枚举判据（⛔ 不要"你去看一下"）。

# 5. 我不要的

⛔ 不要"建议做全面审计" · ⛔ 不要"可以考虑 A/B/C" · ⛔ 不要重述我的事实 · ⛔ 不要客套的收尾段。
"""


def _key():
    k = ENV.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    k = _key()
    print("provider=deepseek model=deepseek-chat  key_len=%d  prompt_chars=%d" % (len(k), len(Q)))
    body = {"model": "deepseek-chat", "max_tokens": 32000, "temperature": 0.3,
            "messages": [{"role": "system",
                          "content": "你是资深金融量化数据工程顾问，回答用中文，"
                                     "给可执行的形状与判据，不要客套，不要给选项菜单。"},
                         {"role": "user", "content": Q}]}
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + k})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode())
    el = time.time() - t
    ch = resp["choices"][0]
    ans = ch["message"]["content"]
    fr = ch.get("finish_reason")
    print("elapsed=%.1fs finish=%s answer_chars=%d usage=%s" % (el, fr, len(ans), resp.get("usage")))
    if not ans.strip() or fr == "length":
        sys.exit("回复为空或被截断（finish=%s）=> 不落盘" % fr)
    out = Path("docs/audit-20261007/deepseek-a97b-landing-20261007.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    hdr = ("# DeepSeek 咨询（2026-10-07）：A97 残余行落地形状（第 4 步）\n\n"
           "- 时间：%s\n- 模型：deepseek-chat\n- 顾问回复 finish_reason=%s，%d 字符\n\n---\n\n"
           % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)))
    out.write_text(hdr + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
