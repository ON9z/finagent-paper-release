# -*- coding: utf-8 -*-
"""论文支线 · 面 #2「蒸馏」的重跑入口（补 A5 §2.5.2b 那句「0 命中」缺的可执行件）。

## 它判什么（一句话，可证伪）
    本仓**没有任何训练器**在损失里使用**教师软标签 / KL / logit 蒸馏项**；
    每个训练器的损失都是 `ModelForCausalLM(..., labels=<硬标签>).loss`。

## 判据（先写死，再读数）
- `FALSIFIER` 词表（KD 专有机制名）在**训练器域**里任意命中 **> 0** ⇒ 断言**红**（rc=1）。
- 每个选中文件必须至少命中了 `CE_EVIDENCE` 之一；否则**该文件判不了** ⇒ 整轮 `INDETERMINATE`（rc=2）。
  ⚠ 这一条防的是「文件没读到 / 读的是空文件」被印成「没有蒸馏」——
  「没跑」不等于「通过」（准则 10 的入口条件）。
- 读失败 / 文件消失 ⇒ `INDETERMINATE`（rc=2），⛔ 不吞成绿。

## 训练器域怎么选（运行时打印，可复核）
- **主判域** = `scripts/mc4_*.py` ∪ `logs/tmp/_mc4/**/*.py`（去 `__pycache__`）里**真的调用了** `.backward()` 的文件。
  ⚠ 2026-11-04 修（LIFECYCLE-MATRIX §3-②）：旧判据是**裸子串**，于是**在 doc 里引用训练器代码**的记账脚本
  也被算成训练器（`_s288_manifest_face15_20261104.py:31`）——它没有 CE 记号 ⇒ 把 PRIMARY 拖成 INDETERMINATE。
  现判据 = **AST 里存在 `ast.Call` 且 `func` 是 `.backward` 属性**；**解析失败则退回裸子串**（保守，⛔ 不静默排除）。
  双向实测见 `logs/tmp/_mc4/_s339_distill_domain_diff_20261104.py`：去掉 2、新增 0。
  判据 = 「进了反传图」就是训练路径；⚠ 不用 `model(` 当判据 —— 实测它会把
  `_logitskeep_check.py` 漏掉（该件用 `orig_fwd(...)` + `ForCausalLMLoss(logits=…)` 算损失，不直呼 `model(`）。
- **副判域** = 同一目录里**全部** `.py`（含 eval/工具，1559 份）：那里出现 KD 专有词同样要报（只作弱证据）。
⚠ 这**比 A5 的「两训练器」宽**：A5 只扫 `mc4_qlora_train.py` + `_train7b_student.py`。

## 自证（准则 10：拿已知会失败的样本喂一遍）
`--selftest` 跑四个夹具，全部符合预期才 `SELFTEST: PASS`：
  ① 合成坏样本（含 `kl_div`）        ⇒ 必须 RED
  ② 合成好样本（只有 `labels=`）      ⇒ 必须 GREEN
  ③ 不存在的路径                      ⇒ 必须 INDETERMINATE（⛔ 不是 GREEN）
  ④ **真实训练器副本 + 追加一行 KD 损失** ⇒ 必须 RED（证明读路径在真实文件形状上也灵）

## 边界（⛔ 本件不主张的事）
- 词表扫描证明的是「**没有以这些名字出现的机制**」，⛔ 不是数学上「不可能蒸馏」。
  所以本件的结论句写成「无 KD 专有对象」，与 A5 §2.5.2b 的口径一致
  （教师**产数据**是真的：`distill`/`teacher_reference` 在语料生成侧；⛔ 本件不否认教师存在）。
- ⛔ 不跑训练、⛔ 不改任何冻结件、⛔ 不写 `src/**`。

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/check_distill_mechanism_20261031.py
      python -X utf8 docs/llm-lifecycle-paper-20261029/check_distill_mechanism_20261031.py --selftest
"""
from __future__ import annotations

import argparse
import ast
import pathlib
import re
import shutil
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]

# KD 专有机制名 —— 任意命中即推翻「无蒸馏损失」。
FALSIFIER = re.compile(
    r"kl_div|kldiv|kl_loss|KLDivLoss|soft_target|soft[ _-]?label|"
    r"teacher_logits|teacher_output|teacher_model|distill_loss|distillation_loss",
    re.I,
)
# 记录用、不进判决：这些词单独出现不能说明机制（采样温度、诊断里读 logits 优化显存）。
AMBIGUOUS = re.compile(r"temperature|softmax|teacher|\blogits\b", re.I)
# 「损失确实是硬标签 CE」的记号；每个选中文件必须 >=1，否则该文件判不了。
CE_EVIDENCE = re.compile(r"labels\s*=|ForCausalLMLoss|CrossEntropyLoss", re.I)
# 教师产数据（数据级蒸馏）的记号：只记录，不参与判决。
DATA_DISTILL = re.compile(r"distill|teacher_reference|pilot", re.I)


def _has_backward_call(tree: "ast.AST") -> bool:
    """真·反传调用：`<expr>.backward(...)`。⛔ 字符串/注释里的同形串不算。"""
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "backward"):
            return True
    return False


def _is_trainer(src: str) -> bool:
    """训练器域判据（2026-11-04 由裸子串改成 AST）。

    ⚠ 解析失败 ⇒ **退回裸子串**（保守）：读不懂的文件 ⛔ 不许被静默判成「不是训练器」，
    否则「没跑」会被印成「通过」（准则 10 的入口条件）。
    """
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return ".backward()" in src
    return _has_backward_call(tree)


def discover():
    """→ (训练器域, 全部域文件, 读失败, AST 解析失败退回子串的文件).

    读失败必须浮现，⛔ 不许静默丢弃分母。
    """
    cands = list(REPO.glob("scripts/mc4_*.py"))
    cands += [p for p in (REPO / "logs/tmp/_mc4").glob("**/*.py") if "__pycache__" not in p.parts]
    trainers, errors, unparsed = [], [], []
    for p in cands:
        try:
            s = p.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as e:
            errors.append((str(p), repr(e)))
            continue
        try:
            ast.parse(s)
        except SyntaxError:
            unparsed.append(str(p))
        if _is_trainer(s):
            trainers.append(p)
    return sorted(trainers), sorted(cands), errors, sorted(unparsed)


def scan(files: list[pathlib.Path], require_ce: bool = True) -> dict:
    res = {
        "n_files": 0,
        "n_bytes": 0,
        "falsifier_hits": [],   # (path, line, term, text)
        "ambiguous_hits": [],
        "data_distill_hits": 0,
        "per_file": [],         # (path, ce_n, falsi_n)
        "read_errors": [],
        "require_ce": require_ce,
    }
    for p in files:
        try:
            s = p.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError) as e:
            res["read_errors"].append((str(p), repr(e)))
            continue
        res["n_files"] += 1
        res["n_bytes"] += len(s.encode("utf-8"))
        ce_n = len(CE_EVIDENCE.findall(s))
        fal_n = 0
        for i, line in enumerate(s.splitlines(), 1):
            for m in FALSIFIER.finditer(line):
                fal_n += 1
                res["falsifier_hits"].append((str(p), i, m.group(0), line.strip()[:160]))
            for m in AMBIGUOUS.finditer(line):
                res["ambiguous_hits"].append((str(p), i, m.group(0), line.strip()[:160]))
        res["data_distill_hits"] += len(DATA_DISTILL.findall(s))
        res["per_file"].append((str(p), ce_n, fal_n))
    return res


def verdict(res: dict) -> tuple[str, int]:
    if res["read_errors"]:
        return "INDETERMINATE", 2
    if res["falsifier_hits"]:
        return "RED", 1
    if res["require_ce"] and any(ce == 0 for _, ce, _ in res["per_file"]):
        return "INDETERMINATE", 2
    if res["n_files"] == 0:
        return "INDETERMINATE", 2
    return "GREEN", 0


def print_report(res: dict, title: str, verbose: bool = True) -> tuple[str, int]:
    v, rc = verdict(res)
    print(f"=== {title} ===")
    print(f"[denominator] files_scanned={res['n_files']} bytes={res['n_bytes']}")
    if verbose or res["n_files"] <= 50:
        print(f"[per-file] path | CE_evidence_hits | falsifier_hits")
        for p, ce, fal in res["per_file"]:
            rel = pathlib.Path(p).relative_to(REPO) if pathlib.Path(p).is_relative_to(REPO) else p
            print(f"  {rel} | {ce} | {fal}")
    else:
        with_hits = [x for x in res["per_file"] if x[2] > 0]
        print(f"[per-file] suppressed (n={res['n_files']} > 50); files_with_falsifier_hits={len(with_hits)}")
    for p, e in res["read_errors"]:
        print(f"  READ-ERROR {p}: {e}")
    print(f"[falsifier] KD 专有机制名词表命中 = {len(res['falsifier_hits'])}")
    for p, i, term, line in res["falsifier_hits"]:
        print(f"  HIT {p}:{i}: [{term}] {line}")
    print(f"[ambiguous] 不进判决的同形词命中 = {len(res['ambiguous_hits'])}")
    seen = {}
    for p, i, term, line in res["ambiguous_hits"]:
        seen.setdefault(term.lower(), []).append(f"{p}:{i}")
    for term, locs in sorted(seen.items()):
        print(f"  {term}: {len(locs)} 处（例：{locs[0]}）")
    print(f"[data-distill] 教师产数据类记号（不产梯度）= {res['data_distill_hits']}")
    print(f"VERDICT: {v}")
    print("READING: " + (
        "无 KD 专有对象（软标签/KL/教师 logits 蒸馏项）；每个选中训练器的损失都是硬标签 CE"
        if v == "GREEN" else
        "发现 KD 专有对象 ⇒ 「蒸馏面 = 硬标签 SFT」这句必须撤回" if v == "RED" else
        "判不了（有文件没读到 / 没有 CE 记号）⇒ ⛔ 不许写成 0 或写成绿"
    ))
    return v, rc


def _write(tmp: pathlib.Path, name: str, text: str) -> pathlib.Path:
    p = tmp / name
    p.write_text(text, encoding="utf-8")
    return p


def selftest() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="distill_selftest_"))
    ok = True
    try:
        bad = _write(tmp, "bad_kd.py",
                     "import torch.nn.functional as F\n"
                     "loss = F.kl_div(F.log_softmax(student_logits, -1), teacher_soft, reduction='batchmean')\n"
                     "loss.backward()\nmodel(input_ids=x, labels=y)\n")
        good = _write(tmp, "good_ce.py",
                      "out = model(input_ids=x, attention_mask=m, labels=y)\nout.loss.backward()\n")
        missing = tmp / "does_not_exist.py"

        # ④ 真实训练器副本 + 追加一行 KD：证明读路径在真实文件形状上也灵
        real_src = REPO / "scripts/mc4_qlora_train.py"
        real_copy = tmp / "real_plus_kd.py"
        shutil.copyfile(real_src, real_copy)
        with real_copy.open("a", encoding="utf-8") as f:
            f.write("\nloss_extra = torch.nn.KLDivLoss()(log_softmax(student_logits, -1), teacher_soft)\n")

        cases = [
            ("① synthetic known-bad (kl_div)", [bad], "RED"),
            ("② synthetic known-good (labels=)", [good], "GREEN"),
            ("③ missing path", [missing], "INDETERMINATE"),
            ("④ real trainer + appended KD", [real_copy], "RED"),
        ]
        for title, files, want in cases:
            v, _rc = print_report(scan(files), title)
            got = "PASS" if v == want else "FAIL"
            if v != want:
                ok = False
            print(f"  self-test expects={want} got={v} ⇒ {got}\n")

        # ⑤⑥⑦ 判据改成 AST 之后，**入口条件**本身的自证（准则 10）。
        #   ⚠ 上面四个夹具只打 `scan()`，从来碰不到 `discover()`/`_is_trainer()`
        #   ⇒ 旧版对「域怎么选」零覆盖 —— 而那正是这次改的东西。
        for k, (title, txt, want) in enumerate([
            ("⑤ 只在 docstring 里出现 .backward()",
             '"""见 (out.loss / grad_accum).backward() 那一行"""\nx = 1\n', False),
            ("⑥ 真的存在 .backward() 调用",
             "out = model(input_ids=x, labels=y)\nout.loss.backward()\n", True),
            ("⑦ 语法错误 + 含 .backward()（必须保守留下）",
             "def f(:\n    (out.loss).backward()\n", True),
        ]):
            p = _write(tmp, "dom%d.py" % k, txt)
            got = _is_trainer(p.read_text(encoding="utf-8"))
            print(f"  self-test {title}: expects trainer={want} got={got} ⇒ "
                  f"{'PASS' if got == want else 'FAIL'}")
            if got != want:
                ok = False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("SELFTEST: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    trainers, domain, disc_errors, unparsed = discover()
    print(f"[domain] candidates={len(domain)} with_backward(trainers)={len(trainers)} "
          f"discovery_read_errors={len(disc_errors)} ast_unparsed_fallback={len(unparsed)}")
    for p, e in disc_errors:
        print(f"  DISCOVERY-READ-ERROR {p}: {e}")
    for p in unparsed:
        print(f"  AST-UNPARSED (退回裸子串判据) {p}")

    v1, rc1 = print_report(scan(trainers), "PRIMARY: trainer domain (has .backward())")
    print()
    v2, rc2 = print_report(scan(domain, require_ce=False),
                           "SECONDARY: whole domain (weak evidence, no CE requirement)", verbose=False)

    if disc_errors:
        print("\nVERDICT-OVERALL: INDETERMINATE (有一部分文件没读到 ⇒ ⛔ 不许写成 0/绿)")
        return 2
    # RED（1，已推翻）优先于 INDETERMINATE（2，判不了）：判不了不能盖住已证伪。
    overall = 1 if (rc1 == 1 or rc2 == 1) else (2 if (rc1 == 2 or rc2 == 2) else 0)
    print(f"\nVERDICT-OVERALL: rc={overall} (primary={v1} secondary={v2})")
    return overall


if __name__ == "__main__":
    sys.exit(main())
