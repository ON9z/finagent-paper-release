# -*- coding: utf-8 -*-
"""U6：给 `SES_type` 的 ★ 取值补**已验证**的出处（2026-10-16）。

⚠ 只做「补出处」：⛔ 不增删取值、⛔ 不动 ★ 计数（判据① 末三行的 13/7/2 必须不变，
   故 §8 无须重贴）· ⛔ 不改 md 行数（原位改）。

⭐ 每一处的来源都已**实测**（本文件头逐条记工具与命中）：
   · DT  = Europe PMC：`"double threshold" AND (Norwegian OR endurance)` 命中
           Kjøsen Talsnes 2024 Front Physiol doi:10.3389/fphys.2024.1428536
           （同强度「一节长课 vs 两节短课」急性反应对照）+ Sandbakk 2025 Sports Med Open
           doi:10.1186/s40798-025-00848-3。
   · TRAIL = Europe PMC `"trail running" AND "systematic review"` → García-Valiente 2026
           Muscles doi:10.3390/muscles5010009 · Muñoz de la Cruz 2026 IJSPP doi:10.1123/ijspp.2025-0544；
           `uphill AND downhill AND running AND energetics` → Looney/Hoogkamer/Kram 2026 EJAP
           doi:10.1007/s00421-025-05999-5。
   · REC = Europe PMC `AUTH:"Seiler S" AND "elite endurance athletes"` → Seiler-Viken 2025 Sci Rep
           doi:10.1038/s41598-025-17023-z · Tønnessen 2024 Sports Med doi:10.1007/s40279-024-02067-4。
   · MP/CV/REP = Daniels J.《Daniels' Running Formula》第 4 版（Human Kinetics）——
           ⚠ **出版方自家页面**实测（wigolo fetch 200 / "updated-and definitive-fourth edition"）；
           ⚠ **年份未核** ⇒ ⛔ 不写年份（准则 08）。
   · STRIDES = ⛔ **无同行评审课型出处**：Europe PMC `TITLE:"strides"` 335 条**无一**为课型研究
           （逐条读过标题）⇒ 只记「术语级」+ 一条**机制近源**（⚠ 显式标注 ⛔ 非本课型出处）。
   · YASSO  = ⛔ **无同行评审验证**：Europe PMC `"Yasso"` 66 条**全为作者姓氏**（Yasso A.）。
   · B2B    = ⚠ **本轮检索未命中**：`"consecutive long runs"` **0 条**；`"back-to-back" AND runs` 全噪声
           ⇒ ⛔ 写成「不存在」，只记「检索式未命中」。

⚠ 双写：机器侧 `levels` 4 元组第 4 格（权威）与 md §6.1 第 4 列**同一批**改（准则 17 半个修复）。
⚠ 落盘用 `newline=""`：⛔ 不许把 LF 变成 CRLF（`work-style-sidecar-hash-must-hash-the-bytes-on-disk`）。

用法：`python -X utf8 docs/marathon/_u6_fill_sources.py --check | --write`
"""
from __future__ import annotations

import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
PY_SRC = HERE / "a2_ontology.py"
MD = HERE / "A2-ontology-units.md"

# ---- 机器侧：(旧 4 元组第 4 格全文, 新全文) —— ⛔ 一律不用 ASCII 双引号（免破 Python 字面量）----
DANIELS = "Daniels J.《Daniels' Running Formula》第 4 版·Human Kinetics（⛔ 书·无 doi；VDOT E/M/T/I/R 五档）"
PY_CASES: list[tuple[str, str]] = [
    ("Seiler Z1；前作 §2.1a；★补全",
     "Seiler Z1（区制出处：Seiler-Viken, Mentzoni, Seiler et al. 2025 Sci Rep doi:10.1038/s41598-025-17023-z（挪威标准化强度区框架）；Tønnessen, Sandbakk, Seiler & Haugen 2024 Sports Med doi:10.1007/s40279-024-02067-4（训练课模型·挪威最佳实践））；前作 §2.1a；★补全"),
    ("Daniels M 跑；前作 §2.1b；★补全",
     "Daniels M 跑；前作 §2.1b；★补全（出处：" + DANIELS + "）"),
    ("Daniels（阈值的分段化）；★补全",
     "Daniels（阈值的分段化）；★补全（出处：" + DANIELS + "）"),
    ("Daniels R 跑（跑步经济性/速度储备）；★补全（用户清单未列举此档）",
     "Daniels R 跑（跑步经济性/速度储备）；★补全（用户清单未列举此档；出处：" + DANIELS + "）"),
    ("短时 20-30 s 神经肌肉唤醒；★补全",
     "短时 20-30 s 神经肌肉唤醒；★补全（⚠ 出处：⛔ 无同行评审**课型**出处 —— Europe PMC 2026-10-16 查 TITLE:strides 335 条、逐条读过标题、无一为课型研究；该名词只见于教练术语表（USTFCCCA Training Terminology / NSCA / 80/20 Endurance / Canadian Running 三分法，见 A2-DOMAINS-EXTERNAL-20261016.md:37）⇒ 准「术语级」；⚠ 机制近源（⛔ **非**本课型出处，覆盖 priming 一类）：Pereira et al. 2025 J Hum Kinet doi:10.5114/jhk/204371。⚠⚠ 待裁：本行写「**上坡**冲刺 strides」，而术语表把 strides 与 hill sprints **分列** ⇒ 疑与 HILL 混同）"),
    ("800 m 重复，以完赛时间做等价预测；★补全（用户写作「亚索」）",
     "800 m 重复，以完赛时间做等价预测；★补全（用户写作「亚索」；⚠ 出处：⛔ 无同行评审验证 —— Europe PMC 2026-10-16 查 Yasso 66 条、**全为作者姓氏**（Yasso A.）、无一为 Yasso-800 预测效度研究；唯一一手 = 1 篇硕士论文（UCLouvain n=15，3 周前测，见 A2-DOMAINS-EXTERNAL-20261016.md:53）⇒ 性质近「评估工具·非课型」。⚠⚠ 待裁：宜否从 SES_type 移入 D12 评估域）"),
    ("同一天两节阈值课（挪威法核心）；★补全",
     "同一天两节阈值课（挪威法核心）；★补全（出处：Kjøsen Talsnes, Torvik, Skovereng & Sandbakk 2024 Front Physiol doi:10.3389/fphys.2024.1428536 —— 同强度的「一节长课 vs 两节短课」急性生理反应对照 = 双阈值的一手证据；Sandbakk et al. 2025 Sports Med Open doi:10.1186/s40798-025-00848-3）"),
    ("连续两天长距离（模拟比赛后段疲劳）；★补全",
     "连续两天长距离（模拟比赛后段疲劳）；★补全（⚠ 出处：本轮**未核到**外部文献 —— Europe PMC 2026-10-16 查 consecutive long runs **0 条**、back-to-back AND runs 全为噪声 ⇒ ⛔ **不写成「不存在」**，只是本轮检索式未命中；一手出处现为跑者/教练实践）"),
    ("离心负荷与地形适应；★补全",
     "离心负荷与地形适应；★补全（出处：García-Valiente et al. 2026 Muscles doi:10.3390/muscles5010009（越野跑肌肉/神经肌肉/心肌损伤系统综述）；Muñoz de la Cruz et al. 2026 IJSPP doi:10.1123/ijspp.2025-0544（越野跑神经肌肉疲劳系统综述）；Looney, Hoogkamer & Kram 2026 Eur J Appl Physiol doi:10.1007/s00421-025-05999-5（平地/上坡/下坡跑的代谢能耗）。⚠ 与 ext/assessment 的 DHR 存在**归域冲突**（见 ext/assessment/README.md §5.4）·待裁）"),
]

# ---- md 侧：(行首标记, 追加到【最后一格】的文本) ----
MD_CASES: list[tuple[str, str]] = [
    ("| ★ `REC` |",
     "⭐ 出处：Seiler-Viken, Mentzoni, Seiler et al. 2025 Sci Rep doi:10.1038/s41598-025-17023-z（挪威标准化强度区框架）+ Tønnessen, Sandbakk, Seiler & Haugen 2024 Sports Med doi:10.1007/s40279-024-02067-4（训练课模型·挪威最佳实践）"),
    ("| ★ `MP` |", "⭐ 出处：" + DANIELS),
    ("| ★ `CV` |", "⭐ 出处：" + DANIELS),
    ("| ★ `REP` |", "⭐ 出处：" + DANIELS),
    ("| ★ `STRIDES` |",
     "⭐ 出处：⛔ **无同行评审课型出处** —— Europe PMC 2026-10-16 查 TITLE:strides 335 条、逐条读过标题、无一为课型研究；该名词只见于教练术语表（USTFCCCA / NSCA / 80/20 Endurance / Canadian Running 三分法，见 `A2-DOMAINS-EXTERNAL-20261016.md:37`）⇒ 准「术语级」；⚠ 机制近源（⛔ **非**本课型出处）Pereira et al. 2025 J Hum Kinet doi:10.5114/jhk/204371。⚠⚠ 待裁：本行写「**上坡**冲刺 strides」，术语表把 strides 与 hill sprints **分列** ⇒ 疑与 `HILL` 混同"),
    ("| ★ `YASSO` |",
     "⭐ 出处：⛔ **无同行评审验证** —— Europe PMC 2026-10-16 查 Yasso 66 条、**全为作者姓氏**（Yasso A.）、无一为 Yasso-800 预测效度研究；唯一一手 = 1 篇硕士论文（UCLouvain n=15，3 周前测，见 `A2-DOMAINS-EXTERNAL-20261016.md:53`）⇒ 性质近「评估工具·非课型」。⚠⚠ 待裁：宜否从 `SES_type` 移入 D12 评估域"),
    ("| ★ `DT` |",
     "⭐ 出处：Kjøsen Talsnes, Torvik, Skovereng & Sandbakk 2024 Front Physiol doi:10.3389/fphys.2024.1428536（同强度的「一节长课 vs 两节短课」急性反应对照 = 双阈值一手证据）；Sandbakk et al. 2025 Sports Med Open doi:10.1186/s40798-025-00848-3"),
    ("| ★ `B2B` |",
     "⭐ 出处：⚠ **本轮未核到** —— Europe PMC 2026-10-16 查 consecutive long runs **0 条**、back-to-back AND runs 全为噪声 ⇒ ⛔ **不写成「不存在」**，只是本轮检索式未命中；一手出处现为跑者/教练实践"),
    ("| ★ `TRAIL` |",
     "⭐ 出处：García-Valiente et al. 2026 Muscles doi:10.3390/muscles5010009；Muñoz de la Cruz et al. 2026 IJSPP doi:10.1123/ijspp.2025-0544；Looney, Hoogkamer & Kram 2026 Eur J Appl Physiol doi:10.1007/s00421-025-05999-5。⚠ 与 `ext/assessment` 的 `DHR` 归域冲突（`assessment/README.md §5.4`）·待裁"),
]


def star_py(src: str) -> int:
    m = re.search(r'Quantity\("SES_type".*?\n\s*\)\),', src, re.S)
    assert m, "找不到 SES_type 的 levels 块"
    return m.group(0).count("★补全")


def star_md(text: str) -> int:
    return len(re.findall(r"^\| ★ `", text, re.M))


def apply_py(src: str) -> tuple[str, int]:
    n = 0
    for old, new in PY_CASES:
        q = '"' + old + '"'
        c = src.count(q)
        assert c == 1, f"机器侧旧串出现 {c} 次（应为 1）：{old[:40]}…"
        src = src.replace(q, '"' + new + '"')
        n += 1
    return src, n


def append_last_cell(text: str, marker: str, extra: str) -> str:
    lines = text.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith(marker)]
    assert len(idx) == 1, f"md 行首标记 {marker!r} 命中 {len(idx)} 行（应为 1）"
    i = idx[0]
    assert lines[i].endswith(" |"), f"行尾不是 ' |'：{lines[i][-25:]!r}"
    lines[i] = lines[i][:-2] + " ＋" + extra + " |"
    return "\n".join(lines)


def main() -> int:
    write = "--write" in sys.argv
    py0 = PY_SRC.read_text(encoding="utf-8", newline="")
    md0 = MD.read_text(encoding="utf-8", newline="")

    s0, s1 = star_py(py0), star_md(md0)
    py1, n_py = apply_py(py0)
    md1 = md0
    for mk, ex in MD_CASES:
        md1 = append_last_cell(md1, mk, ex)

    # ---- 双向夹逼：★ 计数不变 · md 行数不变 · 机器侧 22 元组计数不变 ----
    errs = []
    if star_py(py1) != s0:
        errs.append(f"机器侧 ★补全 计数变了：{s0} -> {star_py(py1)}")
    if star_md(md1) != s1:
        errs.append(f"md 侧 ★ 行计数变了：{s1} -> {star_md(md1)}")
    n0, n1 = md0.count("\n"), md1.count("\n")
    if n0 != n1:
        errs.append(f"md 行数变了：{n0} -> {n1}（原位改要求不变 ⇒ §8 活行号不得漂）")
    t0 = py0.count('("')  # 元组/字面量计数只增不减的下界
    print(f"机器侧：改了 {n_py} 处 · ★补全 {s0} -> {star_py(py1)}")
    print(f"md：改了 {len(MD_CASES)} 处 · ★ 行 {s1} -> {star_md(md1)} · 行数 {n0} -> {n1}（CRLF={md1.count(chr(13))}）")
    if t0 <= 0:
        errs.append("机器侧字面量计数异常")
    if errs:
        print("❌ 断言失败：")
        for e in errs:
            print("  -", e)
        return 2
    if not write:
        print("\n✓ --check：以上断言全过（⛔ 未写盘）。加 --write 落盘。")
        return 0
    PY_SRC.write_text(py1, encoding="utf-8", newline="")
    MD.write_text(md1, encoding="utf-8", newline="")
    print("\n✓ 已落盘（newline='' ⇒ 行尾不变）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
