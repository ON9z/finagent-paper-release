# -*- coding: utf-8 -*-
"""⚠ **薄壳**（2026-11-02 起）：真正的实现在 `scripts/_auto_path_census.py`。

为什么留这个文件而不是删掉：
  - `build_premise_recheck.py` 按 `family_carrier_check.table_rows(car)` 这一句调用它
    （准则 32：报告里的数字必须由**量它的那个函数**直接产出，⛔ 不许人手抄）。
  - 而 8 类载体的**唯一实现**必须只有一份 —— 否则两份会各自漂，
    2026-11-02 实测就漂过一次：本文件旧版漏了 5 个 `.ps1`（`_fcup_win_*.ps1`）
    且旧版靠一份导出的 JSON 快照，其中 `FinAgent_FuturesMinute` 的两个 action
    被 `;;` 拼在一起过一次，⛔ 不保证以后还拼。

⚠ 本文件**只保留**这个族自己的东西：23 条的 `FAMILY` 标记表。
  载体展开 / 扫描 / 计数全部转调 `_auto_path_census`。
用法：`python -X utf8 scripts/family_carrier_check.py`
⚠ 2026-11-02 team-lead 裁决：本文件由 `docs/anchor/closure-20261102/_tmp/` **移到** `scripts/`（薄壳，⛔ 不接任何自动通路）。
⚠ 2026-11-02 盘上状态：本文件是**未跟踪新文件**（`git status --porcelain` 里 `??`）——
  收尾时要么**单独按路径** `git add scripts/family_carrier_check.py`，要么明确不留；
  ⛔ 不要让一次 `git add scripts/` 把它**顺带**卷进无关提交（同族：提交前必看 `git diff --cached --name-only`）。
"""
from __future__ import annotations

import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[1]  # → C:/Users/<USER>/finagent
sys.path.insert(0, str(_ROOT / "scripts"))
import _auto_path_census as _A  # noqa: E402

# 每条：id -> (标记列表, 说明)。标记按**字面**子串匹配（ASCII 大小写不敏感）。
FAMILY = {
    "A41":  (["nature"], "nature 断言是否上了通路"),
    "A71":  (["industry", "delist", "report_date"], "退市/行业口径优化是否落地"),
    "A70":  (["预注册"], "两件设计项是否立预注册"),
    "A114": ([], "⚠ 条目原文只说「该条」—— 无独立标记，见格内正文"),
    "N6":   (["or 0"], "「哪一类 or 0 算缺陷」有无判据"),
    "57":   (["750"], "750 轮转分批"),
    "A142": (["41/58"], "两个口径是否上通路"),
    "A143": (["margin", "σ"], "margin/σ 判决行有无强制"),
    "A145": ([], "⚠ 证据写「内 0 命中」但**没写标记**（原句无标记）"),
    "A146": (["906", "去重率"], "三个数是否固定上通路"),
    "A147": (["ICC", "design effect"], "ICC / design effect 判据"),
    "A149": (["条款分桶", "对照"], "条款分桶/对照"),
    "A157": (["单变量"], "单变量臂"),
    "A158": (["三句"], "三句"),
    "A159": (["探索"], "探索标签"),
    "A160": (["预注册"], "预注册"),
    "A161": (["13/14"], "13/14"),
    "W62":  (["generated_at"], "generated_at 字段"),
    "A148": (["enum", "enumerates"], "受约束参数是否配 enum"),
    # ---- 以下 3 条已在 §8.2 重写过证据；本表为同一把尺子的复现 ----
    "O4":   (["LastTaskResult"], "计划任务返回码有无消费者（§8.2）"),
    "17":   (["pre_gate_signals"], "pre_gate_signals 新鲜度判据（§8.2）"),
    "A141": (["含口径罚分"], "措辞禁令 −12 必带「含口径罚分」（§8.2）"),
    "27":   (["SCHEDULE", "EVENT_BUDGET_MIN"], "调度表元素数（AST 口径，非本族写法）"),
}

# 转调（保持旧调用形状）
read = _A.read_text
scan = _A.scan
short = _A.short
hits_by_class = _A.hits_by_class


def carriers():
    """→ 8 类载体的 dict（旧签名）。⚠ 任一类读不出来 ⇒ rc=2，⛔ 不折成 0。"""
    car, bad, _src = _A.carriers()
    if bad:
        print("判不了（family_carrier_check 薄壳）：")
        for b in bad:
            print("  -", b)
        raise SystemExit(2)
    return car


def table_rows(car):
    """→ [(id, 标记, 命中摘要, 落点摘要)]；供 build_premise_recheck.py 直接写表。"""
    return _A.table_rows(FAMILY, car)


def main(argv=None):
    return _A.main(argv if argv is not None else ["--marker", "backlog #80", "--marker", "concept_board"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
