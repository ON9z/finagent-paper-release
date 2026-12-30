# -*- coding: utf-8 -*-
"""5,999 行「无分母」的落地形状 —— 用户问「维持 fillna(0) 还是 五列 NULL + 第三态 MISSING」。

落盘：docs/audit-20261007/deepseek-a97-nodenom-20261007.md
⚠ 只打印 key 长度，⛔ 不打印值；提问不含凭据、不含账本正文。
⚠ 喂进去的每条事实都在本仓当天实测过（含对上一份咨询里一句不精确表述的订正）。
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

Q = r"""# 0. 你的角色

资深量化数据工程顾问。**只回答下面四个裁决 + 一个落地形状**。
⛔ 不要复述我的话、⛔ 不要客套、⛔ 不要给选项菜单让我挑、⛔ 不要"建议先调研"。
每条结论都要能被一行 SQL 或一个断言脚本验证。

# 1. 一句话背景

单人维护的 A 股量化仓（SQLite）。表 `money_flow_daily(symbol,date,main_net,super_large,large,medium,small)`，
**五列都是"占成交额的百分比(%)"**，不是金额。分母取自另一张表 `stock_daily.amount`（成交额，元）。
下游消费者 = 每周重训的 ML 因子 + 回测。**没有实时交易在下单读它**。

# 2. 今天实测的事实（全部一手、可复跑）

**(A) 我这轮已回补完的那批：** 窗口 `date>='2026-05-01'` 共 703,687 行，其中"口径≠DECIMAL"命中 18,147 行
（那个谓词是**上界**，不是缺陷数）。实跑只改了 **186 行**（含"源无此日 / 源全0 / 值相同"三类跳过）。
**剩下 5,999 行是"算不出百分比"的**（无分母）。

**(B) ⚠ 我上一份咨询里把这 5,999 行写成了"stock_daily 里没有该 (code,date) 行"——不精确。今天逐行核过：**
- **998 行** = `stock_daily` 确实**没有**该 (code,date) 行；
- **5,001 行** = `stock_daily` **有行**，`open/high/low/close/volume` **全在**，
  **只有 `amount` 与 `turnover` 两列是 NULL**（同一行两列同时缺）。

**(C) 这不是 ETF 专属，也不是源侧没有。**
- 抽到的普通股 `000807`（云铝股份）窗口 104 个交易日里 **87 天** `amount` 为 NULL；
  `159653`（ETF）同样 87 天。缺的日子**集中在 2026-05-06 .. 2026-09-04**，`2026-09-07` 起两列都有值。
- 源侧**给**这个数：东财 `push2his` 日线（`secid` 带市场前缀，`fqt=0`）对 **8/8** 只都返回了成交额，
  其中 4 只是 ETF（159653/159804/159965/159642）、4 只是普通股（000807/000809/002063/002064）。
  例：`159009 2026-06-01 ⇒ 成交量 42882 手 / 成交额 4,834,692.738 元`。

**(D) 本地替代分母我测过，判它不可用：**
`stock_daily_qfq.amount` 与 `stock_daily.amount` 在重叠的 654,018 个 (code,date) 上
**只有 82.784% 逐值相同，17.216% 不同**；连**答案已知的点** 600519/2026-09-30 都对不上
（4,793,480,703.9 vs 4,797,246,636.0，差 ~0.08%）。⇒ 它是**另一套数**，不是同一分母的另一份拷贝。

**(E) 下游现在怎么吃"缺失"：**
`_fetch_real_money_flow_values` 里 `fillna(0)`，且"缺没缺"是靠 **`(col==0)`** 反推的
（记忆库把它登记为**已知局限、暂不改**：真值为 0 与"无数据"混同）。
⇒ 也就是说：**今天"缺失"在下游被当成"净流入=0"这个真值在用。**

**(F) 表没有"口径列 / 来源列"。** 仓里有一个纯函数按**形状**判口径，它的 `DECIMAL` 语义
**只等于"确定不是整百分点"，不声称来源**（它 docstring 逐字这么写）。它现在的三态是
`DECIMAL / LEGACY / UNKNOWN`，**没有第四个"未知/缺失"态**。
⚠ 且我实测：ETF 那种"主力三列恒 0、中/小非 0"的形状，**即使分母齐了也仍被判成 `UNKNOWN`**
（因为该函数把"三列整数 + 加和成立"一律归为可疑，ETF 真值正好长这样）。
仓里计划书把"口径不可见"列为 **C 档结构缺口**，并写「正解 = 让口径进入消费者视野，
⚠ 而这一步 = 改 schema / 改机制 ⇒ **归用户**」。

**(G) 用户的原话（二选一，要我答"哪个更好"）：**
> 「是维持已登记的 fillna(0) 取舍，还是改成「五列 NULL + 口径纯函数加第三态 MISSING」？二者哪个更好？」
⚠ 本仓有一条明文规矩：**能从"系统当前阶段 + 已有设计"推出唯一答案的，⛔ 不许回去问用户，自己判并写明依据。**

# 3. 我要你裁的（逐条给唯一结论）

**Q1（主裁决）：** 既然 5,001/5,999（83.4%）是"我们自己的 `stock_daily` 少了 `amount` 这一列"的
**本地字段缺口**，而源侧给这个数、且回补它**不改任何语义**（分母补齐后这 5,001 行就能算出
和其余 685,654 行**同一口径**的百分比）——**"先把 `stock_daily.amount` 从源补上"是否应当
排在用户问的那个二选一【之前】？** 还是说我有反向理由漏了（例如：补 `stock_daily` 是另一条数据路，
会引出新的口径/一致性风险，不该为这 5,999 行去动它）？请给结论，不要给"视情况"。

**Q2（残余）：** 回补分母之后仍会有**算不出**的行（998 行无 `stock_daily` 行 + 源侧也没数的）。
对这些行，二选一：**(a) 维持现状**（保持已登记的 `fillna(0)` 语义，下游继续把它读成 0）
还是 **(b) 五列置 NULL + 口径纯函数加第三态 `MISSING`**？请判，并说明若选 (b)，
**"下游把 NULL 读成 0"这个已登记的行为，靠什么保证它真的改了**（⛔ 我不要再加一道只写在文档里的规矩）。

**Q3（形状的粒度）：** 那个纯函数该加**一个**第三态 `MISSING`，还是**两个**
（`MISSING`=无分母/无数据 与 `EXOTIC`/`ETF_SIGNATURE`=源就是"主力三列 0、中/小有值"）？
判据是什么？（我倾向两个，理由是"算不出"和"算得出但这形状天生如此"是两回事，
混成一个态会让 C 档那个结构缺口继续不可见。请判对错。）

**Q4（落地形状 + 判据）：** 给我一个**最小**的落地形状（改哪几处、每处改什么），
以及**每处各一条**能一行跑完、且**在什么输入下会变红**的断言。
⚠ 特别要求：断言必须**双向** —— 既要证明"该写的写了"，也要证明"该拦的拦了"。
⚠ 若你认为这件事**根本不该现在做**，直接说"不做"，并给出"什么条件下才该做"。

# 4. 我不要的东西

⛔ 不要"建议做一次全面审计"这类无边界动作；⛔ 不要"可以考虑 A/B/C"；⛔ 不要重述我的事实。
"""


def _key():
    k = ENV.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    k = _key()
    print("provider=deepseek model=deepseek-flash  key_len=%d  prompt_chars=%d" % (len(k), len(Q)))
    body = {"model": "deepseek-flash", "max_tokens": 32000, "temperature": 0.3,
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
        sys.exit("回回复为空或被截断（finish=%s）=> 不落盘" % fr)
    out = Path("docs/audit-20261007/deepseek-a97-nodenom-20261007.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    hdr = ("# DeepSeek 咨询（2026-10-07）：无分母行的落地形状\n\n"
           "- 时间：%s\n- 模型：deepseek-flash\n- 顾问回复 finish_reason=%s，%d 字符\n\n---\n\n"
           % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)))
    out.write_text(hdr + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
