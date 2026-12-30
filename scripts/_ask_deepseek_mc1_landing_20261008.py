# -*- coding: utf-8 -*-
"""问 DeepSeek（MC-1 落点 · 第三次）。

⚠ 为什么还要问：你前两次（12:26 / 12:35）对 MC-1 落点给的答案**互相冲突**，
   而且各自撞在一条硬约束上（第一次撞【schema 仍冻】，第二次撞【本仓禁手写测量】）。
   本轮带去的是**这一窗口新实测的两条事实**（N1 既有只读先例 / N2 MC-2 已把机读方向写进 metrics），
   请你在三条约束里点名【哪一条让】。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（MC-1 落点 · 第三次）。前两次你的答案互相冲突，且各自撞墙。
⛔ 请各选一个，不要视情况。

═══ 你前两次的答案（逐字）═══
· 第一次（12:26，`deepseek-mc1-shape-20261008.md`）Q3=(c)：
  「权威源 = MC-2 扩展后的 `factor_registry.record_verdict()` 机读记录；不是 `DEAD_EVIDENCE` 散文；
    不是 `factor_hypotheses` 原始表本身。`factor_hypotheses` 是证据/审计层，可以用来回填 registry，
    但消费者不直接读它。」同轮 Q4=(a)：「落点在 `factor_researcher.run()`；但先 `record_verdict`，再 append `preregistry`。」
· 第二次（12:35，`deepseek-mc2-mc4-20261008.md`）Q3=(c) 别的：
  「**以用户冻结面①为准：MC-1 落 `factor_library.FACTORS[*]` 代码，不碰 DB。**
    · `direction_class(name)` 的权威源 = `FACTORS[*]` 里的代码字段；源码持久化即可。
    · 不写 `factor_registry`，不加列；也不塞 `factor_hypotheses.metrics`。
    · `record_verdict()` 只负责 MC-2 的判决与方向输出，不承担 MC-1 持久化。」

⚠⚠ 这两条**不能同时成立**：第一条的权威源住在 `factor_registry`，而第二条说 ⛔ 不加列、⛔ 不碰 DB。

═══ 三条硬约束（我实测过，出处都在括号里）═══
H1 **冻结面①（用户逐字）**：「`factor_library.FACTORS[*]` 加 `direction_class` 枚举 + 一个非测试消费者（回测编排器）。」
H2 **冻结**：第六次解冻的「仍冻/仍红」逐字含「其它生产库 · 权限/schema」。
   实测：`factor_registry` 建在 `<EXCLUDED_DATA_ROOT>/database/market_data.db`（= 生产库，与 `factor_hypotheses` 同库）；
   表只有 5 列 `factor/state/since/note/updated_at`（实库 `PRAGMA table_info` 复核，50 行）
   ⇒ 存 `direction_class` **必须 ALTER TABLE 加列**。
H3 **本仓两条明文规矩**：①「人手维护的数必然腐烂 ⇒ 写命令别写数字」；
   ②「一个「刚做完」的测量是**时点量**不是**状态量** …… 把时点量写成状态 ⇒ 它一分钟内就变假」。
   ⇒ 手写 `direction_class` 字面量 = 把**会变的测量**固化进**定义文件**（对比 `FACTOR_DIRECTION` 是 a-priori = 设计决定，手写正当）。

⇒ H1+H2+H3 **字面上无解**：第一次的答案（权威源 = registry）撞 H2；
  第二次的答案（权威源 = `FACTORS[*]` 代码字段）撞 H3。

═══ 这一轮新实测的两条（可能给你第三条路）═══
N1 **`factor_hypotheses.metrics` 已经是这个仓【判决/死亡轴】的既有只读权威源，不是证据层的私产**：
   · `factor_researcher.dead_factors()`（:1009-1030）是**生产代码**，只读连接（`file:...?mode=ro`），逐字：
     `SELECT factor, direction, horizon_days, metrics FROM factor_hypotheses WHERE metrics IS NOT NULL`
   · 而 `factor_registry.py` 的**模块 docstring 自己**（:33）逐字写着：
     「`dead_factors()`(researcher:924) 读的是 `factor_hypotheses.verdict=FAIL`, **不读本表**」
   ⇒ ⭐ 你第一次的偏好「消费者不直接读 `factor_hypotheses`」**与这个仓既有的生产消费者相反**。
N2 **MC-2 已落地**（提交 `f860945b`，用户签字）：`_verdict` 现产出 `direction_signal`
   （`|te_t|>=2` 时按 `sign(te_ex)` 给 `+1`/`-1`，否则 `None`），而它经 `factor_researcher.py:672` 的
   `json.dumps(res, ensure_ascii=False, default=str)` **已经写进 `metrics`**
   ⇒ ⭐ **机读的方向测量已经存在，零新增写入、零 schema 改动。**
   ⚠ 但实库 `metrics.verdict` 有 **dict / 裸串两种历史形状**（17 行里 8 行是裸串，出处 = researcher:1030 的注释），
     唯一的 shape-tolerant 取值入口 = `family_wise.verdict_str`。

═══ 请你裁（各选一个条目，Q2 若与 Q1 无关请照答）═══
Q1（MC-1 落点 —— 上面三条约束**哪一条让**）：
   (a) **权威源 = `factor_hypotheses.metrics` 只读**（先例 N1），`factor_library.direction_class(name)` 做成派生访问器；
       ⇒ H1/H2/H3 三条**全满足**；代价 = **放宽**你第一次的「消费者不直接读 factor_hypotheses」偏好。
   (b) 照你第二次的字面：`direction_class` 作为**代码字段**落 `factor_library`（源码持久化）；
       ⇒ 满足 H1/H2；代价 = 撞 H3（把测量固化成常量）。
   (c) 向**用户**申请一次 schema 例外（给 `factor_registry` 加一列），照你第一次的形状落地。
   (d) 别的（请点名）。

Q2（历史行怎么办 —— 这是**口径边界**，不是我能自定的）：
   `direction_signal` 在所有**历史** `metrics` 行上都**不存在**（今天才进代码），而实库里还有 8/17 行
   `verdict` 连 dict 都不是（裸串）。⇒ 派生访问器对这些行该回什么？
   (a) 回 `None`（= 未测/无方向，⛔ 不冒充）；
   (b) 回 `near_zero`（= 按「非显著」兜底）；
   (c) 别的（请点名）。
   ⚠ 这一问与 `factor_researcher._row_bc_class` 的守卫同族，那个守卫 docstring 逐字：
     「⚠ 这是「零对象 vs 测了没翻」不混淆的**唯一**关口 …… **绝不能**因「没有 zero 标记」就倒推成「已测」
      —— 那正是本模块要防的**假阳性（把未测量报成已测量）**。」
"""


def _key() -> str:
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
            return k
    return ""


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 2
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({
            "model": "deepseek-v4-flash",
            "messages": [{"role": "user", "content": Q}],
            "temperature": 0,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    rc = ch.get("reasoning_content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if len(c) < 400 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc1-landing-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · MC-1 落点（第三次）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc1_landing_20261008.py`（⛔ 未含任何凭据）。\n"
        "> ⚠ 为什么要第三次：前两次（12:26 / 12:35）对 MC-1 落点的答案**互相冲突**，\n"
        "> 且各自撞一条硬约束 —— 第一次撞【schema 仍冻】，第二次撞【本仓禁手写测量】。\n"
        "> 本轮带去两条新实测：N1 `factor_hypotheses.metrics` 已是既有**只读**权威源\n"
        "> （`dead_factors()` 生产只读消费者 + `factor_registry.py:33` 自述「不读本表」）；\n"
        "> N2 MC-2 已把 `direction_signal` 写进 `metrics`（零 schema 改动）。\n"
        "> 请顾问在三条约束里点名【哪一条让】。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
