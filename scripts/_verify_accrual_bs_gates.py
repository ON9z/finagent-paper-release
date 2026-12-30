"""accrual_bs 分片的**喂靶自证**(2026-09-24)：证明所用的判据既不恒绿也不恒红。

为什么必须有这一份(不是走过场):
  · [[work-style-guard-must-fail-on-known-bad]] —— 新守卫/新判据必须拿**已知坏样本**喂一遍,
    贴出那次真的变红的输出;「没跑」≠「通过」。
  · [[work-style-one-sided-assertion-blind-to-loosening]] —— **单向断言对「放松」方向失明**:
    只证明「噪声会 FAIL」是不够的, 还必须证明「真信号会 PASS」, 否则一个「永远返回 FAIL」的
    坏判据也能通过前一半测试。

三个靶(全走**同一条** `backtest_generated` 全闸门链, 不新造机制):
  A. 噪声靶(**应红**): fv = 标准正态白噪声 ⇒ 两条判据(超额>0 且 |t|>=2 / net_t>=2)必须不满足。
  B. 先知靶(**应绿**): fv = 引擎自己算的前向收益(`_add_calendar_aligned_forward` +
     `_sellable_exit_close`, 与 `_backtest_series` 内部同一对函数) ⇒ 真信号必须被判据抓到。
     ⚠ 这不是「测一个能赚钱的因子」—— 它是**纯 look-ahead 的上界**, 只用来证明判据有分辨力。
  C. PIT 口径靶(**应产生不同数字**): 用 `git show HEAD:<path> > <临时路径>` 取**已提交版本**,
     复制到临时路径后仅改 PIT 口径(真实披露日 `pub_date+1` → 法定截止日 `_report_avail`),
     证明本管路**真的消费**了 pub_date 口径(接线≠生效 / 未见过的接线)。
     ⛔ 不 `sed -i` 原地改生产文件; 全部改动只落在临时副本上。

运行: python -m scripts._verify_accrual_bs_gates
"""
from __future__ import annotations

import argparse
import gc
import importlib.util
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl

FB_PATH = "src/agent/factor_backtester.py"


def _criteria_met(rec: dict) -> tuple[bool, bool]:
    """作业单 §3 的两条判据: ① 超额>0 且 |t|>=2 ; ② net_t>=2。"""
    ex, t = rec.get("test_excess"), rec.get("test_t")
    net_t = rec.get("test_net_t")
    c1 = (ex is not None and t is not None and ex > 0 and abs(t) >= 2.0)
    c2 = (net_t is not None and net_t >= 2.0)
    return c1, c2


def _run(bt, fv, name, since, direction, h) -> dict:
    res = bt.backtest_generated(fv, name, since, direction=direction, selection=0.10, horizon=h)
    te = res.get("test") or {}
    v = res.get("verdict") or {}
    return {"name": name, "verdict": v.get("verdict"), "failed_gates": v.get("failed_gates"),
            "test_excess": te.get("excess_per_horizon"), "test_t": te.get("excess_t"),
            "test_net": te.get("excess_net_per_horizon"), "test_net_t": te.get("excess_net_t"),
            "dsr": v.get("dsr"), "coverage": (res.get("full") or {}).get("coverage")}


def _patch_pit_caliber(src: str, add_cols: bool) -> str:
    """把已提交版本的加载层改成两处: ①(可选)补 accrual_bs 需要 3 列; ②PIT 换成法定截止日。

    ①+② 都做 ⇒ 与工作副本的**唯一**差异就是 PIT 口径(可归因)。
    """
    if add_cols:
        old_sel = '"debt_to_asset, current_ratio, quick_ratio, eps_diluted, bvps, ocfps "\n        "FROM fundamental_indicators", c)'
        new_sel = ('"debt_to_asset, current_ratio, quick_ratio, eps_diluted, bvps, ocfps, "\n'
                   '        "deducted_net_profit, total_assets, cfo_to_assets "\n'
                   '        "FROM fundamental_indicators", c)')
        assert old_sel in src, "未找到基本面 SELECT 锚点(已提交版本与预期不符), 中止不猜"
        src = src.replace(old_sel, new_sel, 1)
    # ② PIT: 真实披露日 pub_date+1 → 法定截止日 _report_avail(09-12 被证伪的 look-ahead 口径)
    old_pit = ('fund["avail_date"] = fund.apply(\n'
               '            lambda r: (pd.to_datetime(r["pub_date"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")\n'
               '                      if pd.notna(r["pub_date"]) else _report_avail(r["report_date"]),\n'
               '            axis=1)')
    new_pit = 'fund["avail_date"] = fund["report_date"].map(_report_avail)  # ← 已知坏口径(喂靶)'
    assert old_pit in src, "未找到 PIT 锚点(已提交版本与预期不符), 中止不猜"
    return src.replace(old_pit, new_pit, 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2018-01-01")
    ap.add_argument("--horizon", type=int, default=10)
    ap.add_argument("--db", default=fb.DB)
    ap.add_argument("--skip-pit", action="store_true")
    args = ap.parse_args()
    h, since = args.horizon, args.since
    ok = True

    # ── 靶 A / B: 同一次载入, 共用全闸门链 ────────────────────────────────────
    bt = fb.FactorBacktester(args.db)
    df = bt._data()["df"]
    n = len(df)
    print(f"[靶A/B] df shape={df.shape} since={since} h={h}", flush=True)

    rng = np.random.default_rng(20260924)
    fv_noise = pd.Series(rng.standard_normal(n), index=df.index)

    # 先知靶: 用引擎**自己**的前向收益函数构造(与 _backtest_series 内部同一对)
    d2 = fb._add_calendar_aligned_forward(df.copy(), h, 1)
    d2["fwd_close"] = fb._sellable_exit_close(d2, h)
    fv_oracle = d2["fwd_close"] / d2["entry_open"] - 1.0
    del d2
    gc.collect()

    rec_a = _run(bt, fv_noise, "TARGET_A_noise", since, "high", h)
    ca1, ca2 = _criteria_met(rec_a)
    print(f"[靶A 噪声] verdict={rec_a['verdict']} ex={rec_a['test_excess']} t={rec_a['test_t']} "
          f"net_t={rec_a['test_net_t']} | 判据①={ca1} 判据②={ca2}", flush=True)
    if ca1 or ca2:
        print("  ❌ 靶A 失败: 白噪声满足了判据 ⇒ 判据恒真, 无分辨力", flush=True)
        ok = False
    else:
        print("  ✅ 靶A 通过: 白噪声两条判据均不满足(判据会红)", flush=True)

    rec_b = _run(bt, fv_oracle, "TARGET_B_oracle", since, "high", h)
    cb1, cb2 = _criteria_met(rec_b)
    print(f"[靶B 先知] verdict={rec_b['verdict']} ex={rec_b['test_excess']} t={rec_b['test_t']} "
          f"net_t={rec_b['test_net_t']} | 判据①={cb1} 判据②={cb2}", flush=True)
    if not (cb1 and cb2):
        print("  ❌ 靶B 失败: 纯 look-ahead 都没过判据 ⇒ 判据在「放松」方向失明(单向断言)", flush=True)
        ok = False
    else:
        print("  ✅ 靶B 通过: 真信号被抓住(判据会绿) ⇒ 双向夹逼成立", flush=True)

    del fv_noise, fv_oracle, bt, df
    gc.collect()

    # ── 靶 C: PIT 口径(临时副本, 不碰生产文件) ───────────────────────────────
    if not args.skip_pit:
        src = subprocess.run(["git", "show", f"HEAD:{FB_PATH}"], capture_output=True,
                             encoding="utf-8", errors="replace", cwd=os.getcwd())
        if src.returncode != 0 or not src.stdout:
            print(f"[靶C] git show 失败 rc={src.returncode} err={src.stderr[:200]}", flush=True)
            return 2
        patched = _patch_pit_caliber(src.stdout, add_cols=True)
        tmpdir = tempfile.mkdtemp(prefix="accrual_pit_target_")
        mod_path = os.path.join(tmpdir, "fb_badpit.py")
        with open(mod_path, "w", encoding="utf-8") as f:
            f.write(patched)
        print(f"[靶C] 已知坏版本(法定截止日口径)落于临时路径 {mod_path}", flush=True)

        spec = importlib.util.spec_from_file_location("fb_badpit", mod_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["fb_badpit"] = mod
        spec.loader.exec_module(mod)

        bt2 = mod.FactorBacktester(args.db)
        df2 = bt2._data()["df"]
        fv2 = fl._accrual_bs(df2)
        rec_c_bad = _run(bt2, fv2, "accrual_bs", since, "low", h)
        del df2, bt2, fv2
        gc.collect()

        bt3 = fb.FactorBacktester(args.db)
        df3 = bt3._data()["df"]
        fv3 = fl._accrual_bs(df3)
        rec_c_good = _run(bt3, fv3, "accrual_bs", since, "low", h)
        del df3, bt3, fv3
        gc.collect()

        print(f"[靶C] 法定截止日口径(坏): ex={rec_c_bad['test_excess']} t={rec_c_bad['test_t']} "
              f"net={rec_c_bad['test_net']} net_t={rec_c_bad['test_net_t']} cov={rec_c_bad['coverage']}",
              flush=True)
        print(f"[靶C] 真实披露日口径(好): ex={rec_c_good['test_excess']} t={rec_c_good['test_t']} "
              f"net={rec_c_good['test_net']} net_t={rec_c_good['test_net_t']} cov={rec_c_good['coverage']}",
              flush=True)
        same = (rec_c_bad["test_t"] == rec_c_good["test_t"]
                and rec_c_bad["test_excess"] == rec_c_good["test_excess"])
        if same:
            print("  ❌ 靶C 失败: 换 PIT 口径后数字**完全相同** ⇒ 加载层可能没真的消费 pub_date(接线≠生效)",
                  flush=True)
            ok = False
        else:
            print("  ✅ 靶C 通过: 换 PIT 口径确实改变了结果 ⇒ pub_date 口径**真的在生效**", flush=True)

    print(f"\n[喂靶汇总] {'全部通过' if ok else '存在失败项 —— 见上'}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
