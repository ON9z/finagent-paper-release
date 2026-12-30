# -*- coding: utf-8 -*-
"""B 的 size 分层复算 —— 只加【一个】变量: 市值控制 (准则 05 单变量)。

复刻 _industry_neutral_momentum_probe.py 的全部管线(N=20 H=20, industry_sw_l1,
top/bot = 每日横截面 rank(pct) 0.8/0.2, neutral = stock_mom - ind_mom),
只多读 stock_daily_qfq.total_mv 并做两种 size 控制:
  (i)  size 五分位分层: 每日按 total_mv 分 5 层, 层内各自算 spread(top-bot)
  (ii) size 残差化: 每日把 neutral 对 size_rank 回归取残差, 再 rank 算 spread
并打印 top/bot 两组的市值分位, 看 size 到底是不是混淆源。
⛔ 只读 (mode=ro)。⛔ 不改任何既有文件。
"""
import gc, sqlite3
import numpy as np, pandas as pd

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
N, H = 20, 20

c = sqlite3.connect(f"file:{MD}?mode=ro", uri=True)
c.execute("PRAGMA busy_timeout=5000")
df = pd.read_sql_query("""
    SELECT s.code, s.date, s.change_pct AS ret, s.total_mv AS mv, st.industry_sw_l1 AS ind
    FROM stock_daily_qfq s JOIN stocks st ON s.code = st.code
    WHERE st.delist_date IS NULL AND st.industry_sw_l1 IS NOT NULL
      AND s.change_pct IS NOT NULL AND s.total_mv IS NOT NULL
""", c)
c.close()
print(f"加载 {len(df)} 行 (带 total_mv)", flush=True)
df["ret"] = df["ret"].clip(-21, 21)
df = df.sort_values(["code", "date"]).reset_index(drop=True)
g = df.groupby("code")["ret"]
df["stock_mom"] = g.transform(lambda s: s.rolling(N, min_periods=N).sum())
df["fwd"] = g.transform(lambda s: s.rolling(H, min_periods=H).sum().shift(-H))
del g
df["ind_mom"] = df.groupby(["date", "ind"])["stock_mom"].transform("mean")
df["neutral"] = df["stock_mom"] - df["ind_mom"]
df = df.dropna(subset=["neutral", "fwd"]).copy()

# ---- 原口径(无 size 控制): 复现 -1.253% 作对照 ----
df["rk"] = df.groupby("date")["neutral"].rank(pct=True)
df["mvpct"] = df.groupby("date")["mv"].rank(pct=True)   # ⚠ 先建列再切片
top = df[df["rk"] >= 0.8]; bot = df[df["rk"] <= 0.2]
base = top["fwd"].mean() - bot["fwd"].mean()
print(f"\n=== [对照·原口径] 全样本 spread(top-bot) = {base:+.3f}%  "
      f"(top{top['fwd'].mean():+.3f}/bot{bot['fwd'].mean():+.3f}, n_top={len(top)} n_bot={len(bot)})")

# ---- size 到底是不是混淆源: top/bot 两组市值分位 ----
print(f"  top 组 市值分位均值 = {top['mvpct'].mean():.3f} | bot 组 = {bot['mvpct'].mean():.3f}"
      f"  (若两者接近 ⇒ size 不是混淆源)")

# ---- (i) size 五分位分层: 层内 spread ----
df["sq"] = df.groupby("date")["mv"].transform(
    lambda s: pd.qcut(s.rank(method="first"), 5, labels=False))
print("\n=== (i) size 五分位分层 (层内 spread top-bot, 每日层内 rank) ===")
within = df.copy()
within["rk_in"] = within.groupby(["date", "sq"])["neutral"].rank(pct=True)
tot_w = 0.0; wsum = 0.0
for q in range(5):
    sub = within[within["sq"] == q]
    t = sub[sub["rk_in"] >= 0.8]["fwd"]; b = sub[sub["rk_in"] <= 0.2]["fwd"]
    s = t.mean() - b.mean(); n = len(t) + len(b)
    tot_w += n; wsum += s * n
    print(f"  size_q{q+1}: spread={s:+.3f}%  n={n}")
print(f"  ⇒ 分层加权平均 spread = {wsum/tot_w:+.3f}%  (对比原口径 {base:+.3f}%)")

# ---- (ii) size 残差化: neutral 对 size_rank 回归取残差 ----
def resid(gp):
    x = gp["mvpct"].values; y = gp["neutral"].values
    x = np.c_[np.ones_like(x), x, x*x]      # 截距 + size + size^2
    try:
        beta, *_ = np.linalg.lstsq(x, y, rcond=None)
        return pd.Series(y - x @ beta, index=gp.index)
    except np.linalg.LinAlgError:
        return pd.Series(y, index=gp.index)
df["neutral_r"] = df.groupby("date", group_keys=False).apply(resid)
df["rk_r"] = df.groupby("date")["neutral_r"].rank(pct=True)
top2 = df[df["rk_r"] >= 0.8]; bot2 = df[df["rk_r"] <= 0.2]
print(f"\n=== (ii) size 残差化 (neutral ⊥ size,size²) ===\n"
      f"  spread(top-bot) = {top2['fwd'].mean()-bot2['fwd'].mean():+.3f}%  "
      f"(top{top2['fwd'].mean():+.3f}/bot{bot2['fwd'].mean():+.3f})")

print("\n=== 判据 ===")
print("  若分层后每层 spread 仍显著为负、且残差化 spread 不缩水 ⇒ size 非混淆源(与 sector_rel_ret 同结论)")
print("  若负 spread 只在最小市值层显著、大市值层归零/转正 ⇒ size 混淆坐实")
