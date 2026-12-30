# -*- coding: utf-8 -*-
"""**臂判决器** —— 把「读数 → F / B_A / B_O / K_hat → 分支」这一段从手工变成字段。

⭐ 为什么要有它：PREREG §14.8 写死了三条分支，**判据是 `A_fail` 上的 F**，
而它逐字警告「⛔ 不许用总 K 的变化反推 F（会把 B_A / B_O 混进 F）」。
⚠ 但在此之前，F 要靠人从 census 里读、K_hat 要靠人按公式手算 —— 那正是**缝缝补补**的形状，
而且**每一次手算都是一次夹带 B_A/B_O 的机会**。⇒ 把它做成一条命令。

输入：
  --arm  待评臂的评测产物（`{"detailed": {<arm>: [{"id","ok","why"}...]}}`）
  --base 基线评测产物（同一把尺：id 集合必须相等，否则 rc=2）
  --subsets `logs/tmp/_mc4/SUBSETS_v6_20261026.json`（四子集 + 估计量 + go/no-go 阈值）
  --ks   K 集合（可选；给了就额外算**实测** K，用来对拍 K_hat）
  --role **必填**：`control`（A/A 等零处理对照）或 `treatment`（真处理）。
     ⚠ 为什么必填：A/A 臂一评完，如果默认按 treatment 走，会打印
     「F<10 ⇒ 竞争桶假设**证伪**」——**对一条没有任何处理的臂下判决**。
     ⇒ `control` 只出**噪声带**（翻转总数 + b−c 不对称），⛔ 不出分支。
  --json 输出

产出字段（⛔ 不是散文）：
  n_fix_A         ⭐ **F** = `A_fail` 上 基线错 → 本臂对
  n_reg_A         `A_control` 上 基线对 → 本臂错（= B_A）
  n_reg_competitor `Competitor_control` 同上（B_C）
  n_reg_canary    `NonA_canary` 同上（B_canary，**计数**）
  B_O             = round(extrapolation_factor × B_canary)
  K_hat           = K_base + F − B_A − B_O
  K_measured      （仅 --ks 时）全尺实测正确数
  branch          PREREG §14.8 三支（按 **F**，⛔ 不按总 K）
  go_no_go        逐项对照 §14.8 阈值，⛔ 未达到就直说

⚠ **口径提醒（写在产出里，不靠人记）**：
  · F 只数 `A_fail`（题域口径 82 道）里的**翻转**；⛔ 不加 `A_control` 的翻转（那是别的题）。
  · ⚠ **2026-10-27 00:2x 实测订正**：原文写「`A_control` 与 `Competitor_control` 有 **50** 题重叠」，
    实算是 **208/208 —— `Competitor_control` 整体包含在 `A_control` 里**（含 208 题全在内）。
    ⇒ ⛔ 两边回归不许相加（因为**是嵌套**，不是为了躲开 50 题）。
    ⇒ ⭐ 推论一：`B_A ⊇ B_C` **恒成立** ⇒ 闸 `B_competitor_max` **不是独立闸**（`B_A≤5` 一过它必过），
      ⛔ 「四项闸全过」⛔ 不许读成四条独立证据。
    ⇒ ⭐ 推论二：`A_fail` 与两对照池交集 **0**、`NonA_canary` 与其余三池交集 **0**（都是实测）。
  · `K_hat` 是**估计**；⛔ 不许它替代 `K_measured`，两者都给出来并排看。
  · `--subsets` 的四个 id 列表会**按文件自带的 sha256 逐个复算**；对不上 ⇒ rc=2（⛔ 不静默用被改过的子集）。

退出码：0 = 出数；2 = 判不了（缺输入 / 尺不一致 / id 不在子集里）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]

# ⚠ 「同一把尺」的判据只有一份（`_s35_bucket_verdict_20261027.ruler_identity`）。
#   ⛔ 不在这里另写一份 —— 两处各写一份 = 迟早只有一处被修（准则 17）。
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    from _s35_bucket_verdict_20261027 import ruler_identity  # noqa: E402
    _IMPORT_ERR = None
except Exception as _exc:      # noqa: BLE001
    ruler_identity = None
    _IMPORT_ERR = _exc


def mcnemar_p_one_side(b: int, c: int) -> float:
    """精确 McNemar 单侧 p = P(X >= b | n=b+c, p=0.5)。b=本臂修好数，c=本臂弄坏数。

    ⛔ 不用正态近似：n 在 100 量级时它会把 p 压到 0.01 以下，而精确值还在 0.02 附近。
    ⛔ 也⛔ 不引 scipy（本机 venv 有，但判决器要能在最裸的 python 上跑）。
    """
    from math import comb
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(b, n + 1))
    return tail / (2 ** n)


def verify_subsets(S: dict) -> tuple[bool, list[str]]:
    """复算四个子集的 sha256（口径 = 换行连接，与文件生成时一致）。

    ⚠ 存在的意义：子集文件是判决的**全部**输入。若它被改过而判决照跑，
    我会得到一个「算术正确、输入错误」的判决 —— 那比 rc=2 危险得多。
    """
    import hashlib
    want = S.get("sha256") or {}
    bad = []
    for k, v in S["ids"].items():
        got = hashlib.sha256("\n".join(v).encode()).hexdigest()
        if k not in want:
            bad.append("%s 没有声明 sha256" % k)
        elif got != want[k]:
            bad.append("%s 现算 %s… != 声明 %s…" % (k, got[:12], want[k][:12]))
    return (not bad), bad


def load_okmap(path: pathlib.Path) -> tuple[str, dict[str, bool], dict[str, str]]:
    d = json.loads(path.read_text(encoding="utf-8"))
    if "detailed" not in d:
        raise SystemExit("⛔ %s 没有 detailed 段 ⇒ 判不了" % path.name)
    arm = next(iter(d["detailed"]))
    rows = d["detailed"][arm]
    ok = {r["id"]: bool(r.get("ok")) for r in rows}
    why = {r["id"]: (r.get("why") or "") for r in rows}
    return arm, ok, why


def flips(base: dict[str, bool], arm: dict[str, bool], ids) -> dict[str, list[str]]:
    fix, reg, same = [], [], 0
    for i in ids:
        b, a = base.get(i), arm.get(i)
        if b is None or a is None:
            continue
        if not b and a:
            fix.append(i)
        elif b and not a:
            reg.append(i)
        else:
            same += 1
    return {"fix": fix, "reg": reg, "same": same}


def load_teacher(path: pathlib.Path) -> dict[str, bool]:
    """老师逐题 ok（= 3 票多数）。⚠ 与学生的 1 次贪心**预算不对等** —— 报的时候必须带上这一条。"""
    d = json.loads(path.read_text(encoding="utf-8"))
    recs = d.get("recs")
    if not isinstance(recs, list) or not recs:
        raise SystemExit("⛔ %s 没有 recs ⇒ 判不了师生配对" % path.name)
    return {r["id"]: bool(r.get("ok")) for r in recs}


def train_manifest(eval_doc: dict) -> tuple[dict | None, str]:
    """从评估件的 `.adapter` 指向的臂目录取 `TRAIN_MANIFEST.json`。

    ⚠ 返回 (None, 原因) 时 ⛔ 不当成「通过」—— 见 `provenance()`。
    """
    a = eval_doc.get("adapter")
    if not a:
        return None, "评估件没有 `.adapter` 字段"
    p = pathlib.Path(a)
    for q in (p / "TRAIN_MANIFEST.json", p.parent / "TRAIN_MANIFEST.json"):
        if q.exists():
            return json.loads(q.read_text(encoding="utf-8")), str(q)
    return None, "在 %s 及其上一级都找不到 TRAIN_MANIFEST.json" % p


# 「同配方」要逐项相等的那几个键（⚠ 只放**训练数学**相关的）。
# ⛔ 2026-10-27 02:5x 移除 `n_train`：它是**语料属性**、不是配方 —— 放在这里会把
#    「语料规模变了」误报成「配方被改了」（准则 16：能直接量就别用代理）。
#    ⚠ 语料规模这一维由 `corpus_sha256` 直接覆盖，不需要再借 n_train。
_SAME_TRAIN_KEYS = ("config", "base", "target_modules")


def _compare_manifests(role: str, ma: dict, mb: dict) -> list[str]:
    """训练侧 provenance 的双向夹逼（准则 05）。返回违规清单（空 = 通过）。

    ⭐ 为什么要双向：只查「配方相同」会放过「语料根本没换」（处理臂无处理）；
    只查「语料不同」会放过「配方被顺手改了」（差异没法归因到语料）。
    ⚠ 这一条有实伤出处：10-21 §30「语料三份同名，训练用的是另一份」。

    ⭐ 语料身份 = **路径 + 内容哈希**，且**哈希是主判据**（准则 16）：
    只比路径字符串看不见「同一条路径、内容被改过」—— 那正是 §30 的形状。
    ⚠ 任一边缺 `corpus_sha256` ⇒ **判不了**（⛔ 退回「只比路径」不等于通过）。
    """
    bad = []
    for k in _SAME_TRAIN_KEYS:
        if ma.get(k) != mb.get(k):
            bad.append("同配方破裂 %s：arm=%r · base=%r" % (k, ma.get(k), mb.get(k)))
    pa, pb = ma.get("corpus"), mb.get("corpus")
    sa, sb = ma.get("corpus_sha256"), mb.get("corpus_sha256")
    if not sa or not sb:
        bad.append("训练语料内容哈希缺失（arm=%r · base=%r）⇒ 判不了："
                   "「同一条路径」⛔ 不等于「同一份内容」" % (pa, pb))
        return bad
    if role == "control":
        if pa != pb:
            bad.append("对照臂的**训练语料路径不同**（arm=%r · base=%r）⇒ 它不是零处理对照" % (pa, pb))
        if sa != sb:
            bad.append("对照臂的**训练语料内容不同**（路径%s）⇒ 不是零处理对照"
                       % ("相同" if pa == pb else "也不同"))
    if role == "treatment" and sa == sb:
        bad.append("处理臂的**训练语料内容哈希与基线相同**（%r）⇒ 语料其实没变，判决无意义" % (pb,))
    return bad


def provenance(role: str, arm_doc: dict, base_doc: dict) -> tuple[bool, list[str]]:
    """读两份训练清单并比对。⚠ 任一份读不到 ⇒ 判不了（⛔ 不是「通过」）。"""
    ma, where_a = train_manifest(arm_doc)
    mb, where_b = train_manifest(base_doc)
    if ma is None or mb is None:
        return False, ["训练清单缺失 ⇒ 判不了：arm %s · base %s" % (where_a, where_b)]
    bad = _compare_manifests(role, ma, mb)
    return (not bad), bad


def verdict(arm_path: pathlib.Path, base_path: pathlib.Path, sub_path: pathlib.Path,
            ks_path: pathlib.Path | None, role: str = "treatment",
            teacher_path: pathlib.Path | None = None,
            extra_path: pathlib.Path | None = None) -> tuple[int, dict]:
    _, a_ok, _ = load_okmap(arm_path)
    b_arm, b_ok, _ = load_okmap(base_path)
    S = json.loads(sub_path.read_text(encoding="utf-8"))
    est = S["Estimator"]
    ids = S["ids"]

    # ---------- 入口：子集文件必须与它自己声明的 sha256 一致 ----------
    ok_ids, bad_ids = verify_subsets(S)
    if not ok_ids:
        return 2, {"fatal": "子集文件被改过（现算 sha256 != 文件自带）⇒ 判不了",
                   "subset_integrity": bad_ids}

    # ---------- 入口：必须是同一把尺 ----------
    if set(a_ok) != set(b_ok):
        only_a = sorted(set(a_ok) - set(b_ok))[:5]
        only_b = sorted(set(b_ok) - set(a_ok))[:5]
        return 2, {"fatal": "两臂 id 集合不等 ⇒ 判不了（⛔ 不是「没有变化」）",
                   "arm_only": only_a, "base_only": only_b,
                   "n_arm": len(a_ok), "n_base": len(b_ok)}

    # ---------- 只读诊断增补（⛔ 不参与 F / B_A / B_O 算术） ----------
    diag = None
    if extra_path:
        X = json.loads(extra_path.read_text(encoding="utf-8"))
        okx, badx = verify_subsets(X)
        if not okx:
            return 2, {"fatal": "诊断增补文件被改过（现算 sha256 != 文件自带）⇒ 判不了",
                       "addendum_integrity": badx}
        diag = {k: flips(b_ok, a_ok, v) for k, v in X["ids"].items()}

    res: dict = {"arm_file": arm_path.name, "base_file": base_path.name,
                 "subsets_file": sub_path.name, "baseline_arm": b_arm,
                 "flip_counts": {}}
    per = {}
    for name in ("A_fail", "A_control", "Competitor_control", "NonA_canary"):
        f = flips(b_ok, a_ok, ids[name])
        per[name] = f
        res["flip_counts"][name] = {"n": len(ids[name]), "fix": len(f["fix"]),
                                    "reg": len(f["reg"]), "same": f["same"],
                                    "fix_ids": f["fix"][:40], "reg_ids": f["reg"][:40]}

    if diag is not None:
        res["diagnostic_subsets"] = {}
        for k, f in diag.items():
            res["diagnostic_subsets"][k] = {
                "n": len(X["ids"][k]),
                "fix": len(f["fix"]), "reg": len(f["reg"]),
                "teacher_right_on_base_wrong": (X.get("teacher_ok") or {}).get(k),
                "scope": (X.get("scope") or {}).get(k, "base_wrong"),
                "_note": "⛔ 只读诊断：不参与 F / B_A / B_O / K_hat 的算术",
            }

    # ---------- 估计量 ----------
    F = len(per["A_fail"]["fix"])
    B_A = len(per["A_control"]["reg"])
    B_C = len(per["Competitor_control"]["reg"])
    B_canary = len(per["NonA_canary"]["reg"])
    fac = est["extrapolation_factor"]
    B_O = round(fac * B_canary)
    K_hat = est["K_base"] + F - B_A - B_O

    # ---------- 实测 K（给了 K 集合才算） ----------
    K_measured = None
    if ks_path:
        Kd = json.loads(ks_path.read_text(encoding="utf-8"))
        ks = set(Kd["ids"])
        have = [i for i in ks if i in a_ok]
        # ⭐ K 集上本臂 vs 基线（同一把尺 ⇒ 配对，直接出 b/c/p）
        kb = sum(1 for i in have if b_ok.get(i))
        ka = sum(1 for i in have if a_ok[i])
        fk = [i for i in have if not b_ok.get(i) and a_ok[i]]   # b: 本臂修好
        rg = [i for i in have if b_ok.get(i) and not a_ok[i]]   # c: 本臂弄坏
        teacher_ok = Kd.get("teacher_ok")
        K_measured = {
            "n_K": len(ks), "n_covered": len(have),
            "K_ok": ka,
            "complete": (len(have) == len(ks)),
            "K_base_on_K": kb,
            "b_fix": len(fk), "c_reg": len(rg),
            "net": len(fk) - len(rg),
            # ⚠ 单侧：H1 = 本臂 > 基线。b<c 时 p 会接近 1 —— 那是「没变好」，⛔ 不是「变好但不显著」
            # ⚠ 2026-10-27 订正：原来 `round(p, 6)` 会把 6.589e-08 舍成 **0.0**
            #   ⇒ 判据件里出现「精确 McNemar 的 p 恰好 = 0」这个不可能值，
            #   下游任何 `if p == 0` 告警会误报，`-log10(p)` 无意义，且 6.6e-8 与 1e-300 在盘上不可区分。
            #   ⛔ 不四舍五入：JSON 能原样存浮点，判决要的是**可复算**。
            "p_arm_gt_base": mcnemar_p_one_side(len(fk), len(rg)),
            "teacher_ok": teacher_ok,
            "gap_to_teacher": (teacher_ok - ka) if teacher_ok is not None else None,
            "_lines": {"追平783": teacher_ok,
                       "冻结反超784": (teacher_ok + 1) if teacher_ok is not None else None,
                       "显著反超≈810": 810},
            "_dist": ({"vs_783": (teacher_ok - ka) if teacher_ok is not None else None,
                       "vs_784": (teacher_ok + 1 - ka) if teacher_ok is not None else None,
                       "vs_810": 810 - ka}),
            "vs_teacher": None,
        }
        # ⭐ 师生配对（这才是「超越老师」该用的统计）：b=生对师错，c=生错师对
        if teacher_path:
            tp = load_teacher(teacher_path)
            both = [i for i in ks if i in tp and i in a_ok]
            bb = sum(1 for i in both if a_ok[i] and not tp[i])
            cc = sum(1 for i in both if tp[i] and not a_ok[i])
            K_measured["vs_teacher"] = {
                "n_paired": len(both),
                "teacher_ok": sum(1 for i in both if tp[i]),
                "student_ok": sum(1 for i in both if a_ok[i]),
                "b": bb, "c": cc,
                # ⚠ 2026-10-27 订正：见上面 `p_arm_gt_base` 的同一条理由 —— ⛔ 不许舍入 p。
                "p_student_gt_teacher": mcnemar_p_one_side(bb, cc),
                "_budget_asymmetry": "老师 3 票多数 vs 学生 1 次贪心（⛔ 报 p 时必须同时报这一条）",
            }

    # ---------- ⭐ 角色闸：对照臂 ⛔ 不出分支 ----------
    noise = {}
    for name, f in per.items():
        noise[name] = {"flips": len(f["fix"]) + len(f["reg"]),
                       "up": len(f["reg"]), "down": len(f["fix"]),   # up = 弄坏(从对到错)，down = 修好
                       "net": len(f["fix"]) - len(f["reg"])}
    res["noise_floor"] = noise
    res["role"] = role

    # ---------- PREREG §14.8 三支（⭐ 只按 F） ----------
    if role != "treatment":
        res.update({"F": F, "B_A": B_A, "B_competitor": B_C, "B_canary_count": B_canary,
                    "B_canary_pp": round(100.0 * B_canary / max(1, len(ids["NonA_canary"])), 2),
                    "B_O": B_O, "K_base": est["K_base"], "K_hat": K_hat,
                    "K_measured": K_measured,
                    "branch": None,
                    "branch_reason": ("role=control（零处理对照）⇒ ⛔ 不出分支判决；"
                                      "本节只产出**噪声带**：A_fail 上翻转 %d 次（净 %+d）"
                                      % (noise["A_fail"]["flips"], noise["A_fail"]["net"])),
                    "gates": None, "all_gates_pass": None})
        return 0, res

    if F >= 25:
        branch = "F>=25 ⇒ 竞争桶假设成立 ⇒ v6 只做「A 轴内部腾挪」（总数仍 1212）"
    elif F < 10:
        branch = ("F<10 ⇒ 竞争桶假设【证伪】⇒ ⛔ 不加剂量，改跑【竞争桶移除对照臂】"
                  "（把竞争名拿掉但不加目标行）")
    else:
        branch = "10<=F<25 ⇒ 剂量不足（非方向错）⇒ v6 按 1:1 补到 top3，仍不动其他轴"

    g = est["go_no_go"]
    canary_pp = round(100.0 * B_canary / max(1, len(ids["NonA_canary"])), 2)
    gates = {
        "F_min": {"want": ">=", "threshold": g["F_min"], "got": F, "pass": F >= g["F_min"]},
        "B_A_max": {"want": "<=", "threshold": g["B_A_max"], "got": B_A, "pass": B_A <= g["B_A_max"]},
        "B_competitor_max": {"want": "<=", "threshold": g["B_competitor_max"], "got": B_C,
                             "pass": B_C <= g["B_competitor_max"]},
        "B_canary_pp_max": {"want": "<=", "threshold": g["B_canary_pp_max"], "got": canary_pp,
                            "pass": canary_pp <= g["B_canary_pp_max"]},
    }
    res.update({
        "F": F, "B_A": B_A, "B_competitor": B_C, "B_canary_count": B_canary,
        "B_canary_pp": canary_pp, "B_O": B_O, "K_base": est["K_base"],
        "K_hat": K_hat, "K_measured": K_measured,
        "branch": branch, "gates": gates,
        "all_gates_pass": all(v["pass"] for v in gates.values()),
        "_caliber": [
            "F 只数 A_fail（题域口径 82）里的翻转；⛔ 不加 A_control 的翻转",
            "A_control 与 Competitor_control 有 50 题重叠 ⇒ ⛔ 两边回归不许相加",
            "K_hat 是估计；⛔ 不许它替代 K_measured",
            "分支只按 F；⛔ 不用总 K 变化反推 F（PREREG §14.8 逐字）",
        ],
    })
    return 0, res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="")
    ap.add_argument("--base", default="")
    ap.add_argument("--subsets", default="")
    ap.add_argument("--ks", default="")
    ap.add_argument("--teacher", default="")
    ap.add_argument("--extra-subsets", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--role", default="", choices=["", "control", "treatment"])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        import tempfile
        base_p = REPO / "logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json"
        sub_p = REPO / "logs/tmp/_mc4/SUBSETS_v6_20261026.json"
        extra_p = REPO / "logs/tmp/_mc4/SUBSETS_v6_ADDENDUM_20261027.json"
        ks_p = REPO / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
        teacher_p = REPO / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json"
        bdir = json.loads(base_p.read_text(encoding="utf-8"))
        S = json.loads(sub_p.read_text(encoding="utf-8"))
        ids = S["ids"]
        n_pass = n_all = 0
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)

            def write(name, mutate) -> pathlib.Path:
                d = json.loads(json.dumps(bdir))
                arm = next(iter(d["detailed"]))
                for r in d["detailed"][arm]:
                    mutate(r)
                p = td / name
                p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                return p

            # ① 与基线逐字相同 ⇒ F=0、所有回归=0、K_hat=K_base 且走 F<10 支
            p = write("same.json", lambda r: None)
            rc, r = verdict(p, base_p, sub_p, None)
            ok = (rc == 0 and r["F"] == 0 and r["B_A"] == 0 and r["B_O"] == 0
                  and r["K_hat"] == r["K_base"] and r["branch"].startswith("F<10"))
            n_all += 1; n_pass += ok
            print("%s ① 零变化 ⇒ F=0 K_hat=K_base  F<10 支  rc=%d" % ("✅" if ok else "🔴", rc))

            # ② 精确翻转：A_fail 修好 30 道 ⇒ F 必须是 30（⛔ 不是 30+别的）
            target = set(ids["A_fail"][:30])

            def m2(r):
                if r["id"] in target:
                    r["ok"] = True
            p = write("fix30.json", m2)
            rc, r = verdict(p, base_p, sub_p, None)
            ok = (rc == 0 and r["F"] == 30 and r["K_hat"] == r["K_base"] + 30)
            n_all += 1; n_pass += ok
            print("%s ② 只修 A_fail 的 30 道 ⇒ F=30（不多算）  F=%d K_hat=%d"
                  % ("✅" if ok else "🔴", r.get("F"), r.get("K_hat")))

            # ③ 在 A_control 上弄坏 4 道 ⇒ B_A=4（⛔ 不许算进 F）
            ctl = set(ids["A_control"][:4])

            def m3(r):
                if r["id"] in ctl:
                    r["ok"] = False
            p = write("reg4.json", m3)
            rc, r = verdict(p, base_p, sub_p, None)
            ok = (rc == 0 and r["B_A"] == 4 and r["F"] == 0)
            n_all += 1; n_pass += ok
            print("%s ③ A_control 弄坏 4 道 ⇒ B_A=4 且 F 仍为 0  B_A=%d F=%d"
                  % ("✅" if ok else "🔴", r.get("B_A"), r.get("F")))

            # ④ 只跑了一半的尺（id 集合不等）⇒ rc=2（⛔ 不是「没变化」）
            d = json.loads(json.dumps(bdir))
            arm = next(iter(d["detailed"]))
            d["detailed"][arm] = d["detailed"][arm][:50]
            p = td / "half.json"
            p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            rc, r = verdict(p, base_p, sub_p, None)
            ok = (rc == 2 and "判不了" in (r.get("fatal") or ""))
            n_all += 1; n_pass += ok
            print("%s ④ 尺不完整 ⇒ rc=2 判不了  rc=%d" % ("✅" if ok else "🔴", rc))

            # ⑤ 分支判据必须是 F 不是总 K：修 30 道 A_fail + 弄坏 25 道 A_control
            #    ⇒ 净 K 只 +5，但分支必须仍走 F>=25 支（若按总 K 会误走 F<10 支）
            mix = set(ids["A_fail"][:30])
            bad = set(ids["A_control"][:25])

            def m5(r):
                if r["id"] in mix:
                    r["ok"] = True
                elif r["id"] in bad:
                    r["ok"] = False
            p = write("mix.json", m5)
            rc, r = verdict(p, base_p, sub_p, None)
            ok = (rc == 0 and r["F"] == 30 and r["B_A"] == 25 and r["branch"].startswith("F>=25"))
            n_all += 1; n_pass += ok
            print("%s ⑤ 净 K 只 +5 但 F=30 ⇒ 必须走 F>=25 支  F=%d B_A=%d K_hat=%d"
                  % ("✅" if ok else "🔴", r.get("F"), r.get("B_A"), r.get("K_hat")))

            # ⑥ ⭐ 同一个臂改判为 control ⇒ **⛔ 不出分支**，只出噪声带
            #    （防的是：A/A 零处理臂一评完就被判「证伪」）
            rc, r = verdict(p, base_p, sub_p, None, "control")
            ok = (rc == 0 and r["branch"] is None and r["gates"] is None
                  and r["noise_floor"]["A_fail"]["flips"] == 30
                  and r["noise_floor"]["A_fail"]["net"] == 30)
            n_all += 1; n_pass += ok
            print("%s ⑥ role=control ⇒ branch=None，只出噪声带  flips=%s"
                  % ("✅" if ok else "🔴", r.get("noise_floor", {}).get("A_fail")))

            # ⑦ 零处理臂 ⇒ 噪声带必须报 0 翻转（证明噪声带不是恒真地非零，也不是恒真地零）
            p0 = write("zero.json", lambda r: None)
            rc, r = verdict(p0, base_p, sub_p, None, "control")
            ok = (rc == 0 and all(v["flips"] == 0 for v in r["noise_floor"].values()))
            n_all += 1; n_pass += ok
            print("%s ⑦ 零处理臂 ⇒ 噪声带全 0  %s" % ("✅" if ok else "🔴",
                                                    {k: v["flips"] for k, v in r["noise_floor"].items()}))

            # ⑧ 子集文件被改过（id 删一条、sha256 不动）⇒ rc=2（⛔ 不静默用被改过的子集）
            tam = json.loads(json.dumps(S))
            tam["ids"]["A_fail"] = tam["ids"]["A_fail"][:-1]
            tp_ = td / "subsets_tampered.json"
            tp_.write_text(json.dumps(tam, ensure_ascii=False), encoding="utf-8")
            rc, r = verdict(p0, base_p, tp_, None)
            ok = (rc == 2 and "sha256" in json.dumps(r, ensure_ascii=False))
            n_all += 1; n_pass += ok
            print("%s ⑧ 子集被改过 ⇒ rc=2  rc=%d" % ("✅" if ok else "🔴", rc))

            # ⑨ McNemar 精确单侧的三条【解析锚点】——⛔ 不是拿它自己比自己
            from math import comb
            a1 = mcnemar_p_one_side(0, 5)                      # P(X>=0)=1
            a2 = mcnemar_p_one_side(5, 0)                      # (1/2)^5
            b_, c_ = 7, 3
            nn = b_ + c_
            ident = (mcnemar_p_one_side(b_, c_) + mcnemar_p_one_side(c_, b_)
                     - (1.0 + comb(nn, b_) / 2 ** nn))         # 恒等式 P(b,c)+P(c,b)=1+P(X=b)
            mono = all(mcnemar_p_one_side(x, 5) > mcnemar_p_one_side(x + 1, 5) for x in range(0, 5))
            ok = (abs(a1 - 1.0) < 1e-12 and abs(a2 - 2 ** -5) < 1e-12
                  and abs(ident) < 1e-12 and mono)
            n_all += 1; n_pass += ok
            print("%s ⑨ McNemar 解析锚点 (0,5)=%.6f (5,0)=%.6f 恒等式残差=%.1e 单调=%s"
                  % ("✅" if ok else "🔴", a1, a2, ident, mono))

            # ⑩ 师生配对必须**重现独立分解**：K 集 906 上 老师 783 / 学生 744
            #    ⇒ b(生对师错)=744-676=68 · c(生错师对)=783-676=107（676 = 双双对，来自 FINDING 四格表）
            #    ⚠ 拿【另一条通路算出来的已知值】当靶，⛔ 不是拿它自己比自己
            rc, r = verdict(p0, base_p, sub_p, ks_p, "treatment", teacher_p)
            vt = (r.get("K_measured") or {}).get("vs_teacher") or {}
            ok = (rc == 0 and vt.get("teacher_ok") == 783 and vt.get("student_ok") == 744
                  and vt.get("b") == 68 and vt.get("c") == 107
                  and vt.get("p_student_gt_teacher", 0) > 0.99)
            n_all += 1; n_pass += ok
            print("%s ⑩ 师生配对重现分解：师 %s / 生 %s · b=%s c=%s · p=%.4f（>0.99 ⇒ 学生落后）"
                  % ("✅" if ok else "🔴", vt.get("teacher_ok"), vt.get("student_ok"),
                     vt.get("b"), vt.get("c"), vt.get("p_student_gt_teacher", -1)))

            # ⑪ ⭐ 双向夹逼：修好 10 道 ARG_OMIT ⇒
            #    (a) A 轴算术 **一点都不能变**（F 仍 0、K_hat 仍 = K_base）—— 这是"看不见"的那一面；
            #    (b) 但诊断面 **必须报出 10** —— 这是"看见"的那一面。
            #    只断言其中一面 ⇒ 会漏掉另一种坏法（要么它偷偷改了算术，要么它其实没接线）。
            X = json.loads(extra_p.read_text(encoding="utf-8"))
            arg10 = set(X["ids"]["ARG_OMIT"][:10])

            def m11(r):
                if r["id"] in arg10:
                    r["ok"] = True
            p11 = write("arg10.json", m11)
            rc0, r0 = verdict(p11, base_p, sub_p, None)
            rc1, r1 = verdict(p11, base_p, sub_p, None, "treatment", None, extra_p)
            ok = (rc0 == 0 and rc1 == 0
                  and r0["F"] == 0 and r1["F"] == 0
                  and r0["K_hat"] == r1["K_hat"]
                  and r1["diagnostic_subsets"]["ARG_OMIT"]["fix"] == 10)
            n_all += 1; n_pass += ok
            print("%s ⑪ 修 10 道 ARG_OMIT ⇒ A 轴算术不变(F=%d,K_hat=%d) 但诊断报 fix=%s"
                  % ("✅" if ok else "🔴", r1.get("F"), r1.get("K_hat"),
                     (r1.get("diagnostic_subsets") or {}).get("ARG_OMIT", {}).get("fix")))

            # ⑫ 增补文件被改过 ⇒ rc=2
            tX = json.loads(json.dumps(X))
            tX["ids"]["ARG_OMIT"] = tX["ids"]["ARG_OMIT"][:-1]
            tp2 = td / "addendum_tampered.json"
            tp2.write_text(json.dumps(tX, ensure_ascii=False), encoding="utf-8")
            rc, r = verdict(p0, base_p, sub_p, None, "treatment", None, tp2)
            ok = (rc == 2 and "addendum_integrity" in json.dumps(r, ensure_ascii=False))
            n_all += 1; n_pass += ok
            print("%s ⑫ 增补被改过 ⇒ rc=2  rc=%d" % ("✅" if ok else "🔴", rc))

        # ---- provenance 闸的喂靶（3 绿 + 4 红）----
        # ⚠ 这些直接喂 `_compare_manifests`（纯函数），⛔ 不碰盘上任何清单。
        cfg = {"r": 16, "alpha": 32, "seq": 1024, "lr": 1e-4, "epochs": 3,
               "grad_accum": 16, "seed": 20261019}
        sha_v2 = {"tasks.jsonl": "2c612c94"}
        sha_v3 = {"tasks.jsonl": "9f00ab11"}
        good = {"config": cfg, "base": 7, "target_modules": ["q_proj"], "n_train": 1212,
                "corpus": "logs/tmp/_mc4/magnet_corpus_v2", "corpus_sha256": sha_v2}
        pcases = [
            ("对照：同配方同语料 ⇒ 绿",
             "control", good, dict(good), True),
            ("对照：语料路径+内容都换了 ⇒ 红",
             "control", dict(good, corpus="logs/tmp/_mc4/magnet_corpus_v3_x",
                             corpus_sha256=sha_v3), good, False),
            # ⭐ §30 的形状：路径一字不改、内容被改过 —— 只比路径会漏
            ("对照：同一路径但内容被改 ⇒ 红",
             "control", dict(good, corpus_sha256=sha_v3), good, False),
            ("对照：内容哈希缺失 ⇒ 红（判不了）",
             "control", dict(good, corpus_sha256=None), good, False),
            ("处理：语料与基线完全相同 ⇒ 红（没有处理）",
             "treatment", dict(good), dict(good), False),
            ("处理：语料换了但 seed 也换了 ⇒ 红（配方破裂）",
             "treatment", dict(good, corpus="v3", corpus_sha256=sha_v3,
                               config=dict(cfg, seed=1)), dict(good), False),
            ("处理：只换语料内容（路径不变）⇒ 绿",
             "treatment", dict(good, corpus_sha256=sha_v3), dict(good), True),
        ]
        for nm, role, ma, mb, want_ok in pcases:
            bad = _compare_manifests(role, ma, mb)
            ok = (not bad) == want_ok
            n_all += 1; n_pass += ok
            print("%s ⑬ %-34s 期望绿=%-5s 实际绿=%s" % ("✅" if ok else "🔴", nm, want_ok, not bad))

        print("自证：%d/%d 通过" % (n_pass, n_all))
        return 0 if n_pass == n_all else 1

    if not a.arm or not a.base or not a.subsets:
        print("⛔ 缺 --arm/--base/--subsets（且未给 --selftest）⇒ 判不了")
        return 2
    if a.ks and not a.teacher:
        print("⚠ 给了 --ks 但没给 --teacher ⇒ 只出「本臂 vs 基线」，"
              "⛔ 出不了「学生 vs 老师」的配对 p（那才是「超越老师」该用的统计）")
    if a.role not in ("control", "treatment"):
        print("⛔ 缺 --role {control|treatment} ⇒ 判不了。"
              "⚠ 不给默认值是因为：把 A/A 零处理臂当 treatment 会打印"
              "「F<10 ⇒ 证伪」—— 那是对无处理臂下判决。")
        return 2
    for s in (a.arm, a.base, a.subsets):
        if not pathlib.Path(s).exists():
            print("⛔ 输入不存在：%s ⇒ 判不了（⛔ 不是「无变化」）" % s)
            return 2
    doc_arm = json.loads(pathlib.Path(a.arm).read_text(encoding="utf-8"))
    doc_base = json.loads(pathlib.Path(a.base).read_text(encoding="utf-8"))

    # ⭐ 闸 A：同一把尺（id 集 + 解码预算 + 解码方式）。⚠ 判据复用 §35 那份，⛔ 不各写一份。
    if ruler_identity is None:
        print("⛔ 判不了 —— 尺子判据模块导入失败：%s" % _IMPORT_ERR)
        return 2
    _, ok_a0, _ = load_okmap(pathlib.Path(a.arm))
    _, ok_b0, _ = load_okmap(pathlib.Path(a.base))
    rbad, rnotes = ruler_identity(doc_base, a.base, doc_arm, a.arm, list(ok_b0), list(ok_a0))
    if rbad:
        print("⛔ 判不了 —— 两份件不是同一把尺：")
        for x in rbad:
            print("   ·", x)
        return 2
    for x in rnotes:
        print("  ⚠ 尺子备注：%s" % x)

    # ⭐ 闸 B：训练侧 provenance（准则 05 双向夹逼）：配方必须同、语料必须按 role 反/同。
    # ⚠ 两道闸都放在出判决**之前** —— 否则「语料没换」的臂会照样打出一份看起来很正常的读数。
    pv_ok, pv_bad = provenance(a.role, doc_arm, doc_base)
    if not pv_ok:
        print("⛔ 判不了 —— 训练侧 provenance 不成立：")
        for x in pv_bad:
            print("   ·", x)
        return 2
    # ⚠ 通过时也要留痕：⛔ 不许让「闸 B 跑没跑」只能靠「没报错」去猜（准则 09 接线≠生效）
    _ma, _ = train_manifest(doc_arm)
    _mb, _ = train_manifest(doc_base)
    _sa = (_ma or {}).get("corpus_sha256") or {}
    _sb = (_mb or {}).get("corpus_sha256") or {}
    print("  ⭐ provenance（role=%s）：配方同（%s）· 语料%s（tasks.jsonl %s vs %s）"
          % (a.role, "/".join(_SAME_TRAIN_KEYS),
             "相同" if _sa == _sb else "不同",
             str(_sa.get("tasks.jsonl", "?"))[:8], str(_sb.get("tasks.jsonl", "?"))[:8]))

    rc, res = verdict(pathlib.Path(a.arm), pathlib.Path(a.base), pathlib.Path(a.subsets),
                      pathlib.Path(a.ks) if a.ks else None, a.role,
                      pathlib.Path(a.teacher) if a.teacher else None,
                      pathlib.Path(a.extra_subsets) if a.extra_subsets else None)
    if rc == 2:
        print("⛔ %s" % res.get("fatal"))
        print(json.dumps(res, ensure_ascii=False, indent=1)[:800])
        return 2

    print("臂判决 · %s  (基线 %s)" % (res["arm_file"], res["base_file"]))
    for k, v in res["flip_counts"].items():
        print("  %-19s n=%4d  修好 %3d · 弄坏 %3d · 不变 %4d"
              % (k, v["n"], v["fix"], v["reg"], v["same"]))
    if res.get("diagnostic_subsets"):
        print("  ── 只读诊断子集（⛔ 不参与 K_hat；四子集看不见这些）──")
        for k, v in res["diagnostic_subsets"].items():
            # ⚠ 口径必须跟着子集自己声明的 scope 走：
            #   base_wrong = 只含基线错的题 ⇒ 「老师对 N 道」就是该子集的净可恢复上界
            #   family_all = 按题面条款族取**全族**（含基线已对的）⇒ 「老师对 N 道」≠ 可恢复量
            sc = v.get("scope") or "base_wrong"
            tail = ("老师对 %s 道" % v["teacher_right_on_base_wrong"] if sc == "base_wrong"
                    else "全族·老师对 %s 道（⛔ 非可恢复量）" % v["teacher_right_on_base_wrong"])
            print("     %-28s n=%3d  修好 %3d · 弄坏 %3d（%s）"
                  % (k, v["n"], v["fix"], v["reg"], tail))
    print("  F=%d  B_A=%d  B_competitor=%d  B_canary=%d(%.2f pp)  B_O=%d"
          % (res["F"], res["B_A"], res["B_competitor"], res["B_canary_count"],
             res["B_canary_pp"], res["B_O"]))
    print("  K_hat = %d + %d - %d - %d = **%d**" % (res["K_base"], res["F"], res["B_A"],
                                                    res["B_O"], res["K_hat"]))
    if res["K_measured"]:
        m = res["K_measured"]
        print("  K_measured = %d/%d%s" % (m["K_ok"], m["n_K"],
                                          "" if m["complete"] else "（⚠ 只覆盖 %d 题 ⇒ 不是全尺）" % m["n_covered"]))
        print("    K 集配对：基线 %d → 本臂 %d（修好 b=%d / 弄坏 c=%d，净 %+d）"
              % (m["K_base_on_K"], m["K_ok"], m["b_fix"], m["c_reg"], m["net"]))
        print("    McNemar 精确单侧 p(本臂>基线) = %.6f%s"
              % (m["p_arm_gt_base"],
                 "" if m["p_arm_gt_base"] < 0.05 else "  ⚠ 不显著"))
        d = m["_dist"]
        print("    距老师：783 差 %s · 784 差 %s · 810（显著反超中心）差 %s"
              % (d["vs_783"], d["vs_784"], d["vs_810"]))
        if m["K_ok"] >= 784:
            print("    ⚠ 读数已过 784 线：**点估计过线**；⛔ 不写「超越老师」（§19：显著门槛≈810；"
                  "师生配对的 p 见 --teacher 那一节，⛔ 不是上面那个 p）")
        if m.get("vs_teacher"):
            vt = m["vs_teacher"]
            print("    vs 老师（K 集配对）：老师 %d · 学生 %d ⇒ b(生对师错)=%d · c(生错师对)=%d"
                  % (vt["teacher_ok"], vt["student_ok"], vt["b"], vt["c"]))
            print("    McNemar 精确单侧 p(学生>老师) = %.6f%s"
                  % (vt["p_student_gt_teacher"],
                     "" if vt["p_student_gt_teacher"] < 0.05 else "  ⚠ 不显著 ⇒ ⛔ 只能说「追平/打平」"))
    if res["branch"] is None:
        print("  ⭐ 噪声带（role=control，⛔ 不出分支）：")
        for k, v in res["noise_floor"].items():
            print("     %-19s 翻转 %3d 次（弄坏 %2d / 修好 %2d）净 %+d"
                  % (k, v["flips"], v["up"], v["down"], v["net"]))
        print("  %s" % res["branch_reason"])
        if a.json:
            pathlib.Path(a.json).write_text(
                json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print("→ %s" % a.json)
        return 0
    print("  分支：%s" % res["branch"])
    for k, v in res["gates"].items():
        print("  %s %-20s 阈值 %s %s · 实得 %s"
              % ("✅" if v["pass"] else "🔴", k, v["want"], v["threshold"], v["got"]))
    print("%s" % ("✅ 四项闸全过" if res["all_gates_pass"] else "🔴 未过闸 —— 见上面逐项"))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")
        print("→ %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
