# -*- coding: utf-8 -*-
"""问 DeepSeek（第六轮 · MC-2 的落法与你的 Q2(a) 实测冲突）：

你第五轮 Q2 裁「MC-2 只改闸①；正显著绿且 direction=+，负显著绿且 direction=−」。
我照办前先量了爆炸半径 —— **三条独立通路同结论：只改闸① 的判决翻转数 = 0，且上界也是 0**。
⇒ 「负显著绿」按你的落法**实现不了**。请你重裁。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第六轮）。你第五轮 Q2 裁了 MC-2 的落法（逐字）：
「**(a) 只改闸①；BH(q=0.10) 明确记为未做/零对象；不自建 sweep。** 落法：闸①：
`te_ex > 0 and abs(te_t) >= 2` 改为 `abs(te_t) >= 2`；方向：按 `sign(te_ex)` 宣布…
必须保留"已知样本喂靶"：**正显著绿且 direction=+，负显著绿且 direction=−**，不显著红，
边界 `|t|=2` 按定义锁死。」

⛔ 我没有直接照做，而是**先去量了爆炸半径**。结果与你的落法冲突。下面全部可复核。

═══ A. 三条独立通路，同一结论：只改闸① 的判决翻转数 = 0 ═══

**通路①（真数据 · 42 行）**：`reverify_factors.json`（14 因子 × h5/10/20，一手）。
  |t|>=2 的行 = 12（负 7 / 正 5）。这 12 行上：闸① 过 5/12 · **闸② 过 0/12** · **闸⑦ 过 0/12**。
  ⇒ 7 个显著为负的行，**7/7 同时栽在闸②**（`te_net > 0` 为假）。

**通路②（真数据 · 99 行，更大的分母）**：`scripts/_nw_t_rerun_results.jsonl`。
  闸① FAIL 89/99 · 闸② FAIL 95/99 · 闸⑦DSR FAIL 98/99。
  ⭐ **同时过 ①②⑦ 的行 = 1 行**（`smart_analyst high h=5`），而它**本来就过闸①**（它是唯一 NARROW）。
  ⇒ 改闸① 后：那 89 行里没有任何一行能翻绿（其余闸挡住）⇒ **翻转数 0，且上界也是 0**。

**通路③（合成喂靶，直接喂给 `_verdict`）**：`logs/tmp/_feed_verdict_probe.py`。
  · 造一个逐闸全绿的样本 ⇒ **verdict=PASS，failed=0** ⇒ 判据有下界（⛔ 不是恒红）✓
  · 把同一样本**整条序列反向**（均值/t/skew 翻号，std/kurt/sfc/置换 p 不变）——
    这才是一个「显著为负」因子的真实形状 ⇒ 挂 **3 道闸**：
      ✗ test超额>0且|t|>=2          （闸①，单边 —— 你要改的那条）
      ✗ test动态成本后净超额显著为正(net_t>=2)   （闸②，**也是单边**：`te_net > 0`）
      ✗ DSR>=0.95(去膨胀,T=45)      （闸⑦，**符号耦合**：`sr = te_ex/excess_std` 带符号）
  ⇒ ⭐ **改完闸①，它仍挂 2 道闸，verdict 仍是 FAIL** ⇒ 你要的「负显著绿」**落不了地**。

═══ B. 为什么闸②⑦ 也是单边的 —— 源码逐字（⛔ 非转述）═══
· 闸① `src/agent/factor_backtester.py:1139` = `te_ex > 0 and abs(te_t) >= 2`
· 闸② `:1144-1146` = `te_net is not None and te_net > 0 and te_net_t is not None and te_net_t >= 2`
  它的 docstring（`:1140-1141`）自述：「成本闸门 = 动态成本后净超额**显著为正**(net t>=2)」。
· 闸⑦ `:1157-1162` = `sr = te_ex / te_std` → `_deflated_sharpe(sr, n_eff, skew, kurt, T)` → `dsr >= 0.95`。
  `_deflated_sharpe`（`:325-347`）= `Φ((sr − expected_max)/√sr_var)`；sr<0 ⇒ 必 ≈0 ⇒ 必挂。
  ⚠ 且 `sr_var = (1 − skew·sr + (kurt−1)/4·sr²)/(n−1)` —— **skew 也带符号**，
  所以「取 |sr|」**⛔ 不等于**「反转后因子的 DSR」；精确的反转式是 `_deflated_sharpe(-sr, n, -skew, kurt, T)`。
· 闸③ `:1147`（`(te_ex>0)==(tr_ex>0)`）、闸④（符号一致率）、闸⑤（置换 p，本就双侧）—— **符号无关**，两向都过。

═══ C. 外部材料（⚠ 通路台账：wigolo search 池塌了 = 1/5 引擎健康、返回的是无关词典页；
   已换第二条通路「内置搜索」复核，⛔ 不把「搜不到」写成「没有」）═══
① **DSR 按构造就是带符号的**。`ml4t/diagnostic` 的 DSR 文档逐字：`DSR = Φ((SR̂ − SR₀)/√V[SR̂])`，
   `V[SR̂] = (1/T)(1 − γ₃·SR₀ + (γ₄−1)/4·SR₀²)`；`deflated-sharpe`(PyPI) 逐字：
   「**A negative DSR means the expected maximum Sharpe from random chance alone exceeds your observed
   Sharpe**」⇒ ⛔ 负 SR 得到低 DSR 是**定义如此**，⛔ 不是 bug。
② **符号翻转是一次新的试验，要计数**。同一文档逐字：「**Every parameter variation, feature combination,
   and lookback period counts as a trial**」⇒ 「把因子反过来再测一遍」是一个**新配置**。
③ **DSR 常是那条真正卡死的闸**。检索到的 2026 预印本《Twelve Rejections》报告：某残差动量因子
   t=2.017 **过了它预注册的 t 阈值 2.0**，**却被 DSR 闸否掉**（「accounts for the number of
   configurations tried, **not the t-statistic**」）。⚠ 与本仓吻合：上面 99 行里 **DSR FAIL 98/99**。

═══ D. 由此产生的冲突（⚠ 这才是要你裁的）═══
你的落法要「**负显著绿**」，而按 A/B，那要求**同时**把闸②和闸⑦ 也改成双侧。
而 C② 说：把因子反过来是一个**新试验**，该走**新的预注册 + 自己的试验计数**，
⛔ 不该由**原假设的那道闸**免费发给它一个「绿」。
⇒ ⭐ **你的 Q2(a) 与外部材料在根上不一致**：一个要「原闸发绿」，一个要「新假设另算」。

═══ 请你重裁（⛔ 请各选一个，不要视情况）═══
Q6（MC-2 的落法形状）：
  (a) **只宣布方向，⛔ 不动任何闸**：11 道闸**一字不改**；`_verdict` 的输出**新增**一个字段
      （例：`"direction_signal": +1/-1/None`，= `sign(te_ex)` 当 `|te_t|>=2` 否则 None）。
      爆炸半径 = **0**（已实测）。MC-1 消费它。⚠ 但这**偏离**用户冻结面②的字面（「判决闸由单边改为双侧」）
      ⇒ 需一次**冻结面订正**，或你裁「冻结面② 的『双侧』指的是 BH 的 p 值本就双侧、『宣布方向』就是这个字段」。
  (b) **闸①②⑦ 三处一起改双侧**（要「负显著绿」就得这样）：
      闸①→`abs(te_t)>=2`；闸②→`abs(te_net_t)>=2`（并请裁**是否还要求 sign 与 te_ex 一致**）；
      闸⑦→`_deflated_sharpe(-sr, n, -skew, kurt, T)`（精确反转式）。请**明写爆炸半径可接受**
      （实测：42 行上闸②会新过 7/12、99 行上至少 89 行的失败门从 3 减到 2）。
  (c) 别的（请点名）。

Q7（「按符号宣布方向」的**权威源**是哪个）：
  (a) 读 `res["test"]["excess_t"]`（回测器**自己的**统计量，与闸① 同一个输入）—— 我认为这是**一手测量**；
  (b) 你第五轮 Q5 逐字说「只能从 `res['test']['excess_t']` 的符号自行推导 = **又一个自编尺子**」——
      若你仍这么看，请**点名**权威源是谁；
  (c) 别的（请点名）。

Q8（反转候选要不要计入试验数 T）：
  按 C②「每个变体都算一次试验」，MC-1 生成的**反向候选本身**是不是一个**新的 trial**
  ⇒ 是否要 `DSR_N_TRIALS` 或该候选的 `n_trials` **加一**？(a) 要（请点名加在哪一层）；
  (b) 不要（请说明为什么反转不算新试验）；(c) 别的。

Q9（若你选 Q6(a)）：**谁**有权把用户冻结面② 从「判决闸改双侧」订正为「判决闸不动 + 宣布方向」？
  (a) **必须问用户**（冻结面是用户批的，⛔ advisory 改不了）；
  (b) 你（顾问）**已可裁定**它是同一件事的措辞澄清，⛔ 不需问用户；
  (c) 别的（请点名）。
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
           / "deepseek-mc2-conflict-20261008.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "# DeepSeek 顾问 · 第六轮（MC-2 落法与 Q2(a) 的实测冲突）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc2_conflict_20261008.py`（⛔ 未含任何凭据）。\n"
        "> A 三条独立通路：只改闸① 的判决翻转数 = **0**（真数据 42 行 / 真数据 99 行 / 合成喂靶）；\n"
        "> B 闸②⑦ 也是符号耦合的（源码逐字）；\n"
        "> C 外部：DSR 按构造带符号（`deflated-sharpe` 逐字「negative DSR…」）、符号翻转是一次新试验；\n"
        "> D 冲突：Q2(a) 要「负显著绿」，而那要求连带改闸②⑦，与 C② 矛盾。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
