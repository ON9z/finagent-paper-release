# -*- coding: utf-8 -*-
"""考试的**第 0 层判决器**：考生实例化的可分辨带宽 `R`。

## 它判什么（一句话）
> 两臂的分差 `|Δ|` **不超过同卷同配方在不同行序/seed 下的极差 `R`** ⇒
> 这个差 **⛔ 不能读成能力差**，只能读成「我还分不出来」。

## 为什么要有这一件
2026-10-22 实测（本件自己从产物重算，⛔ 不读任何人的结论）：

| 固定 | 变化 | hard_ruler_v3 | 极差 |
|---|---|---|---:|
| 语料 L0 | seed 变了 | 220 / 213 / 222 | **9** |
| seed 固定 | **行序** L∈{0,16,31,48} | 220/195/137/213 · 213/131/200/221 | **83 / 90** |

`arms_manifest.json` 自己的公式：`F(L)=head[:871-16L]+block+head[:871-16L:]`
⇒ 四臂 `rows=1212`、`bytes=369100` **逐字节相同**，只有 sha256 不同。
⇒ **一个"应该无关"的旋钮值 83–90 题**，而我要检测的效应是 3–29 题。

## 拒绝判的情形（每条都打出来，⛔ 不静默）
- 同一 seed 组里 `corpus` 不同 ⇒ ⛔ 那不是同一张卷（**这正是"不可等值"的陷阱**）
- 同一组里 `n` 不同 ⇒ ⛔ 分母不同，不能比
- 行序臂 < 3 档 ⇒ `R` 估不出来 ⇒ **判不了**
- `R == 0` ⇒ 产物可疑（准则 06：恒真/恒假的判据不许报绿）

## rc
`0` = **可分辨**（这个 Δ 授权了一个方向性结论）
`2` = **不授权**（`|Δ| ≤ R` 不可分辨 · 或数据不足/口径不齐判不了）
`3` = 自检红

⚠ `0` 的语义是「**授权方向性结论**」，⛔ 不是「跑完了」——
否则下游任何 `rc==0` 的消费方都会把「不可分辨」当成绿灯。

用法：
  python -X utf8 scripts/_exam_band_judge_20261023.py
  python -X utf8 scripts/_exam_band_judge_20261023.py --delta 29
  python -X utf8 scripts/_exam_band_judge_20261023.py --selftest
"""
from __future__ import annotations

import argparse
import contextlib
import io
import datetime
import hashlib
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
RUNS = REPO / "logs" / "tmp" / "_mc4" / "_ruler_runs"

NAME_RE = re.compile(r"^(s\d+)_(ruler\w*?)_arms_(L\d+)\.json$")


def load_arms(root: pathlib.Path, caliber: str = "lenient", notes: list | None = None):
    """→ {(paper, seed): [(L, n_ok, n, corpus, path, venue)]}；⚠ 只收 `_arms_L<d>.json`，⛔ 收 `L0_plus_*`。

    `caliber='strict'` ⇒ 用 `detailed` 逐题重算 `n_ok = ok ∧ industry == slots.sw`（`META.caliber` 的主判）。
    ⚠ 严格口径下**任何一件取不到原料**（无 `detailed` / 无 `corpus` / 无 `slots.sw`）⇒ **拒绝该件并记账**，
      ⛔ 不退回 lenient（否则会静默把两种口径混进同一个 R）。
    """
    groups: dict[tuple[str, str], list] = {}
    notes = notes if notes is not None else []
    for p in sorted(root.glob("*.json")):
        m = NAME_RE.match(p.name)
        if not m:
            continue
        seed, paper, arm = m.group(1), m.group(2), m.group(3)
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        # ⚠ 产物里 `arms` 的键是**表示法**（`R_nf4` / `M_bf16`），⛔ 不是文件名里的 L 标签。
        #   ⇒ 单臂件取唯一那一条；多臂件必须按名命中，否则**拒绝**（⛔ 不猜）。
        arms_d = j.get("arms") or {}
        if len(arms_d) == 1:
            ak = next(iter(arms_d))
            a = arms_d[ak]
        elif arm in arms_d:
            ak = arm
            a = arms_d[arm]
        else:
            continue
        if "n_ok" not in a or "n" not in a:
            # 有些旧件把分数放在 S 里
            s = (j.get("S") or {}).get(arm)
            if s is None:
                continue
            a = {"n_ok": s, "n": (j.get("n") or 240)}
        n_ok, n = int(a["n_ok"]), int(a["n"])
        if caliber == "strict":
            n_ok = _strict_ok(j, ak, notes, p.name)
            if n_ok is None:
                continue
        # ⭐ 「考场指纹」：同一张卷还不够，还得是**同一个考场**。
        #   ⚠ 实测过的反例：`_decode_sweep` 同 adapter 同语料同打分器，只改 MAX_NEW 16→48
        #   ⇒ acc 9.4% → 89.7%。⇒ 解码条件不同的两臂**不许进同一个 R 组**。
        venue = "|".join(str(j.get(k)) for k in ("decoding", "max_new_tokens", "provider"))
        groups.setdefault((paper, seed), []).append(
            (arm, n_ok, n, str(j.get("corpus") or ""), p.name, venue))
    return groups


def _strict_ok(j: dict, arm_key: str, notes: list, fname: str, _cache: dict = {}):
    """从 `detailed` 重算 strict 的通过数；取不到原料 ⇒ None + 记账（⛔ 不退回 lenient）。"""
    det = (j.get("detailed") or {}).get(arm_key)
    corpus = str(j.get("corpus") or "")
    if not isinstance(det, list) or not det or not corpus:
        notes.append("%s：⛔ strict 缺原料（detailed=%s corpus=%r）⇒ 该件不进 R"
                     % (fname, type(det).__name__, corpus))
        return None
    if corpus not in _cache:
        try:
            sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
            from _item_difficulty_20261023 import load_sw  # ⭐ 与难度件**同一个** strict 金标来源
            _cache[corpus] = load_sw(pathlib.Path(corpus))
        except Exception as e:  # noqa: BLE001
            notes.append("%s：⛔ 读不到 slots.sw（%s）⇒ 该件不进 R" % (fname, e))
            _cache[corpus] = None
    sw = _cache[corpus]
    if not sw:
        notes.append("%s：⛔ corpus 里没有 slots.sw ⇒ 该件不进 R" % fname)
        return None
    from _item_difficulty_20261023 import _hit_industry
    return sum(1 for r in det if r.get("ok") and _hit_industry(r) == sw.get(r.get("id")))


def compute_R(groups, knob: str):
    """`knob` = 'L'（组内行序）或 'seed'（组间同 L0）。

    → (R, used, refused) —— `refused` 是逐条打出来的拒绝理由。
    """
    used, refused = [], []
    if knob == "L":
        for (paper, seed), items in sorted(groups.items()):
            if len(items) < 3:
                refused.append("%s/%s: 只有 %d 个行序臂（<3）⇒ 不可估" % (paper, seed, len(items)))
                continue
            corpora = {c for _, _, _, c, _, _ in items}
            ns = {n for _, _, n, _, _, _ in items}
            venues = {v for *_, v in items}
            if len(corpora) > 1:
                refused.append("%s/%s: corpus 不一致 %s ⇒ ⛔ 不是同一张卷" % (paper, seed, sorted(corpora)))
                continue
            if len(ns) > 1:
                refused.append("%s/%s: n 不一致 %s ⇒ ⛔ 分母不同" % (paper, seed, sorted(ns)))
                continue
            if len(venues) > 1:
                refused.append("%s/%s: ⛔ **考场不一致** %s ⇒ 解码条件不同，不许拼 R"
                               % (paper, seed, sorted(venues)))
                continue
            vals = [ok for _, ok, _, _, _, _ in items]
            used.append((paper, seed, max(vals) - min(vals), len(vals)))
    else:
        by_paper: dict[str, list] = {}
        for (paper, seed), items in groups.items():
            for arm, ok, n, corpus, _fn, venue in items:
                if arm == "L0":
                    by_paper.setdefault(paper, []).append((seed, ok, n, corpus, venue))
        for paper, items in sorted(by_paper.items()):
            if len(items) < 3:
                refused.append("%s: 只有 %d 个 seed 的 L0（<3）⇒ 不可估" % (paper, len(items)))
                continue
            if len({i[3] for i in items}) > 1:
                refused.append("%s: L0 各 seed 的 corpus 不一致 ⇒ 不可估" % paper)
                continue
            if len({i[2] for i in items}) > 1:
                refused.append("%s: L0 各 seed 的 n 不一致 ⇒ 不可估" % paper)
                continue
            if len({i[4] for i in items}) > 1:
                refused.append("%s: ⛔ **考场不一致** %s ⇒ 解码条件不同，不许拼 R"
                               % (paper, sorted({i[4] for i in items})))
                continue
            vals = [ok for _, ok, _, _, _ in items]
            used.append((paper, "seed", max(vals) - min(vals), len(vals)))
    if not used:
        return None, used, refused
    return max(u[2] for u in used), used, refused


def judge(delta: int, R: int):
    """唯一的判决函数（run 与 selftest 共用 —— 准则 32）。"""
    if delta is None:
        return "判不了（没给 Δ）", 2
    if R is None or R <= 0:
        return "判不了（R 估不出来或为 0）", 2
    if abs(delta) <= R:
        # ⚠ rc **必须是 2**：本件的语义是「这个 Δ 有没有**授权**一个方向性结论」。
        #   「不可分辨」= 不授权 ⇒ 下游 `rc==0` 的消费方**不许**拿它当绿灯（准则 06）。
        return "**不可分辨**：|Δ|=%d ≤ R=%d ⇒ ⛔ 不得读成能力差" % (abs(delta), R), 2
    side = "高于" if delta > 0 else "低于"
    return "**可分辨**：|Δ|=%d > R=%d ⇒ 后一臂%s前一臂，且超出实例化带宽" % (abs(delta), R, side), 0


def build_card(verdict, rc, R, RL, Rs, groups, delta, root):
    """**三件套卡**（文献 arXiv:2607.26191：评估分数是**会过期**的知识主张）。

    ⛔ 这不是散文：下游按**字段**消费（`work-style-review-output-must-be-a-field`）。
    ⚠ 每个字段的**值都从产物里取**，⛔ 不写死；取不到就写「未记录（⚠ 未核）」。
    """
    files = sorted({it[4] for v in groups.values() for it in v})
    n_arms = sum(len(v) for v in groups.values())
    decs, nts = set(), set()
    for name in files:
        try:
            j = json.loads((root / name).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        decs.add(str(j.get("decoding")))
        nts.add(str(j.get("max_new_tokens")))
    decoder = ("; ".join(sorted(decs)) if decs else "未记录（⚠ 未核）")
    if nts:
        decoder += " · max_new_tokens=" + "/".join(sorted(nts))
    fp_src = []
    for name in files:
        p = root / name
        try:
            fp_src.append("%s:%d" % (name, p.stat().st_size))
        except OSError:
            fp_src.append("%s:?" % name)
    fp = hashlib.sha256("\n".join(fp_src).encode("utf-8")).hexdigest()[:16]
    return {
        "verdict": verdict,
        "rc": rc,
        "formality": {
            "tier": "实测",  # R 是从产物重算的，⛔ 不是转述
            "measured_from": files,
            "not_measured": [
                "⛔ 不跨解码条件外推：本件 R 取自产物的 `ok` 字段（单票贪心）；"
                "若待判的 Δ 来自别的解码条件（如 b=1024/3 票），两者不可直接相减",
                "⛔ 不跨卷借用：同一配方在 ruler1 上 R=20–37、ruler3 上 83–90",
                "⛔ 不含「我的训练流程产出的学生」这个总体命题 —— 那是跨训练方差，不是本件的 R",
            ],
        },
        "scope": {
            "papers": sorted({p for p, _ in groups}),
            "seeds": sorted({s for _, s in groups}),
            "corpora": sorted({it[3] for v in groups.values() for it in v if it[3]}),
            "n_arms": n_arms,
            "n_groups": len(groups),
            "decoder": decoder,
            "delta": delta,
            "R_used": R,
            "R_line_order": RL,
            "R_seed": Rs,
        },
        "expiry": {
            "date": (datetime.date.today() + datetime.timedelta(days=30)).isoformat(),
            "invalidated_when": [
                "`_ruler_runs/` 里任一 `_arms_L<d>.json` 增删或改字节 ⇒ inputs_fingerprint 变 ⇒ 本卡作废",
                "硬尺子换版（hard_ruler_v3 → vN）",
                "产物 `decoding` / `max_new_tokens` 变",
                "产物 `corpus` 变（= 换卷）",
            ],
            "check_how": "重跑 `python -X utf8 scripts/_exam_band_judge_20261023.py`，比对 inputs_fingerprint",
        },
        "inputs_fingerprint": fp,
    }


CARD_REQUIRED = ("formality", "scope", "expiry", "inputs_fingerprint", "verdict")


def check_card(card, groups, root):
    """卡的**双向**校验 ⇒ 返回问题列表（空 = 通过）。

    ⚠ 判据必须能红（准则 06）：这里的红点是「卡里写的」与「当场重算的」**不一致**，
    不是「有没有写」—— 后者恒真。
    """
    bad = []
    for k in CARD_REQUIRED:
        if k not in card or card[k] in (None, "", [], {}):
            bad.append("卡缺字段 %s" % k)
    if bad:
        return bad
    if card["formality"].get("tier") not in ("实测", "推断", "未核"):
        bad.append("formality.tier=%r 不在 {实测,推断,未核}" % card["formality"].get("tier"))
    n_arms = sum(len(v) for v in groups.values())
    if card["scope"].get("n_arms") != n_arms:
        bad.append("scope.n_arms=%s ⛔ 与当场数的 %d 不符" % (card["scope"].get("n_arms"), n_arms))
    if card["scope"].get("n_groups") != len(groups):
        bad.append("scope.n_groups=%s ⛔ 与当场数的 %d 不符" % (card["scope"].get("n_groups"), len(groups)))
    files = sorted({it[4] for v in groups.values() for it in v})
    fp_src = []
    for name in files:
        p = root / name
        fp_src.append("%s:%d" % (name, p.stat().st_size) if p.exists() else "%s:?" % name)
    fp = hashlib.sha256("\n".join(fp_src).encode("utf-8")).hexdigest()[:16]
    if card.get("inputs_fingerprint") != fp:
        bad.append("inputs_fingerprint=%s ⛔ 与当场重算的 %s 不符"
                   % (card.get("inputs_fingerprint"), fp))
    try:
        exp = datetime.date.fromisoformat(str(card["expiry"].get("date")))
        if exp <= datetime.date.today():
            bad.append("expiry.date=%s 已过期" % exp)
    except Exception:  # noqa: BLE001
        bad.append("expiry.date=%r 不是 ISO 日期" % card["expiry"].get("date"))
    if not card["expiry"].get("invalidated_when"):
        bad.append("expiry.invalidated_when 为空 ⇒ 到期日不可复核")
    return bad


def report(root: pathlib.Path, delta, verbose=True, caliber: str = "lenient"):
    if caliber not in ("lenient", "strict"):
        raise ValueError("caliber must be lenient|strict")
    _notes: list = []
    groups = load_arms(root, caliber=caliber, notes=_notes)
    if _notes:
        for x in _notes:
            print(x)
    if verbose:
        print("扫到 %d 个 (paper, seed) 组 · 共 %d 个臂"
              % (len(groups), sum(len(v) for v in groups.values())))
    RL, usedL, refL = compute_R(groups, "L")
    Rs, useds, refs = compute_R(groups, "seed")
    if verbose:
        print("\n[行序带宽 R_L]（同一 seed、同一卷、只挪行序）")
        for paper, seed, rng, k in usedL:
            print("  %-12s %-10s 极差=%3d  (臂数=%d)" % (paper, seed, rng, k))
        for r in refL:
            print("  ⛔ 拒绝: " + r)
        print("[seed 带宽 R_seed]（同一卷、同 L0、只换 seed）")
        for paper, _, rng, k in useds:
            print("  %-12s %-10s 极差=%3d  (seed 数=%d)" % (paper, "seed", rng, k))
        for r in refs:
            print("  ⛔ 拒绝: " + r)
        n_used = sum(k for _, _, _, k in usedL)
        print("\n分母：行序臂 %d 个参与估 R（⚠ 下界要求 ≥6）" % n_used)

    # ── 两条双向夹逼的断言（准则 05）
    problems = []
    n_used = sum(k for _, _, _, k in usedL)
    if RL is not None and n_used < 6:
        problems.append("行序臂只有 %d 个（<6）⇒ R 的稳定性没有下界" % n_used)
    if RL is not None and RL == 0:
        problems.append("R_L == 0 ⇒ 产物可疑（判据恒真）")
    if RL is not None and Rs is not None and RL < Rs:
        problems.append("R_L(%d) < R_seed(%d) ⇒ 与一手公式矛盾（行序是更强的旋钮）" % (RL, Rs))

    R = RL if RL is not None else Rs
    if problems:
        print("\n⚠ 断言问题：")
        for p in problems:
            print("  - " + p)

    verdict, rc = judge(delta, R)
    if problems:
        verdict, rc = "判不了（断言问题，见上）", 2
    print("\nR = 行序 %s / seed %s ⇒ 用的 R = %s" % (RL, Rs, R))
    if delta is not None:
        print("Δ = %d" % delta)
    print("判决：%s" % verdict)

    # ── 三件套卡（形式性 / 适用域 / 有效期）—— ⛔ 缺一个就把 rc 抬到 3
    card = build_card(verdict, rc, R, RL, Rs, groups, delta, root)
    card_bad = check_card(card, groups, root)
    if card_bad:
        print("\n⛔ 判决卡不合格（rc=3）：")
        for b in card_bad:
            print("  - " + b)
        rc = 3
        card["rc"] = rc
        card["card_problems"] = card_bad
    if verbose:
        print("\nCARD " + json.dumps(card, ensure_ascii=False))
    return rc, R


# ────────────────────────── selftest ──────────────────────────
def _mk(root: pathlib.Path, seed: str, paper: str, arm: str, ok: int, n: int, corpus: str,
        extra: dict | None = None):
    obj = {"arms": {arm: {"n_ok": ok, "n": n}}, "corpus": corpus}
    if extra:
        obj.update(extra)
    (root / ("%s_%s_arms_%s.json" % (seed, paper, arm))).write_text(
        json.dumps(obj), encoding="utf-8")


def selftest():
    cases = []

    def run(name, build, delta, want_rc, want_R=None):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            build(root)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc, R = report(root, delta, verbose=False)
            okrc = (rc == want_rc)
            okR = (want_R is None or R == want_R)
            cases.append((name, okrc and okR, "rc=%s(期望%s) R=%s(%s)"
                          % (rc, want_rc, R, "未检查" if want_R is None else "期望%s" % want_R)))

    def good(root):
        for seed, vals in (("s1", [220, 195, 137, 213]), ("s2", [213, 131, 200, 221])):
            for L, v in zip(("L0", "L16", "L31", "L48"), vals):
                _mk(root, seed, "ruler3", L, v, 240, "corpusX")

    run("① 正常产物 · Δ=29 ⇒ 不可分辨（不授权）", good, 29, 2, 90)
    run("② 正常产物 · Δ=120 ⇒ 可分辨", good, 120, 0, 90)
    run("③ Δ 恰好 == R ⇒ 不可分辨（边界，不授权）", good, 90, 2, 90)
    run("④ 行序臂不足（每 seed 只 2 个）⇒ 判不了",
        lambda r: [_mk(r, "s1", "ruler3", L, v, 240, "c") for L, v in (("L0", 220), ("L16", 195))]
        or [_mk(r, "s2", "ruler3", L, v, 240, "c") for L, v in (("L0", 213), ("L16", 131))],
        29, 2)
    run("⑤ corpus 不一致 ⇒ 判不了",
        lambda r: [(_mk(r, "s1", "ruler3", L, v, 240, "cA" if L != "L31" else "cB"))
                   for L, v in (("L0", 220), ("L16", 195), ("L31", 137))],
        29, 2)
    run("⑥ n 不一致 ⇒ 判不了",
        lambda r: [(_mk(r, "s1", "ruler3", L, v, 240 if L != "L31" else 200, "c"))
                   for L, v in (("L0", 220), ("L16", 195), ("L31", 137))],
        29, 2)

    def flat(root):  # R == 0
        for L in ("L0", "L16", "L31"):
            _mk(root, "s1", "ruler3", L, 200, 240, "c")
    run("⑦ R==0 ⇒ 判不了（判据恒真）", flat, 29, 2)

    # ── ⑧ 判决卡：**好卡要过、四个喂靶要各自红**（准则 10：机制必须能自证）
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        good(root)
        g = load_arms(root)
        card = build_card("x", 2, 90, 90, 9, g, 29, root)
        clean = not check_card(card, g, root)
        c2 = json.loads(json.dumps(card)); c2["scope"]["n_arms"] += 1
        c3 = json.loads(json.dumps(card)); c3["inputs_fingerprint"] = "deadbeef"
        c4 = json.loads(json.dumps(card)); c4["expiry"] = {}
        c5 = json.loads(json.dumps(card)); c5["formality"]["tier"] = "大概"
        red = [bool(check_card(c, g, root)) for c in (c2, c3, c4, c5)]
        cases.append(("⑧ 判决卡：好卡过 + 4 个喂靶各自红",
                      clean and all(red),
                      "clean=%s · 喂靶红=%s（n_arms / fingerprint / expiry / tier）"
                      % (clean, red)))

    # ── ⑨ 考场指纹：同一张卷、同一个 seed，但**解码条件不同** ⇒ 该组必须被拒
    #   ⚠ 喂靶要能**双向**说话：既要求「拒绝了」，也要求「R 没被拉大」
    #   （若守卫失效 ⇒ s2 的 400 会把 R 拉到 269，而 rc 可能仍是 2 ⇒ 只看 rc 会漏）。
    def mixed_venue(root):
        for seed, vals in (("s1", [220, 195, 137, 213]), ("s3", [215, 130, 205, 215])):
            for L, v in zip(("L0", "L16", "L31", "L48"), vals):
                _mk(root, seed, "ruler3", L, v, 240, "c")
        for L, v in (("L0", 213), ("L16", 131), ("L31", 200)):
            _mk(root, "s2", "ruler3", L, v, 240, "c")
        # 真实反例的形状：同 adapter 同语料，只把 MAX_NEW 16 → 48（acc 9.4% → 89.7%）
        _mk(root, "s2", "ruler3", "L48", 400, 240, "c", {"max_new_tokens": 48})

    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        mixed_venue(root)
        g = load_arms(root)
        RL, usedL, refL = compute_R(g, "L")
        venue_refused = any("考场不一致" in r for r in refL)
        bw = io.StringIO()
        with contextlib.redirect_stdout(bw):
            rc9, R9 = report(root, 29, verbose=False)
        counterfactual = 400 - 131  # s2 若被拼进来 ⇒ R 会是 269
        keep = max(220 - 137, 215 - 130)  # s1=83 · s3=85 ⇒ 守住时 R 必须是 85
        cases.append(("⑨ 同组混入不同解码条件 ⇒ ⛔ 拒绝该组（R 仍=%d，⛔ 不是 %d）"
                      % (keep, counterfactual),
                      venue_refused and R9 == keep and R9 != counterfactual and rc9 == 2,
                      "rc=%s R=%s(期望%d) 拒绝=%s 组数=%d"
                      % (rc9, R9, keep, venue_refused, len(usedL))))

    # ── ⑩/⑪ strict 口径（2026-10-23 00:5x 加）。⚠ 这两条是**双向**的：
    #   ⑩ 口径切换必须**真的改变 R**（⛔ 不是「我加了分支」）；⑪ 缺原料必须**拒绝**、⛔ 不静默退回 lenient。
    def strict_fixture(root):
        cp = root / "corpusS"
        cp.mkdir()
        with (cp / "tasks.jsonl").open("w", encoding="utf-8") as f:
            for i in (1, 2, 3):
                f.write(json.dumps({"id": "i%d" % i,
                                    "slots": {"sw": "SW%d" % i, "industry": "口语%d" % i}},
                                   ensure_ascii=False) + "\n")

        def art(seed, L, inds):
            det = [{"id": "i%d" % (i + 1), "type": "tool_call", "ok": True,
                    "why": "工具与参数都对（命中 args_any 之一: {'industry': '%s'}）" % inds[i]}
                   for i in range(3)]
            obj = {"arms": {"R_nf4": {"n_ok": 3, "n": 3}}, "corpus": str(cp),
                   "decoding": "greedy", "max_new_tokens": 256, "provider": "x",
                   "detailed": {"R_nf4": det}}
            (root / ("%s_ruler3_arms_%s.json" % (seed, L))).write_text(
                json.dumps(obj, ensure_ascii=False), encoding="utf-8")

        art("s1", "L0", ["口语1", "口语2", "口语3"])   # 回显口语名 ⇒ lenient 3 · strict 0
        art("s1", "L16", ["SW1", "SW2", "SW3"])        # 全写正式名 ⇒ strict 3
        art("s1", "L31", ["SW1", "口语2", "口语3"])    # 混合 ⇒ strict 1（⚠ 臂数必须 ≥3，否则 compute_R 判不了）

    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        strict_fixture(root)
        with contextlib.redirect_stdout(io.StringIO()):
            _, R_le = report(root, None, verbose=False, caliber="lenient")
            _, R_st = report(root, None, verbose=False, caliber="strict")
        cases.append(("⑩ 换口径必须**真的改变 R**（回显口语名 ⇒ lenient 0 / strict 3）",
                      R_le == 0 and R_st == 3,
                      "lenient R=%s(期望0) strict R=%s(期望3)" % (R_le, R_st)))

    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        good(root)                       # ⚠ 这份夹具**没有** detailed / corpus/tasks.jsonl
        with contextlib.redirect_stdout(io.StringIO()):
            _, R_st2 = report(root, None, verbose=False, caliber="strict")
        cases.append(("⑪ 缺 strict 原料 ⇒ ⛔ 拒绝（R 必须是 None，⛔ 不是退回 lenient 的 85）",
                      R_st2 is None, "strict R=%s(期望 None)" % R_st2))

    bad = [c for c in cases if not c[1]]
    for name, ok, why in cases:
        print("%s %s   %s" % ("✅" if ok else "⛔", name, why))
    print("\n# 自测结果：%d/%d 通过" % (len(cases) - len(bad), len(cases)))
    return 0 if not bad else 3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--delta", type=int, default=None, help="待判的两臂总分差（后一臂减前一臂）")
    ap.add_argument("--root", default=str(RUNS))
    ap.add_argument("--caliber", default="lenient", choices=("lenient", "strict"),
                    help="strict = 逐题 ok ∧ industry==slots.sw（META 声明的主判）；缺原料的件**拒绝**，⛔ 不退回 lenient")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    rc, _ = report(pathlib.Path(a.root), a.delta, caliber=a.caliber)
    return rc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
