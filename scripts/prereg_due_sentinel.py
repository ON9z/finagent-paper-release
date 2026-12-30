# -*- coding: utf-8 -*-
"""研究预注册的**到期点**哨兵 —— 让「还差多少个交易日」每会话可见，到期即报警。

## 为什么要这个东西（⚠ 一句话：一个声明得很清楚、但没有任何东西会提醒的日期）

`scripts/prereg_flow_chase_correction.py` 逐字写着
  `"data_insufficiency_threshold": "未来交易日 <466(main) 只记录不判定; 满 466 一次性判定(a)"`
  `"binding": "… 取更长 main 466 交易日 ≈1.9 年 (2026-09-14 起 **≈2028-08**)"`

⚠ **实测**：全仓搜那个键名 = **1 处**（就在定义它的那个文件里）⇒ ⭐ **没有消费者**；
`src/agent/forward_shadow_gate.py:31` 只是**在 docstring 里引了那句话**。
⇒ ⭐⭐ **所以这条规则是【声明】，⛔ 不是【强制】**：
  距今还有 **≈2 年**，而**唯一记得它的是一个 .py 里的字符串常量** ——
  同族于本仓反复出现的「**接了线但从未被看见**」，⚠ 更糟的是**它连"线"都还没有**。

## ⭐ 设计上的一个关键取舍（⛔ 别把它读成缺陷）

- **触发条件是【精确】的**：`已过交易日 >= 466` ⇒ ⭐ 只用本仓日历就能算，**不需要任何预测**
- **「还有多久」是【估算】**：本仓日历上界只到 **2026-12-31**，
  `add_trading_days(d0, 466)` 会**响亮地**抛 `ValueError`（⚠ 这是好设计，不是 bug）
  ⇒ 所以 ETA 按**已观测速率**投影，⭐ 且**在输出里逐字标明它是估算** ✓

## 用法

```
python scripts/prereg_due_sentinel.py            # 报告（⛔ 不改任何东西）
python scripts/prereg_due_sentinel.py --strict    # 有到期 ⇒ 退出码 1
python scripts/prereg_due_sentinel.py --selftest  # 双向喂靶（⚠ 必须红/绿各一次）
```

⚠ **只读**：不写库、不写文件、不改任何配置。
"""
from __future__ import annotations

import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

# ── 登记面（⚠ 每一项必须给出处；⛔ 不许凭记忆填）────────────────────────────
PREREGS: list[dict] = [
    {
        "key": "flow_chase_correction_main",
        "start": "2026-09-14",
        "need": 466,
        "unit": "交易日",
        "what": "main 净流入修正（判据 (a)）—— 满 466 交易日「一次性判定」",
        "source": "scripts/prereg_flow_chase_correction.py:55（`data_insufficiency_threshold`）"
                  " · :45（`binding` 逐字「(2026-09-14 起 ≈2028-08)」）",
        "owner": "用户裁决（⚠ 到期时要做的是一次【判定】，不是自动动作）",
    },
]

# ⚠ 下界：登记表不得为空（⛔ 防「一条都没有 ⇒ 静默通过」）
MIN_PREREGS = 1


class _Cal:
    """薄封装：把本仓日历的**抛错**变成**可读的状态**（⛔ 不让它静默）。"""

    def __init__(self):
        self.cal = None
        self.err = ""
        try:
            from src.utils.calendar import get_calendar
            self.cal = get_calendar()
        except Exception as e:                      # noqa: BLE001
            self.err = "%s: %s" % (type(e).__name__, e)

    def ok(self) -> bool:
        return self.cal is not None

    def elapsed(self, start: datetime.date, today: datetime.date) -> int:
        """已过交易日（⚠ 精确：只用日历，⛔ 不投影）。"""
        return int(self.cal.trading_days_count(start, today))

    def per_year(self, year: int = 2025) -> float:
        """**已观测**的年化交易日数（⚠ 取一个**已过完**的年份，⛔ 不猜）。"""
        return float(self.cal.trading_days_count(datetime.date(year, 1, 1),
                                                datetime.date(year, 12, 31)) + 1)


def evaluate(cal: _Cal, today: datetime.date) -> dict:
    """返回 {rows: [...], due: [...], err: str} —— ⭐ 纯函数，便于喂靶。"""
    if not cal.ok():
        return {"rows": [], "due": [], "err": cal.err}
    rows = []
    for p in PREREGS:
        start = datetime.date.fromisoformat(p["start"])
        done = cal.elapsed(start, today)
        left = p["need"] - done
        eta = None
        if left > 0:
            rate = cal.per_year()
            # ⚠ 估算：按【已观测】的年化交易日数投影 ⇒ ⭐ 必须标成估算
            eta = today + datetime.timedelta(days=round(left / rate * 365.25))
        rows.append({"key": p["key"], "what": p["what"], "start": start, "need": p["need"],
                     "done": done, "left": left, "eta": eta, "rate": cal.per_year(),
                     "source": p["source"], "owner": p["owner"],
                     "due": left <= 0})
    return {"rows": rows, "due": [r["key"] for r in rows if r["due"]], "err": ""}


def report(res: dict) -> int:
    print("=" * 72)
    print("📌 研究预注册到期哨兵（只读）—— 「还差多少个交易日」")
    print("=" * 72)
    if res["err"]:
        # ⚠ 失败**不静默**：跑不成 ≠ 没问题（本仓铁律）
        print("  ⚠️⚠️ **哨兵没跑成**（%s）—— 这是「没有传感器」，⛔ 不是「一切正常」" % res["err"])
        print()
        return 2
    if not res["rows"]:
        print("  ⚠️⚠️ **登记表为空** —— 那不是「没有到期项」，是**这道哨兵失效了**")
        print()
        return 2
    for r in res["rows"]:
        if r["due"]:
            print("  🔔 **已到期**：%s" % r["what"])
            print("     起点 %s · 需要 %d 个交易日 · **已过 %d** ⇒ ⭐ 应**一次性判定**"
                  % (r["start"], r["need"], r["done"]))
            print("     ⚠ 归谁：%s" % r["owner"])
        else:
            print("  ⏳ %s" % r["what"])
            print("     起点 %s · 需要 %d 个交易日 · 已过 **%d** ⇒ 还剩 **%d**"
                  % (r["start"], r["need"], r["done"], r["left"]))
            print("     预计到期 ≈ **%s**（⚠ **估算**：按已观测 %.0f 交易日/年投影，"
                  "⛔ 不是日历事实 —— 本仓日历上界只到 2026-12-31）"
                  % (r["eta"].isoformat(), r["rate"]))
        print("     出处：%s" % r["source"])
    print()
    if res["due"]:
        print("  ⚠ 有 %d 项已到期 ⇒ ⭐ 到期的动作是【一次性判定】，⛔ 本哨兵**不自动判定**。"
              % len(res["due"]))
    else:
        print("  ✅ 无到期项（⚠ 这是「还没到」，⛔ 不是「不用管」）")
    print()
    return 1 if res["due"] else 0


def selftest() -> int:
    """⭐⭐ 双向喂靶：**已知该红的必须红、已知该绿的必须绿**（⛔ 不只看一侧）。

    ⚠ 用**真的日历** + **两个人造登记项**（一个起点远在过去 ⇒ 必到期；一个起点=今天 ⇒ 必未到期）。
    """
    cal = _Cal()
    if not cal.ok():
        print("⛔ 自证跑不了：日历打不开（%s）" % cal.err)
        return 2
    today = datetime.date.today()
    global PREREGS
    keep = PREREGS
    try:
        PREREGS = [
            {"key": "BAD_DUE", "start": "2020-01-02", "need": 10, "what": "坏样本·必到期",
             "source": "selftest", "owner": "selftest"},
            {"key": "GOOD_NOTDUE", "start": today.isoformat(), "need": 466,
             "what": "好样本·必未到期", "source": "selftest", "owner": "selftest"},
        ]
        res = evaluate(cal, today)
        due = set(res["due"])
        print("喂了两个样本 ⇒ due = %s" % sorted(due))
        assert due == {"BAD_DUE"}, (
            "⛔ 分类器错了：期望只 {BAD_DUE} 到期，实际 %s" % sorted(due))
        # ⭐ 反向：好样本必须【不】在 due 里（⚠ 单独断言，⛔ 不靠上面那句顺带）
        assert "GOOD_NOTDUE" not in due, "⛔ 好样本被判成到期了"
        # ⭐ 再反向：把 need 调成 0 ⇒ **两条都该到期**（⚠ 证明 due 不是恒为空/恒非空）
        PREREGS[1]["need"] = 0
        res2 = evaluate(cal, today)
        assert set(res2["due"]) == {"BAD_DUE", "GOOD_NOTDUE"}, (
            "⛔ 把 need 调成 0 后两条都该到期，实际 %s" % sorted(res2["due"]))
        print("✅ 自证通过（三个方向：坏样本红 · 好样本绿 · 边界翻转）")
        return 0
    finally:
        PREREGS = keep


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    assert len(PREREGS) >= MIN_PREREGS, "⛔ 登记表为空（下界 %d）" % MIN_PREREGS
    res = evaluate(_Cal(), datetime.date.today())
    rc = report(res)
    return rc if "--strict" in args else 0


if __name__ == "__main__":
    raise SystemExit(main())
