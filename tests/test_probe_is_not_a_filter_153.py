# -*- coding: utf-8 -*-
"""账本 `A153` 的回归锁：**probe 不得当筛子**（2026-11-01 落）。

## 账本原文（`A153` 状态格 [01]，逐字）

> ⭐ **probe 不能当筛子：probe 与 full 两套 LoRA 配置 8 个字段里 6 个不同**
> —— 「probe 没过 ⇒ full 也别跑」是拿另一把尺的读数否掉本尺的候选。
> **补救**：probe 降级为连通性检查；开工单模板里删除 probe 筛子。

## 本文件锁三件事（每件事都能答「什么输入下它为假」）

1. **前提仍成立**（准则 06）：`CONFIGS["probe"]` 与 `CONFIGS["full"]` 至少 **2 个键不同**。
   ⚠ 若两套配置被改成一样，那条「另一把尺」的论证就**失去前提** ⇒ 本锁要红，
     让下一个人重新审，而⛔ 不是继续引用一句已经过期的理由。
2. **选择器不读 probe 读数**：`mc4_qlora_train.main()` 里决定 `probe|full` 的那段，
   AST 上只能读 `a.config` 与 `cdir`（语料目录名）—— ⛔ 不许出现任何 probe 评测产物。
3. **全仓没有「probe 没过 ⇒ 不跑 full」的机械装置**：对 `scripts/**/*.py` 与
   `logs/tmp/_mc4/**` 做 AST 扫描，命中数必须 **0**；并**断言扫描面下界**（准则 29：
   数出来的闸必须断言 floor —— ⛔ 否则「一个文件都没扫到」也会绿）。

## 怎么证明它会红（准则 10）

    python -X utf8 -m pytest tests/test_probe_is_not_a_filter_153.py -q     # 绿
    # 文件内 `_SELFTEST_BAD` 三条坏样本在本轮每次运行都会被喂进同一个检测器，
    # 并断言它【必须命中】—— 检测器退化成「恒不命中」时，那三条断言先红。

⚠ 未接进 `.githooks/pre-commit` 的 12 道守卫名单：那是**机制改动**，`MECH_FROZEN`
  未解冻 ⇒ 本锁目前只走「显式跑」这一条通路（该限制已写进 `docs/open-items-execution-20261101.md`）。
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# ⚠ 只用于**喂靶**（证明本锁会红）：默认 = 真训练器。
#   用法见文件头「怎么证明它会红」；⛔ 日常/CI 路径不受影响。
TRAINER = Path(os.environ.get("TRAINER_PATH", str(ROOT / "scripts" / "mc4_qlora_train.py")))
if not TRAINER.is_absolute():
    TRAINER = (ROOT / TRAINER).resolve()

# probe **评测产物**的名字（⛔ 不含泛义的 "probe"，那会把上游存活探针一起扫进来）
PROBE_ARTIFACTS = re.compile(
    r"(mc4_probe_eval|_ruler_runs|probe_eval|PROBE_OK|probe_ok|probe_score|probe_result)",
    re.I)
# 「不跑 full」这一侧的判据词
# ⚠ 用**子串**而非 `\bfull\b`：实测 `skip_full = True` / `skip_full()` 这种写法
#   在 `_` 边界上匹配不到 `\bfull\b`（`_` 是词字符）⇒ 一个真实的筛子会被漏掉
#   （2026-11-01 本文件自证的第一版就是这么漏的，被 `_SELFTEST_BAD[2]` 当场抓住）。
SKIP_FULL = re.compile(r"full|skip|abort", re.I)
# 「读 probe 产物」的调用名 —— ⛔ 纯路径拼接（`REPO / "…_ruler_runs" / x.json`）不算读，
#   它只是**造输出路径**；实测这一条把 4 个「产物已在盘就跳过重算」的幂等脚本误报成筛子。
READ_CALLS = {"load", "loads", "open", "read_text", "read", "readlines", "readline"}


def _const_strings(node) -> list[str]:
    return [n.value for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _is_probe_read(node) -> bool:
    """这个表达式是不是**在读** probe 产物（⛔ 不是仅仅拼出它的路径）。"""
    if not any(PROBE_ARTIFACTS.search(s) for s in _const_strings(node)):
        return False
    for c in ast.walk(node):
        if not isinstance(c, ast.Call):
            continue
        fn = c.func
        name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
        if name in READ_CALLS:
            return True
    return False


def probe_gated_full_decisions(src: str) -> list[str]:
    """返回「probe 读数决定跑不跑 full」的形状（空列表 = 没有）。

    判据（**定义出来的一类**，⛔ 不止我见过的那一次）：
      ① 一个名字被赋值自**含 probe 产物字符串常量**的表达式；
      ② 某个 `if` 的测试条件**读到那个名字**，且它的分支体里出现 `full`/`skip`/`abort`。
    """
    tree = ast.parse(src)
    tainted: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            if _is_probe_read(n.value):
                tgts = n.targets if isinstance(n, ast.Assign) else [n.target]
                for t in tgts:
                    if isinstance(t, ast.Name):
                        tainted.add(t.id)
        # `with open("<probe 产物>") as f:` ⇒ with 体里读 f 的那些赋值也算被污染
        if isinstance(n, ast.With):
            for it in n.items:
                if it.context_expr is not None and _is_probe_read(it.context_expr):
                    for sub in ast.walk(n):
                        if isinstance(sub, (ast.Assign, ast.AnnAssign)):
                            for t in (sub.targets if isinstance(sub, ast.Assign) else [sub.target]):
                                if isinstance(t, ast.Name):
                                    tainted.add(t.id)
    hits: list[str] = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.If):
            continue
        names = {x.id for x in ast.walk(n.test) if isinstance(x, ast.Name)}
        if not (names & tainted):
            continue
        body = "\n".join(ast.get_source_segment(src, b) or "" for b in n.body)
        if SKIP_FULL.search(body):
            hits.append("L%d: if 条件读 {%s} → 分支体含 full/skip" %
                        (n.lineno, ",".join(sorted(names & tainted))))
    return hits


def _scan_surface() -> tuple[int, list[str]]:
    files = sorted(p for p in (ROOT / "scripts").rglob("*.py")
                   if p.name != "__init__.py" and not p.name.startswith("futures_cup"))
    mc4 = ROOT / "logs" / "tmp" / "_mc4"
    if mc4.is_dir():
        files += sorted(p for p in mc4.rglob("*") if p.suffix in (".py", ".sh"))
    hits: list[str] = []
    for p in files:
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # ⚡ 先做**廉价的子串跳过**再 AST 解析：2823 个文件里绝大多数与 probe 无关
        #   （实测：不跳 7.1s → 跳后 <1s）。
        # ⚠⚠ 跳过的判据**必须是 PROBE_ARTIFACTS 的超集**：第一版只查 `probe`，
        #   而 `_ruler_runs` 这个分支**不含** `probe` 字样 ⇒ 会漏掉一批文件
        #   （2026-11-01 我自己复核时抓到的：那正是「半个修复比没有修复更误导」，
        #    一个只覆盖一半模式的预筛会把假阴性伪装成绿）。
        _low = src.lower()
        if "probe" not in _low and "ruler_runs" not in _low:
            continue
        if p.suffix == ".sh":
            # shell 不做 AST：只认「同一行同时出现 probe 产物 与 跳过 full」
            for i, ln in enumerate(src.splitlines(), 1):
                if PROBE_ARTIFACTS.search(ln) and re.search(r"\bfull\b", ln, re.I):
                    hits.append("%s:%d %s" % (p.relative_to(ROOT), i, ln.strip()[:110]))
            continue
        try:
            hs = probe_gated_full_decisions(src)
        except SyntaxError:
            continue
        hits += ["%s %s" % (p.relative_to(ROOT), h) for h in hs]
    return len(files), hits


# ══ 自证：三条【已知坏】样本必须命中，两条【已知好】样本必须不命中 ══════════
_SELFTEST_BAD = {
    "直接读 JSON 后跳过": '''
import json
probe = json.load(open("logs/tmp/_mc4/_ruler_runs/probe_L0.json"))
if probe["score"] < 0.5:
    print("probe failed; skip full")
    raise SystemExit(0)
''',
    "with-open 读产物": '''
import json
with open("logs/tmp/_mc4/_ruler_runs/x.json") as f:
    pr = json.load(f)
if pr["ok"] is False:
    print("do not run full")
''',
    "读 mc4_probe_eval 的结果": '''
import json
res = json.loads(open("out/mc4_probe_eval.json").read())
if res.get("acc", 0) < 0.3:
    skip_full = True
''',
}
_SELFTEST_GOOD = {
    "只看语料目录名（本仓现行）": '''
def pick(cdir, a):
    which = a.config
    if which == "auto":
        which = "probe" if "probe" in cdir.name else "full"
    return which
''',
    "存了 probe 路径但不用它决策": '''
p = "logs/tmp/_mc4/_ruler_runs/x.json"
print("probe artifact at", p)
print("running full")
''',
}


def test_detector_hits_known_bad():
    for name, src in _SELFTEST_BAD.items():
        assert probe_gated_full_decisions(src), (
            f"⛔ 检测器对已知坏样本「{name}」没红 ⇒ 它是个恒不命中的空闸（准则 10）")

def test_detector_spares_known_good():
    for name, src in _SELFTEST_GOOD.items():
        assert not probe_gated_full_decisions(src), (
            f"⛔ 检测器对已知好样本「{name}」误报 ⇒ 它会把正常代码判成缺陷")


# ══ 1. 前提：两套配置确实不是同一把尺 ══════════════════════════════════════
def _configs_ast(tree) -> dict[str, dict]:
    for n in ast.walk(tree):
        if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "CONFIGS":
            out = {}
            for k, v in zip(n.value.keys, n.value.values):
                out[k.value] = {kw.arg: ast.literal_eval(kw.value) for kw in v.keywords}
            return out
    return {}


def test_probe_and_full_configs_are_different_rulers():
    assert TRAINER.is_file(), "⛔ 找不到 scripts/mc4_qlora_train.py（入口条件不成立）"
    cfgs = _configs_ast(ast.parse(TRAINER.read_text(encoding="utf-8")))
    assert set(cfgs) == {"probe", "full"}, (
        f"⛔ AST 里没找到 CONFIGS 的两套字面量（实得 {sorted(cfgs)}）—— 检测器要跟着改，⛔ 别跳过本用例")
    p, f = cfgs["probe"], cfgs["full"]
    diff = sorted(k for k in p if p[k] != f.get(k))
    assert len(diff) >= 2, (
        f"⛔ probe 与 full 只差 {len(diff)} 个键 {diff} ⇒ 「另一把尺」的前提不成立，"
        "本锁代表的理由已过期，须重新裁（⛔ 不要为了让测试变绿而改它）")


# ══ 2. 选择器只读 CLI + 语料目录名 ═══════════════════════════════════════════
def test_config_selector_reads_only_cli_and_corpus_name():
    tree = ast.parse(TRAINER.read_text(encoding="utf-8"))
    main_fn = next((n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    assert main_fn is not None, "⛔ 找不到 main()"
    src = ast.get_source_segment(TRAINER.read_text(encoding="utf-8"), main_fn)
    # 选中 which 的那两行必须在
    assert 'which = a.config' in src and 'if "probe" in cdir.name else "full"' in src, (
        "⛔ 配置选择器的形状变了 —— 先人工读一遍它现在读什么（⛔ 别直接放宽本断言）")
    # 且 main() 里没有任何 probe 评测产物
    bad = [s for s in _const_strings(main_fn) if PROBE_ARTIFACTS.search(s)]
    assert bad == [], f"⛔ main() 里出现 probe 评测产物字符串 {bad} ⇒ 它可能又被当筛子用"


# ══ 3. 全仓零装置 + 扫描面下界 ═══════════════════════════════════════════════
def test_no_probe_gate_exists_anywhere_in_surface():
    n, hits = _scan_surface()
    assert n >= 100, f"⛔ 只扫到 {n} 个文件 ⇒ 扫描面塌陷，这个「零命中」不算数（准则 29 的 floor）"
    assert hits == [], "⛔ 发现「probe 读数 ⇒ 跑不跑 full」的装置：\n  " + "\n  ".join(hits[:10])
