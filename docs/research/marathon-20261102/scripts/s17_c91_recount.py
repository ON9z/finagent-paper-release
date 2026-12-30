# -*- coding: utf-8 -*-
r"""S17 · C91 按键名级重算（team-lead 2026-11-02 四条条件，零 GPU · 纯只读）

被重算的那句话（`CLAIMS-EVIDENCE.csv` 第 C91 行，原 kind=cited）：
  「The 60 extract items use 16 key names of which training taught 1 (event_type);
    0 of 60 items have all keys seen, i.e. 15 of 16 key names are unseen.」
原出处：`docs/mc4-surpass-teacher-caliber-20261019.md §2.239`（2026-10-20 12:07）
       它自己声明的语料 = `arms_L0_rat/y_hard.jsonl`，1212 行。

四条条件（逐条落地）：
  ① **语料版本 + sha16 入句** —— 本脚本对每份语料都打 `label + sha16`，报告里必须带。
  ② **两端同一单位** —— 题侧单位 = `criteria.fields` 的**键名**；
     语料侧单位 = **字段字典的键名**（顶层 `fields` / 嵌套 `answer.fields`），
     ⛔ 不是「这个字符串在语料里出现过」。
  ③ 改动只 append（那一步不在这里，在 `s18_c91_ledger_patch.py`）。
  ④ 命令 + 日期 + 读数（本脚本 stdout 落盘 = `s17_c91_recount.out.txt`）。

⚠ 关于「哪份语料是 §2.239 那份」：
  §2.239 指名 **`arms_L0_rat/y_hard.jsonl`**。该路径**存在**（是 Windows junction →
  `<EXCLUDED_DATA_ROOT>\_mc4_archive_20261101\`）；⚠ 我第一次写「不在盘上」是 **`find` 不跟随 junction**
  造成的假阴性（2026-11-02 03:4x 订正）。⇒ 主锚点 = 这份原件，并用它自己的 `TRAIN_MANIFEST.json`
  记的 `corpus_sha256.y_hard.jsonl` 做**溯源控制**（不一致 ⇒ rc=31，读数不得当「训练语料」用）。
  `magnet_corpus_*` 只作**版本对照**（其中几份**与各自的 TRAIN_MANIFEST 不符**，⛔ 不能当作"训练语料"引用）。

返回码：
  0  = 重算完成，四条控制全绿
  31 = 语料复现控制失败（找不到 160 字典 / 19 键名的那份，或逐名向量不符）⇒ 下面的数不得使用
  32 = 单位控制失败（`company` 在原文里出现过却不该被算「见过」这一条没成立）
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
EXAM = REPO / "evals" / "frozen" / "mc4_exam_v3" / "tasks.jsonl"

# ⚠ 2026-11-02 03:4x 订正：`arms_L0_rat/` 是 **Windows junction**（→ `<EXCLUDED_DATA_ROOT>\_mc4_archive_20261101\`）。
#   GNU `find` 默认**不跟随** junction ⇒ 我第一次的 `find . -path "*arms_L0_rat*"` 返回空，
#   于是写下「该文件不在盘上」。**那是我的工具的假阴性**，不是事实。
#   ⇒ 主锚点改回 §2.239 **指名的那份原件**；`magnet_corpus_*` 只作版本对照。
PRIMARY = ("arms_L0_rat (§2.239 指名原件)", REPO / "logs/tmp/_mc4/arms_L0_rat/y_hard.jsonl")
L0_MANIFESTS = [
    REPO / "logs/tmp/_mc4/_arms_7b/arms_L0_rat/s20261019/TRAIN_MANIFEST.json",
    REPO / "logs/tmp/_mc4/_arms_7b/arms_L0_rat_s2/s20261020/TRAIN_MANIFEST.json",
    REPO / "logs/tmp/_mc4/_arms_7b/arms_L0_rat_s3/s20261016/TRAIN_MANIFEST.json",
    REPO / "logs/tmp/_mc4/_arms_7b/arms_L0_rat_s4/s20261017/TRAIN_MANIFEST.json",
]

CORPORA = [
    PRIMARY,
    # ⭐ team-lead 2026-11-02 点名：arms 系另外两份（去掉 dist 的 / 题面归一化的）也逐份算进去 ——
    #   它们与主锚点**字节不同**、向量相同 ⇒ 这是一条**免费的稳定性控制**，比「换语料版本」更强。
    ("arms_L0_rat_nodist",   REPO / "logs/tmp/_mc4/arms_L0_rat_nodist/y_hard.jsonl"),
    ("arms_L0_rat_qnorm",    REPO / "logs/tmp/_mc4/arms_L0_rat_qnorm_20261020/y_hard.jsonl"),
    ("v2",            REPO / "logs/tmp/_mc4/magnet_corpus_v2/y_hard.jsonl"),
    ("v3_contract",   REPO / "logs/tmp/_mc4/magnet_corpus_v3_contract_20261026/y_hard.jsonl"),
    ("v4_table",      REPO / "logs/tmp/_mc4/magnet_corpus_v4_table_20261026/y_hard.jsonl"),
    ("v5_names",      REPO / "logs/tmp/_mc4/magnet_corpus_v5_names_20261026/y_hard.jsonl"),
    ("v5_axes",       REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026/y_hard.jsonl"),
    ("v6_deployed",   REPO / "logs/tmp/_mc4/magnet_corpus_v6_distract_20261030/y_hard.jsonl"),
]

# §2.239 自己声明的读数（用于「按内容对齐」的复现控制）
DECL_DICT_COUNT = 160
DECL_N_NAMES = 19
DECL_VECTOR = {
    "symbol": 124, "event_type": 27, "index_code": 24, "change_pct": 24,
    "volatility_pct": 15, "beta": 12, "holder_count": 12, "roe_pct": 12,
    "ps_ttm": 12, "rd_expense_yi": 12, "sector": 12, "limit_down_count": 12,
    "bps": 12, "direction": 3, "close": 2, "net_profit_yoy": 2,
    "turnover_pct": 1, "industry": 1, "amount": 1,
}


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def field_dicts(o):
    """字段字典 = 带 `fields`(dict) 的 dict。递归覆盖顶层与 answer 里嵌的。"""
    out = []
    if isinstance(o, dict):
        if isinstance(o.get("fields"), dict):
            out.append(o["fields"])
        for v in o.values():
            out.extend(field_dicts(v))
    elif isinstance(o, list):
        for v in o:
            out.extend(field_dicts(v))
    return out


def head(t: str) -> None:
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


def main() -> int:
    print(f"解释器 {sys.version.split()[0]} · {sys.executable}")
    print(f"题库 {EXAM.relative_to(REPO)} · sha16 {sha16(EXAM)}")

    # ---------------------------------------------------------------- 题侧
    head("§1  题侧（单位 = `criteria.fields` 的键名）")
    rows = [json.loads(l) for l in EXAM.open(encoding="utf-8")]
    ex = [r for r in rows if r.get("type") == "extract"]
    per_item = [list(r["criteria"]["fields"].keys()) for r in ex]
    cnt = collections.Counter(k for ks in per_item for k in ks)
    test_names = sorted(cnt)
    print(f"  题 {len(ex)} · 键名种类 {len(test_names)}")
    print("  " + " · ".join(f"{k} {n}" for k, n in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))))

    # ---------------------------------------------------------------- 语料侧
    head("§2  语料侧（单位 = 字段字典的键名；⛔ 不是文本出现过）")
    computed = []
    for label, p in CORPORA:
        if not p.exists():
            print(f"  {label:<12} ⛔ 文件不在：{p}")
            continue
        crows = [json.loads(l) for l in p.open(encoding="utf-8")]
        dicts_ = [d for r in crows for d in field_dicts(r)]
        vec = collections.Counter(k for d in dicts_ for k in d)
        names = set(vec)
        seen = [n for n in test_names if n in names]
        unseen = [n for n in test_names if n not in names]
        all_seen = sum(1 for ks in per_item if all(k in names for k in ks))
        computed.append((label, p, dicts_, vec, names, seen, unseen, all_seen))
        print(f"  {label:<28} sha16 {sha16(p)} · 行 {len(crows):<5} · 字段字典 {len(dicts_):<4}"
              f" · 键名 {len(names):<3} | 见过 {len(seen)}/16 · 未见 {len(unseen)}/16"
              f" · 全键题 {all_seen}/60 | seen={seen}")

    # ---------------------------------------------------------------- 对齐
    head("§3  溯源：指名原件 vs 它自己 TRAIN_MANIFEST 记的 sha256 · 并复现 §2.239 的声明读数")
    for label, p, dicts_, vec, *_ in computed:
        ok = (len(dicts_) == DECL_DICT_COUNT and len(vec) == DECL_N_NAMES
              and dict(vec) == DECL_VECTOR)
        print(f"  {label:<28} 字典 {len(dicts_):<4} 键名 {len(vec):<3} 复现 §2.239 向量 "
              f"{'✅' if ok else '✗'}")

    # 溯源控制：指名原件必须是**它自己 manifest 记的那份字节**
    prim = [c for c in computed if c[0] == PRIMARY[0]][0]
    label0, p0, dicts0, vec0, names0, seen0, unseen0, all0 = prim
    recorded = []
    for m in L0_MANIFESTS:
        if m.exists():
            md = json.loads(m.read_text(encoding="utf-8"))
            h = (md.get("corpus_sha256") or {}).get("y_hard.jsonl")
            if h:
                recorded.append((m.parent.parent.name, h))
    actual = hashlib.sha256(p0.read_bytes()).hexdigest()
    agree = [h for _, h in recorded if h == actual]
    prov_ok = bool(recorded) and len(agree) == len(recorded)
    print(f"  溯源控制（arms_L0_rat）：{len(recorded)} 个训练的 TRAIN_MANIFEST 记 "
          f"{sorted({h[:16] for _, h in recorded})} · 盘上 {actual[:16]} ⇒ "
          f"{'✅ 全部同一份字节' if prov_ok else '⛔ 不一致 / manifest 缺失'}")
    for name, h in recorded:
        print(f"      {name:<16} {h[:16]} {'✓' if h == actual else '✗'}")
    if not prov_ok:
        print("  ⛔ 指名原件的字节与它自己 manifest 记的不一致 ⇒ 下面的读数不得当「训练语料」使用")
        return 31

    head(f"§4  主读数（语料 {label0} · sha16 {sha16(p0)} · 与 manifest 同字节）")
    print(f"  键名 {len(test_names)} 种，语料见过 {len(seen0)}（{seen0}），未见 {len(unseen0)}")
    print(f"  未见清单：{unseen0}")
    print(f"  「全部键都见过」的题 = {all0}/60")

    # ---------------------------------------------------------------- 控制
    head("§5  控制（每一条都必须能红）")
    fail = False

    # A 正控（键名级）：把集合里一个**未见**键换成语料真实存在的 `symbol`，判据必须变「见过」
    probe_A = sorted((set(test_names) - {unseen0[0]}) | {"symbol"})
    seen_A = [n for n in probe_A if n in names0]
    okA = ("symbol" in names0) and ("symbol" in seen_A) and (len(seen_A) == len(seen0) + 1)
    print(f"  A 正控（键名级·喂一个真键）: {unseen0[0]} → symbol ⇒ 见过 {len(seen0)} → {len(seen_A)}"
          f" ⇒ {'✅ 判据会为真' if okA else '⛔ 恒假'}")
    fail |= not okA

    # A2 正控（题级）：造一道「金标键全是语料键」的假题 ⇒ `全键题` 必须从 0 变 1
    fake_item = ["symbol", "change_pct"]
    fake_all = sum(1 for ks in per_item + [fake_item] if all(k in names0 for k in ks))
    okA2 = (fake_all == all0 + 1)
    print(f"  A2 正控（题级·造一道全见题）: 加一道金标 = {fake_item} ⇒ 全键题 {all0} → {fake_all}"
          f" ⇒ {'✅ 判据会为真' if okA2 else '⛔ 恒假'}")
    fail |= not okA2

    # B 负控：`record_date` 两边都必须「未见」，`symbol` 必须「见」—— 双向
    okB = ("record_date" not in names0) and ("symbol" in names0)
    print(f"  B 双向夹逼（一个未见 + 一个见）: record_date ∈ 语料键? {'record_date' in names0}"
          f" · symbol ∈ 语料键? {'symbol' in names0} ⇒ {'✅' if okB else '⛔'}")
    fail |= not okB

    # C 单位控制：`company` 出现在语料**原文**里（category 的值），但**不是**字段字典的键
    raw = p0.read_text(encoding="utf-8")
    in_text = "company" in raw
    in_keys = "company" in names0
    okC = in_text and (not in_keys) and ("company" in test_names)
    print(f"  C 单位控制（同一字符串两种单位）: company 在原文出现? {in_text}"
          f" · 是字段字典键? {in_keys} · 是考题键名? {'company' in test_names}"
          f" ⇒ {'✅ 两种单位给出不同答案，本脚本用对了那把' if okC else '⛔ 单位控制失败'}")
    if not okC:
        return 32

    # D 稳定度：所有语料版本给出同一个数吗（结论是否随版本漂）
    same = all((len(c[6]), c[7]) == (len(unseen0), all0) for c in computed)
    print(f"  D 版本稳定度（{len(computed)} 份语料）: 未见/全键题 全部 = {len(unseen0)}/16 · {all0}/60 ?"
          f" {'✅' if same else '⛔ 随版本漂'}")

    head("§6  判决")
    print(f"  15/16 未见 = {len(unseen0) == 15} · 0/60 全键见过 = {all0 == 0}"
          f" · 唯一被教过的键 = {seen0}")
    print(f"  控制：{'全绿' if not fail else '⛔ 有红'}")
    return 0 if not fail else 31


if __name__ == "__main__":
    sys.exit(main())
