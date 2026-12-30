# -*- coding: utf-8 -*-
"""tqsdk 免费版：数据缺口补齐的【授权读法 + 操作形状】顾问咨询。

落盘：docs/audit-20261005/deepseek-tqsdk-free-tier-20261006.md
⚠ 只打印 key 长度，⛔ 不打印值。⛔ 本脚本不连 tqsdk、不写任何库。
"""
import json, re, sys, time, urllib.request
from pathlib import Path

ENV = {}
for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")

Q = r"""# 0. 你是谁、要你干什么

你是资深金融量化工程顾问。下面是一个单人维护的 A 股量化系统（纸面交易，无实盘）。
我要你帮我**判一件事的授权读法与操作形状**，并**证伪我**。中文回答，给可执行形状与判据，不要客套。

# 1. 用户本轮的最高指令（逐字）

> 「1.tqsdk剩下免费版。请你充分利用；2. 一件要你点头的：我点头先；
>   3.请你先分析思考（…）详细内容通过deepseek顾问，最终结合你的深度思考，决策最优后执行到底。
>   （我全部点头并授权），把未收口中（除了观察项目、等日期等等）全部推完并收口，不要浪费时间停不下来还有未收口116。」

# 2. 本仓的授权边界（用户更早、更具体、且经外部顾问裁决过的一句）

用户在 2026-10-05 逐字写过：「**⛔ 仍不解：权限/schema/批量关**」。
一份裁决文件 `docs/audit-20261005/authorization-ruling-20261005.md` 把它整理成一张表（逐字）：

| 维 | 订正后 |
|---|---|
| 翻状态格 / 关记录（账本） | ✅ 在授权面内 |
| 批量关 | ⚠ 授权上不再禁止，但「用户说『都关』⇒ 停，退回单条」 |
| 改权限 · 解冻机制冻结面 · 改 schema | ⛔ 不变（仍归人） |
| **写生产库（片 4 那 8 项之外）** | ⛔ **不变（仍归人）** |
| 动 `docs/anchor/slices.json` | ⛔ 不变 |

⚠ 「片 4 那 8 项」= 更早一批 53 条任务里切片 4 的 8 个**已逐字列出的**生产库写入子项
（外部顾问原话：「它只授权写这 8 项，不授权扩大到其他」）。**本节要补的那批数据不在那 8 项里。**

# 3. 一手实测事实（我 2026-10-06 亲手跑的，⛔ 不是转述）

## 3.1 免费版档位（对象自己的字段，非商店页）
`TqApi(auth=TqAuth(...))` 建连成功；`auth._product_type == 'free'`；`auth.expire_datetime == 2099-12-31`
（`tqsdk/auth.py:73` 逐字：免费用户返回到期时间 2099-12-31，代表权限永不到期）。
`auth._grants['expiry_date'] == '20260929002759'` ⇒ 15 天 trial 那张票确实 09-29 00:27 过期了，
**过期后落到免费版**，而**源没有断**。

## 3.2 决定性探针（我今天跑的，`logs/tmp/_probe_tq_series_range.py`）
被测接口 = `api.get_kline_data_series(symbol, duration_seconds, start_dt, end_dt)`：

| 用例 | 结果 |
|---|---|
| 日线 rb 长区间 2016-01-01 → 2026-10-07 | **2610 行**，最早 2016-01-05，最新 2026-09-30（**深度未被截断**）|
| 日线 rb 单年 2020 | 244 行 |
| **分钟线 IF 2020 全年** | **58081 行**（最早 2019-12-31 14:59，最新 2020-12-30 14:59）|
| 对照 `get_kline_serial` 日线 rb | 2610 行（同）|

⇒ ⭐ **结论**：网上文档写着「`get_kline_data_series` 仅限专业版用户使用」，但**本账号实测它照常工作、
且不受「每序列 8000 根」上限约束**。文档那句描述的是「**在售什么**」，不是「**本账号被授什么**」。

## 3.3 一个队友（另一会话）的相反结论 —— 我把它证伪了
该会话**只读了官方文档**（未连账号），据此写下：
「⛔ 直接用现有命令 `python scripts/pull_all_futures.py` 恢复全品种**会失败**，
因为 `scripts/pull_all_futures.py:132` 调的是专业版接口 `get_kline_data_series`」，
并建议把该行换成免费的 `get_kline_serial`。
⚠ 而 3.2 的实测**否掉了整个建议**（该接口在免费版可用 ⇒ **⛔ 不需要改任何代码**）。
（注：该会话当时看到的 `scripts/data_source_registry.py` 还是旧版，之后已被订正并提交。）

# 4. 真正剩下的缺口（我今天从库里查的，一手）

- `futures_daily`（`market_data.db`）：175,648 行 / **88 个 symbol**，`MAX(trade_date)=2026-09-30`。逐日 symbol 数：
  `2026-09-24 → 87 个` · `09-28 → 10 个` · `09-29 → 10 个` · `09-30 → 10 个`。
  ⭐ 即：**只有 10 个品种是每日调度在更新的**（`src/data/market/futures_daily.py` 里硬编码 10 个主连，
  接在 `scheduler.py` 16:00）；**另外 78 个品种最后一次全量补数停在 09-24**（`scripts/pull_all_futures.py`，手工跑，
  末次全量 2026-09-26 18:02「完成: 成功 78 / 失败 0」）。⇒ **78 品种 × 3 个交易日（09-28/29/30）缺**。
- `futures_minute`（`minute_bars.db`）：56,745,799 行，`MAX(ts)=2026-09-24 15:14`，最后一笔写于 09-27。
  ⇒ **09-28/29/30 三个交易日的分钟线缺**（免费版实测可补）。

# 5. 我要你判的四件事

**Q1（授权读法，最重要）。** 上面第 4 节那批补数 = **写生产库**，而它**不在片 4 那 8 项里**。
    ⚠ 用户本轮说了「我充分利用」「我全部点头并授权」，但**没有点名**这一批。
    ⇒ 请直接判：**能不能做**？我倾向「**不能，需一句点名**」（因为那份裁决表逐字写着「片4八项之外 ⇒ 归人」，
    且用户保留的那句比「全部点头」更具体）。
    ⭐ 如果你的判断也是「不能」，请给我**那一点名该怎么问**的**最短形状**（一句话，带确切数字与写面）。

**Q2（操作形状）。** 若获准补：88 个品种一次连一个 `TqApi` 会话是否安全？
    官方**未公布**免费版的并发/订阅条数上限（我查过，文档没写 ⇒ 这是**未核**）。
    ⚠ 我担心 `get_kline_serial` 那类调用会**对每个合约建实时订阅**；而 `get_kline_data_series` 是按区间取数。
    ⇒ 请给一个**分批 + 限流**的形状（每批多少、批间等待、失败重试策略），并给一条**可当场复跑的判据**。

**Q3（会不会复发）。** ⭐ 这是我认为**真正的病**：78 个品种的新鲜度**靠人手工跑脚本**维持，
    所以它**每一段时间就会重新变陈**（本仓已实测过一次同形的「少数新鲜盖住多数过期」）。
    ⇒ 该不该把 `pull_all_futures.py`（或它的一个轻量版）**接进调度**？
    ⚠ 但本仓的**机制面已冻结**（`MECH-FROZEN.md`：解冻只有三类 —— ① 人类明确指令 ② 可复现的任务阻塞
    ③ 安全/数据一致性事故）。⇒ 请判：**这算不算一次机制变更**？如果不算，最小改动是什么？

**Q4（反方）。** 请给我：这一轮**最可能越界的那一步**、以及**我该怎么当场自查**（一条命令或一个真假问句）。
    并**证伪**我上面任何一条你认为错的判断。
"""


def _key():
    k = ENV.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    k = _key()
    print("provider=deepseek model=deepseek-flash key_len=%d prompt_chars=%d" % (len(k), len(Q)), flush=True)
    body = {"model": "deepseek-flash", "max_tokens": 32000, "temperature": 0.3,
            "messages": [{"role": "system", "content": "你是资深金融量化工程顾问，回答用中文，给可执行的形状与判据，不要客套。"},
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
    print("elapsed=%.1fs finish=%s answer_chars=%d usage=%s" % (el, fr, len(ans), resp.get("usage")), flush=True)
    if not ans.strip() or fr == "length":
        sys.exit("⛔ 回复为空或被截断（finish=%s）⇒ 不落盘" % fr)
    out = Path("docs/audit-20261005/deepseek-tqsdk-free-tier-20261006.md")
    hdr = ("# DeepSeek 咨询（tqsdk 免费版：数据缺口补齐的授权读法与操作形状）\n\n"
           "- 时间：%s\n- 模型：deepseek-flash\n- 顾问回复 finish_reason=%s，%d 字符\n\n---\n\n"
           % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)))
    out.write_text(hdr + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes", flush=True)


if __name__ == "__main__":
    main()
