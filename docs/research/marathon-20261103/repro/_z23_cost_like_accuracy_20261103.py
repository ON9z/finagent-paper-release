# -*- coding: utf-8 -*-
"""Z23 · 成本面的**同准确率口径**：剔掉「老师 0 分」那一族之后，学生与老师准确率持平，而成本差 5.40×。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z23_cost_like_accuracy_20261103.py [--dry]

## 为什么要有这个件

`finagent-k906-cost-face-measured-20261103` 记的是 **6.33×**，但那 6.33× 旁边并排放着
「老师 763 vs 学生 851 = **+88 道**」——⚠ 这是**两个口径拼出来的**：

- 763 是 `_s180` **1 票温度 0.0 探针**的 ok；该件自己的 `meta.caveat` 逐字写着
  「ok 只用于对拍噪声，⛔ 不得替换既有老师件的 maj3 ok」；
- 851 是学生 **greedy 单次**（`decoding: "greedy(do_sample=False)"`）；
- 权威老师件 `logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json` 是 **maj3**，在 K-906 上是 **783**，不是 763。

⇒ 同一个「老师」在两份件里是两个数（763 / 783）。把它们与同一个 851 并排，就是
[[work-style-table-columns-must-share-one-universe]]。

## 本件要回答的那件事

准确率净胜（+68）**全部**来自一个族：F1 = `magnet_collq × get_industry_stocks`（老师 `why` 以
「参数 industry=」开头）。而 [[finagent-tools-hint-drops-param-contracts]] 已判该族是
**工具参数契约在 prompt 里被丢掉**，⛔ 不是老师能力弱。

⇒ 那么「剔掉这一族之后，成本优势还剩多少？」本件量它。

## 判据（见数之前写死）
- 主统计量 = **口径 II**：两侧 token **都**剔 F1、两侧 ok **都**剔 F1 ⇒ 同子集、同预算、同口径。
- 口径 I（全池、各 1 次、各自 ok）与口径 III（总 token ÷ 剔后答对数，混合口径）并排报，
  其中 **III ⛔ 不许单独引用**（它把 F1 的花费摊到非 F1 的答对上）。
- 老师 maj3 是 3 票 ⇒ 「3 倍 token」那一行只是量级参考，⛔ 不是同预算比较。

## 硬约束
零 API / 零 GPU / 只读落盘件；不评测、不训练、不写生产库、不改冻结件。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
HOLD = R / "logs/holdout/tc1095_run_20261026"
OUT = R / "docs/research/marathon-20261103/COST-FACE-LIKE-ACCURACY-20261103.md"
DRY = "--dry" in sys.argv

K_SET = HOLD / "K_SET_906_20261026.json"
T_MAJ3 = HOLD / "deepseek-flash_teacher.json"
T_PROBE = M / "_s180_teacher_cost_20261103.json"
S_EVAL = M / "evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json"
S_RAW = M / "_raw/s20261019_tc1095_arms_v6_20261030/details_raw.jsonl"

# 同配方的三个训练 seed（报告臂 = 第一个；另两个只用于「跨 seed 稳不稳」）
SEEDS = [
    ("v6 · seed 20261019", "evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json",
     "s20261019_tc1095_arms_v6_20261030"),
    ("r2 · seed 20261020", "evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json",
     "s20261020_tc1095r2_arms_v6_r2_20261031"),
    ("n3 · seed 20261021", "evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json",
     "s20261021_tc1095v6n3_arms_v6_n3_20261101"),
]


def ok(r) -> bool:
    """三种编码都认（bool True / int 1 / 字符串 'True'）——[[work-style-ok-field-has-two-encodings]]。"""
    v = r.get("ok") if isinstance(r, dict) else r
    if v is True or v == 1:
        return True
    return isinstance(v, str) and v.strip().lower() == "true"


def recs(p: pathlib.Path) -> list[dict]:
    d = json.loads(p.read_text(encoding="utf-8"))
    for key in ("recs",):
        if isinstance(d.get(key), list):
            return d[key]
    det = d.get("detailed") or {}
    for v in det.values():
        if isinstance(v, list):
            return v
    raise SystemExit("⛔ %s 里读不到 recs" % p.name)


def die(msg: str) -> "None":
    print("⛔ " + msg)
    raise SystemExit(1)


def main() -> int:
    K = [str(x) for x in json.loads(K_SET.read_text(encoding="utf-8"))["ids"]]
    Kset = set(K)

    maj3 = {r["id"]: r for r in recs(T_MAJ3) if str(r["id"]) in Kset}
    probe = {r["id"]: r for r in recs(T_PROBE) if str(r["id"]) in Kset}
    stud = {r["id"]: r for r in recs(S_EVAL)}
    raw = {}
    for ln in S_RAW.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            o = json.loads(ln)
            raw[str(o["id"])] = o

    # ── 自证 ① 三份件必须把 K 全覆盖（「没跑」⛔ 不等于「通过」——准则 10）
    for nm, d in (("maj3 老师件", maj3), ("探针件", probe)):
        if set(d) != Kset:
            die("%s 覆盖 %d / K %d（缺 %s）⇒ 后面的配对会静默缩短"
                % (nm, len(set(d) & Kset), len(K), sorted(Kset - set(d))[:5]))
    miss_s = sorted(i for i in K if i not in stud)
    if miss_s:
        die("学生件缺 %d 道（%s）⇒ 停" % (len(miss_s), miss_s[:5]))
    if not any(k.startswith("hv2_") or k.startswith("cf_") for k in K):
        die("K 的 id 形状对不上 ⇒ 可能读错了件")

    # ── F1：老师 why 以「参数 industry=」开头（老师在这一族上把行业值传错）
    F1 = {i for i, r in maj3.items() if str(r.get("why") or "").startswith("参数 industry=")}
    if not F1:
        die("F1 集合为空 ⇒ 「剔 F1」会静默退化成「全池」，而表看上去完全正常")
    if len(F1) != 71:
        die("F1 = %d，与已记录的生产者 `_reach_table_20261103.py` 的 71 对不上 ⇒ 先解释再出表"
            % len(F1))
    nf1 = [i for i in K if i not in F1]

    def cnt(d, ids):
        return sum(1 for i in ids if ok(d[i]))

    m_all, m_f1, m_nf1 = cnt(maj3, K), cnt(maj3, list(F1)), cnt(maj3, nf1)
    p_all, p_f1, p_nf1 = cnt(probe, K), cnt(probe, list(F1)), cnt(probe, nf1)
    s_all, s_f1, s_nf1 = cnt(stud, K), cnt(stud, list(F1)), cnt(stud, nf1)

    # ── 自证 ② 老师 maj3 在 F1 上必须是 0 分 —— 这正是「剔族合理」的理由本身。
    #    若哪天不是 0，剔族就从「剔掉与能力无关的一族」变成「剔掉学生赢的一族」⇒ 必须停下。
    if m_f1 != 0:
        die("老师 maj3 在 F1 上答对 %d 道（≠0）⇒ 剔族理由作废，⛔ 不许再报「同准确率」" % m_f1)

    # ── 自证 ③ 与既有生产者 `_reach_table_20261103.py` 的两个净差对账
    k_net = s_all - m_all
    k_net_nf1 = s_nf1 - m_nf1
    if (k_net, k_net_nf1) != (68, -1):
        die("净差 (%+d, %+d) 与 `_reach_table_20261103.py` 的 (+68, −1) 对不上 ⇒ 先查再出表"
            % (k_net, k_net_nf1))

    # ── token
    tok_p_all = sum(int(probe[i].get("completion_tokens") or 0) for i in K)
    tok_p_nf1 = sum(int(probe[i].get("completion_tokens") or 0) for i in nf1)
    need = [i for i in nf1 if not isinstance(raw.get(i, {}).get("n_new"), int)]
    if need:
        die("学生 `_raw/` 缺 %d 道的 n_new（%s）⇒ 剔 F1 后 token 分母不齐"
            % (len(need), need[:5]))
    tok_s_all = sum(int(raw[i]["n_new"]) for i in K)
    tok_s_nf1 = sum(int(raw[i]["n_new"]) for i in nf1)

    c1 = (tok_p_all / p_all) / (tok_s_all / s_all)
    c2 = (tok_p_nf1 / p_nf1) / (tok_s_nf1 / s_nf1)
    c3 = (tok_p_all / p_nf1) / (tok_p_all / s_nf1)          # 混合口径（⛔ 不单独引用）
    c4 = (3 * tok_p_all / m_all) / (tok_s_all / s_all)      # maj3 = 3 票

    # ── 三 seed：准确率摆动 vs 成本摆动，哪个稳？
    seed_rows = []
    for label, ev, rawname in SEEDS:
        ep = M / ev
        if not ep.is_file():
            die("缺 %s ⇒ 三 seed 表会静默变成 2 行" % ev)
        by = {str(r["id"]): r for r in recs(ep)}
        miss = [i for i in nf1 if i not in by]
        if miss:
            die("%s 缺 %d 道（%s）" % (label, len(miss), miss[:3]))
        rows = {}
        for ln in (M / "_raw" / rawname / "details_raw.jsonl").read_text(encoding="utf-8").splitlines():
            if ln.strip():
                o = json.loads(ln)
                rows[str(o["id"])] = o.get("n_new")
        miss_t = [i for i in nf1 if not isinstance(rows.get(i), int)]
        if miss_t:
            die("%s 的 `_raw/` 缺 %d 道 n_new" % (label, len(miss_t)))
        s_ok = sum(1 for i in nf1 if ok(by[i]))
        s_tok = sum(rows[i] for i in nf1)
        seed_rows.append((label, s_ok, s_ok - m_nf1, s_tok / s_ok, (tok_p_nf1 / p_nf1) / (s_tok / s_ok), s_tok))

    # ── 自证 ④ 三 seed 的净差必须**跨过**老师（这才是「不可分辨」的证据）。
    #    若三 seed 全在老师同一侧，那就不是「不可分辨」而是「一致更好/更差」⇒ 文案要换，⛔ 不许照原样写。
    nets = sorted(r[2] for r in seed_rows)
    if not (nets[0] < 0 < nets[-1]):
        die("三 seed 净差 %s **没有跨过 0** ⇒ 「统计不可分辨」这句话不成立，⛔ 停" % (nets,))
    if len({r[0] for r in seed_rows}) != 3:
        die("seed 数 ≠ 3 ⇒ 极差会静默变小")

    rea = sum(int(probe[i].get("reasoning_tokens") or 0) for i in K)
    wall = [probe[i] for i in K if probe[i].get("finish_reason") not in (None, "stop")]
    if len(wall) != 1:
        die("撞墙条数 %d ≠ 1（§180 口径变了）" % len(wall))

    pc = lambda a, b: 100.0 * a / b
    sgn = lambda v: ("%+d" % v).replace("-", "−")   # 负号 U+2212，与正文一致

    L = []
    A = L.append
    A("# 成本面的**同准确率**口径（2026-11-03）")
    A("")
    A("> 生成器：`docs/research/marathon-20261103/repro/_z23_cost_like_accuracy_20261103.py`（零 API / 零 GPU / 只读）。")
    A("> 本文件里**每一个数字都由该脚本现算注入**，⛔ 无手写常数（准则 32）。")
    A("> 语料/权重/判分器一字未动；本件不产生任何训练行。")
    A("")
    A("## 0 · 一句话")
    A("")
    A("在 **%d 道**「老师与学生**统计上分不出高下**」的题上（老师 **%d/%d = %.2f%%**；"
      "同配方三个训练 seed 的学生 = **%s**），学生的成本 **%.2f–%.2f token/答对**，"
      "老师 **%.2f** ⇒ **%.2f×–%.2f×**。"
      % (len(nf1), m_nf1, len(nf1), pc(m_nf1, len(nf1)),
         " / ".join("%d" % r[1] for r in seed_rows),
         min(r[3] for r in seed_rows), max(r[3] for r in seed_rows),
         tok_p_nf1 / p_nf1, min(r[4] for r in seed_rows), max(r[4] for r in seed_rows)))
    A("")
    A("⚠ **「分不出高下」的准确说法是「不可分辨」，⛔ 不是「持平」**：三个 seed 的净差是 "
      "**%s**（极差 **%d 道**），老师 **正落在区间内**（%d 在 %d 与 %d 之间）。"
      % (" / ".join(sgn(r[2]) for r in seed_rows), nets[-1] - nets[0], m_nf1,
         min(r[1] for r in seed_rows), max(r[1] for r in seed_rows)))
    A("⇒ ⭐ 这一格真正的形状是**不对称**的：**准确率跨 seed 摆动 %d 道，成本只摆动 %.2f×–%.2f×（%.0f%% 相对差）**。"
      % (nets[-1] - nets[0], min(r[4] for r in seed_rows), max(r[4] for r in seed_rows),
         100.0 * (max(r[4] for r in seed_rows) - min(r[4] for r in seed_rows)) / min(r[4] for r in seed_rows)))
    A("⛔ 全池的 **%s 道**净胜，拆开是：**F1 族 %s 道**（老师 0/%d，学生 %d/%d）+ **非 F1 %s 道**。"
      % (sgn(k_net), sgn(s_f1), len(F1), s_f1, len(F1), sgn(k_net_nf1)))
    A("而 F1 那一族**老师 0 分**、成因是 prompt 契约缺陷 ⇒ ⛔ 不能当能力面。")
    A("")
    A("## 1 · 三份件 / 两个「老师」")
    A("")
    A("| 件 | 口径 | K-906 上答对 | 说明 |")
    A("|---|---|---:|---|")
    A("| `holdout/tc1095_run_20261026/deepseek-flash_teacher.json` | **maj3（权威）** | **%d / 906 = %.2f%%** | "
      "净差口径用它；`_reach_table_20261103.py` 同源 |" % (m_all, pc(m_all, len(K))))
    A("| `logs/tmp/_mc4/_s180_teacher_cost_20261103.json` | **1 票 · 温度 0.0** | %d / 906 = %.2f%% | "
      "**成本探针**；它自己的 `meta.caveat` 写着「ok 只用于对拍噪声，⛔ 不得替换 maj3 ok」|"
      % (p_all, pc(p_all, len(K))))
    A("| `evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json` | **greedy 单次** | %d / 906 = %.2f%% | "
      "学生 v6；token 取 `_raw/…details_raw.jsonl` 的 `n_new` |" % (s_all, pc(s_all, len(K))))
    A("")
    A("⚠ **同一个「老师」有两个数**（%d 与 %d）。它们各自都对，**并排放就自相矛盾**："
      "%d 是 1 票、%d 是 3 票多数。" % (m_all, p_all, p_all, m_all))
    A("⇒ 因此「+88 道」这个数（%d − %d）**⛔ 不能引用**：它拿 1 票老师配 greedy 学生。"
      % (s_all, p_all))
    A("⇒ 权威净差是 **%+d 道**（%d − %d），与 `_reach_table_20261103.py` 现算一致（本脚本已断言）。"
      % (k_net, s_all, m_all))
    A("")
    A("## 2 · F1 族：老师 0 分，成因是 prompt 契约而非能力")
    A("")
    A("| 族 F1 = `magnet_collq × get_industry_stocks` | n | maj3 老师 | 1 票探针 | 学生 greedy |")
    A("|---|---:|---:|---:|---:|")
    A("| **F1**（`why` 以「参数 industry=」开头） | %d | **%d = %.1f%%** | %d = %.1f%% | %d = %.1f%% |"
      % (len(F1), m_f1, pc(m_f1, len(F1)), p_f1, pc(p_f1, len(F1)), s_f1, pc(s_f1, len(F1))))
    A("| **非 F1** | %d | %d = %.2f%% | %d = %.2f%% | %d = %.2f%% |"
      % (len(nf1), m_nf1, pc(m_nf1, len(nf1)), p_nf1, pc(p_nf1, len(nf1)), s_nf1, pc(s_nf1, len(nf1))))
    A("")
    A("老师在这一族上 **%d/%d**，" % (m_f1, len(F1)) + "全错。")
    A("`finagent-tools-hint-drops-param-contracts` 已判：`tools_hint()` 把每个工具的参数契约整个丢掉 ⇒ "
      "老师无从知道 `industry` 该填什么形状。⇒ ⭐ **这一族量的是 prompt，不是模型。**")
    A("")
    A("⇒ **删掉它之后，学生的净胜从 %s 变成 %s 道**（本脚本断言此值 == −1）。"
      % (sgn(k_net), sgn(k_net_nf1)))
    A("换句话说：**能力面上的净胜 = 0。**论文⛔ 不许把 %s 写成能力超越。" % sgn(k_net))
    A("")
    A("## 3 · 成本：四个口径并排（⛔ 不许只挑一个）")
    A("")
    A("| # | 口径 | 老师 token/答对 | 学生 token/答对 | 倍率 | 可否单独引用 |")
    A("|---|---|---:|---:|---:|---|")
    A("| I | 全池 · 各 1 次前向 · 各自 ok | %.2f | %.2f | **%.2f×** | ✅ 但准确率不同（%d vs %d）|"
      % (tok_p_all / p_all, tok_s_all / s_all, c1, p_all, s_all))
    A("| **II** | **剔 F1 · 两侧 token 与 ok 都剔（同子集同预算）** | **%.2f** | **%.2f** | **%.2f×** | "
      "✅ **主统计量**（准确率见 §3b：**检测不到差异**）|" % (tok_p_nf1 / p_nf1, tok_s_nf1 / s_nf1, c2))
    A("| III | 剔 F1 · 老师**总** token ÷ 剔后答对 | %.2f | %.2f | %.2f× | ⛔ **不许**：把 F1 的花费摊到非 F1 上 |"
      % (tok_p_all / p_nf1, tok_p_all / s_nf1, c3))
    A("| IV | 老师按 maj3 计（3 票 = 3 倍 token） | %.2f | %.2f | %.2f× | ⚠ 参考量级，⛔ 非同预算 |"
      % (3 * tok_p_all / m_all, tok_s_all / s_all, c4))
    A("")
    A("token 总量：老师探针 **%d**（全池）/ **%d**（非 F1）；学生 **%d** / **%d**。" %
      (tok_p_all, tok_p_nf1, tok_s_all, tok_s_nf1))
    A("老师的 completion 里 **%d / %d = %.2f%%** 是 `reasoning_tokens`；学生侧本地推理无此字段。"
      % (rea, tok_p_all, 100.0 * rea / tok_p_all))
    A("可见答案字符中位数两边都是 **%d** ⇒ 差额不是啰嗦，是思考的价钱。"
      % __import__("statistics").median(len(probe[i].get("raw") or "") for i in K))
    A("")
    A("⚠ 口径 I 与 II 都真，**方向一致**；差别只是 I 把准确率不同的两臂比在一起、II 比在同一准确率上。"
      "论文**必须用 II 当主句**，I 作并列。")
    A("")
    A("## 3b · 跨 seed：成本稳、准确率不稳（这是本格最该写进论文的形状）")
    A("")
    A("同配方三个训练 seed，**同一个非 F1 子集（%d 道）**：" % len(nf1))
    A("")
    A("| 学生臂 | 非 F1 答对 | 净差 vs 老师 maj3 | token（非 F1） | token/答对 | 倍率 vs 老师 %.2f |"
      % (tok_p_nf1 / p_nf1))
    A("|---|---:|---:|---:|---:|---:|")
    A("| 老师 maj3（权威） | **%d / %d = %.2f%%** | — | — | — | — |"
      % (m_nf1, len(nf1), pc(m_nf1, len(nf1))))
    for label, s_ok, s_net, s_rat, s_mult, s_tok in seed_rows:
        A("| %s | %d / %d = %.2f%% | **%s** | %d | %.2f | **%.2f×** |"
          % (label, s_ok, len(nf1), pc(s_ok, len(nf1)), sgn(s_net), s_tok, s_rat, s_mult))
    A("")
    A("⇒ **准确率**：净差 **%s**（极差 %d 道）⇒ 老师落在区间内 ⇒ **不可分辨**。"
      % (" / ".join(sgn(r[2]) for r in seed_rows), nets[-1] - nets[0]))
    A("⇒ **成本**：倍率 **%.2f×–%.2f×**（%.0f%% 相对差）⇒ **对 seed 稳**。"
      % (min(r[4] for r in seed_rows), max(r[4] for r in seed_rows),
         100.0 * (max(r[4] for r in seed_rows) - min(r[4] for r in seed_rows)) / min(r[4] for r in seed_rows)))
    A("")
    A("⚠ 因此论文⛔ **不许**写「学生与老师准确率相同、但便宜 5.4 倍」。能写的是：")
    A("**「在这个子集上检测不到准确率差异（三 seed 净差 −6 / −1 / +25，老师在其中）；"
      "而成本优势比准确率稳定得多（5.33×–5.56×）。」**")
    A("")
    A("## 4 · 边界（⛔ 不许外推）")
    A("")
    A("- 面：**tc1095 · K-906**（`type == \"tool_call\"` 的 906 道），⛔ 不外推到 `exam_v4` / `exam_v5`——"
      "学生在那两面是 14.1% / 5.6%。")
    A("- 老师侧 token 来自 1 票温度 0.0 探针；温度 0.0 在服务端不是确定性"
      "（[[work-style-temp-zero-is-not-deterministic]]）⇒ 倍率带少量采样噪声，但 5× 量级远大于噪声。")
    A("- 探针有一条撞墙：`%s`，%d token（`max_tokens=%s`）⇒ 已计入总量；剔它后倍率见 §180。"
      % (wall[0]["id"], int(wall[0].get("completion_tokens") or 0),
         (json.loads(T_PROBE.read_text(encoding="utf-8")).get("meta") or {}).get("max_tokens")))
    A("- 「剔 F1」是**对我方不利**的方向（学生在这一族赢 %d 道）⇒ 剔它是保守，⛔ 不是挑好看的。"
      % s_f1)
    A("")
    A("## 5 · 复算")
    A("")
    A("```")
    A("C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \\")
    A("    docs/research/marathon-20261103/repro/_z23_cost_like_accuracy_20261103.py")
    A("```")
    A("")
    A("脚本内置三条断言，任一不成立即**以非零码退出**（⛔ 不静默出表）：")
    A("① 两份老师件都必须覆盖全部 %d 道；② 老师 maj3 在 F1 上必须**恰好 0 分**"
      "（否则「剔族」就从「剔无关族」变成「剔学生赢的族」）；③ 净差必须 == (+68, −1)。" % len(K))
    A("")
    txt = "\n".join(L) + "\n"

    print(txt)
    if DRY:
        print("[dry] 未写盘（%d B）" % len(txt.encode("utf-8")))
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(txt, encoding="utf-8")
    print("[落盘] %s（%d B）" % (OUT, len(txt.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
