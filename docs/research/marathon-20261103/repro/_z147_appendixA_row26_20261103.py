# -*- coding: utf-8 -*-
"""Z147 · 附录 A #26 从「转述」改成**现量实测**，并订正它里面一个**退化**读数。

## 为什么必须改（不是数字过期，是口径）
旧行：`llm_calls` **8479 行**；`latency_ms` **0 行**。
今天现量（2026-11-03 16:17，只读、5 个 `.db` 全扫）：
  · `llm_calls` = **10254 行**（涨了 ⇒ 旧数是时点快照，⛔ 不是常数）
  · `usage_json` 非空 = 10240/10254 = 99.86%（**比率三个月不动**，这一条是真稳的）
  · `agent_decisions` **总行数 = 0** ⇒ `latency_ms` 是 **0/0**
    ⚠ 「0 个非空」有两种机制：① 写了但值是空（= 写者缺字段）② **表里根本没有行**（= 那条通路没跑）
    ⇒ 旧行把它写成「latency_ms 0 行」，会被读成 ①；而今天实测是 ②（空表）⇒ **这是退化读数，判不了**。
  · `daily_briefings.llm_tokens` = **0/166 非空**（旧数 139 行 0 非空 ⇒ 行数涨、非空仍是 0 ✓ 真实缺口）

## 准则 32
所有数由本件**现查库**注入；表下的「实测 N + 转述 M」由 `_z146` 的 `classify()` **同一个函数**重算
（⛔ 不用两处各自算再「预测」相等）。

## 闸
① 行/注释锚点各恰好 1 处。② 分类闭合 == 28。③ 孤立 LF 不变。④ 写入走 tmp + `os.replace`。
"""
from __future__ import annotations
import importlib.util, os, pathlib, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
DB = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"


def load_z146():
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def measure() -> dict:
    c = sqlite3.connect(DB, uri=True)
    q = lambda s: c.execute(s).fetchone()[0]
    d = {
        "calls": q("select count(*) from llm_calls"),
        "usage_nn": q("select count(*) from llm_calls where usage_json is not null and usage_json<>''"),
        "ad_rows": q("select count(*) from agent_decisions"),
        "ad_lat_nn": q("select count(*) from agent_decisions where latency_ms is not null"),
        "db_rows": q("select count(*) from daily_briefings"),
        "db_tok_nn": q("select count(*) from daily_briefings where llm_tokens is not null"),
    }
    c.close()
    return d


def main() -> int:
    z = load_z146()
    d = measure()
    print("现量：", d)
    assert d["ad_rows"] == 0, "⛔ agent_decisions 不再是空表 ⇒ 本件的『退化』判语要重写，先停"

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")

    idx = [i for i, ln in enumerate(lines) if ln.startswith("| 26 |")]
    if len(idx) != 1:                                                        # ── 闸①
        print("⛔ 闸① #26 行命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    pct = 100.0 * d["usage_nn"] / d["calls"]
    lines[i] = ("| 26 | `llm_calls` **%d 行** · `usage_json` 非空 **%d/%d = %.2f%%**；"
                "`agent_decisions` **总行数 %d** ⇒ `latency_ms` **%d/%d（退化读数，⛔ 不是「量到 0」）**；"
                "`daily_briefings.llm_tokens` **%d/%d 非空** | 计数 |"
                " **本件 2026-11-03 16:1x 只读现量**（5 个 `.db` 全扫，仅 `market_data.db` 有该表） |"
                " %d / %d | — | ✅ 只读复算 | **实测（口径已订正，见下方 26 注）** |"
                % (d["calls"], d["usage_nn"], d["calls"], pct,
                   d["ad_rows"], d["ad_lat_nn"], d["ad_rows"],
                   d["db_tok_nn"], d["db_rows"], d["calls"], d["db_rows"]))

    # 26 注
    na = [k for k, ln in enumerate(lines) if ln.startswith("- **23 注（2026-11-03 16:1x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「23 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **26 注（2026-11-03 16:1x）**：旧行「`latency_ms` **0 行**」把两件事写成了一件 ——"
                 "① 写了但值为空 ② **表里根本没有行**。今日实测 `agent_decisions` **总行数 %d** ⇒ 是 ②："
                 "那条通路没跑过，所以这个 0 **⛔ 不能当「写者不写 latency」的证据**（那件事判不了）。"
                 "而 `usage_json` 那一条 **%d/%d = %.2f%%** 与 `daily_briefings.llm_tokens` **%d/%d** 是真的："
                 "前者一直写、后者一直不写。" % (d["ad_rows"], d["usage_nn"], d["calls"], pct,
                                                 d["db_tok_nn"], d["db_rows"]))

    out = "\r\n".join(lines)
    measured, relay = z.classify(lines)                                      # ── 闸②
    if len(measured) + len(relay) != 28:
        print("⛔ 闸② 分类未闭合：%d + %d ≠ 28" % (len(measured), len(relay))); return 2
    s = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(s) != 1:
        print("⛔ 闸① 汇总行命中 %d 次 ≠ 1" % len(s)); return 2
    s = s[0]
    lines[s] = ("⚠ **本表加总（由本件扫描状态列现算，⛔ 不沿用旧数字）：%d 行 = 实测 %d + 转述 %d**"
                "（%d+%d=%d）。" % (len(measured) + len(relay), len(measured), len(relay),
                                   len(measured), len(relay), len(measured) + len(relay)))
    lines[s + 1] = ("- **实测 %d 行**（%s）可直接进稿；⚠ 其中 **#15 只有「计数」是实测，文字版本未核**。"
                    % (len(measured), " · ".join(measured)))
    lines[s + 2] = ("- **转述 %d 行**（%s）在投稿前必须逐条重跑，或改写成「转引自 X、未复算」。"
                    % (len(relay), " · ".join(relay)))
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸③
        print("⛔ 闸③ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ 附录 A #26 已更新：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
