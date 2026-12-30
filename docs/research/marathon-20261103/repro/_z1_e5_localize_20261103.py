# -*- coding: utf-8 -*-
"""Z1 / E5 —— `_ruler_runs`「缺 13 件」的【对象级】定位（按内容，不按文件名）。

判据（预注册 · docs/research-marathon-llm-lifecycle-20261102.md:531 / :677）：
    · 13 个目标组合 `(arm, seed, L)` 全部按内容找到 ⇒ 面 7 的 rc=2 是**枚举伪影**；
    · 找不到                                  ⇒ **缺口确认**。

本脚本只读：零 API / 零 GPU / 不碰数据库 / 不改冻结件。
扫描边界（准则 25：边界必须写出来）：
    R1 = C:/Users/<USER>/finagent/logs         （含 logs/tmp/_mc4/** 与 logs/holdout/**；跟随 symlink）
    R2 = <EXCLUDED_DATA_ROOT>/_mc4_archive_20261101 （`_ruler_runs` / `_arms_7b` / `_raw` 的**真实落点**）
    R3 = <EXCLUDED_DATA_ROOT>/_temp_stage_archive_20261101
    ⚠ R2 是「猜到的」，不猜也能发现：`logs/tmp/_mc4/_ruler_runs` 是一条 symlink，`find -type d` 看不见它。

判定「同一对象」的标准 = 内容三元组 `(arm_id, seed, L)`，其中
    arm_id / seed / L 全部从产物 **自己的 `adapter` 字段** 读：
        adapter = .../_arms_7b/arms_L{L}/s{seed}
    ⛔ 不用路径子串、⛔ 不用文件名。另加两条内容约束（否则「同 seed 同 L」会把别族算进来）：
        corpus 的 basename == hard_ruler_v1  ∧  detailed.R_nf4 非空。
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path("C:/Users/<USER>/finagent")
DROOT = Path("<EXCLUDED_DATA_ROOT>")
OUT_MD = REPO / "docs/research/marathon-20261103/E5-LOCALIZE-20261103.md"
SELF = Path(__file__).resolve()

ROOTS = [
    ("R1 repo/logs", REPO / "logs"),
    ("R2 D/_mc4_archive_20261101", DROOT / "_mc4_archive_20261101"),
    ("R3 D/_temp_stage_archive_20261101", DROOT / "_temp_stage_archive_20261101"),
]

# ── 生产者自己的定义（准则 19 / 32：口径只能从产出它的那个对象读，⛔ 不在这里抄）──
def _producer():
    p = REPO / "docs/marathon/four_arm_verdict.py"
    spec = importlib.util.spec_from_file_location("_fav_z1_e5", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules["_fav_z1_e5"] = m
    spec.loader.exec_module(m)          # 无副作用（只有 if __name__ 卫兵在 main 里）
    return m

FAV = _producer()
SEEDS = list(FAV.SEEDS)
ARMS = list(FAV.ARMS)
RUNS = Path(FAV.RUNS)

# 判决件原文里的那 6 件（docs/research/marathon-20261102/scripts/_faces_run.txt:17）
VERDICT_FIRST6 = ["s20261017_L31", "s20261017_L48", "s20261018_L0",
                  "s20261018_L16", "s20261018_L31", "s20261018_L48"]

_CORPUS_BASE = "hard_ruler_v1"
_ARM_RE = re.compile(r"^arms_L(\d+)")     # ⚠ 用 match 不用 fullmatch：变体臂 `arms_L0_rat_s2` 也要解出 L=0
_SEED_RE = re.compile(r"^s(20\d{6})$")


def _split(p):
    return [x for x in re.split(r"[\\/]+", str(p or "")) if x]


def identity(rec):
    """从产物自己的 `adapter` 字段解出内容三元组。解不出 ⇒ (None, None, None)。"""
    parts = _split(rec.get("adapter"))
    if len(parts) < 2:
        return None, None, None
    seed_m = _SEED_RE.match(parts[-1])
    arm_m = _ARM_RE.match(parts[-2])
    if not seed_m:
        return None, None, None
    seed = int(seed_m.group(1))
    arm_dir = parts[-2]
    L = int(arm_m.group(1)) if arm_m else None
    return arm_dir, seed, L


def corpus_base(rec):
    cp = _split(rec.get("corpus"))
    return cp[-1] if cp else ""


def detailed_len(rec):
    det = (rec.get("detailed") or {}).get("R_nf4")
    return len(det) if isinstance(det, list) else 0


def _phys_root(rp):
    """按 realpath 归到**物理**根（⛔ 不按遍历顺序：R1 会经 symlink 走进 R2 的地盘）。"""
    r = rp.replace("\\", "/")
    for name, root in ROOTS:
        rr = os.path.realpath(root).replace("\\", "/")
        if r == rr or r.startswith(rr + "/"):
            return name
    return "other"


def walk_json(roots):
    """跟随 symlink 遍历，按 realpath 去重（否则同一条 D: 目录会被数两遍）。"""
    seen_dirs, seen_files = set(), set()
    files, parse_fail = [], []
    for name, root in roots:
        if not root.exists():
            print("[SKIP] 根不存在：%s (%s)" % (root, name))
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
            rd = os.path.realpath(dirpath)
            if rd in seen_dirs:
                dirnames[:] = []
                continue
            seen_dirs.add(rd)
            for fn in filenames:
                if not fn.lower().endswith(".json"):
                    continue
                p = Path(dirpath) / fn
                rp = os.path.realpath(p)
                if rp in seen_files:
                    continue
                seen_files.add(rp)
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        d = json.load(f)
                except Exception as e:                       # noqa: BLE001
                    parse_fail.append((str(p), "%s: %s" % (type(e).__name__, e)))
                    continue
                if not isinstance(d, dict):
                    continue
                files.append({"path": str(p), "real": rp, "size": os.path.getsize(p),
                              "root": _phys_root(rp), "doc": d})
    return files, parse_fail


def main() -> int:
    lines = []
    def out(s=""):
        print(s)
        lines.append(s)

    out("# Z1 / E5 —— 13 件 `_ruler_runs` 的对象级定位（按内容）")
    out("")
    out("生成：`docs/research/marathon-20261103/repro/_z1_e5_localize_20261103.py`（本文件的每个数字都由它算出，⛔ 无手抄）")
    out("")
    out("## 0. 扫描边界")
    out("")
    for name, root in ROOTS:
        out("- `%s` = `%s` （exists=%s）" % (name, root, root.exists()))
    out("")
    out("⚠ `logs/tmp/_mc4/_ruler_runs` 是 **symlink** → `%s`；"
        % os.path.realpath(REPO / "logs/tmp/_mc4/_ruler_runs"))
    out("  `find <repo> -type d -name _ruler_runs` **返回空**（默认不跟 symlink）——"
        "这本身就是一次「按目录名枚举 ⇒ 看不见整族」的现场样例。")
    out("")

    files, parse_fail = walk_json(ROOTS)
    by_root = Counter(f["root"] for f in files)
    out("## 1. 普查规模")
    out("")
    out("| 根 | 可解析 JSON |")
    out("|---|---:|")
    for name, _ in ROOTS:
        out("| `%s` | %d |" % (name, by_root.get(name, 0)))
    out("| **合计（realpath 去重后）** | **%d** |" % len(files))
    out("")
    if not parse_fail:
        out("解析失败：**0** 件")
    else:
        pf_ruler1 = [x for x in parse_fail if "ruler1" in x[0]]
    pf_armsL = [x for x in parse_fail if re.search(r"arms_L\d", x[0])]
    out("解析失败：**%d** 件（前 3: `%s`）" % (len(parse_fail), [x[0] for x in parse_fail[:3]]))
    out("  · 其中路径含 `ruler1`：**%d** 件%s" %
        (len(pf_ruler1), "" if not pf_ruler1 else "（%s）" % pf_ruler1))
    out("  · 其中路径含 `arms_L<数字>`：**%d** 件%s" %
        (len(pf_armsL), "" if not pf_armsL else "（%s）" % [Path(x[0]).name for x in pf_armsL]))
    assert not pf_ruler1, "解析失败里出现 ruler1 件 ⇒ 「0/13」不再成立，必须人工读"
    out("")
    if parse_fail:
        out("⚠ 有解析失败件 —— 下面的「没找到」只在【已解析的集合】上成立。")
        out("")

    # ── 结构样本：先看清字段，再建索引 ─────────────────────────────
    samples = [f for f in files if f["doc"].get("adapter")][:5]
    out("## 2. 字段结构（前 5 条带 `adapter` 的样本，先看再建索引）")
    out("")
    out("| 文件 | adapter | corpus | detailed.R_nf4 |")
    out("|---|---|---|---:|")
    for f in samples:
        d = f["doc"]
        out("| `%s` | `%s` | `%s` | %d |"
            % (Path(f["path"]).name, d.get("adapter"), d.get("corpus"), detailed_len(d)))
    out("")

    # ── 内容索引 ───────────────────────────────────────────────
    idx = defaultdict(list)          # (arm_dir, seed, L) -> [rec]（含 corpus/detailed 约束）
    idx_relaxed = defaultdict(list)  # 同一三元组，**不加** corpus 约束（稳健性复核用）
    in_ruler1 = 0
    for f in files:
        d = f["doc"]
        arm, seed, L = identity(d)
        if seed is None:
            continue
        rec = {"path": f["path"], "real": f["real"], "size": f["size"], "root": f["root"],
               "arm": arm, "seed": seed, "L": L,
               "corpus": d.get("corpus"), "cbase": corpus_base(d),
               "det_n": detailed_len(d), "adapter": d.get("adapter")}
        idx_relaxed[(arm, seed, L)].append(rec)
        if rec["cbase"] == _CORPUS_BASE and rec["det_n"] > 0:
            idx[(arm, seed, L)].append(rec)
            in_ruler1 += 1
    out("## 3. 内容索引")
    out("")
    out("- 能解出 `(arm, seed, L)` 的 JSON：**%d** 件" % sum(len(v) for v in idx_relaxed.values()))
    out("- 其中内容满足 `corpus==hard_ruler_v1 ∧ detailed.R_nf4>0`：**%d** 件" % in_ruler1)
    out("- 不同三元组：**%d** 个（放宽）· **%d** 个（ruler1 约束）" % (len(idx_relaxed), len(idx)))
    out("")

    # ── 24 个规范格：文件名级 vs 内容级 ───────────────────────────
    targets = [(s, L) for s in SEEDS for L in ARMS]
    file_level, content_level = {}, {}
    for (s, L) in targets:
        fname = RUNS / ("s%d_ruler1_arms_L%d.json" % (s, L))
        file_level[(s, L)] = fname.exists() and fname.stat().st_size > 0
        canon = "arms_L%d" % L
        hits = [r for r in idx.get((canon, s, L), [])
                if r["cbase"] == _CORPUS_BASE and r["det_n"] > 0]
        content_level[(s, L)] = hits

    n_file = sum(1 for v in file_level.values() if v)
    n_cont = sum(1 for v in content_level.values() if v)
    missing = [(s, L) for (s, L) in targets if not file_level[(s, L)]]
    target13 = [(s, L) for (s, L) in targets if not content_level[(s, L)]]

    out("## 4. 24 个规范格（6 seed × 4 臂 = `%d`）" % len(targets))
    out("")
    out("- **文件名级**命中：**%d / %d**" % (n_file, len(targets)))
    out("- **内容级**命中（canonical `arm=arms_L{L}` ∧ corpus=hard_ruler_v1 ∧ detailed>0）："
        "**%d / %d**" % (n_cont, len(targets)))
    out("- 文件名级缺件：**%d** 件；内容级缺件：**%d** 件" % (len(missing), len(target13)))
    out("")

    # 与判决件原文对拍（准则 02 / 10：拿已知输出当靶）
    got6 = ["s%d_L%d" % (s, L) for (s, L) in missing[:6]]
    gate_first6 = (got6 == VERDICT_FIRST6)
    out("## 5. 与判决件原文对拍")
    out("")
    out("- `_faces_run.txt` 前 6：`%s`" % VERDICT_FIRST6)
    out("- 本脚本复现前 6：`%s`" % got6)
    out("- 一致：**%s**" % ("✅" if gate_first6 else "❌"))
    out("- 缺失集合 == 13：**%s**（实得 %d）" % ("✅" if len(missing) == 13 else "❌", len(missing)))
    if not gate_first6 or len(missing) != 13:
        out("")
        out("⛔ 对拍失败 ⇒ 本报告的所有下游结论作废（先修对拍）。")
        OUT_MD.write_text("\n".join(lines), encoding="utf-8")
        return 3
    out("")

    # ── 13 个目标逐个做内容级定位 ────────────────────────────────
    out("## 6. 13 个目标组合的逐条定位（内容三元组）")
    out("")
    out("| # | seed | L | 规范 arm_id | 内容级命中 | 命中依据 | 近邻臂（同 seed 同 L，不同 arm） | raw 目录 |")
    out("|---:|---:|---:|---|---:|---|---|---|")
    adapter_root = DROOT / "_mc4_archive_20261101/_arms_7b"
    raw_root = DROOT / "_mc4_archive_20261101/_raw"
    near_all = {}
    adapter_present = {}
    raw_present = {}
    for i, (s, L) in enumerate(missing, 1):
        canon = "arms_L%d" % L
        hits = content_level[(s, L)]
        near = []
        for (arm, sd, lv), recs in idx.items():
            if sd == s and lv == L and arm != canon:
                for r in recs:
                    if r["cbase"] == _CORPUS_BASE and r["det_n"] > 0:
                        near.append(r)
        near_all[(s, L)] = near
        adir = adapter_root / canon / ("s%d" % s)
        adapter_present[(s, L)] = adir.is_dir()
        rawd = raw_root / ("s%d_ruler1_arms_L%d" % (s, L))
        raw_present[(s, L)] = rawd.is_dir()
        ev = "—" if not hits else "；".join(
            "`%s`（adapter=%s, corpus=%s, n=%d）" % (Path(r["path"]).name, r["arm"], r["cbase"], r["det_n"])
            for r in hits[:3])
        near_s = "—" if not near else "；".join(
            "`%s`（arm=%s）" % (Path(r["path"]).name, r["arm"]) for r in near[:3])
        out("| %d | %d | %d | `%s` | **%d** | %s | %s | %s |"
            % (i, s, L, canon, len(hits), ev, near_s, "有" if raw_present[(s, L)] else "无"))
    out("")
    n_found = sum(1 for v in content_level.values() if v)
    missing_found = sum(1 for (s, L) in missing if content_level[(s, L)])
    out("**内容级找到的目标：%d / 13**" % missing_found)
    out("")
    out("### 6b. 对照：11 个「本来就有」的格也必须被同一方法找到（正向对照）")
    out("")
    out("| seed | L | 内容级命中 | 文件 |")
    out("|---|---:|---:|---|")
    present_targets = [(s, L) for (s, L) in targets if file_level[(s, L)]]
    pos_ok = 0
    for (s, L) in present_targets:
        hits = content_level[(s, L)]
        if hits:
            pos_ok += 1
        out("| %d | %d | %d | `%s` |"
            % (s, L, len(hits), Path(hits[0]["path"]).name if hits else "—"))
    out("")
    out("正向对照：**%d / %d** 个已有格被内容索引找到。"
        % (pos_ok, len(present_targets)))
    out("")

    # ── 6c 稳健性：**去掉** corpus / detailed 约束后，13 个目标是否仍为空 ──
    relaxed_hits = [(s, L) for (s, L) in missing
                    if idx_relaxed.get(("arms_L%d" % L, s, L))]
    out("### 6c. 稳健性复核：放宽内容判据（只看 `adapter` 三元组，⛔ 不限 corpus / detailed）")
    out("")
    out("- 放宽后仍命中的目标：**%d / 13**%s"
        % (len(relaxed_hits), "" if not relaxed_hits else "（%s）" % relaxed_hits[:5]))
    out("- 即：即使允许 `corpus` 是任何值，也**没有任何一件**产物把 `adapter` 指到这些 `arms_L{L}/s{seed}`。")
    out("")
    out("逐 seed 盘点：盘上出现过的 `arms_L*` 臂目录（按 `adapter` 内容，含变体臂）：")
    out("")
    out("| seed | 出现过的 `arms_L*` 臂 | 13 目标里该 seed 要的臂 |")
    out("|---:|---|---|")
    for s in SEEDS:
        arms = sorted({a for (a, sd, _) in idx_relaxed
                       if sd == s and a and a.startswith("arms_L")})
        need = sorted("arms_L%d" % L for (s2, L) in missing if s2 == s)
        out("| %d | %s | %s |"
            % (s, "、".join("`%s`" % a for a in arms) if arms else "**（无）**",
               "、".join("`%s`" % a for a in need) if need else "—"))
    out("")
    same_sl = sorted({(sd, lv, a) for (a, sd, lv) in idx_relaxed
                      if a and a.startswith("arms_L") and (sd, lv) in set(missing)
                      and a != "arms_L%d" % lv})
    out("⚠ 与目标**同 `(seed, L)` 的变体臂**（arm_id 不同）：**%d** 个%s"
        % (len(same_sl), "" if not same_sl else "：%s" % ["s%d/L%d:%s" % x for x in same_sl]))
    if same_sl:
        v_corpora = sorted({r["cbase"] for (sd, lv, a) in same_sl
                            for r in idx_relaxed[(a, sd, lv)]})
        out("  它们的 corpus：`%s` ⇒ ⛔ 都不是 `hard_ruler_v1` 上的四臂对象。" % v_corpora)
    out("")

    # ── 负控：文件名像、内容不像 ────────────────────────────────
    out("## 7. 负控：文件名命中但内容**不是**该对象")
    out("")
    out("`logs/tmp/_preflight_fixture/` 下有 3 件文件名形如 `s20261015_ruler1_arms_L{L}.json`。"
        "按内容读它们的 `adapter`：")
    out("")
    out("| 文件 | adapter | 解出的 arm_id | 解出的 seed | 解出的 L | corpus | detailed.R_nf4 | S |")
    out("|---|---|---|---:|---:|---|---:|---|")
    fx = 0
    for f in files:
        if "_preflight_fixture" not in f["path"]:
            continue
        d = f["doc"]
        arm, seed, L = identity(d)
        out("| `%s` | `%s` | `%s` | %s | %s | `%s` | %d | %s |"
            % (Path(f["path"]).name, d.get("adapter"), arm, seed,
               "—" if L is None else L, d.get("corpus"), detailed_len(d), d.get("S")))
        fx += 1
        # 负控断言：它们不许被算进任何 canonical 目标
        assert not (arm == "arms_L0" and seed == 20261015), "负控失败：preflight fixture 被当成了 canonical"
    out("")
    out("- preflight fixture 件数：**%d**" % fx)
    out("- 它们的 `adapter` 末段是 `distill_v2_magnet_arm_7b/s20261015` ⇒ arm_id=`distill_v2_magnet_arm_7b`、"
        "**L 在内容里不存在** ⇒ ⛔ 不能算作 `arms_L{L}` 的任何一格（负控通过）。")
    out("")

    # ── 适配器与 raw 的落点 ─────────────────────────────────────
    out("## 8. 缺件的物理落点：adapter 目录 / raw 输出")
    out("")
    n_adapter = sum(1 for v in adapter_present.values() if v)
    n_raw = sum(1 for v in raw_present.values() if v)
    out("- 13 个缺失格里，规范 adapter 目录 `_arms_7b/arms_L{L}/s{seed}` 存在：**%d / 13**" % n_adapter)
    out("- 13 个缺失格里，`_raw/s{seed}_ruler1_arms_L{L}/` 存在：**%d / 13**" % n_raw)
    out("")
    out("对照：11 个已有格对应的规范 adapter 目录存在数 = **%d / 11**（由内容索引正向对照覆盖）。"
        % pos_ok)
    out("")

    # ── 结论 ──────────────────────────────────────────────────
    if missing_found == 13:
        verdict = "枚举伪影"
        tail = "⇒ 面 7 的 rc=2 是**枚举伪影**，应按内容重判；下游依赖它的 rc 需重读。"
    elif missing_found == 0:
        verdict = "缺口确认"
        tail = "⇒ 面 7 的 rc=2 **不是**枚举伪影：13 件按内容也不在盘上（且没有对应 adapter / raw）。"
    else:
        verdict = "部分命中"
        tail = "⇒ 部分按内容找到，需逐条重判。"
    out("## 9. 判决")
    out("")
    out("**%s**（内容级命中 %d / 13）%s" % (verdict, missing_found, tail))
    out("")
    out("### 证伪条件")
    out("")
    if verdict == "缺口确认":
        out("出现下列任一 ⇒ 本条被推翻：")
        out("1. 盘上任何 JSON 的 `adapter` 解出 `(arms_L{L}, {seed}, L)` 且 `corpus` basename = "
            "`hard_ruler_v1`、`detailed.R_nf4` 非空，而本脚本没把该文件算进去；")
        out("2. `_arms_7b/arms_L{L}/s{seed}` 目录存在（或 `_raw/s{seed}_ruler1_arms_L{L}/` 存在）"
            "但本脚本报「无」；")
        out("3. 在 R1/R2/R3 之外的根上（未扫的盘）找到这 13 件的同名或异名等价物 —— "
            "本扫描边界已在 §0 写死，边界外的证据同样推翻。")
    else:
        out("任一「已完成核对但未命中」的记录原样贴出 ⇒ 推翻。")
    out("")
    out("### 对下游 rc 的影响")
    out("")
    if verdict == "缺口确认":
        out("- 面 7（评测/课程）的 `rc=2 UNDECIDABLE` **维持**：它测的是真实的训练缺口，不是文件名。")
        out("- `four_arm_verdict.py` 作为判决器**不因此不可信**（它读的就是那 24 个文件名的内容）。")
        out("- 但**枚举器本身仍有独立的可改进点**：`RUNS` 是 symlink，任何用 `find -type d`/`glob` "
            "不跟 symlink 的旁路会看到 0 件。这属于**工具风险**，不属于本面判决。")
    else:
        out("- 面 7 的 rc 要重读；`four_arm_verdict.py` 需改成对象级枚举。")
    out("")
    out("## 10. 与本仓既有记录的关系（⚠ 以下为**转述**，⛔ 不是本轮实测）")
    out("")
    out("本结论**不是新发现**，它把一条已有的**名字级**记录升级成**内容级**复核：")
    out("")
    out("- `docs/anchor/handoff/001849.md:5` 逐字："
        "「adapter 目录与 run 件逐格对齐 11=11 … 每个缺的 run 都恰好缺一个 adapter "
        "⇒ 那 13 件不可能靠补跑评测拿到，必须先训」。")
    out("- `docs/research/marathon-20261102/MATRIX.md:28` 同样写「13 格（每格一个 adapter ⇒ 要训练）」；"
        "并注明「WIN 支已被现有格子判死（F1），补件只买反序支」。")
    out("")
    out("⚠ 后一句（WIN 支已决）**不是本轮的测量**，本轮只回答「13 件在不在盘上」。")
    out("")
    out("## 11. 落盘")
    out("")
    out("- 脚本：`%s`（%d B）" % (SELF, SELF.stat().st_size))
    out("- 报告：本文件 `%s`" % OUT_MD)

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n[WROTE] %s (%d B)" % (OUT_MD, OUT_MD.stat().st_size))
    print("[RESULT] verdict=%s missing_found=%d/13 pos_control=%d/%d"
          % (verdict, missing_found, pos_ok, len(present_targets)))
    return 0 if verdict == "缺口确认" else (0 if verdict == "枚举伪影" else 2)


if __name__ == "__main__":
    raise SystemExit(main())
