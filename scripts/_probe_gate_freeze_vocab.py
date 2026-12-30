# -*- coding: utf-8 -*-
"""探针：闸门对「冻结/卡死」这一族断言，到底触不触发？

动机（2026-09-21）：我一整天反复断言「daemon 冻结」。
而闸门自己的消息文本里白纸黑字写着：
    「若断言的是『**进程卡死/不干活/空转**』⇒ **必须先跑 py-spy** 再说」
⇒ 于是要问两个问题：
   ① 那族词在不在**触发词表**里？（不在 ⇒ 闸门根本不响，规则=摆设）
   ② 就算响了，写了「设计文档已查」标记之后，代码还会走到 py-spy 那一段吗？
只读，不改任何东西。
"""
import importlib.util
import sys

sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location(
    "g", r"C:/Users/<USER>\finagent\scripts\defect_claim_gate.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

print("① 触发词表 _CLAIM =")
print(f"   {g._CLAIM}")
print()
print("   今天真实说出口的那些话：")
TODAY = ["daemon 冻结", "进程卡死", "daemon 假死", "僵死", "不干活", "空转",
         "web_server 无响应", "hang", "frozen"]
for s in TODAY:
    hit = [w for w in g._CLAIM if w in s]
    mark = f"命中 {hit}" if hit else "❌ 一个都不命中 ⇒ 闸门不触发"
    print(f"     「{s}」→ {mark}")

print()
print("② 冻结族有无独立正则（像 _CLAIM_UNIQUE_RE 那样的）？")
print(f"   _CLAIM_UNIQUE_RE = {'有' if hasattr(g, '_CLAIM_UNIQUE_RE') else '无'}")
FREEZE = getattr(g, "_CLAIM_FREEZE_RE", None)
print(f"   _CLAIM_FREEZE_RE = {FREEZE!r}  ⇒ {'有' if FREEZE else '❌ 无 —— 冻结族没有自己的闸'}")
