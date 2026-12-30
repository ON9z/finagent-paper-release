# -*- coding: utf-8 -*-
r"""F6 — 面 #6（推理/解码）**两件相反判决**的逐件对账：一红一绿，但**没有一件是错的**。

两件：
  A `scripts/mc4_decode_guard.py`        rc=2 RED —— 29 个文件缺解码常量 · 5 个三元组
  B `scripts/_lifecycle_judge_decode_20261022.py` rc=0 OK —— k_sat=48，生产预算全部 ≥ 它

本件要回答三问（team-lead 点名）：
  ① 两件各自的**判据**与**分母**是什么；
  ② 矛盾是**口径不同**（两个分母都对、⛔ 不许相减），还是**真有一件错了**；
  ③ 哪条命令能把两者分开 —— 若分不开，缺的是哪件产物。

方法：**逐文件 join**（⛔ 不比总账）。
  · A 的谓词 = 模块自己的常量 `TRIPLE = (max_new_tokens, decoding, provider)` 逐字相同；
  · B 的谓词 = `max_new_tokens ≥ k_sat`，**无该字段 ⇒ UNJUDGED**（⛔ 不算违规，也不算通过）。
  ⚠ 两处都是**照抄模块自己的声明**（A 用它的常量，B 用它 `collect_artifacts()`/`load_ladder()`），
    并且**用它们自己打印的计数器校准**（A: 136/104/24/4/1/3/29；B: 140/107/29/4）——
    校准不过就 die，⛔ 不许拿我重算的数去替代它们的数。

负控（两条谓词都必须能红）：
  · A：临时目录里放一个缺三元组的 json ⇒ main() 必须 rc=2；
  · B：合成阶梯 + 一个 `max_new_tokens=32 < k_sat` 的产物 ⇒ judge() 必须 rc=3。

rc: 0 = 三问都答了 · 4 = 对账不上（有一件真的错了）· 2 = 缺前置
⛔ 只读 · 零 GPU · 零 API · 不写任何冻结件（临时文件只在本目录，结束即删）
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import pathlib
import shutil
import sys
import tempfile

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
A_PATH = REPO / "scripts/mc4_decode_guard.py"
B_PATH = REPO / "scripts/_lifecycle_judge_decode_20261022.py"
RUNS = REPO / "logs/tmp/_mc4/_ruler_runs"
BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<46} 期望 {exp!r:>12} · 复算 {got!r:>12}")
    if not ok:
        BAD.append(label)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run_main(mod, argv):
    old = sys.argv
    buf = io.StringIO()
    try:
        sys.argv = argv
        with contextlib.redirect_stdout(buf):
            try:
                rc = mod.main()
            except SystemExit as e:
                rc = e.code
    finally:
        sys.argv = old
    return rc, buf.getvalue()


def a_classify(mod):
    """按 A 自己的 TRIPLE 常量逐文件分类（⛔ 不另立谓词）。

    ⚠ A 把**缺字段的组合本身也当成一个「三元组」**计数（`(None,None,None)` / `(None,None,'…')`），
    所以它印的「5 个不同三元组」= 2 个完整三元组 + 3 个缺字段组合。
    我按**同一种分组**复算（否则「5」这个数根本对不上 —— 首版就是按「只数完整三元组」算成 2 的）。
    """
    groups, missing = {}, []
    for p in sorted(RUNS.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        t = tuple(d.get(k) for k in mod.TRIPLE)
        groups.setdefault(t, []).append(p.name)
        if any(v is None for v in t):
            missing.append(p.name)
    return groups, missing


def b_classify(mod):
    """按 B 自己的 collect_artifacts/load_ladder 与 A3 的字段读法逐文件分类。"""
    ladder = mod.load_ladder(mod.SWEEP)
    k_sat = None
    for k, rows, _ in ladder:
        if sum(1 for r in rows if mod.is_trunc(r)) == 0:
            k_sat = k
            break
    lad = {pathlib.Path(p).resolve() for _, _, p in ladder}
    judged, unjudged, viol = {}, [], []
    for p in mod.collect_artifacts():
        if p.resolve() in lad:
            continue
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            unjudged.append(p.name)
            continue
        if not isinstance(j, dict):
            unjudged.append(p.name)
            continue
        v = j.get("max_new_tokens", j.get("max_new"))
        if v is None:
            unjudged.append(p.name)
            continue
        judged[p.name] = int(v)
        if int(v) < k_sat:
            viol.append(p.name)
    return k_sat, ladder, judged, unjudged, viol


def main() -> int:
    for p in (A_PATH, B_PATH, RUNS):
        if not p.exists():
            print(f"[FATAL] 缺前置 {p}")
            return 2
    A = load("decguard", A_PATH)
    B = load("decjudge", B_PATH)

    # ── ① 两件各自的谓词与分母 ─────────────────────────────────────
    print("① 判据与分母")
    print("   A 谓词 = %r 逐字相同 ⇒ 才能把两个准确率放一起" % (A.TRIPLE,))
    print("   A 分母 = 目录内**全部** json（缺字段也算在分母里，并判 FAIL）")
    print("   B 谓词 = max_new_tokens ≥ k_sat（⛔ 不看 decoding/provider）")
    print("   B 分母 = 带该字段的产物数（无字段 ⇒ UNJUDGED，⛔ 不进分母、也不算违规）")

    groups, a_missing = a_classify(A)
    k_sat, ladder, b_judged, b_unjudged, b_viol = b_classify(B)
    n_files = len(list(RUNS.glob("*.json")))
    print(f"\n   A: 文件 {n_files} · 三元组 {len(groups)} 个 · 缺字段 {len(a_missing)}")
    for t, fs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"      {t} ⇒ {len(fs)}")
    print(f"   B: k_sat={k_sat} · 阶梯 {len(ladder)} 档 · 带字段 {len(b_judged)} · "
          f"UNJUDGED {len(b_unjudged)} · 违规 {len(b_viol)}")

    # 用**两件自己打印的计数器**校准我的逐文件分类（⛔ 不拿我的数替代它们的数）
    print("\n   校准（拿它们自己的输出对拍）")
    want("A 文件数 == 136", n_files, 136)
    want("A 缺字段 == 29", len(a_missing), 29)
    want("A 三元组个数 == 5", len(groups), 5)
    want("A 主三元组文件数 == 104", len(groups.get((256, "greedy(do_sample=False)",
         "transformers 本地（bf16 与 bitsandbytes-NF4）；⛔ 非 ollama、⛔ 非 GGUF/Q4_K_M"), [])), 104)
    want("B 带字段 == 107", len(b_judged), 107)
    want("B UNJUDGED == 29", len(b_unjudged), 29)
    want("B 违规 == 0", len(b_viol), 0)
    want("B 阶梯 == 4 档", len(ladder), 4)
    want("107 + 29 == 136（B 的分母闭合到 A 的文件数）", len(b_judged) + len(b_unjudged), n_files)

    # ── ② 逐文件 join：矛盾落在哪一类 ─────────────────────────────
    print("\n② 逐文件 join（这才是「分开两者」的那条命令）")
    want("B 的 UNJUDGED 集合 == A 的缺字段集合（逐名）", sorted(b_unjudged), sorted(a_missing))
    complete_triple = {t: fs for t, fs in groups.items() if all(v is not None for v in t)}
    only_a_fail = sorted(set(a_missing) | {n for t, fs in complete_triple.items()
                                           if t[0] != 256 for n in fs})
    print(f"   A 判 FAIL 的文件 = {len(only_a_fail)}（{len(a_missing)} 缺字段 + "
          f"{len(only_a_fail)-len(a_missing)} 有字段但三元组不同）")
    print(f"   B 判违规的文件 = {len(b_viol)}")
    want("B 违规 ∩ A 的 FAIL 集 == 空（没有一件被两边同时判死）", sorted(set(b_viol) & set(only_a_fail)), [])
    three = [n for t, fs in complete_triple.items() if t[0] != 256 for n in fs]
    print(f"   ⭐ 那 {len(three)} 个「A 红 B 绿」的文件 = {three}")
    print("      ⇒ 它们 max_new_tokens=4096 ≥ 48 ⇒ **B 的谓词下它们合法**；")
    print("        而 4096 ≠ 256 ⇒ **A 的谓词下它们不可与 256 那批比**。两个判断都真。")
    want("这 3 个文件在 B 的带字段集里", all(n in b_judged for n in three), True)
    want("这 3 个文件 B 判为合法（≥48）", all(b_judged[n] >= 48 for n in three), True)

    # ── ③ 负控：两条谓词都能红 ────────────────────────────────────
    print("\n③ 负控（证明两件都不是恒绿）")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="_f6_", dir=str(pathlib.Path(__file__).parent)))
    try:
        (tmp / "x.json").write_text(json.dumps({"foo": 1}), encoding="utf-8")
        rc, out = run_main(A, [str(A_PATH), "--dir", str(tmp)])
        print(f"   A 喂「缺三元组」⇒ rc={rc} · {out.strip().splitlines()[-1][:80]}")
        want("A 对缺字段文件判红 (rc=2)", rc, 2)

        # ⚠ `why=""` 会被 B 自己的 `^\s*$` 正则判成**截断签名** ⇒ A2 红 ⇒ k_sat 未知 ⇒ rc=2。
        #   首版就踩了这个：负控的 rc=2 是「阶梯没定下 k_sat」，⛔ 不是「低于 k_sat 判红」。
        lad = [{"id": f"q{i}", "why": "完整 JSON：{}", "ok": True} for i in range(4)]
        ladder_syn = [(48, lad, None)]
        p2 = tmp / "y.json"
        p2.write_text(json.dumps({"max_new_tokens": 32}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc_b, _ = B.judge(ladder_syn, [p2])
        print(f"   B 喂「max_new_tokens=32 < k_sat=48」⇒ rc={rc_b}")
        want("B 对低于 k_sat 的产物判红 (rc=3)", rc_b, 3)
        with contextlib.redirect_stdout(io.StringIO()):
            rc_b2, _ = B.judge(ladder_syn, [])
        print(f"   B 喂「一份可判的都没有」⇒ rc={rc_b2}")
        want("B 分母为 0 时判不了，⛔ 不报绿 (rc=2)", rc_b2, 2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # ── ④ 「能判死一件」的那一处：不是谓词，是 B 的**判决句** ─────────
    print("\n④ B 的绿字覆盖了谁（fail-open 的最小见证）")
    # 4a 真实数据：B 在自己的数据上就报绿，而它同一份输出里写着 UNJUDGED 29
    with contextlib.redirect_stdout(io.StringIO()):
        rc_full, log_full = B.judge(B.load_ladder(B.SWEEP), B.collect_artifacts())
    print("   真实数据：rc=%d · 互相矛盾的那两行——" % rc_full)
    for s in log_full:
        if "A3 生产预算" in s or "判决：**绿**" in s:
            print("     " + s.strip())
    want("B 在真实数据上报绿 (rc=0)", rc_full, 0)
    want("B 同一份输出里写着 UNJUDGED 29",
         any("UNJUDGED 29" in s for s in log_full), True)
    verdict_line = [s for s in log_full if "判决：**绿**" in s]
    want("B 的绿句写的是「生产预算全部 ≥ 它」（全称）",
         bool(verdict_line) and "生产预算全部 ≥ 它" in verdict_line[0], True)
    print(f"   ⇒ 绿字覆盖 {len(b_judged)}/{n_files} 份；未判 {len(b_unjudged)}/{n_files} "
          f"= {100.0 * len(b_unjudged) / n_files:.1f}% —— 而这 {len(b_unjudged)} 份"
          f"在「全部」这个词里**没有份**。")

    # 4b 最小见证：1 份可判 + 1 份无字段 ⇒ 仍然绿（⛔ 这就是 fail-open 的定义）
    tmp2 = pathlib.Path(tempfile.mkdtemp(prefix="_f6b_", dir=str(pathlib.Path(__file__).parent)))
    try:
        ok_p, no_p = tmp2 / "ok.json", tmp2 / "nofield.json"
        ok_p.write_text(json.dumps({"max_new_tokens": 48}), encoding="utf-8")
        no_p.write_text(json.dumps({"foo": 1}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc_fo, log_fo = B.judge(ladder_syn, [ok_p, no_p])
        print(f"   最小见证：1 份可判 + 1 份无字段 ⇒ rc={rc_fo} · "
              f"UNJUDGED {sum('UNJUDGED 1' in s for s in log_fo)}")
        want("1 份可判 + 1 份无字段 ⇒ 仍判绿 (rc=0)", rc_fo, 0)
        want("同一份输出里 UNJUDGED 计数 == 1",
             any("UNJUDGED 1" in s for s in log_fo), True)
        print("   ⇒ 绿/红**只由 a3_bad 决定**；无字段不进分母、不进红。"
              "只有「一份可判的都没有」才转红（③ 第三条负控实测 rc=2）——"
              "所以**一份**可判的就够把 29 份未判压成绿。")
    finally:
        shutil.rmtree(tmp2, ignore_errors=True)

    # 4c 它自己知道 —— 备注写了，主张没写（「备注知道、主张不知道」）
    src = B_PATH.read_text(encoding="utf-8")
    want("B 自己的边界句在源码里（UNJUDGED > 0 时…仍未被证明）",
         "UNJUDGED > 0" in src and "仍未被证明" in src, True)
    print("   ⇒ 所以这不是「它不知道自己漏了」：边界写在**注释/边界行**里，")
    print("     而**判决句**仍然写「全部」。① 谓词没错 ② 分母没错 ③ **那一句错了**。")

    print("\n" + ("PASS" if not BAD else "FAIL: " + ", ".join(BAD)))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
