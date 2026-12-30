"""验 `OPEN_MARKS` 加 5 词（待裁/待办/未做/待用户/等你点头）—— 2026-09-24。

⚠ 设计要点：**猴补丁换 `OPEN_MARKS`，跑【真】`parse()`/`_is_done`/`_state_of`**，
  ⛔ 不另写一份副本逻辑（否则「自编的尺子」与「实测」不可区分）。

判据（双向）：
  ① 单向：`done → open` 的翻转数 == 期望增量；**`open → done` 必须 == 0**（反向夹逼）
  ② 全表 `≥5 格行` 数**不变**（⛔ 没碰分栏）
  ③ `_state_of` 喂靶：5 个新词 → `open`；`""` → `unknown`；
     **`✅ 已完成待裁` → `done`**（⚠ 这是**反向那一半**：同时含完成词与新词 ⇒ DONE 必须赢）
输出写 UTF-8 文件（GBK 控制台不打印中文）。
"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backlog_status as bs  # noqa: E402

OLD = ("⏳", "⛔", "🚧", "开", "进行中", "待做", "待排期", "未授权")
NEW = tuple(bs.OPEN_MARKS)
ADDED = [w for w in NEW if w not in OLD]
REMOVED = [w for w in OLD if w not in NEW]

out = io.StringIO()
P = lambda *a: print(*a, file=out)  # noqa: E731


def snapshot(marks):
    bs.OPEN_MARKS = marks
    r = bs.parse()
    flat = {}
    for sec in r["sections"]:
        for it in sec["items"]:
            flat[(sec["title"], it["id"])] = (it["done"], it["status"], it["kind"])
    unk = sum(1 for sec in r["sections"] for it in sec["items"]
              if bs._state_of(it["status"]) == bs.STATE_UNKNOWN)
    return r, flat, unk


r_old, f_old, unk_old = snapshot(OLD)
r_new, f_new, unk_new = snapshot(NEW)
bs.OPEN_MARKS = NEW  # 复位成新值

P("=" * 72)
P("① 单向性 / 双向夹逼")
P("=" * 72)
P(f"总条目   : {r_old['total']} → {r_new['total']}   (⚠ 必须相等，否则对象变了)")
P(f"未收口   : {r_old['open']} → {r_new['open']}   delta = {r_new['open'] - r_old['open']:+d}")
P(f"unknown  : {unk_old} → {unk_new}   delta = {unk_new - unk_old:+d}")
P(f"新增词   : {ADDED}")
P(f"被删词   : {REMOVED}  (⚠ 必须为空)")

only_old = set(f_old) - set(f_new)
only_new = set(f_new) - set(f_old)
P(f"只在旧集 : {len(only_old)}   只在新集: {len(only_new)}")

same_keys = set(f_old) & set(f_new)
flip_open_to_done, flip_done_to_open, same_items = [], [], []
for k in same_keys:
    d0, d1 = f_old[k][0], f_new[k][0]
    if d0 == d1:
        same_items.append(k)
    elif d0 and not d1:
        flip_done_to_open.append(k)
    else:
        flip_open_to_done.append(k)

P("")
P(f"done → open (✅ 预期方向) : {len(flip_done_to_open)} 条")
for k in sorted(flip_done_to_open):
    P(f"    {k[1]:<8} | {f_new[k][1][:70]}")
P(f"open → done (⛔ 必须 0)   : {len(flip_open_to_done)} 条")
for k in sorted(flip_open_to_done):
    P(f"    {k[1]:<8} | {f_old[k][1][:70]}")
P(f"未变                     : {len(same_items)} 条")
P("")
P(f"⚠ 一致性：delta(未收口)={r_new['open'] - r_old['open']:+d} "
  f"vs 翻转数={len(flip_done_to_open)}  ⇒ "
  f"{'一致' if r_new['open'] - r_old['open'] == len(flip_done_to_open) else '⛔ 不一致'}")

P("")
P("=" * 72)
P("② 分栏未受影响（全表 `≥5 格` 行数）")
P("=" * 72)
lines = bs.BACKLOG.read_text(encoding="utf-8", errors="replace").splitlines()
ge5 = [ln for ln in lines if len(bs._cells(ln)) >= 5]
P(f"≥5 格行 = {len(ge5)}   (⚠ 与加词前的 21 对比)")
P(f"总行数  = {len(lines)}")

P("")
P("=" * 72)
P("③ 喂靶：新词 5 个 + 边界（含【反向那一半】）")
P("=" * 72)
FEED = [
    ("待裁", bs.STATE_OPEN), ("待办", bs.STATE_OPEN), ("未做", bs.STATE_OPEN),
    ("待用户", bs.STATE_OPEN), ("等你点头", bs.STATE_OPEN),
    ("⏳ 待裁", bs.STATE_OPEN),
    ("", bs.STATE_UNKNOWN), ("   ", bs.STATE_UNKNOWN),
    ("—", bs.STATE_UNKNOWN),
    ("✅ 已完成待裁", bs.STATE_DONE),          # ⚠ 反向：DONE 必须赢
    ("已修 待办", bs.STATE_DONE),               # ⚠ 反向
    ("✅ 完", bs.STATE_DONE),
    ("🚧 做到一半待办", bs.STATE_OPEN),          # 首标记优先
    ("开", bs.STATE_OPEN),
]
fail = 0
for txt, want in FEED:
    got_s = bs._state_of(txt)
    got_d = bs._is_done(txt)
    ok_s = got_s == want
    # 一致性的独立一侧：state==done ⟺ is_done==True，除非 unknown（unknown ⇒ is_done 必为 True）
    ok_pair = (got_d is True) if want == bs.STATE_DONE else \
              (got_d is False) if want == bs.STATE_OPEN else None
    ok = ok_s and (ok_pair is not False)
    if not ok:
        fail += 1
    P(f"  [{'OK ' if ok else 'FAIL'}] state={got_s:<7} is_done={got_d!s:<5} "
      f"want={want:<7} txt={txt!r}")

P("")
P(f"喂靶 {len(FEED) - fail}/{len(FEED)} 通过")
P("")
P("=" * 72)
P("RESULT: " + ("ALL PASS" if (fail == 0 and not flip_open_to_done and not REMOVED
                               and r_old["total"] == r_new["total"]
                               and r_new["open"] - r_old["open"] == len(flip_done_to_open))
                else "FAIL"))
P("=" * 72)

Path(Path(__file__).resolve().parent / "_verify_open_marks_add5.out.txt").write_text(
    out.getvalue(), encoding="utf-8")
print("written")
