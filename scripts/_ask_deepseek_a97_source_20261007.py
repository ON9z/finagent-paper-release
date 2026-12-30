# -*- coding: utf-8 -*-
"""A97 回补的【源口径】裁决 —— 用户逐字说「从东财重取覆盖」，而一手实测说窗内是新浪。

落盘：docs/audit-20261005/deepseek-a97-source-20261007.md
⚠ 只打印 key 长度，⛔ 不打印值；提问不含凭据、不含账本正文。
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ENV = {}
for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")

Q = r"""# 0. 你的角色

资深量化数据工程顾问。**只回答「用哪个源」这一个裁决 + 它下面的两个子形状**，
⛔ 不要复述我的话、⛔ 不要客套、⛔ 不要给「先调研一下」这类不可执行的建议。结论要能被一行 SQL 验证。

# 1. 背景（一句话）

单人维护的 A 股量化仓。表 `money_flow_daily(symbol,date,main_net,super_large,large,medium,small)`，
五列都是**占成交额的百分比(%)**，不是金额。

# 2. 事实（全部一手实测，2026-10-07，可复跑）

**(A) 窗口内这一列的实际来源 = 新浪 lscjfb。**
取 `date>='2026-05-01'` 的 104 个交易日、3 只票（000001 / 000002 / 600519）：
- 与**新浪 lscjfb** 复算比：**312/312 行逐列精确相等**；
- 与**东财 fflow/kline**（净额 ÷ stock_daily.amount × 100）比：**0/312 相等**，且大量**反号**
  （例 000001 2026-05-06 库 `(-10.81,-10.23,-0.58,-1.61,-0.12)` vs 东财算 `(2.97,0.22,2.75,2.82,-5.80)`）。

**(B) 写者是仓内脚本 `backfill_money_flow_sina.py`**（mtime 2026-09-02），它的 `store()` 逐字：
`main_net=(r0_net+r1_net)/amount*100 ; super_large=r0_net/amount*100 ; large=r1_net/amount*100 ;
medium=r2_net/amount*100 ; small=r3_net/amount*100`（`amount` 取 `stock_daily.amount`）。

**(C) 那个脚本的 docstring 逐字写着这次口径选择的理由（2026-08-23/09-02 的既有裁决）：**
> 背景/根因 (2026-08-23): 东财 push2his 对住宅 IP 有连接级风控, 每 ~10 分钟只放行 1 次请求
> (实测 2 并发即重新封禁、串行第一只也被断连), **6841 只回补不可行**。新浪 lscjfb 端点未被封…
> ⚠️ 定义差异: 新浪主力定义与东财不同(阈值不同), 值会略有差异(实测 600519 新浪主力 -19.1% vs 东财 -13.9%)。
> **但对每周重训的模型, 一致性(全表同一来源)比「与东财数值对齐」更重要。**
> 故本脚本默认 `--clear` 清空旧东财残值, **全表统一为新浪定义**。

**(D) 今天要修的那 18,147 行**（`date>='2026-05-01'` 且「口径≠DECIMAL」，DECIMAL=出现了真实小数）：
本仓有个纯函数按**形状**判口径，`DECIMAL` 的语义**只等于「确定不是整百分点」**，
⛔ **不声称来源**（这是它 docstring 逐字声明的）。这 18,147 行就是**窗口内没被新浪 lscjfb 覆盖到**的残行，
形状是「三列全 0」或「整百分点」。

**(E) 可补率：**我正跑一份全量 dry-run（新浪 lscjfb 重算，只读未写库），约 35 分钟，
**结果还没出来**。我已知的小样本：120 只代码里只有 15 行可写。⇒ **Q1/Q2 的裁决请不要依赖这个数**；
若你认为它必须先有，请明确说「等这个数」，⛔ 不要猜。

**(F) 那 18,147 行的分母可用性（实测）：**
- **12,148 行（67%）** 在 `stock_daily` 里有同日 `amount>0` ⇒ 可换算；
- **5,999 行（33%）** 在 `stock_daily` 里**没有该 (code,date) 行** ⇒ **没有分母就换算不出百分比**。
  这 5,999 行的代码前缀集中在 15(深ETF)/00/60/30/51。
  ⚠ 但我实测新浪 lscjfb **自带** `netamount`（总净额，元）与 `ratioamount`（= netamount/amount，比例），
  且 `netamount = r0_net+r1_net+r2_net+r3_net` **精确成立**（逐行核过）。
  验证：000004 2026-06-23 `netamount=-1575771.22 / ratioamount=-0.213118 = 7,393,898.6`
  而 `stock_daily.amount = 7,393,898.64`（相对误差 ~6e-9）。600519 2026-09-30 同法得 4.7976e9 vs
  `amount=4.7935e9`（**相对误差 8.6e-4**，因 `ratioamount` 只给 ~7 位有效数字）。

**(G) 用户的逐字指令是：「把 date>='2026-05-01' 且口径≠DECIMAL 的 18,147 行【从东财重取覆盖】」。**
用户随后又说「维持『要回补』」。

# 3. 我要你裁的（请逐条给结论，⛔ 不要给选项菜单让我挑）

**Q1（主裁决）：这 18,147 行该用哪个源覆盖 —— 东财，还是新浪 lscjfb？**
我倾向**新浪 lscjfb**，理由是：① 窗口内其余 685,540 行是新浪口径，用东财就在**同一列里混两套厂商定义**，
且这个混源状态**没有任何现存闸能看见**；② 仓里 2026-09-02 已经明文裁决过「一致性 > 与东财对齐」；
③ 东财 push2his 对住宅 IP 是连接级风控（我 2026-10-07 重测仍是：Python urllib/requests 被连接层拒绝，
只有 curl 通），6841 只不可行。
**请你判：我的理由成不成立？有没有我漏掉的反向理由（例如「该列的下游消费者其实期望东财定义」）？**
以及：如果结论是新浪，**用户那句「从东财重取」我该当作「源标签写错了、意图是修好这列」直接执行，
还是必须回去再点名一次？**（本仓有一条规矩：能从「系统当前阶段+已有设计」推出唯一答案的，
⛔ 不许问用户，自己判并写明依据。）

**Q2（5,999 行缺分母）：**三选一，请给唯一结论：
 (a) 用新浪自带的 `amount ≈ netamount/ratioamount` 反推分母（好处：一次修完；
     坏处：与另外 12,148 行**分母来源不同**，且精度受 ratioamount 有效位限制，实测相对误差最高 8.6e-4）；
 (b) 只修有分母的 12,148 行，5,999 行**另开一条**（因为它本质是 `stock_daily` 覆盖缺口，不是资金流问题）；
 (c) 两条都做，但 (a) 的部分**打标记**（可这表没有来源列，加列 = schema 变更，需用户授权）。
**我倾向 (b)**。请判，并给出「若选 (b)，那 5,999 行该以什么形式记录才不会被下一轮当成遗漏」。

**Q3（下游影响）：**这一列的下游是「每周重训的 ML 因子」+ 回测。把这 12,148 行从「全 0 / 整百分点」
改成真实小数，会让**同一个因子的输入在时间序列上出现一个阶跃**（2026-05-01 前后口径不同）。
**该不该在改之前先跑一次「改前 vs 改后」的因子 IC 对照？还是说因为改的全是坏值，阶跃方向单调、无需对照？**
请给可执行的形状与一个能一行跑完的判据。
"""


def _key():
    k = ENV.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    k = _key()
    print("provider=deepseek model=deepseek-flash  key_len=%d  prompt_chars=%d" % (len(k), len(Q)))
    body = {"model": "deepseek-flash", "max_tokens": 32000, "temperature": 0.3,
            "messages": [{"role": "system",
                          "content": "你是资深金融量化数据工程顾问，回答用中文，"
                                     "给可执行的形状与判据，不要客套，不要给选项菜单。"},
                         {"role": "user", "content": Q}]}
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + k})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode())
    el = time.time() - t
    ch = resp["choices"][0]
    ans = ch["message"]["content"]
    fr = ch.get("finish_reason")
    print("elapsed=%.1fs finish=%s answer_chars=%d usage=%s" % (el, fr, len(ans), resp.get("usage")))
    if not ans.strip() or fr == "length":
        sys.exit("⛔ 回复为空或被截断（finish=%s）⇒ 不落盘" % fr)
    out = Path("docs/audit-20261005/deepseek-a97-source-20261007.md")
    hdr = ("# DeepSeek 咨询（2026-10-07）：A97 回补该用哪个源\n\n"
           "- 时间：%s\n- 模型：deepseek-flash\n- 顾问回复 finish_reason=%s，%d 字符\n\n---\n\n"
           % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)))
    out.write_text(hdr + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
