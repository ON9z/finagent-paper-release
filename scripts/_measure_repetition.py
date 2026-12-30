"""量「我自己有多大比例在重复陈述」—— **先量再改**（准则 01）。

## 为什么要这个文件

用户 2026-09-23 的原话：**「'蒸馏已判不做'，第二次出现了！你记忆已经混乱了」**。
我当时的诊断（写进了 `finagent-distillation-verdict-not-yet.md` §三）是：

> 我的消息是**自足的** ⇒ 被问到就**重铺全部支撑材料** ⇒ 重铺与上次**字面高度相似**
> ⇒ 读起来像「他又发现了一遍」 ⇒ 真相是**我只是在复述**。

⚠ **但那只是「机制假说」，不是实测**。在拿它去造 Stop 钩子之前必须先回答两个问题：
  - ① **重复有多频繁？** —— 是 1 次/千条，还是 1 次/十条？（频率决定「钩子」还是「索引」）
  - ② **阈值 0.30 从哪来？** —— 不校准就写死 = 准则「判据先校准」的实伤。

⚠ 与 `work-style-instrument-calibration-first` / 准则 16（代理量双向错）同族：
  **「Jaccard > 0.3 算重复」这句话本身是个判据，而判据在用它之前必须先看它的分布。**

## 用法

    python -X utf8 scripts/_measure_repetition.py <transcript.jsonl> [--window 300] [--min-chars 200]
    python -X utf8 scripts/_measure_repetition.py --all          # 全部 transcript

## 输出（全部是**实测**，不是推断）

  §1 语料统计       —— 有多少条助手消息 / 多少条够长
  §2 J 分布         —— **校准用**：中位数 / 分位数 / 各阈值上的对数
  §3 高 J 对 Top40  —— 时间戳 + J + 共同 n-gram 摘要
  §4 判决句重复     —— 含判决词的句子，按「话题指纹」聚簇，报 **出现 >=2 次** 的簇
  §5 诚实边界       —— 窗口/抽样限制，**明写**

## ⚠ 已知局限（**写在最前面，不是写在最后**）

  - 只比 **窗口内**（默认相邻 300 条）的对 ⇒ ⚠ **跨大半个会话的重复会漏**
    （刻意如此：全量 O(n²) 在 4000 条上要跑很久，而用户抱怨的那次是 **3 分钟之隔**）
  - 归一化只做「去空白 + 转小写 + 去标点」⇒ 改写式复述（换词不换意）**测不到**
  - 这是个**量具**，不是**守卫**。它不改任何东西。
"""

from __future__ import annotations

import argparse
import json
import pathlib as P
import re
import sys
import unicodedata
from collections import Counter, defaultdict

TR_DIR = P.Path.home() / ".claude" / "projects" / "C--Users-<USER>"

# 判决词：与 `defect_claim_gate` / 总账的词汇表**故意不同** ——
# 那两道闸管「不许下的断言」，这里管「我已下过的裁决」。
VERDICT_WORDS = (
    "判死", "已判", "裁了", "裁决", "不做", "已修", "已挂", "待裁", "待办",
    "收口", "FAIL", "PASS", "判为", "已核", "已验", "不作", "否决", "证伪",
)
_VERDICT_RE = re.compile("|".join(VERDICT_WORDS), re.IGNORECASE)

_PUNCT = re.compile(r"[\s　]+")
_STRIP_CHARS = "`*#>|-─═│┌┐└┘├┤·•「」『』【】《》（）()[]{}:：;；,，.。!！?？\"'“”‘’"


def norm(s: str) -> str:
    """归一化：NFKC + 去空白 + 转小写。⚠ **保留标点会更好** —— 但标点噪声大，先粗。"""
    s = unicodedata.normalize("NFKC", s)
    s = _PUNCT.sub("", s)
    return s.lower()


def shingles(s: str, n: int = 3) -> set[str]:
    return {s[i:i + n] for i in range(len(s) - n + 1)} if len(s) >= n else {s}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def load_msgs(path: P.Path) -> list[dict]:
    """抽助手文本消息。⚠ 判据与三个分片队员**同一套**（他们也是这么抽的）。"""
    out: list[dict] = []
    with path.open(encoding="utf-8", errors="replace") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if d.get("type") != "assistant":
                continue
            msg = d.get("message") or {}
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            txt = "".join(c.get("text", "") for c in content
                          if isinstance(c, dict) and c.get("type") == "text")
            if not txt.strip():
                continue
            out.append({"ts": (d.get("timestamp") or "")[:19], "text": txt,
                        "norm": norm(txt)})
    return out


def analyze(path: P.Path, window: int, min_chars: int, topn: int) -> dict:
    msgs = load_msgs(path)
    if not msgs:
        return {"path": path.name, "n_msgs": 0}
    for m in msgs:
        m["sh"] = shingles(m["norm"]) if len(m["norm"]) >= min_chars else None
    idx = [i for i, m in enumerate(msgs) if m["sh"]]
    n_msg = len(msgs)
    n_long = len(idx)

    # ── §2 分布（校准）：**两个度量并排**，因为它们是不同的东西 ──────
    #
    # ⚠⚠ 2026-09-23 实测订正：**原来只报 Jaccard，是选错了度量形状**。
    #   已知坏样本（04:57:26 ↔ 05:00:45，用户点名的重复）实测：
    #        J = 0.139   ← 与「无关对照对」的 0.143 **零区分度**
    #        包含度(短∈长) = 0.495  ← 2.5× 分离
    #   ⇒ 现象是**非对称的「短消息复述长消息里的一段」**（350字 vs 1181字），
    #     而 Jaccard 是**对称**度量、被长度差稀释 ⇒ 它是这个现象的**坏代理**。
    #   ⇒ 准则 16：「用 X 判 Y 之前问：X 在 Y 的两个方向上都是对的吗？」
    #     答不出 ⇒ X 是代理，而代理的坏法不是偏一点，是**两个方向都可能骗你**。
    _FLOOR = 100      # ⚠ 小的那侧至少 100 个 shingle，否则「包含」可被 3 字消息刷满
    js: list[float] = []
    cs: list[float] = []          # 包含度 = max(|A∩B|/|A|, |A∩B|/|B|)
    # ⚠ 2026-09-23：**间隔是第二个必须校准的量**。
    #   「包含度高」本身不决定该不该打断 —— **紧邻**的重复才是用户会体验成
    #   「你刚刚才说过」的那种。间隔大 = 用户早忘了 = 重述是**服务**不是**病**。
    near: dict[int, int] = {}     # gap上限 -> 该上限内 C>=0.70 的对数
    top_j: list[tuple[float, int, int]] = []
    top_c: list[tuple[float, int, int]] = []
    for ii, i in enumerate(idx):
        if len(msgs[i]["sh"]) < _FLOOR:
            continue
        for j in idx[ii + 1:]:
            if j - i > window:
                break
            if len(msgs[j]["sh"]) < _FLOOR:
                continue
            sa, sb = msgs[i]["sh"], msgs[j]["sh"]
            inter = len(sa & sb)
            union = len(sa) + len(sb) - inter
            v = inter / union if union else 0.0
            c = inter / min(len(sa), len(sb))
            js.append(v)
            cs.append(c)
            top_j.append((v, i, j))
            top_c.append((c, i, j))
            if c >= 0.70:
                for cap in (10, 20, 30, 50, 100, 300):
                    if j - i <= cap:
                        near[cap] = near.get(cap, 0) + 1
    def _qs(arr: list[float], p: float) -> float:
        s = sorted(arr)
        if not s:
            return 0.0
        return s[min(len(s) - 1, int(p * len(s)))]
    top_j.sort(reverse=True)
    top_c.sort(reverse=True)
    top = top_j          # §3 默认仍报 J 榜；下方另报 C 榜
    js_sorted = sorted(js)
    cs_sorted = sorted(cs)

    # ── §4 判决句重复：按「句子的 n-gram 指纹」聚簇 ──────────────
    clusters: dict[str, list[dict]] = defaultdict(list)
    for m in msgs:
        if len(m["norm"]) < 40:
            continue
        for sent in re.split(r"[。\n！？!?]", m["text"]):
            if not _VERDICT_RE.search(sent):
                continue
            sn = norm(sent)
            if len(sn) < 24:
                continue
            # 指纹：取句子的 6-gram 集合的「最小 3 个」当键 —— 抗前缀差异
            sg = sorted(shingles(sn, 6))
            if not sg:
                continue
            key = sg[0]  # 用首个 6-gram 作**粗桶键**（只用来分桶，不作判定）
            clusters[key].append({"ts": m["ts"], "sent": sent.strip()[:150],
                                  "sh6": set(sg)})

    # ⚠⚠ 2026-09-23 修：**分桶 ≠ 判重**。
    #   第一版直接按 `key` 聚簇就报 ⇒ **「两条消息引用了同一个记忆名」被算成「我重复了同一个判决」**
    #   （实测：`work-style-guard-must-fail-on-known-bad` 那一簇 x9，9 条里有 8 条是**引文**不是断言）。
    #   ⇒ 判据从「同一个 6-gram」改成「**句子之间 J >= 0.6**」——
    #     分桶仍是 O(n)，但**入簇要过真判据**（准则 06：问「这个判据在什么输入下为假」）。
    _J_SENT = 0.60
    for key, members in list(clusters.items()):
        kept = [members[0]]
        for mm in members[1:]:
            if jaccard(members[0]["sh6"], mm["sh6"]) >= _J_SENT:
                kept.append(mm)
        clusters[key] = kept

    dup = {k: v for k, v in clusters.items() if len(v) >= 2}

    def _pack(lst, k=topn):
        return [(v, msgs[i]["ts"], msgs[j]["ts"],
                 len(msgs[i]["norm"]), len(msgs[j]["norm"]),
                 " ".join(sorted(msgs[i]["sh"] & msgs[j]["sh"])[:8]))
                for v, i, j in lst[:k]]

    return {"path": path.name, "n_msgs": n_msg, "n_long": n_long,
            "n_pairs": len(js),
            "median": _qs(js_sorted, 0.5), "p90": _qs(js_sorted, 0.9),
            "p99": _qs(js_sorted, 0.99),
            "max": js_sorted[-1] if js_sorted else 0.0,
            "ge25": sum(1 for v in js if v >= 0.25),
            "ge35": sum(1 for v in js if v >= 0.35),
            "ge50": sum(1 for v in js if v >= 0.50),
            "c_med": _qs(cs_sorted, 0.5), "c_p90": _qs(cs_sorted, 0.9),
            "c_p99": _qs(cs_sorted, 0.99),
            "c_max": cs_sorted[-1] if cs_sorted else 0.0,
            "c_ge50": sum(1 for v in cs if v >= 0.50),
            "c_ge70": sum(1 for v in cs if v >= 0.70),
            "c_ge90": sum(1 for v in cs if v >= 0.90),
            "near": near, "n_days": None,
            "top": _pack(top_j), "top_c": _pack(top_c),
            "dup_verdicts": sorted(dup.items(), key=lambda kv: -len(kv[1]))}


# ⚠⚠ 2026-09-23 加：**新颖性措辞** —— 这才是用户真正抱怨的那个东西。
#
# 用户原话：「"蒸馏已判不做"，第二次出现了！你记忆已经混乱了」。
# ⚠ 我第一轮把它诊成「字面重复」⇒ 量了 J / 包含度 ⇒ **两个度量都在合法引用上红**（见 §3a 第 1 名）。
# ⇒ 重读原话：抱怨的是**我把一个 09-19 就已裁决的结论框成了「我刚发现」**
#   （[4198] 04:57:18 原文：「🎯🎯🎯 全貌出来了，而且它【推翻了我的假设】」）。
# ⇒ 所以判据该是**措辞**，不是**相似度**。
# ⚠ 词表是**枚举**的（默认拒绝的反面：我枚举「我声称这是新发现」的说法），
#    且**故意不含**「⚠」以外的符号 —— 符号不算措辞。
NOVELTY_MARKERS = (
    "全貌出来了", "发现了", "查出来了", "查出来了", "原来是", "找到了",
    "推翻了", "真结论", "答案出来了", "读到了", "整明白", "搞清楚了",
    "让我意外", "出人意料", "没想到", "这才发现",
)


def _novelty(path: P.Path) -> int:
    msgs = load_msgs(path)
    hits: list[tuple[str, str, tuple[str, ...]]] = []
    for m in msgs:
        found = tuple(w for w in NOVELTY_MARKERS if w in m["text"])
        if found:
            hits.append((m["ts"], m["text"], found))
    days = sorted({m["ts"][:10] for m in msgs if m["ts"]})
    n_day = max(1, len(days))
    print(f"含【新颖性措辞】的消息: {len(hits)} / {len(msgs)} 条"
          f"（{len(hits) / max(1, len(msgs)) * 100:.1f}%）")
    print(f"跨度 {days[0]} ~ {days[-1]} = {n_day} 天"
          f"  ⇒ 约 {len(hits) / n_day:.1f} 次/天")
    from collections import Counter as _C
    c = _C(w for _, _, ws in hits for w in ws)
    print("词频:", ", ".join(f"{w}={n}" for w, n in c.most_common(12)))
    print("-" * 70)
    print("最近 12 条（⚠ 逐条人读，判「这次是真新发现 还是 已裁决过的重述」）:")
    for ts, txt, ws in hits[-12:]:
        print(f"  {ts}  [{','.join(ws)}]  {txt[:110]}".replace(chr(10), " "))
    return 0


def _at(path: P.Path, hhmm: str) -> int:
    msgs = load_msgs(path)
    hits = [(i, m) for i, m in enumerate(msgs) if hhmm in m["ts"]]
    print(f"ts 含 {hhmm!r} 的消息: {len(hits)} 条（该文件共 {len(msgs)} 条）")
    for i, m in hits[:8]:
        print("-" * 70)
        print(f"[{i}] {m['ts']}  ({len(m['text'])}字)")
        print(m["text"][:400].replace("\n", " ⏎ "))
    return 0


def _probe(path: P.Path, sub_a: str, sub_b: str) -> int:
    """**自证**（准则 10）：拿已知坏样本喂这个量具，看它到底会不会红。

    ⚠ 为什么必须有这个模式：用户点名的那对（`04:57:26` ↔ `05:00:45`）
      **没出现在 Top25 里**。⇒ 在信这份量具的其它输出之前，
      必须先回答「**是量具瞎了，还是我对那对的记忆是错的**」。
      ⚠ 这两个答案的后果完全不同：前者修量具，后者修记忆。
    """
    msgs = load_msgs(path)
    for m in msgs:
        m["sh"] = shingles(m["norm"]) if len(m["norm"]) >= 40 else None
    A = [i for i, m in enumerate(msgs) if sub_a in m["text"]]
    B = [i for i, m in enumerate(msgs) if sub_b in m["text"]]
    print(f"含 {sub_a[:40]!r}: {len(A)} 条  含 {sub_b[:40]!r}: {len(B)} 条")
    if not A or not B:
        print("⚠ 至少一侧 0 命中 ⇒ probe 输入选错了，**这次跑不能当证据**")
        return 1
    print(f"（该文件共 {len(msgs)} 条助手文本消息）")
    for i in A[:3]:
        for j in B[:3]:
            if i >= j:
                continue
            sa, sb = msgs[i]["sh"], msgs[j]["sh"]
            v = jaccard(sa, sb) if (sa and sb) else 0.0
            # ⚠⚠ 2026-09-23 加：**非对称的包含度**。
            #   现象是「短消息复述了长消息里的一段」⇒ Jaccard 因长度差被稀释到阈值以下，
            #   而包含度 `|A∩B|/|A|` 正是那个「短的那条有多少是抄来的」。
            #   ⚠ 这是准则 16（代理量当锚点会**双向错**）的直接实例：
            #     **X=Jaccard 能答「两段一样长吗」，答不了「这段是不是从那段抄的」。**
            inter = len(sa & sb) if (sa and sb) else 0
            ca = inter / len(sa) if sa else 0.0
            cb = inter / len(sb) if sb else 0.0
            gap = j - i
            print(f"  J={v:.3f}  包含(i∈j)={ca:.3f}  包含(j∈i)={cb:.3f}  间隔 {gap} 条  "
                  f"{msgs[i]['ts']} <-> {msgs[j]['ts']}  "
                  f"({len(msgs[i]['norm'])}/{len(msgs[j]['norm'])}字)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript", nargs="?", help="单个 jsonl 路径")
    ap.add_argument("--all", action="store_true", help="全部 transcript")
    ap.add_argument("--window", type=int, default=300)
    ap.add_argument("--min-chars", type=int, default=200)
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--probe", nargs=2, metavar=("SUB_A", "SUB_B"),
                    help="自证用：打印含这两个子串的消息**两两之间**的 J（准则 10）")
    ap.add_argument("--at", metavar="HH:MM", help="打印该时刻(前缀匹配)的消息正文前 400 字")
    ap.add_argument("--novelty", action="store_true",
                    help="量【新颖性措辞】的频率 —— 用户抱怨的真正对象")
    a = ap.parse_args()

    if a.novelty:
        return _novelty(P.Path(a.transcript))
    if a.at:
        return _at(P.Path(a.transcript), a.at)
    if a.probe:
        return _probe(P.Path(a.transcript), a.probe[0], a.probe[1])

    if a.all:
        paths = sorted(TR_DIR.glob("*.jsonl"), key=lambda p: -p.stat().st_size)
    elif a.transcript:
        paths = [P.Path(a.transcript)]
    else:
        ap.error("给一个 transcript 路径，或 --all")

    for p in paths:
        if not p.exists():
            print(f"⚠ 不存在: {p}")
            continue
        r = analyze(p, a.window, a.min_chars, a.top)
        print("=" * 78)
        print(f"§1 语料  {r['path']}")
        print(f"   助手文本消息 {r.get('n_msgs',0)} 条；其中 >= {a.min_chars} 字符的 "
              f"{r.get('n_long',0)} 条")
        if not r.get("n_pairs"):
            print("   ⚠ 可比对数为 0 ⇒ 本文件无法给结论")
            continue
        print(f"§2 两个度量并排（窗口 {a.window} 内、两侧均>=100 shingle 的 "
              f"{r['n_pairs']} 对）")
        print(f"   [J 对称]  中位 {r['median']:.3f} | p90 {r['p90']:.3f} | "
              f"p99 {r['p99']:.3f} | max {r['max']:.3f}")
        print(f"             >=0.25: {r['ge25']} 对   >=0.35: {r['ge35']} 对   "
              f">=0.50: {r['ge50']} 对")
        print(f"   [C 包含]  中位 {r['c_med']:.3f} | p90 {r['c_p90']:.3f} | "
              f"p99 {r['c_p99']:.3f} | max {r['c_max']:.3f}")
        print(f"             >=0.50: {r['c_ge50']} 对   >=0.70: {r['c_ge70']} 对   "
              f">=0.90: {r['c_ge90']} 对")
        print("§2b ⚠ 间隔分层：C>=0.70 的对，按「两条消息相隔几条」再切")
        tot_c70 = sum(1 for _ in ())  # 占位，实际值在 near 里
        for cap in (10, 20, 30, 50, 100, 300):
            print(f"     间隔<={cap:>3} 条: {r['near'].get(cap, 0):>4} 对")
        print("     ↑ 紧邻的那些才是「你刚说过」；跨度大的重述是**服务**不是病")
        print(f"§3a 按【包含度】排 Top{len(r['top_c'])}  ← ⚠ 这才是抓「复述」的那个")
        for v, t1, t2, l1, l2, sh in r["top_c"]:
            print(f"   C={v:.3f}  {t1} <-> {t2}  ({l1}/{l2}字)  共现: {sh[:70]}")
        print(f"§3b 按【J】排 Top{min(10, len(r['top']))}  ← 对照：J 榜抓到的是别的形状")
        for v, t1, t2, l1, l2, sh in r["top"][:10]:
            print(f"   J={v:.3f}  {t1} <-> {t2}  ({l1}/{l2}字)  共现: {sh[:70]}")
        print(f"§4 判决句重复簇（同簇 >=2 次）: {len(r['dup_verdicts'])} 个")
        for k, v in r["dup_verdicts"][:15]:
            print(f"   x{len(v)}  {v[0]['ts']}「{v[0]['sent'][:60]}」")
            for e in v[1:4]:
                print(f"          {e['ts']}「{e['sent'][:60]}」")
    return 0


if __name__ == "__main__":
    sys.exit(main())
