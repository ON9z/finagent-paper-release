# -*- coding: utf-8 -*-
"""给 `_extract_face_report_20261027.py` 造一对**已知答案**的桩 —— 仪器自证（准则 10）。

⚠ 只用 real tasks 文件的 id / doc.symbol，判决值**由本脚本编造**（⛔ 不读任何真实结果）。
⭐ 这是**可重复**的喂靶：改过报告脚本就再跑一次，`b=38 c=0` 与手算不符 ⇒ 仪器坏了。
⚠ 它会把桩写进 `logs/tmp/_mc4/_stub_report_20261027/`（⚠ 用完记得删，⛔ 别混进产物流水线）。
"""
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
T = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"
tasks = [json.loads(l) for l in T.read_text(encoding="utf-8").splitlines() if l.strip()]

# 桩设计：让 b=10, c=4 ⇒ 学生赢 6；且 3 条瑕疵题**两臂同色**（不影响净差）
st, te = [], []
for k, t in enumerate(tasks):
    s = (k % 10) < 5          # 学生过 50%
    tt = (k % 10) < 4         # 老师过 40%
    st.append({"id": t["id"], "doc_symbol": t["doc"]["symbol"], "pass": s,
               "fields_ok": {"证券代码": "ok" if s else "red"}, "raw": "{}"})
    te.append({"id": t["id"], "doc_symbol": t["doc"]["symbol"], "pass": tt,
               "votes": [{"ok": tt, "why": {"证券代码": "ok" if tt else "red"},
                          "cand": {}, "raw": "{}", "finish": "stop", "reasoning_tokens": 1}] * 3})

out = REPO / "logs/tmp/_mc4/_stub_report_20261027"
out.mkdir(exist_ok=True)
(out / "s.json").write_text(json.dumps({"per_task": st}, ensure_ascii=False), encoding="utf-8")
(out / "t.json").write_text(json.dumps({"per_task": te}, ensure_ascii=False), encoding="utf-8")
print("stub 落盘:", out)
print("预期：题级 b=38 c=0 净 +38（因为 k%10<5 与 <4 的差恰好在 k%10==4 上）")

# 已知答案自证：b/c 由我控制 ⇒ 脚本必须把这些数原样打出来
b = sum(1 for k, t in enumerate(tasks) if (k % 10) < 5 and not (k % 10) < 4)
c = sum(1 for k, t in enumerate(tasks) if (k % 10) < 4 and not (k % 10) < 5)
print("手算 b=%d c=%d" % (b, c))
sys.exit(0)
