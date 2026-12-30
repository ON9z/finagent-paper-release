# -*- coding: utf-8 -*-
"""从 `magnet_corpus_v2` 派生 **+3 行** 的语料 —— 一个**步数不变**的单变量改动。

## 为什么恰好是 3 行（⛔ 不是随手取的小数）
训练器自己的公式（`scripts/mc4_qlora_train.py` → `_train7b_student.py:96`）：
`total_steps = max(1, (len(data) * epochs) // grad_accum)`，`epochs=3`、`grad_accum=16`。
- 1212 行 ⇒ `3636 // 16 = 227`
- 1213/1214/1215 行 ⇒ `3639/3642/3645 // 16 = 227` ✅
- **1216 行 ⇒ 3648 // 16 = 228** ⛔ 步数就变了

⇒ **最多只能加 3 行**而不动步数。正好 3 个待修簇（餐饮/玻璃/包装）⇒ 一行一个。

## 为什么"只加不换"比"换"好
换行 = 同时**减掉**一门已教的课 ⇒ 两个变量。加行且步数不变 ⇒ **只多教 3 个映射**，
`epochs`、`grad_accum`、`lr`、行序公式一概不动。

## 教哪一句（可证伪性设计）
每个簇在尺子上有 **15 种措辞**，每种 1 题。本件只教 **p01 =「{X}行业有哪些股票？」**，
并在 `META.taught_phrases` 里**点名**它 ⇒ 读数时**把这 1 句剔掉**，只用**其余 14 句**。
⇒ 这样「餐饮变好」才不可能是"背了那一道题"。

## 闸（每条都能被打红 —— 见 `--selftest`）
1. 行数 = 1215 **且** `total_steps == 227`
2. 原 1212 行的三份件**逐行不变**（id→内容字典相等）
3. 新 id 不与任何旧 id 重叠
4. 新行形状 = `skeleton_id` 取自 v2 已有的那一个 + `criteria.tool` + `args.industry` ∈ v2 自己的 31 个一级名
5. `train_prompts` 的 prompt **逐字节等于** `build_prompt(task)`（准则 32：用产出它的那个函数）
6. `mc4_qlora_train.load_corpus(新目录)` 跑通（训练器自己的三件一致性断言）
7. 两次构建 sha256 相同（可复现）

## rc
`0` = 全部闸绿 · `2` = 有闸红（⛔ 不许拿去训练）· `3` = 自检红（闸本身坏了）

用法：
  python -X utf8 scripts/_build_corpus_v2_plus3_20261023.py
  python -X utf8 scripts/_build_corpus_v2_plus3_20261023.py --selftest
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import pathlib
import shutil
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
# ⚠ **必须用 train-qlora venv 的 python**：父环境（3.14）缺 `structlog` ⇒ `build_prompt` 取工具 schema
#   会失败并返回「（取工具 schema 失败：No module named 'structlog'）」，
#   于是 **699/1212 条 prompt 会被误判成"漂了"**（实测：换 venv 后 = 0/1212）。
#   ⇒ 这道解释器闸不是洁癖，它挡的是**一次会写成"语料损坏"的假阳性**。
if "train-qlora" not in sys.prefix:
    print("⛔ 必须用 train-qlora venv：C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe")
    print("   当前解释器 = %s (%s)" % (sys.executable, sys.version.split()[0]))
    raise SystemExit(3)
import mc4_qlora_train as T  # noqa: E402

sys.path.insert(0, str(REPO / "evals"))
from run import SCORERS  # noqa: E402  ⭐ 判 y_hard 用【评测面自己的】打分器，⛔ 不另造

SRC = REPO / "logs" / "tmp" / "_mc4" / "magnet_corpus_v2"
DST = REPO / "logs" / "tmp" / "_mc4" / "magnet_corpus_v2_plus3"

# (口语名, 一级名) —— 三个错得最多的簇
SPEC = [("餐饮", "社会服务"), ("玻璃", "建筑材料"), ("包装", "轻工制造")]
SKEL = "mc_ind_collq"               # 取自 v2 自己已有的骨架
ID0 = 9001


def _learn_template() -> str:
    """从 v2 的 `mc_ind_collq` 行里**反推**最常用的题干模板（⛔ 不硬编码）。"""
    import collections
    c = collections.Counter()
    for r in _read(SRC / "tasks.jsonl"):
        if r.get("skeleton_id") != SKEL:
            continue
        col = (r.get("slots") or {}).get("industry")
        inp = str(r.get("input") or "")
        if col and col in inp:
            c[inp.replace(col, "{X}")] += 1
    if not c:
        raise SystemExit("⛔ 反推不出模板（v2 里没有 %s 行）" % SKEL)
    return c.most_common(1)[0][0]


TPL = ""                            # main() 里由 _learn_template() 填
FILES = ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")


def _read(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def _write(p: pathlib.Path, rows):
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                 encoding="utf-8", newline="\n")


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(dst: pathlib.Path, spec=None, n_ids=None, template=None, skel=SKEL, tamper=None):
    """把 v2 复制到 dst 并追加 len(spec) 行。`tamper` 只给自检用。"""
    template = template or _learn_template()
    spec = SPEC if spec is None else spec
    n_ids = len(spec) if n_ids is None else n_ids
    dst.mkdir(parents=True, exist_ok=True)
    tasks = _read(SRC / "tasks.jsonl")
    ys = {r["id"]: r["y_hard"] for r in _read(SRC / "y_hard.jsonl")}
    prs = {r["id"]: r["prompt"] for r in _read(SRC / "train_prompts.jsonl")}

    new_tasks, new_ys, new_prs, taught = [], [], [], []
    for i, (col, fam) in enumerate(spec):
        if i >= n_ids:
            break
        tid = "mc_%04d" % (ID0 + i)
        task = {"id": tid, "type": "tool_call", "input": template.format(X=col),
                "criteria": {"tool": "get_industry_stocks", "args": {"industry": fam}},
                "skeleton_id": skel, "slots": {"industry": col, "sw": fam}}
        prompt = T.build_prompt(task)
        if tamper == "prompt":
            prompt = prompt + " "
        new_tasks.append(task)
        new_ys.append({"id": tid, "y_hard": {"tool": "get_industry_stocks", "args": {"industry": fam}}})
        new_prs.append({"id": tid, "prompt": prompt})
        taught.append({"id": tid, "colloquial": col, "sw": fam, "phrase": template.format(X=col)})

    all_t = tasks + new_tasks
    all_y = [{"id": t["id"], "y_hard": ys[t["id"]]} for t in tasks] + new_ys
    all_p = [{"id": t["id"], "prompt": prs[t["id"]]} for t in tasks] + new_prs
    if tamper == "dup":                      # id 撞车
        all_t.append(dict(all_t[-1]))
        all_y.append(dict(all_y[-1]))
        all_p.append(dict(all_p[-1]))
    if tamper == "fam":                      # 换成一个**合法但不对**的一级名（criteria 与 y_hard 一起改，保持内部一致）
        for r, yy in zip(all_t, all_y):
            if r["id"].startswith("mc_9"):
                r["criteria"]["args"]["industry"] = "食品饮料"
                r["slots"]["sw"] = "食品饮料"
                yy["y_hard"]["args"]["industry"] = "食品饮料"
                break
    _write(dst / "tasks.jsonl", all_t)
    _write(dst / "y_hard.jsonl", all_y)
    _write(dst / "train_prompts.jsonl", all_p)
    (dst / "META.json").write_text(json.dumps({
        "kind": "magnet_corpus_v2_plus3",
        "derived_from": str(SRC.relative_to(REPO)),
        "src_sha256": {n: _sha(SRC / n) for n in FILES},
        "n_added": len(new_tasks),
        "rows": len(all_t),
        "taught": taught,
        "taught_phrases": sorted({t["phrase"] for t in taught}),
        "read_rule": "读数时把 META.taught_phrases 里那 3 句剔掉，只用其余 14 句/簇",
        "purpose": "修 餐饮/玻璃/包装 三个簇的【口语→一级】映射；⛔ 不是在补覆盖率",
        "prereg": "docs/audit-20261023/curriculum-mapping-prereg.md",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return taught


def gates(dst: pathlib.Path):
    """→ [(闸名, 是否绿, 明细)]。⛔ 任一条红就不许训练。"""
    out = []
    cfg = T.CONFIGS["full"]
    t = _read(dst / "tasks.jsonl")
    y = _read(dst / "y_hard.jsonl")
    p = _read(dst / "train_prompts.jsonl")

    steps = max(1, (len(t) * cfg["epochs"]) // cfg["grad_accum"])
    out.append(("1 行数/步数不变", len(t) == 1215 and steps == 227,
                "rows=%d（期望 1215）· steps=%d（期望 227；公式 (n*%d)//%d）"
                % (len(t), steps, cfg["epochs"], cfg["grad_accum"])))

    src_t = {r["id"]: r for r in _read(SRC / "tasks.jsonl")}
    src_y = {r["id"]: r["y_hard"] for r in _read(SRC / "y_hard.jsonl")}
    src_p = {r["id"]: r["prompt"] for r in _read(SRC / "train_prompts.jsonl")}
    same = (all(src_t.get(r["id"]) == r for r in t if r["id"] in src_t)
            and all(src_y.get(r["id"]) == r["y_hard"] for r in y if r["id"] in src_y)
            and all(src_p.get(r["id"]) == r["prompt"] for r in p if r["id"] in src_p))
    missing = set(src_t) - {r["id"] for r in t}
    out.append(("2 原 1212 行逐行不变", same and not missing,
                "missing=%d · 内容相同=%s" % (len(missing), same)))

    ids = [r["id"] for r in t]
    dup = len(ids) - len(set(ids))
    clash = set(ids) & set(src_t) - set(src_t)
    news = [r for r in t if r["id"] not in src_t]
    out.append(("3 新 id 不撞车", dup == 0 and len(news) == 3 and not (set(r["id"] for r in news) & set(src_t)),
                "总行=%d 唯一=%d 新增=%d" % (len(ids), len(set(ids)), len(news))))

    labels = set(json.loads((SRC / "META.json").read_text(encoding="utf-8"))["labels"])
    skels = {r.get("skeleton_id") for r in src_t.values()}
    bad = [(r["id"], r.get("skeleton_id"),
            ((r.get("criteria") or {}).get("args") or {}).get("industry"))
           for r in news
           if r.get("skeleton_id") not in skels
           or (r.get("criteria") or {}).get("tool") != "get_industry_stocks"
           or ((r.get("criteria") or {}).get("args") or {}).get("industry") not in labels]
    out.append(("4 新行形状合法", len(news) == 3 and not bad,
                "非法=%s（骨架取自 v2、家族名 ∈ v2 的 31 个一级名）" % (bad or "无")))

    # 4b：语义规格 —— 这三个 (口语, 一级) 对**就是** SPEC，⛔ 不许悄悄换成别的（哪怕换成一个合法一级名）
    spec_ok = []
    for r in news:
        col = (r.get("slots") or {}).get("industry")
        fam = ((r.get("criteria") or {}).get("args") or {}).get("industry")
        sw = (r.get("slots") or {}).get("sw")
        spec_ok.append((col, fam) in SPEC and sw == fam)
    out.append(("4b 三行 = SPEC 本身", len(news) == 3 and all(spec_ok),
                "逐行符合=%s（期望 %s）" % (spec_ok, list(SPEC))))

    ymap = {r["id"]: r["y_hard"] for r in y}
    pmap = {r["id"]: r["prompt"] for r in p}
    mis = [r["id"] for r in t if pmap.get(r["id"]) != T.build_prompt(r)]
    out.append(("5 prompt == build_prompt(task)", not mis, "不等 %d 条 %s" % (len(mis), mis[:5])))

    # ⚠ 我第一版这里写的是 `y_hard == criteria`，**判据是错的**：`classify` 类的 y_hard 是
    #   `{"label": ...}`，与 criteria 根本不同形（610/1212 会假红）。⇒ 改用**评测面自己的打分器**。
    ybad = []
    for r in t:
        fn = SCORERS.get(r.get("type"))
        if fn is None:
            ybad.append((r["id"], "无打分器 type=%s" % r.get("type")))
            continue
        try:
            ok, why = fn(ymap.get(r["id"]), r.get("criteria") or {})
        except Exception as e:  # noqa: BLE001
            ok, why = False, "异常 %r" % e
        if not ok:
            ybad.append((r["id"], str(why)[:40]))
    out.append(("5b y_hard 过【真 SCORERS】", not ybad,
                "不过 %d 条 %s" % (len(ybad), ybad[:3])))

    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rows = T.load_corpus(dst)
        ok6, d6 = len(rows) == len(t), "load_corpus 通过 · rows=%d" % len(rows)
    except SystemExit as e:
        ok6, d6 = False, "load_corpus 拒绝：%s" % e
    out.append(("6 训练器自己的三件一致性", ok6, d6))

    # 8 泄漏披露（⛔ 不是"通过/不通过"，是**点名**教了哪几道题 —— 读数时必须剔掉）
    r3 = [json.loads(l) for l in (REPO / "logs/tmp/_mc4/hard_ruler_v3/tasks.jsonl")
          .read_text(encoding="utf-8").splitlines() if l.strip()]
    tails = {i: str(r.get("input") or "").split("\n\n")[-1] for i, r in [(r["id"], r) for r in r3]}
    new_inputs = {r["id"]: r["input"] for r in news}
    hit = [(tid, i) for tid, s in new_inputs.items() for i, tl in tails.items() if tl == s]
    out.append(("8 泄漏披露 = 恰好 %d 道" % len(news), len(hit) == len(news),
                "命中的卷面题 = %s（读数时 ⛔ 必须剔掉）" % (sorted(hit) or "无")))
    return out, hit


def main() -> int:
    if DST.exists():
        shutil.rmtree(DST)
    taught = build(DST)
    g, hit = gates(DST)
    meta_p = DST / "META.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    meta["read_exclude_ruler3_ids"] = sorted(i for _, i in hit)
    meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, ok, detail in g:
        print("%s %-28s %s" % ("✅" if ok else "⛔", name, detail))

    # 7 可复现：再建一次到临时目录比 sha
    with tempfile.TemporaryDirectory() as td:
        d2 = pathlib.Path(td) / "again"
        build(d2)
        same = all(_sha(DST / n) == _sha(d2 / n) for n in FILES)
    print("%s %-28s %s" % ("✅" if same else "⛔", "7 两次构建逐字节相同", "sha256 %s"
                           % ({"same": True} if same else {"same": False})))
    g.append(("7 可复现", same, ""))

    print("\n新增 %d 行：" % len(taught))
    for t in taught:
        print("  %s  %-4s → %-6s  「%s」" % (t["id"], t["colloquial"], t["sw"], t["phrase"]))
    bad = [x for x in g if not x[1]]
    print("\n产出目录：%s" % DST.relative_to(REPO))
    print("# 闸：%d/%d 绿" % (len(g) - len(bad), len(g)))
    return 0 if not bad else 2


SPEC4 = SPEC + [("锂矿", "有色金属")]        # 第 4 行 ⇒ (1216*3)//16 = 228

BAD = [
    ("加 4 行 ⇒ 步数 228", dict(spec=SPEC4), "1 行数/步数不变"),
    ("id 撞车", dict(tamper="dup"), "3 新 id 不撞车"),
    ("家族名写成三级名（餐饮→餐饮）", dict(spec=[("餐饮", "餐饮")] * 3), "4 新行形状合法"),
    ("骨架不取自 v2", dict(skel="no_such_skeleton"), "4 新行形状合法"),
    # ⚠ 换成【另一个合法的一级名】时，形状闸是**故意不响**的（它只在 31 个名里查合法性）；
    #    接住它的是 4b（= SPEC 本身）。这两条分开喂，才证明两个闸不是同一个闸。
    ("换成另一个合法一级名（餐饮→食品饮料）", dict(tamper="fam"), "4b 三行 = SPEC 本身"),
    ("prompt 不逐字节等于 build_prompt", dict(tamper="prompt"), "5 prompt == build_prompt(task)"),
]


def selftest() -> int:
    checks = []
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td) / "good"
        build(d)
        gg = {n: ok for n, ok, _ in gates(d)[0]}
        allgreen = all(gg.values())
        checks.append(("好样本 ⇒ 全绿", allgreen, "%d 条闸 · 红=%s"
                       % (len(gg), [n for n, ok in gg.items() if not ok])))
    for name, kw, want in BAD:
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td) / "bad"
            build(d, **kw)
            gg = {n: ok for n, ok, _ in gates(d)[0]}
            hit = gg.get(want, None) is False
            checks.append((name + " ⇒ 该闸变红", hit, "目标闸=%s 值=%s · 全表红=%s"
                           % (want, gg.get(want), [n for n, ok in gg.items() if not ok])))
    bad = [c for c in checks if not c[1]]
    for n, ok, d in checks:
        print("%s %-42s %s" % ("✅" if ok else "⛔", n, d))
    print("\n# 自检：%d/%d" % (len(checks) - len(bad), len(checks)))
    return 0 if not bad else 3


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    raise SystemExit(main())
