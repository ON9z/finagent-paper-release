==========================================================================
F2/F5 量 —— 被拒候选的 alpha 可观测性（源: generation_audit.jsonl）
==========================================================================
候选总数（= 被拒数，⚠ 存活 0，故分母齐）: 11

── ① alpha 可观测性（⭐ 本表是 F5 的「数」）──
  alpha_status=TESTED   （routed through 统计回测）  : 8
  alpha_status=UNTESTED （在统计回测【之前】被终止）    : 3
  ⇒ UNTESTED 占比 = 27.3%
  ⚠ 语义：这是【alpha 可观测性缺口】，⛔ **不是**误拦率/假杀率。
     UNTESTED 的成因可能是代码真错（该拒），也可能是闸过严（不该拒）——
     ⛔ **不加人工标注就分不开**（顾问 2026-10-05 §2 逐字）。

── ② UNTESTED 逐条（阶段名 + 为什么它没到统计闸）──
  analyst_net_upgrade_momentum     stage=future_function  reason=未来函数: t<2025-02-11 有 8774215 行值依赖未来数据
  insider_net_persistence          stage=output_contract  reason=NaN 占比 100.0% >= 99%(无覆盖)
  profit_revenue_gap               stage=sandbox_runtime  reason=沙箱超时(>120s), 进程树已杀

── ③ 拒绝阶段分布（全人口）──
  backtest           TESTED    8
  future_function    UNTESTED  1
  output_contract    UNTESTED  1
  sandbox_runtime    UNTESTED  1

── ④ 统计读数：0/8 能说什么（⚠ 二项上界，我复算）──
  0/11 ⇒ p(通过) 的 95% 上界 = 23.8%
  0/8 ⇒ p(通过统计闸) 的 95% 上界 = 31.2%
  ⚠ 0/11 **不能**区分「真实通过率 0%」与「真实通过率 24%」
    要把上界压到 <10% ⇒ n ≈ 29
    要把上界压到 <5% ⇒ n ≈ 59
    要把上界压到 <1% ⇒ n ≈ 299

── ⑤ 同族基线（⚠ 本节**只是记录**，⛔ 不产差值 —— 顾问判它伪精度）──
  最相似既有因子的名字分布: {'roa': 2, 'revenue_growth': 1, 'profit_growth': 1, '（无）': 3, 'debt_to_asset': 1, 'rel_ret': 1, 'ret_vol': 1, 'insider_net': 1}
  ⛔ 本脚本**不**算 `candidate - baseline`：同族大多是本系统已判 dead 的因子，
     那是 dead-vs-dead 比较，差值的符号**没有因果解释**（顾问 2026-10-05 §1/§6）。

✅ rc=0（人口 11 ≥ 5）
