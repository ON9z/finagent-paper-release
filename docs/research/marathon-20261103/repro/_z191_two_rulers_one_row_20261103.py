# -*- coding: utf-8 -*-
"""Z191 · 同一个表格行里的两列来自**两个解码口径** —— δ 列是 maj3，净差列是 greedy。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z191_two_rulers_one_row_20261103.py [--dry]

## 要订正的那一句
可达性表第 6 行（K-906）并排放着两列：
    δ 列   = **30 道（三 seed maj3 极差）**
    净差列 = **+68/+94/+63；剔 F1 后 −1/+25/−6**
我原先在净差列后写「⚠ 与 δ 列**同一口径**」。**假。** 净差列是 **greedy 单样本**，
δ 列是 **maj3（3 抽 ≥2）**。两列各自都对，错的是它们之间那半句。

## 本件做三件事（全部现算，⛔ 不转述任何上一轮的数）
1. 从三份学生 greedy 件 + 三组 maj3 三次抽样件 + 老师 maj3 件，**各算一遍**两列。
2. 把结果与预写死的期望值对拍（准则 32：量到的 = 写下的）。
3. 追加 §10.65；并把 `_z41` 里那句错的「同一口径」也改掉（准则 17：⛔ 半个修复）。

## ⛔ 不动
⛔ 不改任何数字，只加口径标签；⛔ 不碰冻结件 / 语料 / adapter；⛔ 不训练、不占 GPU。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
P = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z41 = R / "docs/research/marathon-20261103/repro/_z41_reach_table_three_seeds_20261103.py"
TEACHER = R / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json"
KSET = R / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
S3 = R / "logs/tmp/_mc4/evals_s3_20261102"
GREEDY = [  # (名, 件) —— 与 _z41 同一批，⛔ 不另挑
    ("v6", R / "logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json"),
    ("r2", R / "logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json"),
    ("n3", R / "logs/tmp/_mc4/evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json"),
]
MAJ3 = [("v6", "s20261019_s3_t070_v6", 20261019),
        ("r2", "s20261020_s3_t070_r2", 20261020),
        ("n3", "s20261021_s3_t070_n3", 20261021)]
DRY = "--dry" in sys.argv
ok = lambda v: v is True or v == 1  # noqa: E731
maj = lambda vs: sum(1 for x in vs if ok(x)) >= 2  # noqa: E731


def recs_of(p: pathlib.Path) -> dict:
    det = (json.loads(p.read_text(encoding="utf-8")).get("detailed") or {})
    return {r["id"]: r for r in (det.get("R_nf4") or next(iter(det.values())))}


def main() -> int:
    K = set(json.loads(KSET.read_text(encoding="utf-8"))["ids"])
    T = {r["id"]: r for r in json.loads(TEACHER.read_text(encoding="utf-8"))["recs"]}
    assert len(K) == 906, "⛔ K 不是 906：%d" % len(K)
    t_ok = sum(1 for i in K if ok(T[i].get("ok")))
    assert t_ok == 783, "⛔ 老师 maj3 不是 783：%d" % t_ok
    F1 = {i for i in K if (T[i].get("why") or "").startswith("参数 industry=")}
    assert len(F1) == 71, "⛔ F1 不是 71：%d" % len(F1)
    assert sum(1 for i in F1 if ok(T[i].get("ok"))) == 0, "⛔ 老师在 F1 上不是 0 分 ⇒ 剔族基线要重算"

    # ── 列 1：greedy 单样本
    g_tot, g_f1 = [], []
    for name, p in GREEDY:
        m = recs_of(p)
        assert K <= set(m), "⛔ %s 未覆盖 K" % name
        g_tot.append(sum(1 for i in K if ok(m[i].get("ok"))))
        g_f1.append(sum(1 for i in K if i in F1 and ok(m[i].get("ok"))))
    assert g_tot == [851, 877, 846], "⛔ greedy 总数不是 [851,877,846]：%s" % g_tot
    assert g_f1 == [69, 69, 69], "⛔ greedy F1 不是 69/69/69：%s" % g_f1

    # ── 列 2：maj3（同一 adapter 的三次抽样，逐题 ≥2）
    m_tot, m_f1 = [], []
    for name, stem, seed in MAJ3:
        ds = [recs_of(S3 / ("%s_d%d.json" % (stem, d))) for d in (0, 1, 2)]
        for d in ds:
            assert K <= set(d), "⛔ %s 未覆盖 K" % stem
        win = {i: maj([d[i].get("ok") for d in ds]) for i in K}
        m_tot.append(sum(1 for i in K if win[i]))
        m_f1.append(sum(1 for i in K if i in F1 and win[i]))
    assert m_tot == [845, 862, 832], "⛔ maj3 总数不是 [845,862,832]：%s" % m_tot
    assert m_f1 == [69, 68, 69], "⛔ maj3 F1 不是 69/68/69：%s" % m_f1

    # ── 派生：净差 / 剔 F1 净差 / 极差
    g_net = [t - t_ok for t in g_tot]
    m_net = [t - t_ok for t in m_tot]
    # 剔 F1 净差 = (学生总对 − 学生 F1 对) − (老师总对 − 老师 F1 对)；老师 F1 对 = 0（上面已断言）
    g_nf1 = [(t - f) - t_ok for t, f in zip(g_tot, g_f1)]
    m_nf1 = [(t - f) - t_ok for t, f in zip(m_tot, m_f1)]
    d_g, d_m = max(g_net) - min(g_net), max(m_net) - min(m_net)
    assert g_net == [68, 94, 63], g_net
    assert m_net == [62, 79, 49], m_net
    assert g_nf1 == [-1, 25, -6], g_nf1
    assert m_nf1 == [-7, 11, -20], m_nf1
    assert (d_g, d_m) == (31, 30), (d_g, d_m)

    sg = lambda v: ("%+d" % v).replace("-", "\u2212")  # noqa: E731
    j = lambda xs: "/".join(sg(v) for v in xs)        # noqa: E731
    print("greedy 净差 %s · 剔F1 %s · 极差 %d" % (j(g_net), j(g_nf1), d_g))
    print("maj3   净差 %s · 剔F1 %s · 极差 %d" % (j(m_net), j(m_nf1), d_m))

    # ── ① 行尾：⛔ 不做整份转换（那是 3712 行的无收益大改），只【沿用文件既有约定】
    b0 = P.read_bytes()
    n_crlf, n_lf = b0.count(b"\r\n"), b0.count(b"\n")
    assert n_crlf in (0, n_lf) and b0.count(b"\r") == n_crlf, \
        "⛔ 行尾是混合态（CRLF %d / LF %d / CR %d）⇒ 本件不猜，停" % (n_crlf, n_lf, b0.count(b"\r"))
    EOL = "\r\n" if n_crlf else "\n"
    print("行尾：%s（%d 行）⇒ 追加块沿用同一约定" % ("全 CRLF" if n_crlf else "全 LF", n_lf))

    # ── ② 追加 §10.65
    t = b0.decode("utf-8")
    if "## §10.65" in t:
        print("✅ §10.65 已在 ⇒ 跳过追加")
        return 0
    assert b0.endswith(b"\n"), "⛔ 文件不以换行结尾 ⇒ 停"
    if EOL == "\r\n":
        assert b0.endswith(b"\r\n"), "⛔ 全 CRLF 文件却不以 CRLF 结尾 ⇒ 停"
    BLK = """## §10.65 【订正 §10.50 表第 6 行等】同一行里的两列来自**两个解码口径** —— δ 列是 maj3，净差列是 greedy

**订正什么**：可达性表第 6 行（K-906）把两列并排放：δ 列「**30** 道（三 seed maj3 极差）」与净差列「**+68/+94/+63**；剔 F1 后 **−1/+25/−6**」。我原先在净差列后写「⚠ 与 δ 列**同一口径**」。**这句话是假的**：净差列是 **greedy 单样本**，δ 列是 **maj3（3 抽 ≥2）**。

**实测（`repro/_z191_two_rulers_one_row_20261103.py` 现算，⛔ 不转述）**：

| 量 | 解码 | v6 / r2 / n3 | 备注 |
|---|---|---|---|
| 学生判对 | **greedy** | %(g_tot)s | 单样本 |
| 学生判对 | **maj3** | %(m_tot)s | 三次抽样逐题 ≥2 |
| **净差** | **greedy** | **%(g_net)s** | = 学生 − 783 |
| **净差** | **maj3** | **%(m_net)s** | = 学生 − 783 |
| F1 子集判对 | greedy / maj3 | %(g_f1)s / %(m_f1)s | n=71，老师 **0/71** |
| **剔 F1 净差** | **greedy** | **%(g_nf1)s** | |
| **剔 F1 净差** | **maj3** | **%(m_nf1)s** | |
| **seed 极差** | greedy / maj3 | **%(d_g)d** / **%(d_m)d** | δ 列取的是 **maj3 的 %(d_m)d** |

⇒ 两列差的不只是数字，是**同一构念的两把尺**。⛔ **不可相减、不可互换**。
⭐ **判决方向没变**：两个口径下都是「正净差、且全部出自 F1 一族」；剔 F1 后 maj3 是 **%(m_nf1)s**、greedy 是 **%(g_nf1)s**，同一分歧形态 ⇒ 「学生赢老师」这个结论对口径**稳健**，错的只是**标注**。

**为什么这类错最难抓**：表格里列与列**挨着**，读者（包括我）默认同一行共享口径。⚠ 而每列自己的数字**都是真的** —— 错的只有它旁边那半句说明。
⭐ **判据**：**同一行里任意两列并排之前，先问「这两列是同一个函数、同一次运行产出的吗」**；不是 ⇒ 每列必须**自带口径标签**，⛔ 不许用行级的「同一口径」兜底。

**实测时刻**：%(now)s。
""" % {"g_tot": "/".join(str(v) for v in g_tot), "m_tot": "/".join(str(v) for v in m_tot), "g_net": j(g_net), "m_net": j(m_net),
       "g_f1": "/".join(str(v) for v in g_f1), "m_f1": "/".join(str(v) for v in m_f1),
       "g_nf1": j(g_nf1), "m_nf1": j(m_nf1), "d_g": d_g, "d_m": d_m,
       "now": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M")}
    n_slot = BLK.count("%(")
    assert n_slot == 0, "⛔ 占位符残留 %d 处" % n_slot
    assert "\r" not in BLK
    BB = BLK.replace("\n", EOL).encode("utf-8")
    if DRY:
        print("[dry] 将追加 %d B" % len(BB))
        return 0
    with P.open("ab") as f:
        f.write(BB)
    b2 = P.read_bytes()
    assert len(b2) - len(b0) == len(BB), "⛔ 增量不等于块字节"
    assert b2.count(b"\r") == b2.count(b"\r\n") if EOL == "\r\n" else b2.count(b"\r") == 0, "⛔ 追加后行尾不一致"
    print("§10.65 追加：%d → %d B（%+d）· 行 %d → %d" %
          (len(b0), len(b2), len(b2) - len(b0), b0.count(b"\n"), b2.count(b"\n")))

    # ── ③ 半修复防线：`_z41` 自己那句错的说明也要改（准则 17）
    z = Z41.read_bytes()
    OLD = "（v6/r2/n3，⚠ 与 δ 列**同一口径**；复算件 ".encode("utf-8")
    NEW = ("（v6/r2/n3；⚠ **不是**同一口径 —— 本列 = **greedy**，δ 列 = **maj3**；"
           "见 §10.65；复算件 ").encode("utf-8")
    assert z.count(OLD) == 1, "⛔ _z41 锚点命中 %d 次" % z.count(OLD)
    Z41.write_bytes(z.replace(OLD, NEW, 1))
    print("_z41 订正：%+d B" % (len(NEW) - len(OLD)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
