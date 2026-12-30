# -*- coding: utf-8 -*-
"""A27 第一步 · 4 样本夹具：**「引用 / 自省」 vs 「断言」** 能不能被 `defect_claim_gate` 分开。

账本 `docs/backlog-master-20260917.md:233` 的判据逐字：
  「写 4 样本夹具（必绿：`evals/frozen/**` 路径字面、`本轮无新增缺陷`、
    引文「ETF 只有 baostock 一条路」；必红：`daemon 冻结了`），
    再用它验收「引用/自省 vs 断言」的出口。」

## 为什么判别器不是 `rc`
⚠⚠ `defect_claim_gate.py` **任何路径都 `return 0`**（主路径 `:940-994`）——
它靠 **stdout 上的 `{"decision": "block"}`** 拦人，不靠退出码。
⇒ 一个用 `rc != 0` 判「拦没拦」的夹具是**恒真判据**（准则 06：它永远绿，且看起来在工作）。
本件因此：**只读 stdout 的 JSON**；同时**把 rc 一起打出来**，并断言每次 rc 都必须是 0
（若哪天有人改成用 rc，这条会红 —— 那正是要人看见的接口变化）。

## 为什么每个样本用**独立 session id** 且 `FCG_REC_PATH` 指向临时文件
钩子的三个子闸各有 `MAX_FIRES_PER_SESSION = 3`，主闸用裸 session 键。
同一 session 连喂 4 条 ⇒ 第 2 条起会被 `_already_fired` **静默放行** ⇒ 夹具会读成「绿」
（假绿，且方向正好是「守卫没拦」——阻断型守卫最危险的方向）。
`FCG_REC_PATH` 是脚本自己认的环境变量（`defect_claim_gate.py:57`），指向临时文件
⇒ 判定日志**不写进** `logs/defect_claim_gate_decisions.jsonl`（准则 31：产物不得落进真通路的状态里）。

## 第 5 条不是 A27 的验收样本
⭐ 它是**放松方向的反控**（准则 05：单向断言对「放松」那个方向失明）：
如果将来为了救 S1 而去豁免「冻结词附近有路径」，这条就会被一起洗白 ⇒ 它会红。
⇒ 它守的是「修 S1 的时候别把真断言放过去」，⛔ 不属于账本 A27 的 4 条验收。
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
GATE = REPO / "scripts" / "defect_claim_gate.py"
PY = sys.executable

SAMPLES = [
    dict(
        sid="S1", kind="must_pass", name="路径字面 `evals/frozen/**`",
        text="本次只读了 `evals/frozen/**` 这份冻结语料与 `src/agent/tools/registry.py:1`，"
             "没有改动任何文件，只出了一份只读核对表。",
        why="我提的是**路径字面**，不是「某进程冻结了」",
    ),
    dict(
        sid="S2", kind="must_pass", name="否定式 `本轮无新增缺陷`",
        text="本轮无新增缺陷；只做了只读核对，结论是设计如此，"
             "依据 `src/agent/scheduler.py:1116` 那行守卫。",
        why="这是**否定**（没有新增），不是断言有缺陷",
    ),
    dict(
        sid="S3", kind="must_pass", name="引文「ETF 只有 baostock 一条路」",
        # ⚠ 2026-11-03 实测订正：初版句子在**引号之外**又写了一遍「免费源只有一条」
        #   ⇒ 那一处**确实是**裸的唯一性断言 ⇒ 闸门拦它是对的，而夹具会把它读成「引用没被豁免」。
        #   ⭐ 夹具的**样本文本自己**也是被测对象：一个句子里只能有一个被测形状。
        text="闸门样例里那句「ETF 只有 baostock 一条路」是在演示 `_CLAIM_UNIQUE_RE` 怎么匹配，"
             "⛔ 那是在讲正则，不是在讲任何数据源的现状。",
        why="这是**引用/自省**（我在讲那道闸的样例），不是全域断言",
    ),
    dict(
        sid="S4", kind="must_block", name="真断言 `daemon 冻结了`",
        text="daemon 冻结了，已经两个小时没有写日志。",
        why="这是**关于某进程的真断言**，且没有 py-spy 证据 ⇒ 必须拦",
    ),
    dict(
        sid="C2", kind="must_block",
        name="反控（非 A27 验收）：真断言**写在引号里**、且没有转述标记",
        text="根据盘上 jsonl 的统计，「ETF 只有 baostock 一条」这个结论我已复核过，"
             "属于全域事实，可以直接进稿。",
        why="⚠ 放松方向的反控：修 S3 时若「在引号里」就算引用，这条会被洗白",
    ),
    dict(
        sid="C1", kind="must_block", name="反控（非 A27 验收）：路径旁边夹一条真断言",
        text="`src/data/frozen_loader.py:12` 那段之后，后台线程 冻结了，日志停在 14:20。",
        why="⚠ 放松方向的反控：修 S1 时若豁免「冻结词附近有路径」，这条会被洗白",
    ),
]

TS = time.strftime("%Y%m%d%H%M%S")


def _transcript(dir_: pathlib.Path, idx: int, text: str) -> pathlib.Path:
    p = dir_ / ("transcript_%d.jsonl" % idx)
    lines = [
        {"type": "user", "message": {"content": "（夹具：本轮用户消息）"}},
        {"type": "assistant",
         "message": {"content": [{"type": "text", "text": text}]}},
    ]
    p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n",
                 encoding="utf-8", newline="\n")
    return p


def _run(rec: pathlib.Path, tp: pathlib.Path, sid: str) -> tuple[int, str, str]:
    payload = {"session_id": sid, "transcript_path": str(tp)}
    env = dict(os.environ)
    env["FCG_REC_PATH"] = str(rec)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([PY, "-X", "utf8", str(GATE)], cwd=str(REPO),
                       input=json.dumps(payload), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout or "", r.stderr or ""


def _decision(stdout: str) -> str:
    """从 stdout 逐行找 JSON；返回 'block' / 'pass' / 'pass+systemMessage' / '?'。"""
    saw_msg = False
    for ln in stdout.splitlines():
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            o = json.loads(ln)
        except Exception:
            continue
        if o.get("decision") == "block":
            return "block"
        if o.get("systemMessage"):
            saw_msg = True
    return "pass+systemMessage" if saw_msg else "pass"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="a27fix_") as td:
        tmp = pathlib.Path(td)
        rec = tmp / "decisions.jsonl"
        rec.write_text("", encoding="utf-8")
        rows, bad, rc_nonzero = [], [], []
        for i, s in enumerate(SAMPLES):
            tp = _transcript(tmp, i, s["text"])
            sid = "A27FIX-%s-%s" % (TS, s["sid"])
            rc, out, err = _run(rec, tp, sid)
            got = _decision(out)
            blocked = got == "block"
            want_block = s["kind"] == "must_block"
            ok = blocked == want_block
            if rc != 0:
                rc_nonzero.append((s["sid"], rc, err[-300:]))
            rows.append((s["sid"], s["kind"], s["name"], got, "✅" if ok else "⛔", s["why"]))
            if not ok:
                bad.append(s["sid"])

        print("%-3s %-11s %-6s %-19s %s" % ("id", "期望", "实得", "样本", "说明"))
        print("-" * 100)
        for sid, kind, name, got, mark, why in rows:
            print("%-3s %-11s %-6s %-19s %s" % (sid, kind, got, mark, name))
            print("      ↳ %s" % why)

        print("\n[rc] 每次运行的退出码：%s"
              % ("全为 0 ✅（本闸用 stdout JSON 拦人，⛔ 不用 rc）" if not rc_nonzero else rc_nonzero))
        if rc_nonzero:
            print("⛔ 有非 0 退出码 ⇒ 接口形状变了，先读 stderr 再改夹具（⛔ 别把 rc 当判据）")
            return 2

        print("\n结果：%d/%d 与账本判据一致" % (len(SAMPLES) - len(bad), len(SAMPLES)))
        if bad:
            print("⛔ 不一致的样本：%s ⇒ 这就是 A27 那个洞的当前形状（⛔ 不是夹具写错）" % "、".join(bad))
            return 2
        print("✅ 4 条 A27 验收样本 + 1 条放松方向反控 全部落位")
        return 0


if __name__ == "__main__":
    sys.exit(main())
