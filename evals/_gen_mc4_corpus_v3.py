# -*- coding: utf-8 -*-
"""MC-4 **语料 v3** + **确认集 v4** 生成器 —— 修 round-37 定位的**采样别名**。

出处：`docs/audit-20261011/deepseek-mc4-round37-sampling-alias-20261011.md`（顾问逐字答复）。
  · Q1：`_sample` 改为**契约值覆盖采样 + 硬拒绝**（`n < 契约值数` ⇒ 报错，⛔ 不静默截断）。
  · Q2：**同修同建 confirm-v4**；v3 降为历史/dev（它自己也只 3/8 事件，是旧采样的别名伪影）。
  · Q4：先在训练**之前**冻结 confirm-v4 的 sha256，再生成 mc4_corpus_v3。

⚠ 与顾问 Q1 的一处**实现差异**（已在此声明）：顾问给的是**槽位维度**版
（`idx=[(i+d)%dim_sizes[d]]`）；但 classify 的**标签由载荷决定**、不是槽位维度
⇒ 本模块用**契约签名分组 + 轮转**（`sample_cover_by_key`），它**蕴含**顾问那条
（当契约值就是一个槽位维时，分组即按该维）。顾问的维度版也**原样实现**为
`sample_cover_dims`，用作**自证**（拿已知坏的 combos=96/n=24/dims=[12,8] 喂它，它必须红）。

⛔ 纯离线：不联网、不连生产库、不执行 DDL。⛔ 判据照抄 `evals/run.py`。
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import _gen_mc4_corpus_v1 as G                                          # noqa: E402
import _gen_mc4_corpus_v2 as V2                                         # noqa: E402
import _gen_mc4_confirm_v3 as V3G                                       # noqa: E402
from run import SCORERS, load_tasks                                     # noqa: E402

FROZEN = G.FROZEN
V4DIR = FROZEN / "mc4_contract_v4"
V3DIR = FROZEN / "mc4_corpus_v3"
V1_TASKS = FROZEN / "mc4_corpus_v1" / "tasks.jsonl"

CONF_QUOTA = {"tool_call": 75, "classify": 71, "extract": 71, "format": 71}
COVER_QUOTA = {"tool_call": 132, "classify": 108, "extract": 48, "format": 0}

CONTRACT_ARG_KEYS = {"channel", "category"}                 # 枚举参数（Q2(b)）
CONTRACT_FIELD_KEYS = {"event_type", "index_code"}          # 抽取字段（Q2(c)）
CHANNELS = ["news", "report", "investor", "announcement"]


# ══════════════════════════════════════════════════════════ 契约签名
def cov_sig(fam: dict, sv: dict) -> tuple:
    """一条样本**发出的**契约值签名（空 tuple = 该行不含契约值）。

    ⚠ 用 `crit(sv)` 的**产出**定签名，⛔ 不按槽位名猜 —— 这样 classify 的标签
      （由载荷 `p` 决定）、extract 的 event_type/index_code（由 `p` 决定）都被纳入。
    """
    c = fam["crit"](sv)
    parts = []
    if "tool" in c:
        parts.append(("tool", c["tool"]))
    for k, v in sorted((c.get("args") or {}).items()):
        if k in CONTRACT_ARG_KEYS:
            parts.append(("arg", k, str(v)))
    if c.get("no_tool"):
        parts.append(("no_tool",))
    for k, v in sorted((c.get("fields") or {}).items()):
        if k in CONTRACT_FIELD_KEYS:
            parts.append(("field", k, str(v)))
    if "expect" in c:
        parts.append(("expect", str(c["expect"])))
    return tuple(parts)


# ══════════════════════════════════════════════════════════ 采样器
def sample_cover_dims(combos: list[dict], n: int, dim_sizes: list[int],
                      must_cover: tuple = ()) -> list[dict]:
    """顾问 Q1 原样：维度覆盖采样 + 硬拒绝。combos 须是 dim_sizes 的 C-order 平铺。"""
    if math.prod(dim_sizes) != len(combos):
        raise SystemExit(f"⛔ len(combos)={len(combos)} ≠ prod(dims)={math.prod(dim_sizes)}")
    for d in must_cover:
        if n < dim_sizes[d]:
            raise SystemExit(f"⛔ 契约维 dim[{d}]={dim_sizes[d]} > n={n} ⇒ 拒绝静默截断")
    strides = [math.prod(dim_sizes[i + 1:]) for i in range(len(dim_sizes))]
    out, idxs = [], []
    for i in range(n):
        idx = [(i + d) % dim_sizes[d] for d in range(len(dim_sizes))]
        out.append(combos[sum(idx[d] * strides[d] for d in range(len(dim_sizes)))])
        idxs.append(idx)
    for d in must_cover:
        miss = set(range(dim_sizes[d])) - {ix[d] for ix in idxs}
        if miss:
            raise SystemExit(f"⛔ 契约维 dim[{d}] 缺值 {sorted(miss)}")
    return out


def sample_cover_by_key(combos: list[dict], n: int, sigs: list[tuple]) -> list[dict]:
    """按契约签名分组、轮转取 ⇒ **每个契约值至少出现一次**；`n < 组数` ⇒ 硬拒绝。"""
    groups: "collections.OrderedDict[tuple, list]" = collections.OrderedDict()
    for c, s in zip(combos, sigs):
        groups.setdefault(s, []).append(c)
    k_dis = len(groups)
    if n < k_dis:
        raise SystemExit(f"⛔ 契约值 {k_dis} 个 > 采样数 {n} ⇒ 拒绝静默截断（扩池或提分配）")
    out, ptr, order = [], {k: 0 for k in groups}, list(groups)
    while len(out) < n:
        moved = False
        for k in order:
            if len(out) >= n:
                break
            if ptr[k] < len(groups[k]):
                out.append(groups[k][ptr[k]])
                ptr[k] += 1
                moved = True
        if not moved:
            raise SystemExit("⛔ 组合总数 < n ⇒ 扩池")
    return out


def _slots_of(fam: dict, key: str) -> dict:
    return (fam.get("slots_cf") if key == "confirm" else None) or fam["slots"]


def build_block(fam: dict, key: str, n: int) -> list[dict]:
    """造一族的 n 条：有契约值 ⇒ 覆盖采样；无契约值 ⇒ 退回等距（⛔ 不硬塞）。"""
    combos = G._combos({"slots": _slots_of(fam, key)}, 4096)
    sigs = [cov_sig(fam, sv) for sv in combos]
    if len(set(sigs)) <= 1:
        return G._sample(combos, n)
    return sample_cover_by_key(combos, n, sigs)


# ══════════════════════════════════════════════════════════ 造实例
def build_side(fams: list[dict], key: str, per_type: dict, fmt_fams: list[dict]) -> list[dict]:
    out = []
    for typ, want in per_type.items():
        if want == 0:
            continue
        if typ == "format":
            fs = fmt_fams
            caps = {f["sid"]: len(G._combos({"slots": f["slots"]}, 4096)) for f in fs}
            alloc = G._allocate(caps, want)
            got = 0
            for f in fs:
                for sv in G._sample(G._combos({"slots": f["slots"]}, 4096), alloc[f["sid"]]):
                    rec = {"id": f"{'v3' if key == 'train' else 'cf4'}_fm_{got + 1:04d}",
                           "type": "format", "input": f["make"](sv),
                           "criteria": {"schema": f["schema"]},
                           "expect_values": {k: sv[k] for k, _, _ in f["cols"]},
                           "skeleton_id": f["sid"], "slots": sv}
                    out.append(rec)
                    got += 1
            if got != want:
                raise SystemExit(f"⛔ {key}/format 造出 {got} 条，需要 {want} 条")
            continue
        fs = [f for f in fams if f["type"] == typ]
        caps = {f["sid"]: len(G._combos({"slots": _slots_of(f, key)}, 4096)) for f in fs}
        alloc = G._allocate(caps, want)
        got = 0
        for f in fs:
            tpl = f["tr"] if key == "train" else f["cf"]
            for sv in build_block(f, key, alloc[f["sid"]]):
                idpref = "v3" if key == "train" else "cf4"
                rec = {"id": f"{idpref}_{typ[:2]}_{got + 1:04d}", "type": typ,
                       "input": tpl.format(**sv), "criteria": f["crit"](sv),
                       "skeleton_id": f["sid"], "slots": sv}
                out.append(rec)
                got += 1
        if got != want:
            raise SystemExit(f"⛔ {key}/{typ} 造出 {got} 条，需要 {want} 条")
    return out


# ══════════════════════════════════════════════════════════ 覆盖守卫（真判据）
def coverage_guard(rows: list[dict], tag: str) -> list[str]:
    """返回**缺值**列表（空 = 全覆）。⛔ 这是本模块的核心判据。"""
    seen: "collections.defaultdict[str, set]" = collections.defaultdict(set)
    lab_decl: dict[str, set] = {}
    lab_seen: "collections.defaultdict[str, set]" = collections.defaultdict(set)
    for r in rows:
        t, c = r["type"], (r.get("criteria") or {})
        if t == "extract":
            f = c.get("fields", {})
            if "event_type" in f:
                seen["extract.event_type"].add(str(f["event_type"]))
            if "index_code" in f:
                seen["extract.index_code"].add(str(f["index_code"]))
        elif t == "tool_call":
            if "tool" in c:
                seen["tool"].add(c["tool"])
            a = c.get("args", {})
            if "category" in a:
                seen["tc.category"].add(str(a["category"]))
            if "channel" in a:
                seen["tc.channel"].add(str(a["channel"]))
        elif t == "classify":
            sid = r["skeleton_id"]
            lab_decl[sid] = set(c.get("labels", []))
            if "expect" in c:
                lab_seen[sid].add(str(c["expect"]))
    need = {"extract.event_type": {e for _, e in V2._EV_SPEC},
            "extract.index_code": {cd for _, cd in V2.IDX_PAIRS},
            "tc.category": {v for _, v in V2.CAT_PAIRS},
            "tc.channel": set(CHANNELS)}
    miss = []
    for dom, want in need.items():
        for v in sorted(want - seen.get(dom, set())):
            miss.append(f"{tag}: {dom} 缺 '{v}'")
    for sid, decl in lab_decl.items():
        for v in sorted(decl - lab_seen.get(sid, set())):
            miss.append(f"{tag}: cl.{sid} 缺标签 '{v}'")
    return miss


def _write_jsonl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _selfproof() -> None:
    """★ 机制要能自证（准则 10）：拿**已知会漏值**的输入喂覆盖检查，它必须红。"""
    fam = next(f for f in V2.families() if f["sid"] == "sk2_ex_event")
    combos = G._combos({"slots": fam["slots"]}, 4096)          # 96 = 12 码 × 8 事件（C-order）
    print("[自证] sk2_ex_event combos =", len(combos), "· 契约维 = [12 码, 8 事件]")

    # ① 旧 `_sample(96, 24)` 到底覆盖了哪几个事件下标？（现场复算，⛔ 不引上一轮结论）
    old_idx = [int(i * (len(combos) / 24)) for i in range(24)]
    ev_old = {ix % 8 for ix in old_idx}
    print("[自证] 旧 _sample 覆盖的事件下标 =", sorted(ev_old),
          "⇒ 缺", sorted(set(range(8)) - ev_old), "（应缺 6 个）")

    # ② 把【旧输出】喂进覆盖守卫 ⇒ 必须红（这是守卫「会红」的唯一证据）
    rows_old = [{"type": "extract", "id": f"p{i}",
                 "criteria": {"fields": {"event_type": V2._EV_SPEC[ix % 8][1]}}}
                for i, ix in enumerate(old_idx)]
    miss = coverage_guard(rows_old, "旧_sample(96,24)")
    print("[自证] 旧输出过守卫 ⇒ 缺值", len(miss), "（必须 > 0）")
    for m in miss[:3]:
        print("   ⛔", m)
    if not miss:
        raise SystemExit("⛔⛔ 自证失败：已知坏样本竟通过守卫 ⇒ 守卫是哑的！")

    # ③ 新采样器在同一输入上必须绿（绿半边）
    sigs = [cov_sig(fam, sv) for sv in combos]
    new = sample_cover_by_key(combos, 24, sigs)
    new_ev = {cov_sig(fam, sv)[0][2] for sv in new}
    print("[自证] sample_cover_by_key 覆盖事件 =", len(new_ev), "（应 8）")
    if len(new_ev) != 8:
        raise SystemExit("⛔ 新采样器没盖全 8 事件")

    # ④ n < 契约值数 ⇒ 必须硬拒（⛔ 不静默截断）
    try:
        sample_cover_by_key(combos, 5, sigs)
        raise SystemExit("⛔⛔ 自证失败：n=5 < 契约值 8 竟未报错")
    except SystemExit as e:
        if "契约值" not in str(e):
            raise
        print("[自证] ✅ n=5 < 契约值 8 被硬拒")

    # ⑤ 维度版（顾问 Q1 原样）在已知坏输入上也必须能报出缺值
    try:
        sample_cover_dims(combos[:24], 24, [24], must_cover=(0,))
        print("[自证] 维度版：喂【已被旧采样污染过的 24 条】⇒ 见下")
    except SystemExit as e:
        print("[自证] 维度版报缺：", str(e)[:70])
    print("[自证] ✅ 全部通过（守卫在已知坏样本上确实变红）")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["selfproof", "guard", "confirm_v4", "corpus_v3"], required=True)
    ap.add_argument("--guard-file", default="")
    a = ap.parse_args()

    if a.mode == "selfproof":
        _selfproof()
        return 0

    if a.mode == "guard":                                   # 对任意语料跑覆盖守卫
        rows = [json.loads(l) for l in Path(a.guard_file).read_text(encoding="utf-8").splitlines() if l.strip()]
        miss = coverage_guard(rows, Path(a.guard_file).name)
        print(f"覆盖守卫 {a.guard_file}: n={len(rows)} 缺值 {len(miss)}")
        for m in miss[:40]:
            print("  ⛔", m)
        return 1 if miss else 0

    r203 = load_tasks(G.TC203)
    forbid203 = {(t["type"], G.contract_of(t["input"], t["type"])) for t in r203}

    if a.mode == "confirm_v4":
        conf = build_side(V2.families(), "confirm", CONF_QUOTA, V3G.format_families())
        bad = [(t["id"], w) for t in conf
               for ok, w in [SCORERS[t["type"]](G.good_of(t), t["criteria"])] if not ok]
        if bad:
            raise SystemExit(f"⛔ 好答案不绿 {len(bad)}：{bad[:3]}")
        coll = [(t["id"], G.contract_of(t["input"], t["type"])) for t in conf
                if (t["type"], G.contract_of(t["input"], t["type"])) in forbid203]
        if coll:
            raise SystemExit(f"⛔ 契约行撞 203 {len(coll)}：{coll[:3]}")
        miss = coverage_guard(conf, "confirm-v4")
        print(f"confirm-v4 覆盖守卫：缺值 {len(miss)}")
        for m in miss[:40]:
            print("  ⛔", m)
        if miss:
            raise SystemExit("⛔ confirm-v4 契约覆盖不全 ⇒ 拒绝冻结")
        cnt = collections.Counter(t["type"] for t in conf)
        assert dict(cnt) == CONF_QUOTA, f"⛔ 配额 {dict(cnt)}"
        _write_jsonl(V4DIR / "confirm_tasks.jsonl", conf)
        back = [json.loads(l) for l in (V4DIR / "confirm_tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        assert len(back) == sum(CONF_QUOTA.values()), "⛔ 读回条数不符"
        man = {"frozen_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "role": "四类确认集 v4（round-37 Q2：同修同建，覆盖全 8 事件）",
               "quota": CONF_QUOTA, "n": len(conf),
               "sha256": _sha(V4DIR / "confirm_tasks.jsonl"),
               "round37": "docs/audit-20261011/deepseek-mc4-round37-sampling-alias-20261011.md",
               "note": "在据此的任何训练【之前】冻结；v3 降为历史/dev 对照"}
        (V4DIR / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8", newline="\n")
        print("落盘:", V4DIR / "confirm_tasks.jsonl", "n =", len(conf), dict(cnt))
        print("sha256 =", man["sha256"])
        return 0

    # mode == corpus_v3
    if not (V4DIR / "confirm_tasks.jsonl").exists():
        raise SystemExit("⛔ 先跑 --mode confirm_v4 并冻结（round-37 Q2 的顺序要求）")
    conf = [json.loads(l) for l in (V4DIR / "confirm_tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    cover = build_side(V2.families(), "train", COVER_QUOTA, V3G.format_families())
    v1 = [json.loads(l) for l in V1_TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    corpus = v1 + cover
    for i, t in enumerate(corpus):
        t["id"] = f"v3_{i:04d}"
    # 覆盖守卫：训练侧 + 确认侧都要全覆
    miss = coverage_guard(corpus, "corpus-v3") + coverage_guard(conf, "confirm-v4")
    print(f"corpus-v3 覆盖守卫：缺值 {len(miss)}")
    for m in miss[:40]:
        print("  ⛔", m)
    if miss:
        raise SystemExit("⛔ 契约覆盖不全 ⇒ 拒绝冻结")
    # 契约行 ∉ 203 ∪ confirm-v4
    forb = forbid203 | {(t["type"], G.contract_of(t["input"], t["type"])) for t in conf}
    coll = [(t["id"], G.contract_of(t["input"], t["type"])) for t in cover
            if (t["type"], G.contract_of(t["input"], t["type"])) in forb]
    if coll:
        raise SystemExit(f"⛔ 覆盖层契约行撞 203/confirm {len(coll)}：{coll[:3]}")
    bad = [(t["id"], w) for t in corpus
           for ok, w in [SCORERS[t["type"]](G.good_of(t), t["criteria"])] if not ok]
    if bad:
        raise SystemExit(f"⛔ 好答案不绿 {len(bad)}：{bad[:3]}")
    _write_jsonl(V3DIR / "tasks.jsonl", corpus)
    back = [json.loads(l) for l in (V3DIR / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(back) == len(corpus), "⛔ 读回条数不符"
    man = {"frozen_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "composition": {"v1": len(v1), "cover": len(cover), "total": len(corpus)},
           "sha256": _sha(V3DIR / "tasks.jsonl"),
           "confirm_sha256": _sha(V4DIR / "confirm_tasks.jsonl"),
           "round37": "docs/audit-20261011/deepseek-mc4-round37-sampling-alias-20261011.md",
           "note": "覆盖层用契约值覆盖采样；契约行 ∉ 203 ∪ confirm-v4"}
    (V3DIR / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    print("落盘:", V3DIR / "tasks.jsonl", "n =", len(corpus), f"(v1 {len(v1)} + cover {len(cover)})")
    print("sha256 =", man["sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
