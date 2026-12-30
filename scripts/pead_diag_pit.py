# -*- coding: utf-8 -*-
"""轮 75：证明 `pit_audit_pass` 恒真（判据可被空满足）—— 双向夹逼。

⚠ 背景：输出 JSON 里 `pit_audit_pass = true`，读起来像「PIT 审计通过了」。
   本脚本要证明的是：**这条检查不可能变红**，因此那个 true **不携带信息**。

判据（记忆 `work-style-guard-must-fail-on-known-bad` / `work-style-vacuous-criterion-census`）：
 ① 在【真实事件表】上统计 `~pit_ok` 的行数 ⇒ 预期 **0**（不是「通过」，是「够不着」）
 ② **喂靶**：构造一个 `pub_date >= entry_date` 的已知坏样本，证明那个表达式**会**变假
    ⇒ 说明「表达式本身」没坏，坏的是「它检查的东西被构造保证了」。
    ⛔ 若 ② 也变不了假 ⇒ 那才是真的写死了。

⛔ 只读。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(r"C:/Users/<USER>\finagent\scripts")))
import pead_event_study as P   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

panel = P.load_panel()
st_set = P.load_st_set()
panel, _ = P.clean_panel(panel, st_set)
dec = P.build_decimals()
ev, _ = P.build_events(dec, panel, st_set, None)

n = len(ev)
bad = int((~ev["pit_ok"]).sum())
print("① 真实事件表: %s 行 · pit_ok=False 的行数 = %d" % (format(n, ","), bad))
print("   entry_date > pub_date 的行数 = %d（与上面应当互余）"
      % int((ev["entry_date"] > ev["pub_date"]).sum()))

# 逐条验「构造本身保证了什么」
tdays = np.array(sorted(panel["date"].unique()))
pos = np.searchsorted(tdays, ev["pub_date"].values, side="right")
print("② 构造检查: searchsorted(side='right') 给出的 entry 是否【恒】> pub ? %s"
      % bool((tdays[pos] > ev["pub_date"].values).all()))
print("   ⚠ 这一行才是恒真的来源：side='right' 的定义就是「第一个严格大于」")

# ③ 喂靶：把 pub_date 挪到 entry_date 之后，表达式必须变假
probe = ev.head(5).copy()
probe["pub_date_bak"] = probe["pub_date"]
probe["pub_date"] = probe["entry_date"]          # 伪造：公告日 = 入场日
probe["pit_ok_forged"] = probe["pub_date"] < probe["entry_date"]
print("③ 喂靶（pub_date := entry_date）: pit_ok = %s"
      % probe["pit_ok_forged"].tolist())
assert not probe["pit_ok_forged"].any(), "⛔ 连喂靶都不变假 ⇒ 真写死了"
print("   ✅ 喂靶变假 ⇒ 表达式本身能红；红的**不可能**出现在真实通路上（见②）")

# ④ 反向：把 pub_date 挪到 entry_date 之前一天，必须为真
probe2 = ev.head(5).copy()
i = np.searchsorted(tdays, probe2["entry_date"].values, side="left") - 1
probe2["pub_date"] = tdays[np.clip(i, 0, len(tdays) - 1)]
print("④ 反向（pub_date := entry 前一交易日）: %s"
      % (probe2["pub_date"] < probe2["entry_date"]).tolist())
print()
print("⇒ ⭐ 结论：`pit_audit_pass` 在当前通路上【恒真】—— 它不是「通过了」，是【够不着】。")
print("   ⛔ 所以它**不能**充当「无前视」的证据；§14.5 的行业快照前视等真正风险【不在它的覆盖面内】。")
