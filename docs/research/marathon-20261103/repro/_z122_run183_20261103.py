# -*- coding: utf-8 -*-
"""Z122 · 执行 §10.49 预注册的那次测量：13 个俗名，两种工具，按代码集合比。

⚠ **判决口径逐字来自 §10.49（预注册，写于 2026-11-03 15:40）**：
    ≥10/13 个词 Jaccard ≥ 0.8 ⇒ 尺子过严（那 183 道改判）
    ≤6/13                     ⇒ 模型错成立
    7–9                       ⇒ 判不了（⛔ 不许二选一）

⚠ **本件不写任何判决到论文**：只出 JSON + 控制台表。写论文由下一步单独做，
   且必须逐字引用预注册文本（sha256 见 §10.49(e)）。

## 硬约束
· 出网（第 1/2 层是远端）⇒ 只在 18:00 之后跑；本件自己也会再挡一次（见 gate ①）。
· 生产库只读；⛔ 不改 `evals/**` / `src/**`。
· 每次调用记 `source_label`（问财 / 妙想 / 本地），作用域降级规则见 §10.49(c) 第 2 条。

## 闸
① 当前时刻必须 ≥ 18:00（否则 ⛔ 不跑：峰时窗）。
② 预注册文件的 sha256 必须与 §10.49 里登记的一致（否则口径被改过 ⇒ 红）。
③ 13 个词逐个必须有结果行（⛔ 不许静默丢词）。
"""
from __future__ import annotations
import datetime, hashlib, json, pathlib, re, sys, time, traceback

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(REPO))
OUT = REPO / "logs" / "tmp" / "_mc4" / "_z122_run183_20261103.json"
PREREG = REPO / "logs" / "tmp" / "_mc4" / "_z121_prereg_183_amendment_20261103.md"
PREREG_SHA16 = "928aa72f1b9c669a"

# ⚠ 修正件 2（见 `_z128_prereg_amend2_limits_20261103.md`，写于结果产生之前）：
#   两侧 limit 抬到 1000。原值 100/200 会把 J 压成「≤6/13 只可能是模型错」的**恒假尺子**。
AMEND2 = REPO / "logs" / "tmp" / "_mc4" / "_z128_prereg_amend2_limits_20261103.md"
AMEND2_SHA16 = "dab1fd13e6354982"
ALT_LIMIT = 1000
GOLD_LIMIT = 1000

TERMS = [("信创", "计算机"), ("锂电", "电力设备"), ("固废", "环保"), ("游戏", "传媒"),
         ("燃气", "公用事业"), ("特钢", "钢铁"), ("化妆品", "美容护理"), ("光模块", "通信"),
         ("农药", "基础化工"), ("城商行", "银行"), ("多元化企业", "综合"), ("炼化", "石油石化"),
         ("生猪", "农林牧渔")]


def jac(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def main(argv: list[str]) -> int:
    check_only = "--check-only" in argv
    now = datetime.datetime.now()
    if now.hour < 18 and not check_only:                                     # ── 闸①
        print("⛔ 闸① 现在是 %s，⚠ 峰时窗内不出网 ⇒ ⛔ 不跑" % now.strftime("%H:%M"), flush=True)
        return 2
    # ⚠ 哈希的对象是**正文**（⛔ 不是整份文件）：Z121 在正文末尾追加了 `sha256 = ...` 那一行，
    #   整份文件的哈希必然与登记值不同。这里按标记行切出正文、把 CRLF 还原成 LF 再哈希。
    _b = PREREG.read_bytes()
    _i = _b.find(b"\r\n---\r\n\r\n**\xe9\xa2\x84\xe6\xb3\xa8\xe5\x86\x8c\xe6\x96\x87\xe6\x9c\xac sha256")
    if _i < 0:
        print("⛔ 闸② 预注册文件里找不到正文/哈希分界标记", flush=True); return 2
    h = hashlib.sha256(_b[:_i].replace(b"\r\n", b"\n")).hexdigest()[:16]
    if h != PREREG_SHA16:                                                    # ── 闸②
        print("⛔ 闸② 预注册 sha256 = %s ≠ 登记的 %s ⇒ 口径被改过" % (h, PREREG_SHA16), flush=True)
        return 2

    # ⚠ 闸③（修正件 2）：**文档是权威、代码是被测对象** —— limit 的值从 `_z128` 正文里**读出来**再比，
    #   ⛔ 不是拿代码和自己比（那样是恒真判据）。
    #   反控：改回 100/200 ⇒ 红；改 `_z128` 任一个字节 ⇒ 红（哈希）。
    if not AMEND2.exists():
        print("⛔ 闸③ 修正件 2 不存在：%s" % AMEND2, flush=True); return 2
    _h2 = hashlib.sha256(AMEND2.read_bytes()).hexdigest()[:16]
    if _h2 != AMEND2_SHA16:                                                  # ── 闸③a
        print("⛔ 闸③ 修正件 2 的 sha256 = %s ≠ 登记 %s ⇒ 前置条件被改过" % (_h2, AMEND2_SHA16), flush=True)
        return 2
    _t = AMEND2.read_bytes().decode("utf-8")
    for _name, _cur in (("ALT_LIMIT", ALT_LIMIT), ("GOLD_LIMIT", GOLD_LIMIT)):
        _m = re.search(r"%s = (\d+)" % _name, _t)
        if not _m:                                                           # ── 闸③b
            print("⛔ 闸③ 修正件 2 正文里找不到 `%s = <数>` ⇒ 文档与代码漂移" % _name, flush=True); return 2
        if int(_m.group(1)) != _cur:
            print("⛔ 闸③ 代码 %s=%d ≠ 修正件声明的 %s ⇒ 截断缺陷没被修掉"
                  % (_name, _cur, _m.group(1)), flush=True); return 2
    print("✅ 闸③ 修正件 2 哈希一致 · limit = ALT %d / GOLD %d（两值取自修正件正文）"
          % (ALT_LIMIT, GOLD_LIMIT), flush=True)

    # ⚠ 闸④（**跑之前**加，⛔ 不改预注册的判决阈值）：13 个申万一级名必须**在库里各有 ≥1 行**，
    #   否则那一侧的集合为空 ⇒ 该词的 Jaccard 是 0/0 的伪值，⛔ 会被读成「模型错」。
    #   实测（2026-11-03 15:46，只读）：13 个名全部存在，行数 20–410。
    import sqlite3
    _c = sqlite3.connect("file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    _sizes = []
    try:
        for term, sw in TERMS:
            n = _c.execute("select count(*) from stocks where industry_sw_l1=?", (sw,)).fetchone()[0]
            if n < 1:
                print("⛔ 闸④ 申万一级 `%s` 在库里 0 行（词 `%s`）⇒ 该侧集合为空，判不了" % (sw, term),
                      flush=True)
                return 2
            _sizes.append((term, sw, n))
    finally:
        _c.close()
    # ⚠ 闸④b（**双向**）：limit 必须真的罩得住最大的那个行业，否则截断缺陷又回来了。
    #   ⛔ 只查「≥1 行」是单向的 —— 它对着「被截断」那个方向失明（准则 05）。
    _tiny = min(ALT_LIMIT, GOLD_LIMIT)
    _mx = max(_sizes, key=lambda x: x[2])
    if _mx[2] > _tiny:
        print("⛔ 闸④b 最大行业 `%s`=%d 只 > limit %d ⇒ 仍会截断，J 被压死" % (_mx[1], _mx[2], _tiny),
              flush=True)
        return 2
    print("✅ 闸④ %d 个行业全部非空（%d–%d 只），且最大 %d ≤ limit %d"
          % (len(_sizes), min(x[2] for x in _sizes), _mx[2], _mx[2], _tiny), flush=True)
    if check_only:
        print("✅ --check-only：闸①（峰时窗）被跳过，闸②③④ 全绿 ⇒ ⛔ 未调用任何工具、未出网", flush=True)
        return 0

    from src.agent.tools.iwencai_query import query_iwencai_stocks
    from src.agent.tools.knowledge_query import get_industry_stocks

    rows, t0 = [], time.time()
    for term, sw in TERMS:
        rec = {"term": term, "sw": sw}
        try:
            a = time.time()
            alts = query_iwencai_stocks(query="%s 行业股票" % term, limit=ALT_LIMIT) or []
            rec["alt_ms"] = int((time.time() - a) * 1000)
            rec["alt_n"] = len(alts)
            rec["alt_sources"] = sorted({str(x.get("source_label")) for x in alts}) or ["<空>"]
            rec["alt_codes"] = sorted({str(x.get("code")).zfill(6) for x in alts if x.get("code")})
        except Exception as e:
            rec["alt_error"] = "%s: %s" % (type(e).__name__, e)
            rec["alt_codes"] = []
        try:
            b = time.time()
            gold = get_industry_stocks(industry=sw, limit=GOLD_LIMIT) or []
            rec["gold_ms"] = int((time.time() - b) * 1000)
            rec["gold_n"] = len(gold)
            rec["gold_codes"] = sorted({str(x.get("code")).zfill(6) for x in gold if x.get("code")})
        except Exception as e:
            rec["gold_error"] = "%s: %s" % (type(e).__name__, e)
            rec["gold_codes"] = []
        # ⚠ **修正件 3（2026-11-03 16:1x，写于本臂**跑之前**）**：调用抛异常时，两侧集合里
        #   至少一侧是**空的伪集**（`except` 分支把 codes 置 `[]`）⇒ `jac()` 返回 0.0，
        #   而那会被读成「量到了，且是坏的」—— 与「模型错」同一个数、同一条通路。
        #   ⇒ 与 `_z142` 的预注册 §6 同规矩：**调用失败 ⇒ jaccard = None ⇒ 判不了**，
        #   ⛔ 不许当 0 计入「模型错」（「空」里混着两种机制，见 work-style-empty-conflates-two-mechanisms）。
        #   ⚠ 本修改**只动失败分支**：成功调用的估计量一个字没变，判决阈值 ≥10/13 · ≤6/13 一个字没变。
        rec["call_failed"] = ("alt_error" in rec) or ("gold_error" in rec)
        rec["jaccard"] = (None if rec["call_failed"]
                          else round(jac(set(rec["alt_codes"]), set(rec["gold_codes"])), 4))
        rows.append(rec)
        print("%-8s → %-6s alt=%-4d(%s) gold=%-4d  J=%s"
              % (term, sw, rec.get("alt_n", -1), ",".join(rec.get("alt_sources") or ["<空>"]),
                 rec.get("gold_n", -1),
                 "**判不了（调用失败）**" if rec["call_failed"] else "%.3f" % rec["jaccard"]),
              flush=True)

    if len(rows) != 13:                                                      # ── 闸③
        print("⛔ 闸③ 只有 %d 个词有结果" % len(rows), flush=True); return 2
    hit = sum(1 for r in rows if r["jaccard"] is not None and r["jaccard"] >= 0.8)
    verdict = "尺子过严（那 183 道改判）" if hit >= 10 else ("模型错成立" if hit <= 6 else "判不了")
    unj = sum(1 for r in rows if r["jaccard"] is None)
    layers = sorted({s for r in rows for s in r.get("alt_sources", [])})
    print("\nJ ≥ 0.8 的词：%d / 13（另 %d 个调用失败 · 判不了）⇒ **%s**" % (hit, unj, verdict))
    if unj:
        print("⚠ %d 个词**没量到**：%s" % (unj, ", ".join(r["term"] for r in rows if r["jaccard"] is None)))
    print("来源层：%s" % layers)
    if "问财" not in layers:
        print("⚠ 全部未命中第 1 层 ⇒ 作用域降级为「**本部署**」（§10.49(c) 第 2 条）")

    OUT.write_bytes(json.dumps(
        {"run_at": now.strftime("%Y-%m-%d %H:%M:%S"), "prereg_sha16": h,
         "terms": rows, "n_jaccard_ge_0.8": hit, "n_unjudged": unj, "verdict": verdict,
         "source_layers": layers, "elapsed_s": round(time.time() - t0, 1)},
        ensure_ascii=False, indent=1).encode("utf-8"))
    print("→ 落盘 %s（%d B）" % (OUT.name, OUT.stat().st_size))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception:
        traceback.print_exc()
        sys.exit(3)
