# -*- coding: utf-8 -*-
"""A5 §2「收线台账」的**复活条件可达性**普查 —— 问的是准则 06 的孪生问题：

    这个判据在**什么输入下会为真**？答不出 / 永远为假 ⇒ 它不是一条条件，是一堵墙。

═══ 为什么要做（目标①：「全部为否…是否没考虑其他维度」）═══
  台账 §3 有 **23** 条 C-M 行各写了一条「复活 = …」，本普查 **2026-10-19 起覆盖全部 23 条**
  （⚠ 2026-10-18 时只覆盖 11 条，把**覆盖数**当成了**分母**；那 12 条的判据现由
   `scan_index()` / `classify_cm2..24()` 逐条从盘上重算 —— ⛔ 不是抄台账文字，⛔ 不是人读一遍）。
  本普查把它们分成五类（每类都带**可复算的证据**，⛔ 不是读文档下结论）：

    SATISFIED            装置已在盘上、且满足条件原文
    ENTRY_NO_READING     入口在，但**零读数**（⛔ 按本仓规矩还不算可测映射）
    UNREACHABLE_STRUCTURAL 条件与装置**冲突**（例：要求 seed 轴，而装置是 greedy）
    COLINEAR             入口在，但它**只以与其他字段同变的形式**暴露 ⇒ **有入口但不可识别**
                         （⭐ 2026-10-19 用户裁定新增：`C-M15` 由 `NO_ENTRY` 改判此类）
    NO_ENTRY             按**名字枚举**（准则 24）在三个域里找不到入口

=== 已判出的三条（本轮新增，全部零 GPU）===
  · `C-M14`（量化）⇒ ⭐ **2026-10-19 用户裁定改写了条件**：原「泛化语料 + ≥2 seed」在
    `mc4_probe_eval.py`（`do_sample=False` ⇒ **seed 轴不存在**）上**永远为假**；
    新串 =「泛化语料 + **跨 ≥2 独立语料（或 ≥2 独立量化件）复现**」⇒ **按盘上读数重算 = `SATISFIED`**
    （见 `quant_replication()`：两语料同向显著 + v2fix 训练语料与评测语料 id/input 交集皆 0）。
  · `C-M19`（版本）「adapter 作对比自变量进一次运行」⇒ **SATISFIED**（⚠ 2026-10-18 23:3x 订正：
    原写「`full_eval_*` 一次运行 6 臂」= **两件并集**（件一 2 臂 / 件二 4 臂，相隔 25 分 13 秒）；
    满足条件的其实是**单件** `full_eval_20261009.json` 内的 `B_nf4`（无 adapter）↔ `R_nf4`（有 adapter）。
    ⛔ 判决不变 —— 见本文件 `arms_in_run()` 段与 `census("C-M19", …)` 处的逐件判据）。
  · `C-M13`（硬件）「集群/精度可自变量装置」⇒ **SATISFIED（仅精度半）**：bf16/nf4 同运行可比；
    ⛔ 拓扑半仍 NO_ENTRY。
  ⇒ ⭐ 三条里有两条是**「条件已满足 / 条件永假」而台账仍写「无生产者 / 未声明」** ——
     这不是数据问题，是**判据层**的偏差。

⛔ 只读 · 零 GPU
用法：python -X utf8 docs/marathon/revival_reachability.py [--selftest]
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from math import comb

REPO = pathlib.Path(__file__).resolve().parents[2]
MC4 = REPO / "logs/tmp/_mc4"
MARCH = REPO / "docs/marathon"
A5 = MARCH / "A5-llm-instantiation.md"
SCAN_DIRS = [REPO / "scripts", MARCH, MC4]

# 入口类名字的**词表**（准则 24：先列出这个名字域，再看有没有）
TOKENS = ["serve", "vllm", "sglang", "llamacpp", "throughput",
          "context", "retrieval", "rag", "rlhf", "dpo", "preference",
          "safety", "guardrail", "refusal", "multimodal", "image", "audio",
          "cluster", "nvlink", "topolog", "tensor", "parallel",
          "duplicate", "repetition", "repeat", "corpus"]


def _words(name: str) -> set:
    """文件名的**词级**切分。⚠ 准则 29：判据粒度不得粗于事实粒度 ——
    子串匹配会把 `endpoints` 命中 `dpo`、`coverage` 命中 `rag`（实测过，全是假阳性）。"""
    out, cur = set(), []
    for ch in name.lower():
        if ch.isalnum():
            cur.append(ch)
        elif cur:
            out.add("".join(cur)); cur = []
    if cur:
        out.add("".join(cur))
    return out


def py_names() -> list[str]:
    out = []
    for d in SCAN_DIRS:
        if d.exists():
            out.extend(p.name.lower() for p in d.rglob("*.py"))
    return out


def name_scan(tokens=TOKENS) -> dict:
    """词级匹配；**同时**记下子串匹配的假阳性，⛔ 不静默丢弃（下一条判据的输入就在里面）。"""
    names = sorted(set(py_names()))
    words = {n: _words(n) for n in names}
    hit, substr_only = {}, {}
    for t in tokens:
        hit[t] = [n for n in names if t in words[n]]
        sub = [n for n in names if t in n and t not in words[n]]
        if sub:
            substr_only[t] = sub
    return {"scanned": len(names),
            "hits": {k: v for k, v in hit.items() if v},
            "substring_false_positives": {k: v for k, v in substr_only.items() if v}}


def flags_of(name: str) -> set:
    """文件名命中只是**候选**；真入口的定义 = 它有**以自变量命名的 CLI 旗标**。
    ⚠ 实测反例：`_measure_repetition.py` 名字命中 `repetition`，但它是量**我发言重复度**的工具，
      旗标只有 `--window/--min-chars/--all` ⇒ ⛔ 不是语料重复率入口（名字命中 ≠ 入口，准则 24/29）。"""
    out = set()
    for d in SCAN_DIRS:
        for p in d.rglob(name):
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if "add_argument(" in s and '"--' in s:
                    out.add(s.split('"--', 1)[1].split('"', 1)[0])
    return out


def entry_check(token_hits: dict, tokens) -> tuple[bool, str]:
    """候选名 → 旗标核验。返回 (真入口存在?, 证据串)。"""
    cand, real = [], []
    for t in tokens:
        for n in token_hits.get(t) or []:
            cand.append(n)
            fl = flags_of(n)
            if any(t in f for f in fl):
                real.append("%s:%s" % (n, sorted(f for f in fl if t in f)))
    if real:
        return True, "旗标命中的真入口 = %s" % real
    return False, "候选名 %s —— 旗标核验**均不含** %s ⇒ ⛔ 名字命中不是入口" % (sorted(set(cand)), list(tokens))


# ── C-M15「上下文/记忆」：⭐ 2026-10-19 用户裁定 `NO_ENTRY` → `COLINEAR` ──────────
#    理由逐字：「`seq` 512/1024 在两档 `--config` 里与 5 个字段同变 ⇒ **有入口但不可识别**」。
#    ⛔ 只改分类；`§2.5.1f` 的「真自变量 2/16」计数**不动**（那份计数不由本文件产出）。
def _presets() -> dict:
    """从 `scripts/mc4_qlora_train.py` 的 `CONFIGS` 读两档超参 —— AST 读源，⛔ 不 import 不执行。"""
    import ast
    p = REPO / "scripts/mc4_qlora_train.py"
    if not p.exists():
        return {}
    mod = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
    for node in ast.walk(mod):
        # ⚠ 生产者写的是 **AnnAssign**（`CONFIGS: dict[str, dict] = {…}`）—— 只认 `Assign`
        #    会静默返回 `{}`，而 `{}` 读起来正好等于「没有入口」（2026-10-19 实测踩到）
        tgt = node.targets if isinstance(node, ast.Assign) else (
            [node.target] if isinstance(node, ast.AnnAssign) else [])
        if tgt and any(isinstance(t, ast.Name) and t.id == "CONFIGS" for t in tgt):
            if not isinstance(node.value, ast.Dict):
                return {}
            out = {}
            for k, v in zip(node.value.keys, node.value.values):
                if isinstance(v, ast.Call) and getattr(v.func, "id", "") == "dict":
                    out[ast.literal_eval(k)] = {kw.arg: ast.literal_eval(kw.value)
                                                for kw in v.keywords if kw.arg}
            return out
    return {}


def _cli_flags(rel: str) -> set:
    p = REPO / rel
    if not p.exists():
        return set()
    return set(re.findall(r'add_argument\(\s*"--([A-Za-z0-9_-]+)"',
                          p.read_text(encoding="utf-8", errors="replace")))


def classify_context(presets: dict, flags: set) -> tuple[str, str]:
    """C-M15 的四值判据 —— **每一类都能被一个具体输入翻掉**（准则 06）：

      · `NO_ENTRY`  —— 两档预设里**根本没有** `seq`（无入口）
      · `SATISFIED` —— 有 `--seq` 旗标，**或** `seq` 是两档之间**唯一**不同的字段（可单变量）
      · `COLINEAR`  —— `seq` 有，但只以**与 ≥1 个别的字段同变**的形式暴露 ⇒ 有入口、不可识别

    ⚠ 三类都必须可达（本文件的 selftest ⑦ 逐个喂靶），否则它就是一条恒真的兜底。
    """
    if "seq" in flags:
        return "SATISFIED", "训练器有 `--seq` 旗标 ⇒ 长度是**单自变量**"
    if not presets or any("seq" not in v for v in presets.values()):
        return "NO_ENTRY", "两档预设里没有 `seq` 字段、且无 `--seq` 旗标 ⇒ ⛔ 无长度入口"
    vals = list(presets.values())
    keys = set().union(*(set(v) for v in vals))
    diff = sorted(k for k in keys if len({v.get(k) for v in vals}) > 1)
    cov = [k for k in diff if k != "seq"]
    if not cov:
        return "SATISFIED", "`seq` 是两档之间**唯一**不同的字段 ⇒ 可单变量"
    return "COLINEAR", (
        "`seq` 在两档 `--config` 里与 **%d** 个字段同变（%s；而 `seq` %s）· ⛔ 无 `--seq` 旗标 "
        "⇒ **有入口但不可识别**" % (
            len(cov),
            " · ".join("%s %s" % (k, "/".join(str(v.get(k)) for v in vals)) for k in cov),
            "/".join(str(v.get("seq")) for v in vals)))


# ── 12 条此前未覆盖的 C-M 行（2026-10-19）：判据一律**从盘上重算** ────────────────
#    每条都要求「按名字枚举」（准则 24）+「名字命中 ≠ 入口」（C-M15 的教训：`seq` 就写在
#    `CONFIGS` 里，只是不在词表里 ⇒ 三天被读成「不存在」）。
WATCH_WORDS = ["grad_norm", "early_stop", "patience", "bandit", "curriculum",
               "t_star", "objective", "scheduler", "lr_schedule", "optimizer",
               "restart", "switch", "stage", "loss",
               "brier", "temperature_scal", "auroc", "fpr95", "ece", "ood"]

_INDEX: dict = {}


def scan_index() -> dict:
    """一次扫描，产出两个名录：**旗标 → 定义它的文件** · **生产者词汇 → 出现它的文件**。

    ⚠ 排除**本件自己**（准则 31：普查器的词表会命中普查器 —— 2026-10-18 实测
      `multimodal`/`refusal` 的旧命中里就混着普查器自己）。
    ⚠ `scan_index()` 的结果被 `selftest` 复用；⛔ 每次 `run()` 重扫 1,700+ 文件会慢到没法跑。
    """
    if _INDEX:
        return _INDEX
    me = pathlib.Path(__file__).resolve()
    files = [p for d in SCAN_DIRS if d.exists() for p in d.rglob("*.py")]
    flags, words = {}, {}
    for p in files:
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(p.relative_to(REPO))
        for m in re.finditer(r'add_argument\(\s*"--([A-Za-z0-9_-]+)"', t):
            flags.setdefault(m.group(1), []).append(rel)
        if p.resolve() == me:
            continue                       # ⛔ 不把自己算成生产者
        for w in WATCH_WORDS:
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(w) + r"(?![A-Za-z0-9_])", t, re.I):
                words.setdefault(w, []).append(rel)
    _INDEX.update({"files": len(files), "flags": flags, "words": words})
    return _INDEX


def _gate_flags(idx: dict, wanted) -> tuple[bool, str]:
    """旗标名录做**精确名**匹配（⛔ 子串）—— `--lr` 不得命中 `--lr-schedule`。
    ⚠ 近名**照列**但⛔ 不计入：错名的旗标不是入口（准则 29 的粒度要求）。"""
    f = idx["flags"]
    hit = sorted(w for w in wanted if w in f)
    if hit:
        return True, "旗标 " + " · ".join("`--%s` @ %s" % (w, f[w][:3]) for w in hit)
    near = sorted(x for x in f if len(x) >= 4 and any(w in x or x in w for w in wanted))
    return False, ("全域名录 %d 个旗标里**精确**命中 %s = 0%s"
                   % (len(f), sorted(wanted),
                      "；近名（⛔ 不算入口）：%s" % near[:6] if near else "；连近名都没有"))


def _gate_words(idx: dict, wanted) -> tuple[bool, str]:
    """词级扫（`\\b` 边界、大小写不敏感、排除本件）。0 命中 ⇒ 该面的**生产者词汇**不在域里。"""
    w = idx["words"]
    hit = {k: w[k] for k in wanted if k in w}
    if hit:
        return True, "生产者词汇命中：" + " · ".join("%s=%s" % (k, v[:3]) for k, v in hit.items())
    return False, "词级扫 %d 个 .py（排除本件）：%s 全部 **0** 个文件" % (idx["files"], sorted(wanted))


def _config_choices_of(rel: str) -> list:
    """`--config` 的**离散**候选（判 C-M6 的「连续档」那一腿；⚠ 逐个 owner 读，⛔ 只读一个）。"""
    p = REPO / rel
    if not p.exists():
        return []
    m = re.search(r'add_argument\(\s*"--config"\s*,\s*choices\s*=\s*\[([^\]]*)\]',
                  p.read_text(encoding="utf-8", errors="replace"))
    return [x.strip().strip('"\'') for x in m.group(1).split(",") if x.strip()] if m else []


def classify_cm6(idx: dict) -> tuple[str, str]:
    """C-M6：`--optimizer` **或** `--restart` **或** 连续档 `--config`。
    ⚠ `--config` 存在 ≠ 满足：两处都是 `choices=[...]` 的**离散档**（准则 29；逐个 owner 读）。"""
    f = idx["flags"]
    hard = [w for w in ("optimizer", "restart") if w in f]
    if hard:
        return "SATISFIED", "旗标 %s" % ["--" + w for w in hard]
    owners = f.get("config", [])
    ch = {o: _config_choices_of(o) for o in owners}
    return "NO_ENTRY", (
        "`--optimizer`/`--restart` 精确命中 0（全域名录 %d 个旗标）· `--config` 在 %d 处"
        "但**逐处**都是离散档（%s）⇒ ⛔ 不满足「连续档」"
        % (len(f), len(owners), ch or "读不到"))


def classify_cm2(idx: dict) -> tuple[str, str]:
    """C-M2：出现带 **`--lr-schedule` 入口**的训练器。⚠ **只认旗标**（准则 29）。

    ⚠ 2026-10-19 实测的假阳性：两个训练器确实**建了** warmup 调度
      （`warmup_ratio=0.03` · `warmup_steps` 落盘），但**调度器类型不可选**、也没有同义旗标
      ⇒ 拿「warmup 这个字在训练器里出现」判 SATISFIED = **把实现细节当成了入口**。
    """
    f = idx["flags"]
    hit = sorted(w for w in ("lr-schedule", "lr_schedule", "scheduler") if w in f)
    if hit:
        return "SATISFIED", "旗标 %s" % ["--" + w for w in hit]
    warm = trainer_hits(["warmup", "scheduler"])
    return "NO_ENTRY", (
        "全域名录 %d 个旗标里 `--lr-schedule`/`--lr_schedule` 精确命中 **0**；"
        "两个训练器内的 warmup/scheduler 词 = %s ⇒ 有 **warmup 调度**（`warmup_ratio` 0.03 · "
        "`warmup_steps` 已落盘）但**调度器类型不可选** ⇒ ⛔ 实现细节 ≠ 入口" % (len(f), warm or "0"))


CAL_TOKENS = ("ece", "brier", "calibrat", "temperature_scal", "auroc", "fpr95", "ood")


def calibration_devices() -> list:
    """C-M7：**装置** = 文件名带校准/OOD 词，⛔ 不是正文里提到这个字。"""
    me = pathlib.Path(__file__).resolve()
    out = []
    for d in SCAN_DIRS:
        if not d.exists():
            continue
        for p in d.rglob("*.py"):
            if p.resolve() == me:
                continue
            if any(t in _words(p.name) for t in CAL_TOKENS):
                out.append(str(p.relative_to(REPO)))
    return out


def classify_cm7(idx: dict) -> tuple[str, str]:
    dev = calibration_devices()
    fl = sorted(w for w in CAL_TOKENS if w in idx["flags"])
    if dev or fl:
        return "SATISFIED", "装置：文件名 %s · 旗标 %s" % (dev, ["--" + w for w in fl])
    men = {k: v[:3] for k, v in idx["words"].items() if k in CAL_TOKENS}
    return "NO_ENTRY", (
        "装置（文件名含校准/OOD 词）**0** 个 · 同名旗标 **0** 个；正文提及 = %s ⇒ "
        "`brier` 的那一处是**期货线**脚本（⛔ 不碰、也不是校准装置），`ood` 的几处是**咨询提示里的散文**"
        "（例：「cf4 的 OOD 代价」）—— **提及 ≠ 装置**" % (men or "无"))


TRAINERS = ["scripts/mc4_qlora_train.py", "logs/tmp/_mc4/_train7b_student.py",
            "logs/tmp/_mc4/_train7b_student_sam.py"]


def trainer_hits(words) -> dict:
    """只在**两个 LLM 训练器**里找词 —— ⛔ 不是全域。

    ⚠ 为什么要单独这一条：`patience` 在全域有 1 个命中，但它在
      `scripts/train_minute_v2.py`（A 股分钟模型）⇒ 拿全域命中判「LLM 训练器有停止入口」是**假阳性**。
    """
    out = {}
    for rel in TRAINERS:
        p = REPO / rel
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        for w in words:
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(w) + r"(?![A-Za-z0-9_])", t, re.I):
                out.setdefault(w, []).append(rel)
    return out


def four_arm_seeds() -> list:
    p = MC4 / "_chain_four_arms.sh"
    if not p.exists():
        return []
    m = re.search(r'^SEEDS="([^"]*)"',
                  p.read_text(encoding="utf-8", errors="replace"), re.M)
    return m.group(1).split() if m else []


def classify_cm8(seeds) -> tuple[str, str]:
    """C-M8：`seed 数 > 4`。**只判条件可达性** —— ⛔ 不动台账的收线状态
    （台账逐字写着「复活所需的检验尚未定义」⇒ 即使条件字面已达，收线也不由本件解除）。"""
    n = len(seeds)
    if n > 4:
        return "SATISFIED（条件字面已达）", (
            "`_chain_four_arms.sh` 的 `SEEDS=` 列出 **%d** 个（%s）⇒ 地板 `1/2^%d = %.6f < α_eff=0.025` ✅"
            "；⚠ 台账仍收线：**检验未定义**（R4 的 6/6 是稳健性门，⛔ 不作显著性载体）"
            % (n, " ".join(seeds), n, 1 / 2 ** n))
    return "NO_ENTRY", "`SEEDS=` 只有 **%d** 个 ⇒ `1/2^%d` 不低于 α" % (n, n)


CAP_RE = re.compile(r"Qwen2\.5-(\d+(?:\.\d+)?)B", re.I)


def capacity_sizes() -> dict:
    """训练器实际挂的 base 尺寸（从**训练器自己**的 `from_pretrained` 片段读，⛔ 数文件名）。"""
    out = {}
    for rel in TRAINERS:
        p = REPO / rel
        if p.exists():
            for m in CAP_RE.finditer(p.read_text(encoding="utf-8", errors="replace")):
                out.setdefault(m.group(1), []).append(rel)
    return out


def classify_cm22(sizes: dict) -> tuple[str, str]:
    if len(sizes) >= 3:
        return "SATISFIED", "训练器挂的 base 尺寸 = %s（≥3）" % sorted(sizes)
    return "NO_ENTRY", ("训练器挂的 base 尺寸 = **%d** 个（%s）· 条件要 **≥3 个、同语料同超参**"
                        % (len(sizes), " · ".join("%sB @ %s" % (k, sorted(set(v)))
                                                  for k, v in sorted(sizes.items()))))


def scale_readings() -> int:
    """`_scale_sweep` 的读数件数 —— C-M23 的**第二腿**（α 剂量曲线）。"""
    d = MC4 / "_scale_sweep"
    return len(list(d.glob("*.json"))) if d.exists() else 0


def classify_cm23(n_scale: int, greedy_n: int) -> tuple[str, str]:
    if n_scale >= 2:
        return "SATISFIED", "`_scale_sweep/` 有 **%d** 件读数 ⇒ α 剂量曲线可分辨" % n_scale
    return "NO_ENTRY", (
        "`_scale_sweep/` = **%d** 件 ⇒ 第二腿（α 剂量曲线）无读数；第一腿（多 seed 合并 vs 运行期 Δ 配对）"
        "也缺 seed 轴：评测生产者里 `do_sample=False` 出现 **%d** 次 ⇒ greedy ⇒ 换 seed 不改变读数"
        % (n_scale, greedy_n))


def l2_bound_direction() -> tuple[bool, str]:
    """C-M3 第一腿：L2 的界有没有**方向/上界**字段（⛔ 只有点估计 = 只有下界）。"""
    p = MC4 / "l2_driver.log"
    if not p.exists():
        return False, "缺 `l2_driver.log`"
    keys = sorted(set(re.findall(r'"([A-Za-z_]+)"\s*:', p.read_text(encoding="utf-8", errors="replace"))))
    dirn = [k for k in keys if k in ("upper", "ub", "lower", "lb", "monotone", "direction")]
    return bool(dirn), ("L2 件的 JSON 键 = %s ⇒ %s"
                        % (keys or "无", "有界/方向字段 %s" % dirn if dirn else "⛔ 只有点估计"))


_NONDIM: list = []


def nondim_capacity_predictions() -> list:
    """C-M3 **第二腿**：「不与 3B↔7B **同维**的新容量预测」。

    ⚠ 判据必须比「多一个尺寸」严（准则 16：代理量双向都骗人，而台账逐字写着
      「⛔ **同维翻版不算**」）—— 再加一个 14B **不是**新维，它还是「参数尺寸」这一维。
    ⇒ 这里只认**文件名带 capacity、且正文带 predict** 的产物（即：一份**写下来的容量预测**）。
    """
    global _NONDIM
    if _NONDIM:
        return _NONDIM
    out = []
    for d in SCAN_DIRS:
        if not d.exists():
            continue
        for p in d.rglob("*.py"):
            w = _words(p.name)
            if "capacity" not in w:
                continue
            t = p.read_text(encoding="utf-8", errors="replace").lower()
            if "predict" in t:
                out.append(str(p.relative_to(REPO)))
    _NONDIM = out
    return out


def classify_cm3(has_direction: bool, nondim: list, sizes: dict) -> tuple[str, str]:
    if has_direction:
        return "SATISFIED", "L2 的界出现方向/上界字段（第一腿）"
    if nondim:
        return "SATISFIED", "非尺寸维的容量预测件 = %s（第二腿）" % nondim
    return "NO_ENTRY", (
        "两腿都不成立：L2 只给点估计（无方向/上界）· 非尺寸维容量预测件 = **0**"
        "（当前尺寸点 %d 个：%s —— ⚠ **再加一个尺寸也不算**，那是同维翻版）"
        % (len(sizes), sorted(sizes)))


def classify_cm10(idx: dict) -> tuple[str, str]:
    owners = {w: idx["flags"][w][:2] for w in ("t-star", "switch", "stage", "phase")
              if w in idx["flags"]}
    _, wev = _gate_words(idx, {"t_star"})
    if owners:
        return "NO_ENTRY", ("旗标近名 %s —— ⛔ 都不是**训练器**的损失/目标切换点（`--stage` 属 A 股落库脚本、"
                            "`--switch` 属记忆索引构建）；%s；⚠ 其中 `t_star` 的唯一命中是 "
                            "`docs/marathon/ext/recovery/facts_recovery.py` —— 那是 marathon **recovery 领域**"
                            "的事实核算（算 taper 最优时长），⛔ 不是训练损失/目标的切换点"
                            % (sorted(owners), wev))
    return "NO_ENTRY", ("全域名录无 t*/stage/switch/phase 旗标；%s（`t_star` 只在 marathon "
                        "recovery 领域事实件里，⛔ 不是训练装置）" % wev)


def classify_cm11(idx: dict) -> tuple[str, str]:
    f, fe = _gate_flags(idx, {"bandit", "selector", "select"})
    w, wev = _gate_words(idx, {"bandit", "curriculum"})
    if f:
        return "SATISFIED", fe
    return "NO_ENTRY", ("%s；%s ⇒ 有「课表」文件、⛔ 无**在线反馈 + 选择器**"
                        "（`scripts/curriculum_gate.py` 是到期门；另两个是咨询提示与审计）" % (fe, wev))


def classify_cm24(idx: dict) -> tuple[str, str]:
    f, fe = _gate_flags(idx, {"objective", "loss"})
    w, wev = _gate_words(idx, {"objective"})
    if "objective" in idx["flags"]:
        return "SATISFIED", fe
    return "NO_ENTRY", ("`--objective` = 0；`--loss` 的唯一命中是 `scripts/futures_cup_online_weights.py:66`"
                        "（⛔ **期货线**，且它是贡献度权重口径、⛔ 不是训练目标旋钮）；%s" % wev)


def arms_by_file(files) -> dict:
    """**逐件**的臂名集合 —— ⛔ 不再返回并集。

    ⚠ 2026-10-18 实测的错法（本节自己犯的）：旧版 `arms_in_run()` 把两件并成一个 set，
      而调用处印的却是「**一次运行** 6 臂」。两件的真实形状是
      `full_eval_20261009.json` = **2 臂**（B_nf4/R_nf4）、
      `full_eval_rest_20261009.json` = **4 臂**（M_nf4/B_bf16/R_bf16/M_bf16），
      相隔 **25 分钟**（03:45:35 / 04:10:48）⇒ **没有任何一件是 6 臂**。
      ⇒ 台账条件写的是「进**一次运行**」，而并集 ⛔ 不是一次运行。
    ⚠ 判据粒度不得粗于事实粒度（准则 29）：事实单位是「**一件产物**」。
    """
    out = {}
    for f in files:
        p = MC4 / f
        if p.exists():
            out[f] = set(json.loads(p.read_text(encoding="utf-8"))["detailed"].keys())
    return out


def _adapter_contrast(arms) -> bool:
    """单个 run 内是否同时有「带 adapter」与「不带 adapter」的臂。

    命名：`B_*` = 底模（**无** adapter）· `M_*` = merge · `R_*` = 运行期 Δ（**都带**）。
    ⚠ 只数「臂数 ≥2」是**代理量**：两个 `B_*`（如 B_bf16/B_nf4）也能凑够 2 臂，
      而它们之间**根本没有 adapter 这个自变量**（准则 16：代理量双向都会骗人）。
    """
    dep = {a.split("_")[0] for a in arms if "_" in a}
    return "B" in dep and bool(dep & {"M", "R"})


def greedy_no_seed() -> tuple[str, int]:
    """量化生产者的解码是不是 greedy（⇒ 没有 seed 轴）。返回 (读到的文件相对路径, 出现次数)。"""
    for rel in ["scripts/mc4_probe_eval.py", "logs/tmp/_mc4/_probe_eval.py"]:
        p = REPO / rel
        if p.exists():
            t = p.read_text(encoding="utf-8", errors="replace")
            return rel, t.count("do_sample=False") + t.count("do_sample = False")
    return "(两处生产者都没找到)", 0


def sweep_readings() -> int:
    d = MC4 / "_decode_sweep"
    return len(list(d.glob("*.json"))) if d.exists() else 0


def _mcnemar(a: dict, b: dict, ids) -> tuple[int, int, float]:
    """a=参照(f16) · b=对照(量化)。两向 exact（与 `quantization_face_reading.py` 同式）。"""
    ao = sum(1 for i in ids if a[i] and not b[i])
    bo = sum(1 for i in ids if b[i] and not a[i])
    n = ao + bo
    if n == 0:
        return ao, bo, 1.0
    k = min(ao, bo)
    p = sum(comb(n, j) for j in range(0, k + 1)) / 2 ** n
    return ao, bo, min(1.0, 2 * p)


def quant_replication() -> tuple[str, str]:
    """⭐ 2026-10-19 用户裁定后的 `C-M14` 条件（逐字）：
    「**泛化语料 + 跨 ≥2 独立语料（或 ≥2 独立量化件）复现 + 同一 adapter**」。

    ⛔ 不读文档结论 —— 从盘上读数重算；缺件 ⇒ `NO_READING`（⛔ 不当「没满足」）。
    """
    pairs = [
        ("v2fix@203", "l3_f16_v203.json", "l3_q4_v203.json"),
        ("v2fix@288(q4)", "l3_f16_cf3.json", "l3_q4_cf3.json"),
        ("v2fix@288(q4km)", "l3_ollama_f16_cf3.json", "l3_ollama_q4_cf3.json"),
    ]

    def load(name: str) -> dict:
        d = json.loads((MC4 / name).read_text(encoding="utf-8"))
        return {x["id"]: (x.get("status") == "ok") for x in d["detail"]}

    try:
        res = []
        for tag, ref, q in pairs:
            a, b = load(ref), load(q)
            ids = [i for i in a if i in b]
            ao, bo, p = _mcnemar(a, b, ids)
            res.append((tag, len(ids), ao, bo, p))
        q4, q4km = load("l3_q4_cf3.json"), load("l3_ollama_q4_cf3.json")
        art_diff = sum(1 for i in q4 if i in q4km and q4[i] != q4km[i])
        tr = [json.loads(l) for l in
              (REPO / "evals/frozen/mc4_corpus_v2/tasks.jsonl").read_text(encoding="utf-8").splitlines()
              if l.strip()]
        tr_id = {r["id"] for r in tr}
        tr_in = {r["input"] for r in tr}
        ov = {}
        for name, p in (("tool_contract_v1", REPO / "evals/frozen/tool_contract_v1/tasks.jsonl"),
                        ("confirm_v3", MC4 / "confirm_v3_eval_dir/tasks.jsonl")):
            ev = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
            ov[name] = (len({r["id"] for r in ev} & tr_id), len({r["input"] for r in ev} & tr_in))
    except FileNotFoundError as e:
        return "NO_READING", "缺件：%s" % getattr(e, "filename", "?")

    # 语料分组（288 那两行共享 f16 参照臂 ⇒ 它们**不算两个语料**）
    by_corpus = {"203": [r for r in res if r[0] == "v2fix@203"],
                 "288": [r for r in res if r[0].startswith("v2fix@288")]}
    sig = [c for c, rs in by_corpus.items()
           if any(r[2] > r[3] and r[4] < 0.05 for r in rs)]
    held_out = all(v == (0, 0) for v in ov.values())
    ok = held_out and (len(sig) >= 2 or (art_diff > 0 and len(sig) >= 1))
    ev = ("① adapter：配对内只改精度 ✅ · ② 泛化：v2fix 训于 `mc4_corpus_v2`（%d 行），"
          "与评测语料 id/input 交集 %s ⇒ %s · ③ 复现：显著同向语料 %s（%s）；"
          "两个量化件逐题分歧 **%d** 题"
          % (len(tr), ov, "留出 ✅" if held_out else "⛔ 有重叠", sig,
             " · ".join("%s n=%d %d:%d p=%.3g" % r for r in res), art_diff))
    return ("SATISFIED" if ok else "NOT_REPLICATED"), ev


def census(name: str, cond: str, status: str, evidence: str) -> dict:
    return {"id": name, "condition": cond, "status": status, "evidence": evidence}


# ⚠ 台账里多数 id 格子写成 `C-M8（D13 …）` ⇒ 必须按**前缀**匹配，⛔ 不能要求整格相等
#   （2026-10-18 实测：整格相等版只认出 6/27 行，自证 `分母 == 覆盖 + 缺口` 当场变 False）
ID_CELL = re.compile(r"^(C-M\d+|C-R\d+|C\d)(?![0-9])")


def ledger_cm() -> list:
    """§3 收线台账里**每一条带 C-M id 的行** ⇒ [{"id", "condition"}]。

    ⚠ 为什么要它（2026-10-18 实测）：§3 有 **23** 条 C-M 行，各写一条「复活 = …」，
      而本普查只对其中 **11** 条调用 census() ⇒ 末尾那行「（共 11 条）」会被读成
      「台账一共 11 条」。⛔ 那是**分母被静默缩小**：11 是**覆盖数**，23 才是**分母**
      （准则 29：判据粒度不得粗于事实粒度 —— 更不得把真分母换成本普查自己的行数）。
    """
    lines = A5.read_text(encoding="utf-8").splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.startswith("## 3. 收线台账"))
        end = next(i for i, l in enumerate(lines[start:], start) if l.startswith("## 4."))
    except StopIteration:
        return []                     # ⚠ 边界找不到 ⇒ 返回空，让 selftest ⑤ 变红（⛔ 不抛栈当「没跑」）

    out = []
    for l in lines[start:end]:
        s = l.strip()
        if not s.startswith("|") or re.match(r"^\|\s*-{2,}", s) or "收线判据" in s:
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        for c in cells[:2]:          # ⚠ id 可能落在第 1 列，也可能落在第 2 列（C-M6 起在第 2 列）
            m = ID_CELL.match(c)
            if m:
                out.append({"id": m.group(1), "condition": cells[-1] if cells else ""})
                break
    return out


def run() -> list[dict]:
    scan = name_scan()
    hits = scan["hits"]
    e20, e20s = entry_check(hits, ["duplicate", "repetition", "repeat"])
    e12, e12s = entry_check(hits, ["rlhf", "dpo", "preference"])
    e15, e15s = entry_check(hits, ["context", "retrieval", "rag"])
    e16, e16s = entry_check(hits, ["multimodal", "image", "audio"])
    e17, e17s = entry_check(hits, ["safety", "guardrail", "refusal"])
    e18, e18s = entry_check(hits, ["serve", "vllm", "sglang", "llamacpp", "throughput"])
    e13, e13s = entry_check(hits, ["cluster", "nvlink", "topolog", "tensor", "parallel"])

    src, gn = greedy_no_seed()
    q14_status, q14_ev = quant_replication()
    ctx_status, ctx_ev = classify_context(_presets(), _cli_flags("scripts/mc4_qlora_train.py"))
    by_file = arms_by_file(["full_eval_20261009.json", "full_eval_rest_20261009.json"])
    # C-M19：**单件内**必须同时出现「无 adapter(B)」与「有 adapter(M/R)」
    ok19_single = {f: _adapter_contrast(a) for f, a in by_file.items()}
    ok19_any = any(ok19_single.values())
    ok19_union_only = (not ok19_any) and _adapter_contrast(
        set().union(*by_file.values()) if by_file else set())
    # C-M13：**单件内**必须出现 ≥2 种精度
    precs_single = {f: {a.split("_")[-1] for a in a_set if "_" in a} for f, a_set in by_file.items()}
    ok13_any = any(len(p) >= 2 for p in precs_single.values())
    ok13_union_only = (not ok13_any) and len(
        set().union(*precs_single.values()) if precs_single else set()) >= 2
    reads = sweep_readings()
    # ── 12 条此前未覆盖的 C-M 行（2026-10-19）──────────────────────────────────
    idx = scan_index()
    cm4, cm4e = _gate_words(idx, {"grad_norm"})
    cm4t = trainer_hits(["grad_norm", "clip_grad"])
    cm5f, cm5fe = _gate_flags(idx, {"early-stop", "early_stop", "patience", "stop-when", "stop_when"})
    cm5t = trainer_hits(["early_stop", "patience", "stop_when", "min_delta"])
    cm5 = cm5f or bool(cm5t)
    sizes = capacity_sizes()
    seeds = four_arm_seeds()
    cm3_dir, cm3_dir_ev = l2_bound_direction()
    cm3_status, cm3_ev = classify_cm3(cm3_dir, nondim_capacity_predictions(), sizes)
    cm3_ev = "%s；%s" % (cm3_dir_ev, cm3_ev)
    cm8_status, cm8_ev = classify_cm8(seeds)
    cm22_status, cm22_ev = classify_cm22(sizes)
    cm23_status, cm23_ev = classify_cm23(scale_readings(), gn)

    return [
        census("C-M20", "固定步数下可变重复率/多重集的入口",
               "SATISFIED" if e20 else "NO_ENTRY",
               "扫 %d 个 .py；%s" % (scan["scanned"], e20s)),
        census("C-M21", "同 C-M20（replay 剂量）", "SATISFIED" if e20 else "NO_ENTRY",
               "同 C-M20：%s" % e20s),
        census("C-M12", "偏好 MDP / RLHF 装置", "SATISFIED" if e12 else "NO_ENTRY", e12s),
        census("C-M9", "解码装置 **且** 有读数", "ENTRY_NO_READING" if reads == 0 else "SATISFIED",
               "入口 `docs/marathon/_decode_sweep.py` 在；`_decode_sweep/*.json` = **%d** 件 ⇒ %s"
               % (reads, "只有入口、零读数" if reads == 0 else "有读数")),
        census("C-M15", "可变 context window 或检索入口", ctx_status,
               "① 长度入口（AST 读 `CONFIGS` + 旗标名）：%s · ② 检索入口（词表 context/retrieval/rag）：%s"
               % (ctx_ev, e15s)),
        census("C-M14", "泛化语料 + **跨 ≥2 独立语料（或 ≥2 独立量化件）复现**", q14_status,
               "%s；⚠ 原串「≥2 seed」永假的依据仍真：`%s` 中 `do_sample=False` **%d** 次 ⇒ greedy ⇒ 无 seed 轴"
               % (q14_ev, src, gn)),
        census("C-M16", "多模态语料塔/入口", "SATISFIED" if e16 else "NO_ENTRY", e16s),
        census("C-M17", "安全评测集或偏好-安全装置", "SATISFIED" if e17 else "NO_ENTRY", e17s),
        census("C-M18", "serving 装置（吞吐/延迟可自变量）", "SATISFIED" if e18 else "NO_ENTRY", e18s),
        census("C-M19", "adapter 作**对比自变量**进一次运行",
               "SATISFIED" if ok19_any else
               ("ONLY_UNION" if ok19_union_only else "NO_ENTRY"),
               "**逐件**（台账要的是「一次运行」= **单件**，⛔ 不是两件的并集）："
               + " · ".join("%s = %d 臂%s" % (f, len(a), "（B↔M/R 对比 ✅）" if ok19_single[f] else "（⛔ 无 adapter 对比）")
                            for f, a in sorted(by_file.items()))
               + ("；⚠ 只有**并集**才凑得出对比 ⇒ ⛔ 不算" if ok19_union_only else "")),
        census("C-M13", "集群/**精度**可自变量装置",
               ("SATISFIED" if e13 else "SATISFIED（仅精度半）") if ok13_any else
               ("ONLY_UNION" if ok13_union_only else "NO_ENTRY"),
               "精度半（**单件内** ≥2 种精度，⛔ 不是并集）："
               + " · ".join("%s = %s" % (f, sorted(p)) for f, p in sorted(precs_single.items()))
               + "；拓扑半：%s" % e13s),
        # ── 12 条 2026-10-19 新覆盖（判据全从盘上重算，⛔ 不抄台账文字）────────────────
        census("C-M2", "出现带 `--lr-schedule` 入口的训练器", *classify_cm2(idx)),
        census("C-M3", "L2 的界出现方向/上界，**或**非尺寸维的新容量预测", cm3_status, cm3_ev),
        census("C-M4", "训练器落盘 `grad_norm_history`（⚠ `loss` 不可代）",
               "SATISFIED" if (cm4 or cm4t) else "NO_ENTRY",
               "%s；两个训练器内 grad_norm/clip_grad = %s；⚠ 条件逐字禁止用 `loss` 代，"
               "而 `loss` 词在 %d 个 .py 里 ⇒ ⛔ 不能拿它凑"
               % (cm4e, cm4t or "0", len(idx["words"].get("loss", [])))),
        census("C-M5", "训练器出现**状态依赖**的停止入口（⛔ 非 `--max-steps`）",
               "SATISFIED" if cm5 else "NO_ENTRY",
               "%s；两个训练器内的早期停止词 = %s；⚠ 全域 `patience` 的那 1 个命中的文件 = %s"
               "（A 股分钟模型，⛔ 不是 LLM 训练器）"
               % (cm5fe, cm5t or "0", idx["words"].get("patience", [])[:2])),
        census("C-M6", "`--optimizer` 或连续档 `--config` 或 `--restart`", *classify_cm6(idx)),
        census("C-M7", "换成校准/OOD 失败模型（ECE / OOD）后重判", *classify_cm7(idx)),
        census("C-M8", "`seed 数 > 4`（⇒ 地板 `1/2^n < α`）或地板 < α 的检验",
               cm8_status, cm8_ev),
        census("C-M10", "出现多阶段切换点 `t*` 的入口（需改损失/目标）", *classify_cm10(idx)),
        census("C-M11", "出现**在线反馈 + 选择器**（闭环课程控制器 / 元 bandit）", *classify_cm11(idx)),
        census("C-M22", "≥3 个容量点、**同语料同超参**的读数", cm22_status, cm22_ev),
        census("C-M23", "多 seed 合并 vs 运行期 Δ 配对读数，或 `_scale_sweep` α 剂量曲线",
               cm23_status, cm23_ev),
        census("C-M24", "目标/规格作为自变量的入口（`--objective`）", *classify_cm24(idx)),
    ]


def selftest() -> int:
    """喂靶：这个普查**会**报 NO_ENTRY 吗？（否则它恒真 ⇒ 只是把文档抄一遍）"""
    bad = 0
    # ① 假名字 ⇒ 必须零命中（证明 name_scan 能返回空）
    s = name_scan(["__no_such_token_zzz__"])
    ok = s["hits"] == {}
    bad += 0 if ok else 1
    print("  [SELFTEST] 假 token 零命中              %s" % ("PASS" if ok else "FAIL"))
    # ② 词级切分：复合名必须被切开；子串假阳性必须**不被**当命中
    w = _words("_probe_mairui_unused_endpoints.py")
    ok2a = {"probe", "mairui", "unused", "endpoints", "py"} <= w and "dpo" not in w
    s2 = name_scan(["probe", "dpo"])
    ok2b = bool(s2["hits"].get("probe"))
    ok2 = ok2a and ok2b
    bad += 0 if ok2 else 1
    print("  [SELFTEST] 词级切分 + 已知词命中          %s" % ("PASS" if ok2 else "FAIL"))
    # ②b 子串假阳性**必须被记下来**（⛔ 不是静默丢）
    ok2c = "dpo" in s2["substring_false_positives"]
    bad += 0 if ok2c else 1
    print("  [SELFTEST] 子串假阳性被记录（dpo）        %s" % ("PASS" if ok2c else "FAIL"))
    # ③ 反退化：普查**必须产出 ≥2 种状态**，否则它是个常数（= 什么也没判）
    st = {r["status"] for r in run()}
    ok3 = len(st) >= 2
    bad += 0 if ok3 else 1
    print("  [SELFTEST] 状态非退化（%d 种：%s）      %s"
          % (len(st), sorted(st), "PASS" if ok3 else "FAIL"))
    # ④ 反空话：每行 evidence 必须非空
    ok4 = all(r["evidence"].strip() for r in run())
    bad += 0 if ok4 else 1
    print("  [SELFTEST] 每行都带证据串               %s" % ("PASS" if ok4 else "FAIL"))
    # ⑤ 分母双向夹逼：① 本普查点到的 id **必须**都在台账 §3 里；
    #    ② 拿一个**已知坏的 id**（C-M999）混进去，同一判据**必须变红** —— 否则「覆盖 ⊆ 分母」
    #    在「分母 = 覆盖」的退化情形下恒真（准则 05/06：单向断言对放松方向失明）。
    led = {r["id"] for r in ledger_cm() if r["id"].startswith("C-M")}
    cov = {r["id"] for r in run()}
    ok5a = bool(led) and cov <= led
    ok5b = not ((cov | {"C-M999"}) <= led)
    ok5 = ok5a and ok5b
    bad += 0 if ok5 else 1
    print("  [SELFTEST] 覆盖 ⊆ 台账分母 %d/%d（假 id 会红：%s）  %s"
          % (len(cov), len(led), ok5b, "PASS" if ok5 else "FAIL"))
    # ⑥ **单件 ≠ 并集**（2026-10-18 新增）：三向喂靶
    #    ① **已知坏**：`B_bf16` + `B_nf4` —— 2 臂、但**两个都没有 adapter**
    #       ⇒ 旧判据 `len(arms)>=2` 会绿；新判据**必须红**（这正是原来的假阳性的形状）
    #    ② **已知坏**：一件只有 B、另一件只有 R ⇒ **并集**有对比、**单件**都没有
    #       ⇒ 单件判据必须红（⛔ 不许拿两件的并集冒充「一次运行」）
    #    ③ **已知该绿**：单件内 `B_bf16` + `R_bf16` ⇒ 必须绿
    #       （⚠ 只喂坏的一半 ⇒ 自检全绿却杀光真样本）
    ok6a = not _adapter_contrast({"B_bf16", "B_nf4"})
    ok6b = (not any(_adapter_contrast(s) for s in ({"B_bf16"}, {"R_bf16"}))) and \
           _adapter_contrast({"B_bf16"} | {"R_bf16"})
    ok6c = _adapter_contrast({"B_bf16", "R_bf16"})
    ok6 = ok6a and ok6b and ok6c
    bad += 0 if ok6 else 1
    print("  [SELFTEST] 单件≠并集（坏样本红 / 好样本绿 ①②③=%s%s%s）  %s"
          % (ok6a, ok6b, ok6c, "PASS" if ok6 else "FAIL"))
    # ⑦ **COLINEAR 类四向喂靶**（⭐ 2026-10-19 用户裁定 `C-M15` 改判此类；准则 05/06/10）
    #    ① 盘上真值 ⇒ **必须** `COLINEAR`（⭐ 这一条同时是**裁定依据**的活断言：谁给训练器加了
    #       `--seq`、或把 `seq` 变成两档之间唯一差异 ⇒ 它当场变红，逼人重读裁定依据）
    #    ② `seq` 与别的字段同变 —— 但**其余全相同** ⇒ 仍须 `COLINEAR`（别被「只差一个」骗过）
    #    ③ `seq` 是唯一差异字段 ⇒ 必须翻成 `SATISFIED`（证「同变」这半承重）
    #    ④ 抽掉 `seq` ⇒ 必须翻成 `NO_ENTRY`（证它不是兜底类）
    #    ⑤ 加上 `--seq` 旗标 ⇒ 必须翻成 `SATISFIED`（证「无旗标」这半承重）
    #    ⑥ 反吞并：真实普查里**仍有**别的行是 `NO_ENTRY`（否则新类把一切吃了，计数看起来仍正常）
    pr, fl = _presets(), _cli_flags("scripts/mc4_qlora_train.py")
    s1, _ = classify_context(pr, fl)
    s2, _ = classify_context({"a": {"seq": 512, "lr": 1e-4}, "b": {"seq": 1024, "lr": 1e-3}}, set())
    s3, _ = classify_context({"a": {"seq": 512, "lr": 1e-4}, "b": {"seq": 1024, "lr": 1e-4}}, set())
    s4, _ = classify_context({"a": {"lr": 1e-4}, "b": {"lr": 1e-3}}, set())
    s5, _ = classify_context(pr, fl | {"seq"})
    still_no = sum(1 for r in run() if r["status"] == "NO_ENTRY")
    ok7 = (s1 == "COLINEAR" and s2 == "COLINEAR" and s3 == "SATISFIED"
           and s4 == "NO_ENTRY" and s5 == "SATISFIED" and still_no >= 1)
    bad += 0 if ok7 else 1
    print("  [SELFTEST] COLINEAR 四向（盘上=%s 同变=%s 单变=%s 无seq=%s 有旗标=%s 余NO_ENTRY=%d）  %s"
          % (s1, s2, s3, s4, s5, still_no, "PASS" if ok7 else "FAIL"))
    # ⑧ **12 条新判据的喂靶**（准则 05/06/10：每一条都要能被一个**具体输入**翻掉；
    #    并且**两个方向都喂** —— 只喂坏的一半 ⇒ 自检全绿却杀光真样本）
    idx8 = scan_index()
    #   a) 旗标必须**精确名**：`--lr` ⛔ 不得冒充 `--lr-schedule`
    a_bad, _ = _gate_flags({"flags": {"lr": ["x.py"], "lr-schedule-x": ["y.py"]}}, {"lr-schedule"})
    a_good, _ = _gate_flags({"flags": {"lr-schedule": ["x.py"]}}, {"lr-schedule"})
    #   b) `--config` 离散档 ⛔ 不算「连续档」；`--optimizer` 才算
    b_bad, _ = classify_cm6({"flags": {"config": ["x.py"]}})
    b_good, _ = classify_cm6({"flags": {"optimizer": ["x.py"]}})
    #   c) seed：2 个 ⇒ NO_ENTRY · 5 个 ⇒ 条件字面已达
    c_bad, _ = classify_cm8(["a", "b"])
    c_good, _ = classify_cm8(["a", "b", "c", "d", "e"])
    #   d) 容量点：2 个 ⇒ NO_ENTRY · 3 个 ⇒ SATISFIED
    d_bad, _ = classify_cm22({"3": ["x"], "7": ["y"]})
    d_good, _ = classify_cm22({"3": ["x"], "7": ["y"], "14": ["z"]})
    #   e) α 剂量曲线：0 件 ⇒ NO_ENTRY · 2 件 ⇒ SATISFIED
    e_bad, _ = classify_cm23(0, 2)
    e_good, _ = classify_cm23(2, 0)
    #   f) C-M3：两腿各自都要能单独点亮（⛔ 不是一条腿的两倍）
    f1, _ = classify_cm3(True, [], {})
    f2, _ = classify_cm3(False, ["pred.py"], {})
    f3, _ = classify_cm3(False, [], {"3": ["x"], "7": ["y"], "14": ["z"]})
    #   g) 自排除：普查器的词表 ⛔ 不得把自己算成生产者（准则 31）
    me = str(pathlib.Path(__file__).resolve().relative_to(REPO))
    g_ok = not any(me in v for v in idx8["words"].values())
    #   i) ⭐ 2026-10-19 当场抓到的两个**假阳性**（第一版把它们判成 SATISFIED）：
    #      · C-M2：训练器里**有 warmup 调度** ≠ 有 `--lr-schedule` 入口 ⇒ 必须 NO_ENTRY
    #      · C-M7：提示词里**提到 OOD** ≠ 有校准/OOD 装置 ⇒ 必须 NO_ENTRY
    #      ⚠ 这一对是**组合层**的喂靶；上面 a–f 只喂了纯函数，⛔ 抓不到 `run()` 里的组合逻辑
    i_bad2, _ = classify_cm2({"flags": {"lr": ["x.py"]}})
    i_good2, _ = classify_cm2({"flags": {"lr-schedule": ["x.py"]}})
    i_bad7, _ = classify_cm7({"flags": {}, "words": {"ood": ["prompt.py"]}})
    i_good7, _ = classify_cm7({"flags": {"ece": ["x.py"]}, "words": {}})
    i_ok = (i_bad2 == "NO_ENTRY" and i_good2 == "SATISFIED"
            and i_bad7 == "NO_ENTRY" and i_good7 == "SATISFIED")
    #   h) 覆盖 = 分母：23/23（⛔ 不许再出现「覆盖数冒充分母」）
    led8 = {r["id"] for r in ledger_cm() if r["id"].startswith("C-M")}
    cov8 = {r["id"] for r in run()}
    h_ok = cov8 == led8
    # ⚠ 双向：一个**假 id** 混进来必须让同一比较变红 —— 否则 `==` 可能是恒真（准则 05）
    h_bad = (cov8 | {"C-M999"}) == led8
    h_ok = h_ok and not h_bad
    ok8 = (not a_bad and a_good and b_bad == "NO_ENTRY" and b_good == "SATISFIED"
           and c_bad == "NO_ENTRY" and c_good.startswith("SATISFIED")
           and d_bad == "NO_ENTRY" and d_good == "SATISFIED"
           and e_bad == "NO_ENTRY" and e_good == "SATISFIED"
           and f1 == "SATISFIED" and f2 == "SATISFIED" and f3 == "NO_ENTRY"
           and g_ok and h_ok and i_ok)
    bad += 0 if ok8 else 1
    print("  [SELFTEST] 12 条新判据两向（精确名=%s/%s cm6=%s/%s seed=%s/%s cap=%s/%s α=%s/%s "
          "cm3=%s%s%s warmup≠入口=%s OOD提及≠装置=%s 自排除=%s 覆盖=%d/%d）  %s"
          % (not a_bad, a_good, b_bad, b_good, c_bad == "NO_ENTRY", c_good.startswith("SATISFIED"),
             d_bad, d_good, e_bad, e_good, f1, f2, f3,
             i_bad2 == "NO_ENTRY" and i_good2 == "SATISFIED",
             i_bad7 == "NO_ENTRY" and i_good7 == "SATISFIED",
             g_ok, len(cov8), len(led8), "PASS" if ok8 else "FAIL"))
    print("  SELFTEST %s" % ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


def main() -> int:
    print("== A5 §2 收线台账 · 复活条件可达性普查 ==")
    rc = selftest()
    print()
    rows = run()
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        print("  %-7s %-14s %s\n           ↳ %s" % (r["id"], r["status"], r["condition"], r["evidence"]))
    print("\n  分类计数：%s（共 %d 条 = **本普查覆盖数**；⛔ 不是台账分母）" % (counts, len(rows)))

    # ---- 分母：§3 台账里**全部**带 C-M id 的行（⛔ 不是上面那个 len(rows)）----
    led = ledger_cm()
    cm_all = [r["id"] for r in led if r["id"].startswith("C-M")]
    cov = {r["id"] for r in rows}
    miss = sorted({i for i in cm_all if i not in cov}, key=lambda s: int(s[3:]))
    print("\n  分母（A5 §3 带 C-M id 的台账行）= **%d** · 本普查覆盖 = **%d** · 未覆盖 = **%d**"
          % (len(cm_all), len(cov), len(miss)))
    print("  ⚠ 本普查的行数 **≠** 台账条数 ⇒ 上面那 %d 类的可达性结论**只对这 %d 条成立**。"
          % (len(counts), len(rows)))
    print("  ⚠ **「未覆盖」只表示【本普查】没核它** —— ⛔ 不等于「从没人核过」。"
          "人工逐条核过的另有 `docs/goal1-negverdict-audit-20261016.md §4.75 / §4.83`"
          "（⛔ 这里不写那个数：写了就会随下一次核对过期）。")
    if miss:
        print("  未覆盖的 C-M（各自仍有复活条件，本普查 ⛔ 未核其可达性）：")
        seen = set()
        for r in led:
            if r["id"] in miss and r["id"] not in seen:
                seen.add(r["id"])
                print("    %-6s %s" % (r["id"], r["condition"][:150]))
    print("\n⭐ 三条不同性质的问题：")
    print("   ① C-M14：条件已于 2026-10-19 由用户裁定改写为「跨 ≥2 独立语料（或 ≥2 独立量化件）复现」。")
    print("      ⚠ 原串「≥2 seed」在 greedy 装置上**永假**（`do_sample=False` ⇒ 无 seed 轴）—— 该事实仍真，只是不再被条件引用。")
    print("      ⇒ 新串从盘上重算的结果见上表（⛔ 不在此处写死状态串）。")
    print("   ② C-M19 / C-M13 / C-M14 的条件**已被存量产物满足**；前两条的台账理由曾被产物反证：")
    print("      · `C-M19`（`§3` 台账行，按 id 找）：原写「装置存在但它是产出的记录面、⛔ **不是可自变量**」")
    print("        —— 而 `full_eval_20261009.json` **单件内**就有 `B_nf4` vs `R_nf4`（无/有 adapter）⇒ **它已经是自变量**。")
    print("        ⭐ 2026-10-19 用户裁定：**升 (A) · 解除收线**；该台账行已同步订正。")
    print("      · `C-M13`（`§3` 台账行，按 id 找）：原写「隐喻/弱结构 ⇒ 只能作外生协变量/资源约束」")
    print("        —— 而 `full_eval_rest_20261009.json` **单件内**就有 bf16/nf4 两档 ⇒ **精度已是自变量**（⚠ 档仍 (B)，未裁）。")
    print("      · `C-M14`：旧串「≥2 seed」结构上永假；⭐ 2026-10-19 用户裁定改写后按新串复算 = 上表 `SATISFIED`。")
    print("      ⚠ 2026-10-18 订正：本行原先写「台账仍写「无生产者 / 未声明」」—— **那句话对这两条都是假的**，")
    print("        台账从未说「无生产者」（它说的是「不是可自变量」/「只能作外生协变量」）。")
    print("        ⇒ 同 §4.76 的形状：**一条 FAIL/结论把自己的理由说成了别人的**。")
    print("   ③ C-M9 是**真·未跑**（入口有、读数 0）—— 这一条才是「等 GPU」，⛔ 不是缺装置。")
    print("⚠ 本普查⛔不判任何档位升降；档位改动须用户裁（见 A5 §2.5.1l ⑤）。")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
