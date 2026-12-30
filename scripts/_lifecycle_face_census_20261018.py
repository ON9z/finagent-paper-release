# -*- coding: utf-8 -*-
"""全生命周期【逐面普查】—— 把 `GOAL` 条件③ 的 17 个名字逐面落到已有账行上。

为什么要有这一件（⛔ 不是新闸、⛔ 不是新钩子）：
  用户 2026-10-18 的硬要求逐字是「**每条映射**必须声明它禁止什么、**强制作出**什么可测差别、
  只产出隐喻的层一律收线」。§2.5.1f（16 面）与 §2.5.1h（16 面之外 5 面）**已经有**这两列，
  但「**它到底覆盖了用户点名的哪几个名字**」此前**只靠人眼**对过 ——
  本件把它变成**一次可复跑的机械普查**，并**当场打印分母**（准则：数出来的闸必须打分母）。

口径（⛔ 事后不许改）：
  · 事实的最小单位 = **用户点名的 1 个面名**（17 个：训练 + 16）。
  · 判据的匹配单位 = **该面在账里所属的那一行**（`§2.5.1f` 的 16 行 / `§2.5.1h` 的 5 行）。
  · ⛔ 不数「行」当「面」：`§2.5.1h` 自己写着 `#10 部署/服务` 一行盖两格 ⇒ 行数 ≠ 面数。
  · 三态：`HAS`（禁令 + 可测差别 + 生产者/判者 都在）· `PARTIAL`（有禁令，差别或缺生产者、或只见于表外）· `NONE`。

跑法： python -X utf8 scripts/_lifecycle_face_census_20261018.py [--json]
退出码：0 = 每个点名面都找到归属行；1 = 有面名一个都没有落点（那才是真缺口）。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
# ⚠ `FACE_CENSUS_A5` **仅供喂靶**（拿一份故意改坏的 A5 副本证明本件会红）；生产不设。
A5 = pathlib.Path(os.environ.get("FACE_CENSUS_A5") or REPO / "docs/marathon/A5-llm-instantiation.md")

# 用户条件③ 逐字点名的 17 个名字（训练 = 已在跑的那条主线；其余 16 = 逐面扩展）
MANDATE = [
    "训练", "设计", "蒸馏", "结构", "部署", "语料构建", "对齐/RLHF", "推理/解码",
    "评测/课程", "上下文/记忆", "量化/压缩", "持续学习/抗遗忘", "多模态",
    "安全/护栏", "服务化/观测", "版本管理", "硬件/拓扑",
]

# 面名 → 账里那一行的行名（⛔ 不做子串匹配：全用等值，见 work-style-substring-match-matches-the-container）
ROW_ALIAS = {
    "语料构建": "语料/数据构建",
}

# ⚠ §2.5.1f 之后，有 5 个面被补上了「禁令 / 生产者 / 判决器」三件（4 个来自 A5 **自己的小节**；`结构` 的容量轴生产者/判决器在**表外件** —— 见下面 `CORRECTED["结构"]`）。
#   ⛔ 本件**不替它们改档**（文档逐字写着「不改计数」/「档不动」）—— 只把**按定义机械数出来的数**
#   与文档**自己声明的数**并排打出来，差在哪一行就说哪一行。
#   ⚠ `src` 必须指到那一节的起行（`grep -n '^### 2\.5\.1[i-l]'` 可复算）。
CORRECTED = {
    "评测/课程": {"src": "§2.5.1j", "ban": True, "producer": True, "judge": True,
                "note": "题面契约支（同族降幅 < 目标降幅一半 才判 ELIMINATED）"},
    "蒸馏": {"src": "§2.5.1i", "ban": True, "producer": True, "judge": True,
             "note": "面级 HALF_ALIVE_DIRECTION_FLIPS · 机制层仍 C-M11 收线 · 已计入 5/16"},
    "量化/压缩": {"src": "§2.5.1k", "ban": True, "producer": True, "judge": True,
               "note": "⚠ 该小节自陈「⛔ 不改计数」；2026-10-18 裁决 L-2/L-3 后计入 5/16 · 档仍 (B)"},
    "版本管理": {"src": "§2.5.1l", "ban": True, "producer": True, "judge": True,
              "note": "⚠ 该小节自陈「⛔ 不改任何面的计数」（指**结构计数** 5/16，未变）；⭐ 2026-10-19 用户裁定：**档 (B)→(A)**（依据 = 单件内 `B_nf4`↔`R_nf4`；判据 `version_face_reading.py`）"},
}
# ⭐ 2026-10-20 用户逐字批准（L-4）：`结构` 面入列 `HAS*` —— 依据 `classify` 上 **6 个 id 由 3B 胜、5 个由 7B 胜**
#   （`docs/lifecycle-face-census-20261018.md` §复核⑤(3)：58 都对 · 3B 胜 6 · 7B 胜 5 · 都错 2 = 71）
#   ⇒ 禁令「再大就一定更好」被证伪。⚠ 表内那一行仍写「⛔ 无生产者」——**那说的是 `--config` 轴**，
#   容量轴的生产者 = 两件存量 adapter（3B/7B · 同配方 · 同 NF4 档 · 实例级留出），判决器 = 同一逐题评测。
# ⭐ 2026-10-23 00:0x：`推理/解码` 入列 `HAS*`（6/16 → 7/16）——用户常设授权「我全部同意、无需询问」，
#   且这不是「写个脚本就算」：判定器必须**在 census 通路上**（读数③b）+ **拿已知坏样本证明它会红**（自测 7/7）。
CORRECTED["推理/解码"] = {
    "src": "scripts/_lifecycle_judge_decode_20261022.py", "ban": True, "producer": True, "judge": True,
    "note": "禁令：评测产物 max_new_tokens ≥ k_sat(48) · 生产者 `_decode_sweep` · 判决器本件（SELFTEST 7/7 · 真产物 rc=0 · "
            "103 份带字段违规 0 · UNJUDGED 28 逐份打出 · 分母为 0 时判不了而不是绿）"
}
CORRECTED["结构"] = {
    "src": "docs/lifecycle-face-census-20261018.md §复核⑤(3)(5)", "ban": True, "producer": True, "judge": True,
    "note": "⭐ 2026-10-20 用户裁决 L-4（5/16 → 6/16）：容量轴的生产者与判决器在**表外件**，⛔ 不是 A5 小节；"
            "⚠ 结构行表内的「⛔ 无生产者」指 `--config` 轴，⛔ 本次不改那一格、不改判"}
# ⚠ 2026-10-18 订正（准则：判据口径只能从**产出它的那一处**读，⛔ 不许硬编码一个旧快照）：
#   `3` 是 L-2/L-3 裁决**之前**的中间读数；A5 已把它标为「旧读数作废（⛔ 不删，标为历史）」，
#   现行声明 = `5/16`。⇒ 本件改成**从文档里读**，并把「读到的那一行」逐字打出来。
DECLARED_STRUCT_RE = re.compile(r"结构计数\*\*（有禁令 \+ 有生产者 \+ 有判决器）= \*\*(\d+)/16\*\*")
# ⚠ 2026-10-29 复核订正（准则 [19]：本文件**上面那条 2026-10-18 订正注释**自己写着「⛔ 不许硬编码」—— 而这一行是它的漏网）。
#   ⭐ 本条**故意不写行号**：写这条注释的 5 分钟内，同一个常量在不同人笔下先后被引成 `:77` / `:88` / `:91`
#     （每次都是「上加了几行」而已）⇒ 行号在这里只会**制造新的假指针**。符号名 = `DECLARED_GOAL_COUNT`。
#   上面那句「现行声明 = `5/16`」已过期：本脚本跑出来的「文档自己声明」实读 **7/16**（⛔ 历史值不删）。
#   ⭐ 同族前科：本文件 §订正②（2026-10-18）修过 `DECLARED_STRUCT_COUNT = 3` 的硬编码 ——
#     而那次 **只把结构计数改成从文档读、漏了这一行**（准则 [17] 半个修复）。
#   ⭐ 下面这个 `2` 的出处 **⛔ 不是我的读数**，是 **用户裁决 L-2/L-3（2026-10-18）**：
#     ⚠ 现行落点 = `docs/marathon/A5-llm-instantiation.md` **§2.5.1i 末条（:1012-1013）** 逐字：
#     「严格按 `GOAL §0` 的口径 —— 差别必须**由形式化推出** —— **仍是 2/16**：`蒸馏` / `量化/压缩` / `版本管理`
#      这三条禁令都是**该面自身**可判的，⛔ **不是**马拉松形式化给出的预测。⭐ 两个数都要报，⛔ 不许只报大的那个。」
#     ⇒ 两面对 = 评测/课程 + 持续学习。
#     ⛔ **旧引 `:731-738` 是漂了的行号**（今天那里是 `量化/压缩` 那节）—— 同族 CLAUDE.md「行号只作附注」。
#   ⇒ ⛔ 但它**从未被计算过**（全文件只有定义行与打印行两处引用）。
#     引用它必须写成「**用户裁决的读数（2026-10-18 L-2/L-3）**」，⛔ 不许写成「复算结果」。
#   ⚠ 也⛔ 不许把禁止列的另一个「2」当作对它的独立复算：那类分布是
#     `✅2 · 可声明2 · 条件式4 · 说不清7 · 元面1` —— 五类里有两类是 2，是常态不是信号（台账 §97）。
DECLARED_GOAL_COUNT = 2     # §0 口径：差别必须由**形式化**推出 ⇒ 评测/课程 + 持续学习 · ⛔ 用户裁决的编码，非复算

# ── 把**马拉松 A2** 的那条结构搬到 LLM 生命周期：`控制量 u = 决策者能**事前**下决定的量`
#    （逐字出处 `A2-ontology-units.md:144`）⇒ 这里问的是 LLM 版的同一个问题：
#    **这回跑之前，工程师能不能把这个量调成别的值，且调它不会同时改到别的量？**
#    ⚠ 每一格只许填**账里已有的实测措辞**（⛔ 不新造读数），并标出处。
#    四值：
#      SELF       = 有入口、不共线、**已有读数** ⇒ 真自变量
#      SELF_UNREAD= 有入口、不共线，**但还没跑** ⇒ 可自变量·无读数
#      SELF_HALF  = 面里一个量是自变量，另一个量无入口
#      COLINEAR   = 有入口，但与别的量**绑在一起** ⇒ 改它归因不到它（⚠ 这是本表最贵的一格）
#      NOENTRY    = 无入口 / 装置不可达
#      META       = 元面（选哪条形式化，⛔ 不是训练旋钮 ⇒ 不进分母的分子）
CONTROL = {
    "设计":        ("选哪一条形式化（元面）", "META", "§2.5.1f 设计行"),
    "蒸馏":        ("教师/温度/KL 权重", "SELF_HALF", "§2.5.1f 逐字：缺的是蒸馏专有对象（软标签/KL/容量差），⛔ **不是「教师」**；§2.5.1i：教师侧已有条件与读数（A=15 · 规则句 T=72），但**学生侧无对照**（5 seed 同一份 `magnet_corpus_v2`）⇒ 教师半=有入口·无学生侧读数；温度/KL 半=两训练器 0 命中"),
    "结构":        ("容量（宽度/深度）", "COLINEAR", "§2.5.1f：`--config` 两档同时差 6 个字段"),
    "部署":        ("批大小/并发（serving）", "NOENTRY", "⚠ 2026-10-19 订正（理由文本，⛔ 分类未动）：**有 serving 客户端** —— `evals/run_p3.py:491 ollama_chat()` 直连 `POST /api/chat`、`:523 ollama_version()` 钉运行期；缺的是**计时器**（`perf_counter|elapsed|latency` 在全文 **0 命中**，唯一 `time.` 是 `:556 time.strftime` 打时间戳）⇒ 装置在、吞吐/延迟读数无"),
    "语料/数据构建": ("重复率/配比", "COLINEAR", "§2.5.1f：改语料与改训练长度是同一个旋钮"),
    "对齐/RLHF":   ("偏好数据/β/KL", "NOENTRY", "§2.5.1f：无偏好 MDP / RLHF 装置"),
    "推理/解码":   ("max_new_tokens（cap）", "SELF", "⚠ 2026-10-20 订正（**分类随实测改**：`SELF_UNREAD` 的定义是「有入口、不共线，**但还没跑**」，而它 04:53–05:16 **已跑**）：`_decode_sweep.py` k∈{16,24,32,48} · `hard_ruler_v1` + `arms_L0_rat/s20261019` · rc=0×4 ⇒ acc **9.4%→89.7%**（21/158/186/201 of 224），三台阶 **137/0 · 28/0 · 15/0**（只转对、不转错）⇒ 同一 adapter · 同一语料 · 同一打分器下**只重绑 `MAX_NEW`** 就单独生效 ⇒ 有读数 ⇒ SELF（⚠ 读数分析见 `caliber §2.192`；⛔ 范围 = 该臂该尺，不推 v3；⚠ 2026-10-19 pre-data 订正照旧：原 {64,128,256} 三点全在不绑定区）"),
    # ⚠ 2026-10-23 订正**变量名**（⛔ 分类未动，仍是 SELF）：L 不是「训练序列长度」。
    #   两个一手来源都说它是**行序位移**：`arms_manifest.json` 的
    #   `F(L)=head[:871-16L]+block+head[:871-16L:]`（四臂 rows=1212、bytes=369100 逐字节相同），
    #   以及 `A5:458` 自己那一行「禁止『无顺序依赖的模型能预测 flat 与 f(L) 的差』」。
    #   错名字的代价：会读成「训练长度影响分数」——一个不存在的因果故事（见 exam-anatomy-audit §4④）。
    "评测/课程":   ("行序位移 L（非训练长度；行数恒 1212）", "SELF", "§2.5.1f 活行：四臂 L∈{0,16,31,48}，Σc·score 已出"),
    "上下文/记忆": ("context window / 检索 k", "COLINEAR", "seq 512/1024 在两档 --config 里与 5 个字段同变 ⇒ 有入口但不可识别（⚠ 2026-10-19 用户裁定：NOENTRY→COLINEAR；**本条只改分类** —— ⚠ 当前 `SELF` 计数已变 **3/16**，那是**同日 `版本管理` 升档**的派生量，⛔ 与本条无关）"),
    "量化/压缩":   ("位宽（bf16 / nf4）", "SELF", "§2.5.1f：评测器 7 臂阶梯；⚠ 训练侧无"),
    # ⚠ 同一处订正的第二格（2026-10-23）：#4a「用同四臂」⇒ 它的 L 与上面那格是**同一个行序位移**，
    #   ⛔ 不是「任务序列长度」。⛔ 只改名字，分类 SELF_HALF 与读数都不动。
    "持续学习/抗遗忘": ("行序位移 L（同四臂，非任务序列）/ replay 剂量 r", "SELF_HALF", "§2.5.1f：#4a 用同四臂；#4b 的 r ⛔ 无入口"),
    "多模态":      ("模态配比", "NOENTRY", "§2.5.1f：语料与模型皆纯文本"),
    "安全/护栏":   ("拒答阈值/策略", "NOENTRY", "§2.5.1f：无奖励模型/拒答评测装置"),
    "服务化/观测": ("吞吐/延迟", "NOENTRY", "⚠ 2026-10-19 订正（理由文本，⛔ 分类未动）：同 `部署` —— **有 HTTP serving 客户端、无计时器**；另 `_cmp_ollama_vs_llamacpp.py` 只判两个运行期是否**逐题一致**（身份检验），⛔ 不测吞吐/延迟 ⇒ 本面要的变量仍无读数"),
    "版本管理":    ("adapter 作对比自变量", "SELF", "⚠ 2026-10-19 用户裁定（档 (B)→(A)）⇒ 分类随之订正：`full_eval_20261009.json` **单件内** `B_nf4`（无 adapter）↔ `R_nf4`（有 adapter）（149 vs 162）⇒ 有入口、有读数 ⇒ SELF（⚠ 真自变量计数由 2/16 变 **3/16**，是这一裁定的**派生量**，⛔ 非另立）"),
    "硬件/拓扑":   ("卡型/互联/精度", "SELF_HALF", "⚠ 2026-10-19：单卡 ⇒ 卡型/互联 NOENTRY；**精度半已有入口与读数**（单件 `full_eval_rest_20261009.json` 内 bf16 与 nf4 · 配对 `M_bf16` 167 vs `M_nf4` 145）—— ⚠ **与 `量化/压缩` 的位宽是同一个旋钮**，⛔ 不另计为第 3 个自变量"),
}


def _section(lines, start_pat, end_pat):
    """取 [start, end) 区间；⛔ 不读全文的窗口切片当作「全部」。"""
    s = None
    for i, ln in enumerate(lines):
        if s is None and re.match(start_pat, ln):
            s = i
            continue
        if s is not None and re.match(end_pat, ln):
            return lines[s:i]
    if s is None:
        raise SystemExit("⛔ 找不到小节起点：%s" % start_pat)
    return lines[s:]


def _rows(body):
    """`| **面** | 档 | 禁止 | 可测差别 | 生产者 | 判者 | 台账 |` ⇒ dict 列表。"""
    out = []
    for ln in body:
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) != 7:
            continue
        name = cells[0].replace("*", "").strip()
        if name in ("", "面") or set(name) <= set("-: "):
            continue
        # ⚠ 表头行也会走到这里（它的首格是 `§0.3` 面 / 映射（…））——
        #   判据用**它自己的第二列**：表头那一格逐字是「档」，数据行是 (A)/(B)/元面/`#1` …
        #   ⛔ 不靠「首格长什么样」猜（那会把表头当成一个面）。
        if cells[1] == "档":
            continue
        out.append({
            "face": name, "tier": cells[1], "forbid": cells[2],
            "diff": cells[3], "producer": cells[4], "judge": cells[5], "ledger": cells[6],
        })
    return out


def _lead_mark(forbid_cell):
    """按「禁止」列的**首标记**分类 —— 与 §2.5.1f 自己那张读数表同一把尺子。

    ⚠ 表里写的是 `**可声明**`（加粗），⛔ 不能直接 `startswith("可声明")` ——
    首字符是 `*` ⇒ 全部落进「元面/其他」。第一次跑就是这么错的（17 行 15 个「元面」）。
    """
    f = forbid_cell.lstrip().lstrip("*").lstrip()
    for mark in ("✅", "可声明", "条件式声明", "未声明", "说不清"):
        if f.startswith(mark):
            return mark
    return "元面/其他"


def _has_text(cell):
    t = cell.strip()
    return bool(t) and t not in ("—", "-", "⛔ 无", "无")


def _declared_struct_count(lines):
    """从 A5 **正文**读「结构计数 = N/16」那一句 ⇒ (N, 行号, 逐字行) 或 (None, None, None)。

    ⚠ 只认**定义句**那种形状（`结构计数**（有禁令 + 有生产者 + 有判决器）= **N/16**`）——
    ⛔ 不按 `3/16` 这个数字去 grep：文档里 `旧读数 3/16 作废` 那行也含它（照数字 grep 会把**历史**读成**现行**）。
    """
    for i, ln in enumerate(lines, start=1):
        m = DECLARED_STRUCT_RE.search(ln)
        if m:
            return int(m.group(1)), i, ln.strip()
    return None, None, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true", help="把 17 个点名面打成一张 markdown 裁决表（⛔ 不手抄，直接贴）")
    a = ap.parse_args()

    lines = A5.read_text(encoding="utf-8").splitlines()

    body16 = _section(lines, r"^### 2\.5\.1f ", r"^#### 2\.5\.1f-补")
    body5 = _section(lines, r"^### 2\.5\.1h ", r"^### 2\.5\.1i")
    r16 = _rows(body16)
    r5 = _rows(body5)

    # ── 分母 ①：账里到底有几行 ──
    print("[分母] §2.5.1f 数据行 = %d（应 16）· §2.5.1h 数据行 = %d（应 5）" % (len(r16), len(r5)))
    if len(r16) != 16:
        print("  ⛔ §2.5.1f 行数不是 16 ⇒ 下面的逐面归属不可信")
    if len(r5) != 5:
        print("  ⛔ §2.5.1h 行数不是 5 ⇒ 下面的逐面归属不可信")

    # ── 读数 ①：§2.5.1f 自己的「禁止列首标记」计数（复算它自己声明的那张表）──
    from collections import Counter
    c16 = Counter(_lead_mark(r["forbid"]) for r in r16)
    print("[复算] §2.5.1f 禁止列首标记：", dict(c16), "合计", sum(c16.values()))

    # ── 读数 ②：每行「禁令 / 可测差别」是否都有字 ──
    empty_forbid = [r["face"] for r in r16 + r5 if not _has_text(r["forbid"])]
    empty_diff = [r["face"] for r in r16 + r5 if not _has_text(r["diff"])]
    print("[空格] 禁止列为空 = %d %s · 可测差别列为空 = %d %s"
          % (len(empty_forbid), empty_forbid or "无", len(empty_diff), empty_diff or "无"))

    # ── 读数 ①b：**两个轴分开说**（⭐ 2026-10-19 实伤：`[计数]` 的 `NONE` 被读成「禁令未声明」）──
    #   禁令轴 = 这一行有没有「禁止什么」的声明（含「说不清 ⇒ 收线」，那也是**声明**）；
    #   凭证轴 = 有没有生产者/判决器（`[计数]` 的三态）。⛔ 两者不可相加、不可相减。
    _empty16 = [r["face"] for r in r16 if not _has_text(r["forbid"])]
    _declared_forbid = len(r16) - len(_empty16)
    _falsifiable = c16.get("✅", 0) + c16.get("条件式声明", 0) + c16.get("可声明", 0)
    print("[口径-两轴] ⚠ `[计数]` 的 `NONE` 是**凭证轴**（无生产者/无读数），⛔ **不是「禁令未声明」**：")
    print("   · 禁令轴：有字 = %d/16 %s%s · 其中**可判真假** = %d/16（✅ %d + 条件式声明 %d + 可声明 %d）"
          % (_declared_forbid, "✅" if _declared_forbid == 16 else "⛔", _empty16 or "",
             _falsifiable, c16.get("✅", 0), c16.get("条件式声明", 0), c16.get("可声明", 0)))
    print("   · 「说不清 ⇒ 收线」= %d 面 —— 那是**声明了「给不出禁令」并按规则收线**，⛔ 不是没声明；元面/其他 = %d"
          % (c16.get("说不清", 0), c16.get("元面/其他", 0)))
    print("   ⇒ `NONE` 的面里**同时**含「条件式声明」与「说不清」两种（见 [逐面]）⇒ ⛔ 别把 `NONE` 的数当「未声明」数")

    # ── 逐面普查：用户点名的 17 个名字 ──
    by_name = {r["face"]: r for r in r16 + r5}
    census = []
    for m in MANDATE:
        row_name = ROW_ALIAS.get(m, m)
        r = by_name.get(row_name)
        if r is None:
            census.append({"mandate": m, "row": None, "status": "NONE", "tier": "", "forbid": "", "diff": "", "ledger": ""})
            continue
        st = "HAS" if (r["diff"].strip().startswith("✅")) else (
            "PARTIAL" if _has_text(r["diff"]) and not r["diff"].strip().startswith("⛔") else "NONE")
        census.append({"mandate": m, "row": row_name, "status": st, "tier": r["tier"],
                       "forbid": r["forbid"], "diff": r["diff"], "ledger": r["ledger"]})

    # ⚠「训练」不是账里的一行 —— 它的落点是**已经在跑的那条主线**（四臂 + ruler1/ruler2/ruler3）
    #   ⇒ 单列，⛔ 不并进 16 面的分母（该面没有「收线」这一说：它就是当前唯一在产读数的那面）。
    train = [c for c in census if c["mandate"] == "训练"][0]
    if train["row"] is None:
        train["status"] = "BASE"
        train["tier"] = "活（主线）"
        train["forbid"] = "见 §2.5.1f 的 `评测/课程` 与 `持续学习/抗遗忘` 两行（同一四臂）"
        train["diff"] = "四臂 Σc·score · ruler1 48 题 · ruler2/ruler3 · 逐 seed adapter"
        train["ledger"] = "four_arm_verdict.py（真跑 rc=2 · 缺 23 件）"

    # ── 读数 ②b：§2.5.1f **自己那张读数表** vs 逐行首标记 —— 两边对不对得上 ──
    declared = {}
    for ln in lines:
        m = re.match(r"^\| `?(✅|可声明|条件式声明|未声明|说不清)`?[^|]*\|[^|]*\|(.*)\|\s*$", ln)
        if not m:
            continue
        cls = m.group(1)
        faces = []
        for tok in m.group(2).split("·"):
            tok = tok.split("（")[0].replace("`", "").replace("*", "").strip()
            if tok:
                faces.append(tok)
        declared[cls] = faces
    if declared:
        mech = {}
        for r in r16:
            mech.setdefault(_lead_mark(r["forbid"]), []).append(r["face"])
        print("[对拍] 文档声明（:472-476）vs 逐行首标记（同一把尺子）")
        for cls in ("✅", "可声明", "条件式声明", "未声明", "说不清"):
            d, m_ = declared.get(cls, []), mech.get(cls, [])
            flag = "" if d == m_ else "  ⛔ 不一致"
            print("   %-4s 声明=%d %s | 机械=%d %s%s" % (cls, len(d), d, len(m_), m_, flag))
            if d != m_:
                print("        ⇒ 只在声明里：%s" % (sorted(set(d) - set(m_)) or "无"))
                print("        ⇒ 只在机械里：%s" % (sorted(set(m_) - set(d)) or "无"))

    # ── 读数 ③：按 §2.5.1i:729 那条**定义**（禁令 + 生产者 + 判决器）机械数一遍 ──
    tbl_has = [r["face"] for r in r16 if r["diff"].strip().startswith("✅")]
    corr_has = sorted(set(tbl_has) | set(CORRECTED))
    print("[结构计数] 表内 ✅ 行 = %d %s" % (len(tbl_has), tbl_has))
    print("[结构计数] 按定义（禁令+生产者+判决器，含 §2.5.1i/.1j/.1k/.1l 的补足）= %d/16 %s"
          % (len(corr_has), corr_has))
    declared_n, declared_ln, declared_raw = _declared_struct_count(lines)
    if declared_n is None:
        print("[结构计数] ⛔ 未能从文档读到「结构计数 = N/16」那一句 ⇒ 下面的对拍**不成立**（⛔ 不是「一致」）")
    else:
        print("[结构计数] 文档自己声明 = %d/16（A5:%d 逐字：%s）"
              % (declared_n, declared_ln, declared_raw[:60]))
        # ⚠ 2026-10-29：下面这个数**分成两行打**，因为它与前一行**不是同一种东西** ——
        #   前一行是**从文档里读出来的**，这一行是 `:77` 的**硬编码常量**。合在一行打过一次，
        #   结果被下游引用成「两个独立复算都打出 2/16」（台账 §97）⇒ 分开并显式标出处。
        print("[结构计数] ⚠ 严格 GOAL §0 口径 = %d/16 —— **用户裁决 L-2/L-3（2026-10-18）的编码**"
              "（`A5 §2.5.1i 末条 :1012-1013`；⛔ 旧引 `:731-738` 行号已漂），两面对 = 评测/课程 + 持续学习"
              % DECLARED_GOAL_COUNT)
        # ⭐ 这里**不写「只有两处引用」这类计数断言** —— 我写下它的同一分钟它就变成了 4 处
        #    （评论里点名 + print 里出现两次）。改成**当场验字面量**：谁能把它改成计算出来的，
        #    这一行就会翻成 False（准则 [10]：机制要能在已知坏样本上变红）。
        _lit = re.search(r"^DECLARED_GOAL_COUNT\s*=\s*2\s*(?:#|$)",
                         pathlib.Path(__file__).read_text(encoding="utf-8"), re.M) is not None
        print("           ⇒ ⛔ 本件**从未计算它**（模块级常量 `DECLARED_GOAL_COUNT` · "
              "**当场验字面量赋值 = %s**） · ⛔ 不许写成「复算结果」· ⛔ 不许拿禁止列的另一个 2 当独立复算"
              " · 真复算需要一个 `derivable(face)` 函数（此刻不存在）" % _lit)
        if len(corr_has) != declared_n:
            print("  ⛔ 差 %d 面：机械 %d 面 %s vs 声明 %d/16 ⇒ **未对账**（这不是「一致」，是一处待修的对账缺口）"
                  % (len(corr_has) - declared_n, len(corr_has), corr_has, declared_n))
        else:
            print("  ✅ 机械计数与文档声明一致（%d/16）" % declared_n)

    # ── 读数 ③b：`推理/解码` 的**判决器**（2026-10-22 新建）──
    #   ⭐ 这一面此前判 `NONE` 的理由不是没读数，而是「**没有脚本会因为预算低于饱和点报红**」
    #   ⇒ 只写一个脚本**不够**，它必须出现在这条通路上（[[work-style-a-rule-not-on-a-path-is-not-a-rule]]）。
    #   ✅ 2026-10-26 订正：本行原写「本轮**只接线、不改计数**，把差摆出来给人裁」——
    #      **那是接线当时的注释，而计数在 2026-10-23 00:0x 就已经改了**（`CORRECTED['推理/解码']` 三件齐 ⇒ 入列），
    #      A5:968-969 逐字记着 `6/16 → 7/16`。⇒ 注释与代码矛盾，已改成事实。
    #      ⚠ 但 A5 的**表格行**（`:457`）仍写「⛔ 无生产者」—— 那是**有意**的（下一段 `:319` 的
    #      「改的是计数，⛔ 不是那一行的判」，同 `结构` 面先例）⇒ ⛔ 别顺手把那行也改了。
    jp = REPO / "scripts" / "_lifecycle_judge_decode_20261022.py"
    print("\n[面·推理/解码] 判决器：%s" % jp.name)
    if not jp.exists():
        print("   ✗ 判决器不存在 ⇒ 本面仍是 NONE（⛔ 不是「绿」）")
    else:
        import subprocess
        pr = subprocess.run([sys.executable, "-X", "utf8", str(jp)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        last = [l for l in (pr.stdout or "").splitlines() if l.startswith("判决：")]
        a3 = [l for l in (pr.stdout or "").splitlines() if l.startswith("A3 ")]
        print("   rc=%d · %s" % (pr.returncode, last[-1] if last else "（没打出判决行）"))
        for l in a3:
            print("   " + l.strip())
        if pr.returncode == 0:
            print("   ⇒ 三件齐（禁令：预算 ≥ k_sat · 生产者：`_decode_sweep` · 判决器：本件）")
            print("   ⇒ 已计入 `结构计数`（`CORRECTED['推理/解码']`，6/16 → 7/16，2026-10-23 00:0x）")
            print("   ⚠ 表内那一行**仍写 NONE** —— 改的是**计数**，⛔ 不是那一行的判（同 `结构` 面的先例）")
        else:
            print("   ⇒ 判决器**没给绿**（rc=%d）⇒ 本面**不可**声称闭合" % pr.returncode)

    # ── 读数 ③c：`评测/课程` 的**判据形状**判决器（2026-10-26 新建）──
    #   ⭐ 它判的不是"模型对不对"，是**产物自述的样本量/判据形状与它自己的读数是否一致**：
    #     L1 `kind`/`scale_warning` 写死 `N=32`（352 件，而 `n==32` 的 0 件）·
    #     L3 k>1 却只报题级数（79.0% 被显示成 6.7%）。
    #   ⚠ 本面**早就是**「实测」档 ⇒ 本行**只加读数**，⛔ 不改任何面的判/计数（同 `结构` 面先例）。
    #     它红的含义是「本面有一处**新开的口**」，⛔ 不是「这一面没装置」。
    jp2 = REPO / "scripts" / "_lifecycle_judge_artifact_label_20261026.py"
    print("\n[面·评测/课程] 判据形状判决器：%s" % jp2.name)
    if not jp2.exists():
        print("   ✗ 判决器不存在 ⇒ 本行无读数（⛔ 不是「绿」）")
    else:
        import subprocess as _sp
        st = _sp.run([sys.executable, "-X", "utf8", str(jp2), "--selftest"],
                     capture_output=True, text=True, encoding="utf-8", errors="replace")
        stl = [l for l in (st.stdout or "").splitlines() if "自证" in l]
        print("   自证（⚠ 拿已知坏样本先证明它会红）：rc=%d · %s"
              % (st.returncode, stl[-1].strip() if stl else "（没打出自证行）"))
        pr2 = _sp.run([sys.executable, "-X", "utf8", str(jp2)],
                      capture_output=True, text=True, encoding="utf-8", errors="replace")
        keep = [l for l in (pr2.stdout or "").splitlines()
                if l.startswith(("可判", "  L1（", "  L3（", "  L3 **"))]
        for l in keep:
            print("   " + l.strip())
        print("   rc=%d ⇒ %s" % (pr2.returncode,
                                 "无违规" if pr2.returncode == 0
                                 else "**本面有一处新开的口**（⛔ 不是「这一面没装置」）"))
        if st.returncode != 0:
            print("   ⛔ 自证没过 ⇒ 上面那些读数**不可用**（一个证不出会红的判据不算判据）")

    # ── 读数 ④：把马拉松 A2 的「控制量」结构搬到 16 面（⛔ 不新造读数，只用账里已有的实测措辞）──
    print("\n[控制量] 判据 = 马拉松 A2 `:144` 的「决策者能**事前**下决定的量」的 LLM 版"
          "（跑之前能调、且调它不同时改别的量）")
    for face, (knob, disp, src) in CONTROL.items():
        print("  %-10s %-12s %-10s %s" % (disp, face, knob, src))
    cdisp = Counter(v[1] for v in CONTROL.values())
    print("[控制量] " + " · ".join("%s=%d" % (k, v) for k, v in sorted(cdisp.items()))
          + " ⇒ 合计 %d" % sum(cdisp.values()))
    print("  ⇒ 真自变量（SELF）= %d/%d %s · 有入口未跑 = %d · 半 = %d · **共线** = %d %s · 无入口 = %d"
          % (cdisp["SELF"], len(CONTROL), [f for f, v in CONTROL.items() if v[1] == "SELF"],
             cdisp["SELF_UNREAD"], cdisp["SELF_HALF"], cdisp["COLINEAR"],
             [f for f, v in CONTROL.items() if v[1] == "COLINEAR"], cdisp["NOENTRY"]))

    # 订正后的状态：文档小节补足的，标 `HAS*`（星 = 来自表外小节，⛔ 与表内 ✅ 同权）
    for c in census:
        if c["row"] in CORRECTED and c["status"] != "HAS" and c["mandate"] != "训练":
            c["status"] = "HAS*"

    cnt = Counter(c["status"] for c in census)
    print("\n[逐面] 分母 = 用户点名的 %d 个面" % len(MANDATE))
    for c in census:
        print("  %-6s %-5s %-12s tier=%-8s forbid=%s"
              % (c["status"], c["mandate"], c["row"] or "（无行）", c["tier"][:10], c["forbid"][:34]))
    print("[计数] " + " · ".join("%s=%d" % (k, v) for k, v in sorted(cnt.items()))
          + " ⇒ 合计 %d" % sum(cnt.values()))

    unplaced = [c["mandate"] for c in census if c["status"] == "NONE" and c["row"] is None]
    print("[缺口] 一个落点都没有的面 = %d %s" % (len(unplaced), unplaced or "无"))

    if a.md:
        def _short(cell, n=52, sep=" —— "):
            t = (cell or "").replace("**", "").strip()
            t = t.split(sep)[0].strip()
            return (t[:n] + "…") if len(t) > n else t
        print("\n| 点名面 | 账行 | 档 | ⛔ 禁止什么（首句） | ⭐ 强制的可测差别（首句） | 现状 | 台账 / 出处 |")
        print("|---|---|---|---|---|---|---|")
        for c in census:
            r = by_name.get(c["row"] or "", {})
            print("| %s | %s | %s | %s | %s | %s | %s |" % (
                c["mandate"], c["row"] or "—（无行）", (c.get("tier") or "").strip("*") or "—",
                _short(r.get("forbid", c.get("forbid", ""))), _short(r.get("diff", c.get("diff", ""))),
                c["status"], _short(r.get("ledger", c.get("ledger", "")), 40)))

    if a.json:
        print(json.dumps({"denominator": len(MANDATE), "rows_2_5_1f": len(r16),
                          "rows_2_5_1h": len(r5), "counts": dict(cnt),
                          "lead_marks": dict(c16), "census": census},
                         ensure_ascii=False, indent=1))
    return 0 if not unplaced else 1


if __name__ == "__main__":
    sys.exit(main())
