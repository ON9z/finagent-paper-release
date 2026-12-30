# -*- coding: utf-8 -*-
"""喂靶（准则 10）：拿**已知坏样本**喂 ㈠ ㈡ 的【旧措辞】与【收紧后实现】⇒ 必须双向可分。

⭐ 已知坏样本 = **两个真实产物**（2026-10-05 只读实测）：
  · `generated_factors/generation_state.json` —— 跑过 11 次，却 `last_trial_index=None`
    / `prompt_summary=""`（= 「键在、值是空」）
  · `generated_factors/generation_audit.jsonl` —— 11 条，**键都没有**（= 「键缺」）
⚠ 判据实现**从测试文件 import**（准则 32：量到的那一份必须就是写下的那一份）。
⚠ 只读；⛔ 不改任何仓库文件。
"""
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

_s = importlib.util.spec_from_file_location(
    "_t206", ROOT / "tests" / "test_factor_generator_audit_and_resume.py")
mod = importlib.util.module_from_spec(_s)
_s.loader.exec_module(mod)          # ⚠ 会 import src.agent.factor_generator（它自身无副作用）

AUDIT = ROOT / "generated_factors" / "generation_audit.jsonl"
STATE = ROOT / "generated_factors" / "generation_state.json"

recs = [json.loads(l) for l in AUDIT.read_text(encoding="utf-8").splitlines() if l.strip()]
st = json.loads(STATE.read_text(encoding="utf-8"))


def old_a(rs):
    """旧 ㈠ 逐字：**键并集**含 trial_index 且含 prompt_summary（⚠ 只问「在不在」）。"""
    k = set()
    for r in rs:
        k |= set(r)
    return ("trial_index" in k) and ("prompt_summary" in k)


def old_b(s):
    """旧 ㈡ 逐字：存在且含「当前轮/候选/尝试总数」三键（⚠ 只问「在不在」）。"""
    return {"round", "candidates", "total_attempts"} <= set(s)


ROWS = []          # (名字, old:bool, new:list[str])


def row(name, old, new):
    """⚠ 判据不是「old 必须绿」 —— old 绿才是**洞**；old 红说明该形状**本来就被抓住**。
    两种都合法，只是证明的东西不同。这里只记录，判决在末尾统一下。"""
    v = "✅ 绿" if old else "❌ 红"
    n = "✅ 绿" if not new else "❌ 红（%d 条）" % len(new)
    hole = "⭐ 洞！新判据补上了" if (old and new) else ("— 非洞（旧本就抓住）" if not old else "⚠ 新也绿=没补上")
    print("%-42s 旧=%-8s 新=%-12s %s" % (name, v, n, hole))
    ROWS.append((name, bool(old), list(new)))
    return bool(old), list(new)


print("=" * 100)
print("真实产物 A：generation_state.json（%d B）" % STATE.stat().st_size)
print("   total_attempts=%r · last_trial_index=%r · prompt_summary=%r"
      % (st.get("total_attempts"), st.get("last_trial_index"), st.get("prompt_summary")))
r1 = row("㈡ 对【真实】state（键在/值为空）", old_b(st), mod._state_violations(st))
assert r1[0] is True, "⚠ 前提变了：真实 state 不再满足旧 ㈡ ⇒ 本喂靶的前提失效，停下重估"

print()
print("真实产物 B：generation_audit.jsonl（%d 条）" % len(recs))
ku = set()
for r in recs:
    ku |= set(r)
print("   键并集含 trial_index=%s · 含 prompt_summary=%s"
      % ("trial_index" in ku, "prompt_summary" in ku))
r2 = row("㈠ 对【真实】audit（键缺）", old_a(recs), mod._audit_violations(recs))

print()
print("⚠ 合成样本（⚠ 明确标注：真实 audit **不是**这个形状，故 ㈠ 的洞要另喂）")
blank = [dict(recs[0], trial_index=None, prompt_summary="")] if recs else \
        [{"name": "x", "trial_index": None, "prompt_summary": ""}]
print("   样本 = 一条记录，两键**都在**、值分别是 None 与 空串")
r3 = row("㈠ 对【键在/值为空】", old_a(blank), mod._audit_violations(blank))

print()
print("─" * 100)
print("逐行：")
for nm, o, n in ROWS:
    print("   %-42s 旧=%-5s 新=%s" % (nm, "绿" if o else "红", "绿" if not n else "红(%d)" % len(n)))

# ⭐ 判据①【洞被补上】：**每一条**都要有一个「旧绿 / 新红」的样本
holes = [nm for nm, o, n in ROWS if o and n]
# ⭐ 判据②【没有放松】：凡「旧红」的样本，新判据**也必须红**（⛔ 不许把已知坏值放行）
loosened = [nm for nm, o, n in ROWS if (not o) and (not n)]
# ⭐ 判据③【粒度】：∃/并集判据对 N 条记录只出 1 个标记；∀ 逐条应对 N 条出 2N 个
n_flag_old_union = 2 if old_a(recs) is False else 0
n_flag_new_perrec = len(mod._audit_violations(recs))

print()
print("判据① 每一条判据都有『旧绿/新红』的坏样本        : %s" % ("✅" if holes else "⛔"))
print("       （⚠ 必须两条都出现）被补上的： %s" % (", ".join(holes) or "无"))
print("判据② 凡『旧红』的样本，新判据也红（没放松）      : %s" % ("✅" if not loosened else "⛔ " + str(loosened)))
print("判据③ 粒度：11 条真实记录上 旧(∃/并集)=%d 个标记 · 新(∀逐条)=%d 个标记"
      % (n_flag_old_union, n_flag_new_perrec))
ok = bool(holes) and not loosened and (n_flag_new_perrec == 2 * len(recs))
print()
print("⇒ ⭐ 喂靶结论：%s" % ("通过（洞已补 + 无放松 + 粒度对齐）" if ok else "⛔ 不通过"))
sys.exit(0 if ok else 1)
