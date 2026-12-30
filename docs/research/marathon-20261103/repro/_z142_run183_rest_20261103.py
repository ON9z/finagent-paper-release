# -*- coding: utf-8 -*-
"""Z142 · 执行 `_z142_prereg_183_expansion_20261103.md`：把 §10.49 那条测量**补满覆盖**。

⚠ 对象 = 183 道「换工具」里，**不在** §10.49 那 13 个词上的 **70 道**（17 对俗名/申万一级）。
⚠ 判决口径**逐字来自本件自己的预注册**（写于 18:01 那次跑之前）：
      ≥ 14 / 17 ⇒ 尺子过严（那 70 道改判）
      ≤  7 / 17 ⇒ 模型错成立
      8 – 13    ⇒ 判不了（⛔ 不许二选一）
⛔ **本臂与 13 词臂 ⛔ 不许相加、⛔ 不许合并**（分母 70 vs 113，合并即造数）。

## 闸
① 当前时刻必须 ≥ 18:00（峰会障：⛔ 峰时窗不出网）。
② 预注册文件的 sha256 必须与登记的逐字一致（整份文件；口径被改一个字节 ⇒ 红）。
③ `_z128` 修正件 2 的 limit（1000/1000）必须与文档正文一致（文档是权威、代码是被测对象）。
④ 每个行业在库里必须 ≥1 行，**且**行数 ≤ limit（双向：对「被截断」那一侧也红）。
⑤ ⭐ **对象自证**：从数据里独立重算「不属于 13 词的换工具错题」，必须**恰好 17 对 / 70 道**，
   且与本件 `TERMS` **集合相等** —— ⛔ 否则我量的是另一批题而不自知。
"""
from __future__ import annotations
import datetime, hashlib, json, pathlib, re, sqlite3, sys, time, traceback

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "logs" / "tmp" / "_mc4"))
OUT = REPO / "logs" / "tmp" / "_mc4" / "_z142_run183_rest_20261103.json"
# ⚠ 预注册件住在 `docs/`（⛔ 不是 `logs/tmp/` —— 那目录被 git-ignore，一次清理就没了）。
PREREG = REPO / "docs" / "research" / "marathon-20261103" / "PREREG-183-EXPANSION-20261103.md"
PREREG_SHA16 = "e903a7a0ff60ce17"
AMEND2 = REPO / "logs" / "tmp" / "_mc4" / "_z128_prereg_amend2_limits_20261103.md"
AMEND2_SHA16 = "dab1fd13e6354982"
ALT_LIMIT = 1000
GOLD_LIMIT = 1000

TERMS = [("中药", "医药生物"), ("保险", "非银金融"), ("光伏", "电力设备"), ("券商", "非银金融"),
         ("整车", "汽车"), ("新能源", "电力设备"), ("服装", "纺织服饰"), ("机床", "机械设备"),
         ("电商", "商贸零售"), ("电池", "电力设备"), ("白酒", "食品饮料"), ("芯片", "电子"),
         ("装修", "建筑装饰"), ("软件", "计算机"), ("酒类", "食品饮料"), ("锂矿", "有色金属"),
         ("面板", "电子")]
EXPECT_PAIRS = 17
EXPECT_ITEMS = 70


def jac(a: set, b: set) -> float:
    return 0.0 if not a and not b else len(a & b) / len(a | b)


def self_check_object() -> tuple[set, int]:
    """⭐ 闸⑤：从数据独立重算对象集（⛔ 不信 TERMS 是我写的）。"""
    import importlib.util
    s = importlib.util.spec_from_file_location(
        "_z136x", REPO / "logs" / "tmp" / "_mc4" / "_z136_sec1052_representativeness_20261103.py")
    z = importlib.util.module_from_spec(s)
    s.loader.exec_module(z)
    H = z.H
    T = {}
    for ln in (H / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln:
            r = json.loads(ln)
            T[r["id"]] = r
    TR = {x["id"]: x for x in json.loads(
        (H / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}
    S = set(z.THIRTEEN)
    n = 0
    pairs = set()
    for i, t in T.items():
        sl = t.get("slots") or {}
        if not sl.get("industry") or not sl.get("sw") or sl["industry"] == sl["sw"]:
            continue
        if sl["industry"] in S or z.ok(TR[i]):
            continue
        if z.mode(TR[i].get("why") or "") == "换工具":
            pairs.add((sl["industry"], sl["sw"]))
            n += 1
    return pairs, n


def main(argv: list[str]) -> int:
    check_only = "--check-only" in argv
    now = datetime.datetime.now()
    if now.hour < 18 and not check_only:                                     # ── 闸①
        print("⛔ 闸① 现在是 %s，⚠ 峰时窗内不出网 ⇒ ⛔ 不跑" % now.strftime("%H:%M"), flush=True)
        return 2

    _h = hashlib.sha256(PREREG.read_bytes()).hexdigest()[:16]
    if _h != PREREG_SHA16:                                                   # ── 闸②
        print("⛔ 闸② 预注册 sha256 = %s ≠ 登记 %s ⇒ 口径被改过" % (_h, PREREG_SHA16), flush=True)
        return 2

    if hashlib.sha256(AMEND2.read_bytes()).hexdigest()[:16] != AMEND2_SHA16:  # ── 闸③a
        print("⛔ 闸③ 修正件 2 哈希不符 ⇒ 前置条件被改过", flush=True)
        return 2
    _t = AMEND2.read_bytes().decode("utf-8")
    for _name, _cur in (("ALT_LIMIT", ALT_LIMIT), ("GOLD_LIMIT", GOLD_LIMIT)):
        _m = re.search(r"%s = (\d+)" % _name, _t)
        if not _m or int(_m.group(1)) != _cur:                               # ── 闸③b
            print("⛔ 闸③ `%s` 代码 %d 与修正件 2 正文不一致 ⇒ 截断缺陷没被修掉" % (_name, _cur),
                  flush=True)
            return 2
    print("✅ 闸③ limit = ALT %d / GOLD %d（取自修正件 2 正文）" % (ALT_LIMIT, GOLD_LIMIT), flush=True)

    pairs, n_items = self_check_object()                                     # ── 闸⑤
    if pairs != set(TERMS) or n_items != EXPECT_ITEMS or len(pairs) != EXPECT_PAIRS:
        print("⛔ 闸⑤ 对象不符：数据里 %d 对 / %d 道；本件 TERMS %d 对；差的 = %r"
              % (len(pairs), n_items, len(TERMS),
                 sorted(set(TERMS) ^ pairs)[:6]), flush=True)
        return 2
    print("✅ 闸⑤ 对象自证：%d 对 / %d 道（与预注册逐对相同）" % (len(pairs), n_items), flush=True)

    _c = sqlite3.connect("file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    _sizes = []
    try:
        for term, sw in TERMS:
            n = _c.execute("select count(*) from stocks where industry_sw_l1=?", (sw,)).fetchone()[0]
            if n < 1:                                                        # ── 闸④a
                print("⛔ 闸④ 申万一级 `%s` 在库里 0 行（词 `%s`）⇒ 该侧集合为空，判不了"
                      % (sw, term), flush=True)
                return 2
            _sizes.append((term, sw, n))
    finally:
        _c.close()
    _tiny = min(ALT_LIMIT, GOLD_LIMIT)
    _mx = max(_sizes, key=lambda x: x[2])
    if _mx[2] > _tiny:                                                       # ── 闸④b
        print("⛔ 闸④b 最大行业 `%s`=%d > limit %d ⇒ 仍会截断，J 被压死" % (_mx[1], _mx[2], _tiny),
              flush=True)
        return 2
    print("✅ 闸④ %d 个行业非空（%d–%d 只），最大 %d ≤ limit %d"
          % (len(_sizes), min(x[2] for x in _sizes), _mx[2], _mx[2], _tiny), flush=True)

    if check_only:
        print("✅ --check-only：闸① 被跳过，闸②③④⑤ 全绿 ⇒ ⛔ 未调用任何工具、未出网", flush=True)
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
        # ⚠ 预注册 §6 第 2 条：调用失败的词，J 是空集比值 ⇒ 记「判不了」，⛔ 不许当 0 计入「模型错」
        rec["call_failed"] = ("alt_error" in rec) or ("gold_error" in rec)
        rec["jaccard"] = None if rec["call_failed"] else round(
            jac(set(rec["alt_codes"]), set(rec["gold_codes"])), 4)
        rows.append(rec)
        print("%-6s → %-6s alt=%-4d(%s) gold=%-4d  J=%s"
              % (term, sw, rec.get("alt_n", -1), ",".join(rec["alt_sources"]),
                 rec.get("gold_n", -1),
                 "**判不了（调用失败）**" if rec["call_failed"] else "%.3f" % rec["jaccard"]),
              flush=True)

    if len(rows) != EXPECT_PAIRS:                                            # ── 闸③
        print("⛔ 只有 %d 个词有结果行 ≠ %d" % (len(rows), EXPECT_PAIRS), flush=True)
        return 2
    hit = sum(1 for r in rows if r["jaccard"] is not None and r["jaccard"] >= 0.8)
    unj = sum(1 for r in rows if r["jaccard"] is None)
    verdict = ("尺子过严（那 70 道改判）" if hit >= 14
               else ("模型错成立" if hit <= 7 else "判不了"))
    layers = sorted({s for r in rows for s in r.get("alt_sources", [])})
    print("\nJ ≥ 0.8 的词：%d / %d（另 %d 个调用失败 · 判不了）⇒ **%s**"
          % (hit, len(rows), unj, verdict))
    print("来源层：%s" % layers)
    if "问财" not in layers:
        print("⚠ 全部未命中第 1 层 ⇒ 作用域降级为「**本部署**」（预注册 §4）")
    print("⛔ 本臂 ⛔ 不许与 13 词臂（113 道）相加或合并 —— 两个分母。")

    OUT.write_bytes(json.dumps(
        {"run_at": now.strftime("%Y-%m-%d %H:%M:%S"), "prereg_sha16": _h,
         "terms": rows, "n_jaccard_ge_0.8": hit, "n_unjudged": unj,
         "n_words": len(rows), "items_covered": n_items,
         "verdict": verdict, "source_layers": layers,
         "elapsed_s": round(time.time() - t0, 1)},
        ensure_ascii=False, indent=1).encode("utf-8"))
    print("→ 落盘 %s（%d B）" % (OUT.name, OUT.stat().st_size))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception:
        traceback.print_exc()
        sys.exit(3)
