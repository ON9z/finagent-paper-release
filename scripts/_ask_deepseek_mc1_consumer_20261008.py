# -*- coding: utf-8 -*-
"""问 DeepSeek（MC-1 消费者半 · 第五次）：你自己在两轮里给过**两个不能同时成立的**落法。

轮6 Q4=(a)：「落点在 `factor_researcher.run()`；但先 `record_verdict`，再 append `preregistry`。
              `parent_id` 条件必填，链式哈希才安全。」
轮7 Q1=(a)：「权威源 = `factor_hypotheses.metrics` 只读 … `factor_registry` 不加列、**不写**；
              `record_verdict()` 仍只管 MC-2。」
⇒ ⚠ 轮6 那条链的**第一步**（写 `factor_registry`）住在 `market_data.db` = **生产库**，
   而解冻条的「仍冻/仍红」逐字含「**其它生产库**」⇒ 轮7 已把它拆掉。
⇒ 那么「反向预注册候选」这一步**还剩什么形状**，我要你点名。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（MC-1 消费者半 · 第五次）。⛔ 请各选一个，不要视情况。本轮只问**消费者那半**。

═══ 背景：三条【一手读到的】事实 ═══
F1 ⭐ **用户冻结面①的逐字**（`docs/decision-mc-1to4-20261008.md:29-30`）：
   「加 `direction_class` 枚举，**消费者 = 回测编排器**：读到 `reversed_significant`
     就自动生成带 `parent_id` 的反向**预注册候选**；组合/风险层只消费**已过验证**的反向标签。」
   它的**做完判据**（:33-35）逐字：「…**且有一个非测试的消费者真的读它** —— ⛔ 只加字段不算
     （**接线 ≠ 生效**：量的是「它真的出现在被消费的**输出**里了吗」，⛔ 不是「它跑了」）。」
F2 ⚠⚠ **`preregistry` 的 `_REQUIRED`（`:54`）里有 3 个字段，而该模块自己的 docstring 逐字说它们是
   「人工承诺, 非自动验证」**：
     · `construct_semantics`（构念语义·人话）
     · `construct_impl_check`（「代码逐行对照语义的核对记录 **+ 核对人** + 结论」）
     · `construct_data_check`（「抽样手工核对 3-5 个 + 结果」）
   ⇒ ⭐ **一个自动循环【无法诚实地】填这三个字段** —— 它们按定义要人。
   ⚠ 而 `append()` 对空值是**硬拒**（`missing = [k for k in _REQUIRED if not entry.get(k)]` ⇒ raise）。
   ⚠ 且它是 **append-only + 链式哈希**（`docs/v3-preregistry.jsonl` 实测 **6 条** + `.chainhash`），
     `verify()` 重算整链 ⇒ 多一个写者 = 多一个能把链写断的人。
F3 ⚠ **你自己轮7 Q1=(a) 已把轮6 那条链的第一步拆了**（`record_verdict` ⇒ 写 `factor_registry`，
   而那是生产库 ⇒ 解冻条「仍冻」含「其它生产库」）。⇒ 轮6 的
   「先 `record_verdict`，再 append `preregistry`」**今天无法整条执行**。

═══ 请你裁（各选一个）═══
Q1（**反向候选落在哪**）—— 用户的字面是「生成带 `parent_id` 的反向**预注册候选**」，
   而 `preregistry.append()` 是**登记本身**（不是「候选」），且它的 3 个必填是人证：
   (a) **直接 append 进 `preregistry`**，那 3 个人证字段由循环**自动填占位串**
       （如 `"auto_generated: 待人工补核"`）⇒ ⚠ 代价：**往链上写假的「人工核对记录」**，
         而 `verify()` **只验哈希、验不出内容假** ⇒ 事后无法与真核对区分。
   (b) **落到一个独立的候选队列**（新文件，如 `docs/reverse-candidates.jsonl`，带
       `parent_id`/`source="sign_flip"`/`direction=-原方向`/原行 id），
       **由人**把它提升成正式 `preregistry` 登记 ⇒ ⭐ 与用户字面「**候选**」一致，
       且不伪造人证；代价 = 「自动生成」的**终点是候选**，⛔ 不是登记。
   (c) 别的（请点名）。
Q2（**候选生成之后，下一步谁做**）：
   (a) **只记录**（record-only），⛔ 不自动回测、⛔ 不自动加 trial 数 —— 与人审才接线的现行纪律一致
       （生成循环现在就是 `record-only, 人审才接线`）；
   (b) **自动拿去跑回测/过闸**（你轮5 Q8 逐字：「MC-1 生成反向候选并拿去跑回测/过闸，**算新 trial**」）
       ⇒ ⚠ 代价：那是**自主计算 + 一次 trial 计数写入**（`factor_trial_count.json`）；
   (c) 别的（请点名）。
Q3（**只问一句，答 yes/no + 一句理由**）：今天的实库状态下（17/17 行都没有 `direction_signal`
   ⇒ 按你轮8 Q4=(a) 访问器对**每一行**都回 `None`），用户那条做完判据
   「**量的是「它真的出现在被消费的输出里了吗」**」**能算满足吗**？
   ⚠ 我的读法：能 —— 因为**出现在输出里的值就是 `None`**（= 诚实的零对象），
     而判据要的是「**通路真的接了、值真的流过去了**」，⛔ 不是「值必须非空」。
     ⚠ 若你判**不能**，请点名「那要等到什么条件」。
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
    # ⚠ 2026-10-08 实测校准: 原写 400 ⇒ **把一份【完整】的强制选择答案(368 字符, finish=stop)
    #   判成空响应**, 差点静默丢掉 —— 那个 400 是我没量就挑的数。强制选择类答案天然短。
    #   ⇒ 真判据是 `finish == "length"`(截断); 长度只当下限防线, 且下限按【最短合法答案】定。
    if len(c) < 120 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc1-consumer-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · MC-1 消费者半（第五次）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc1_consumer_20261008.py`（⛔ 未含任何凭据）。\n"
        "> ⚠ 为什么要问：顾问**自己**在轮6 Q4=(a) 与轮7 Q1=(a) 给了**两个不能同时成立**的落法 ——\n"
        "> 轮6 那条链的第一步（写 `factor_registry`）住在**生产库**，而解冻条「仍冻/仍红」逐字含「其它生产库」，\n"
        "> 轮7 已把它拆掉 ⇒「反向预注册候选」这一步的**形状失去定义**。\n"
        "> 另带去：`preregistry._REQUIRED` 的 3 个字段被该模块**自己**称为「人工承诺, 非自动验证」\n"
        "> ⇒ 自动循环**无法诚实填写**，而 `append()` 对空值硬拒。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
