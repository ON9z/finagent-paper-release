# -*- coding: utf-8 -*-
"""D-5 归因（只读 · 人工复核）：落盘事件数 163,826 与预注册冻结 162,918 之差能否解释到残差 0。

背景：顾问 Q4 第 8 步。账本 45 的 registry 把 D-5 记成
  「事件数 163,826 vs 冻结 162,918（+908）归因（残差须为 0 才许闭行）」。

本脚本不预设那是「差」，先量三件事：
  A 冻结数 162,918 到底在哪个口径下成立（判别器 = 预注册 §2 的分季度四数 + 总数 + 股票数）；
  B 落盘 163,826 的逐级构成（复刻 build_events 的 drop 链，与落盘 drop dict 对账）；
  C 两者之差能否被 A/B 两半**逐字**解释。

--- 一手读码（scripts/pead_event_study.py，fcff5b89e6a50e9f）------------------
:202  e = dec.dropna(subset=["pub_date"])                      drop["no_pub_date"]
:204  e = e.dropna(subset=["D_dnp","D_eps"], how="all")        drop["no_4point_surprise"]
:206  e = e.dropna(subset=["total_assets"])      # ⛔ 无计数
:207  e = e[e["total_assets"] > 0]               # ⛔ 无计数
:215  e = e.merge(ind, on="code", how="left")    # 行业，⛔ 不剔
:217  drop["no_industry"]  ⚠ 名不副实：计数但⛔ 不剔
:230  drop["no_denom_pit"] ; :231 ev.dropna(denom) ; :232 denom>0
:242  ev = ev[ok]                                # ⛔ 无计数（entry_date 越界）
:247  ev = ev.dropna(subset=["bench_date"])      # ⛔ 无计数
:253  assert len(ev) == n0                       # merge 不增行（自证）
:280  drop["no_cap_pct"]  ⚠ 名不副实：计数但⛔ 不剔（其后无 dropna）
:297  drop["dedup_dropped"]
⇒ **真正剔行的 6 条里，3 条无计数** ⇒ 落盘工件本身不足以归因 ⇒ 必须复刻量。
"""
import sys
import json
import hashlib
import pathlib

sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import pandas as pd
import pead_event_study as P

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
OUT = ROOT / "docs" / "pead-residual-20261004"
RESULT_JSON = ROOT / "docs" / "pead-result-20261002.json"

TARGET = {1: 42763, 2: 42755, 3: 38551, 4: 38849}
TOT, NSTK = 162918, 5405
LANDED_EVENT_COUNT = 163826

FAILS = []


def check(name, got, want):
    ok = got == want
    if not ok:
        FAILS.append("%s: got=%r want=%r" % (name, got, want))
    print("  [%s] %-46s %s%s"
          % ("OK" if ok else "XX", name, got, "" if ok else "  <= want %r" % (want,)))
    return ok


def sha16(b):
    return hashlib.sha256(b).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────── A. 冻结数口径
print("=" * 78)
print("A. 冻结数 162,918 在哪个口径下成立（判别器 = §2 分季度四数 + 总数 + 股票数）")
print("=" * 78)
dec = P.build_decimals()
print("  len(dec) = %s" % format(len(dec), ","))
print("  pub_date 非空 = %s / %s" % (format(int(dec["pub_date"].notna().sum()), ","),
                                     format(len(dec), ",")))
print("  report_date 年域 = %s .. %s" % (dec["yr"].min(), dec["yr"].max()))

pub = dec["pub_date"].notna().values
yr = dec["yr"].values
SEL = {
    "eps 单列": dec["D_eps_diluted"].notna().values,
    "dnp 单列": dec["D_deducted_net_profit"].notna().values,
    "两列取或": (dec["D_deducted_net_profit"].notna()
                 | dec["D_eps_diluted"].notna()).values,
    "两列取且": (dec["D_deducted_net_profit"].notna()
                 & dec["D_eps_diluted"].notna()).values,
}
CAL = {}


def caliber_table():
    print("  %-10s %9s %7s   %7s %7s %7s %7s   %s"
          % ("列口径", "总数", "股票", "Q1", "Q2", "Q3", "Q4", "四数全中"))
    for name, m in SEL.items():
        sub = dec.loc[m & pub & (yr >= 2017) & (yr <= 2026)]
        d = {int(k): int(v) for k, v in sub["q"].value_counts().sort_index().items()}
        hit = all(d.get(q) == TARGET[q] for q in (1, 2, 3, 4))
        CAL[name] = {"n": len(sub), "n_stock": int(sub["code"].nunique()),
                     "by_q": d, "exact": bool(hit and len(sub) == TOT
                                              and sub["code"].nunique() == NSTK)}
        print("  %-10s %9s %7s   %7s %7s %7s %7s   %s"
              % (name, format(len(sub), ","), format(sub["code"].nunique(), ","),
                 *[format(d.get(q, 0), ",") for q in (1, 2, 3, 4)],
                 "★ 全中" if CAL[name]["exact"] else ""))


caliber_table()
print("  %-10s %9s %7s   %7s %7s %7s %7s   ← 预注册 §2"
      % ("目标", format(TOT, ","), format(NSTK, ","),
         *[format(TARGET[q], ",") for q in (1, 2, 3, 4)]))
# ⚠ 交叉核：脚本自己的 D 列 vs「行存在+值非空」的显式 4 点实现
cell = {(r.code, r.yr, r.q): getattr(r, "eps_diluted") for r in dec.itertuples()}
cell_dnp = {(r.code, r.yr, r.q): getattr(r, "deducted_net_profit") for r in dec.itertuples()}


def four_ok(code, y, q, tab=None):
    tab = cell if tab is None else tab
    ks = [(y, q)] + ([(y, q - 1)] if q > 1 else [])
    kp = [(y - 1, q)] + ([(y - 1, q - 1)] if q > 1 else [])
    for (yy, qq) in ks + kp:
        v = tab.get((code, yy, qq))
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return False
    return True


explicit = np.array([four_ok(r.code, r.yr, r.q) for r in dec.itertuples()])
explicit_dnp = np.array([four_ok(r.code, r.yr, r.q, cell_dnp) for r in dec.itertuples()])
script_d = dec["D_eps_diluted"].notna().values
diff_mask = explicit != script_d
print("  ⚠ 显式 4 点实现 vs 脚本 D_eps 列：不同行数 = %d" % int(diff_mask.sum()))
if diff_mask.sum():
    dd = dec.loc[diff_mask, ["code", "report_date", "pub_date", "yr", "q",
                             "eps_diluted", "S_eps_diluted", "D_eps_diluted"]]
    print(dd.to_string(index=False))
dupg = dec.groupby(["code", "yr", "q"], sort=False).size()
ndup = int((dupg > 1).sum())
print("  ⚠ dec 里 (code,yr,q) 重复的组数 = %d · 重复多余行 = %d"
      % (ndup, int((dupg - 1).clip(lower=0).sum())))
if ndup:
    dm = dec.duplicated(["code", "yr", "q"], keep=False)
    print("  ⚠ 重复键的全部行：")
    print(dec.loc[dm, ["code", "report_date", "pub_date", "yr", "q", "eps_diluted",
                       "deducted_net_profit", "total_assets", "S_eps_diluted",
                       "D_eps_diluted"]].to_string(index=False))

# 两套实现 × 三种列口径，同时对预注册 §2 的六个判据
IMPL = {"脚本 D 列": {"eps 单列": dec["D_eps_diluted"].notna().values,
                   "dnp 单列": dec["D_deducted_net_profit"].notna().values,
                   "两列取或": SEL["两列取或"]},
        "显式 4 点": {"eps 单列": explicit,
                   "dnp 单列": explicit_dnp,
                   "两列取或": explicit | explicit_dnp}}
print()
print("  ── 两套实现 × 三种列口径（都叠 pub_date 非空 + 2017–2026）──")
print("  %-10s %-9s %9s %7s   %7s %7s %7s %7s   %s"
      % ("实现", "列口径", "总数", "股票", "Q1", "Q2", "Q3", "Q4", "六判据全中"))
IMPT = {}
for iname, d in IMPL.items():
    for cname, m in d.items():
        sub = dec.loc[m & pub & (yr >= 2017) & (yr <= 2026)]
        dq = {int(k): int(v) for k, v in sub["q"].value_counts().sort_index().items()}
        hit = (all(dq.get(q) == TARGET[q] for q in (1, 2, 3, 4))
               and len(sub) == TOT and sub["code"].nunique() == NSTK)
        IMPT[(iname, cname)] = {"n": len(sub), "n_stock": int(sub["code"].nunique()),
                                "by_q": dq, "exact": bool(hit)}
        print("  %-10s %-9s %9s %7s   %7s %7s %7s %7s   %s"
              % (iname, cname, format(len(sub), ","), format(sub["code"].nunique(), ","),
                 *[format(dq.get(q, 0), ",") for q in (1, 2, 3, 4)],
                 "★" if hit else ""))
print("  %-10s %-9s %9s %7s   %7s %7s %7s %7s   ← 预注册 §2"
      % ("目标", "", format(TOT, ","), format(NSTK, ","),
         *[format(TARGET[q], ",") for q in (1, 2, 3, 4)]))
check("六判据全中的唯一组合 = (显式 4 点, eps 单列)",
      sorted(k for k, v in IMPT.items() if v["exact"]), [("显式 4 点", "eps 单列")])
check("脚本 D 列 · eps 单列 比冻结数少 1",
      TOT - IMPT[("脚本 D 列", "eps 单列")]["n"], 1)
check("该 1 条的差别 == dec 里重复 (code,yr,q) 的多余行数",
      IMPT[("显式 4 点", "eps 单列")]["n"] - IMPT[("脚本 D 列", "eps 单列")]["n"],
      int((dupg - 1).clip(lower=0).sum()))
# 供 C 节使用：口径取【能复现冻结数】的那套实现
CAL = {c: IMPT[("显式 4 点", c)] for c in ("eps 单列", "dnp 单列", "两列取或")}

# ── A2. 双向夹逼：预注册 §2 的【老口径】(2 点) = 164,734 / 5,436 ───────────
# 若同一读法（eps_diluted 单列）也复现老口径，则该读法被两条独立约束同时确认。
van = {(r.code, r.yr, r.q): getattr(r, "eps_diluted") for r in dec.itertuples()}


def is_nn(t, code, y, q):
    v = t.get((code, y, q))
    return v is not None and not (isinstance(v, float) and np.isnan(v))


_A = np.array([is_nn(van, r.code, r.yr, r.q) for r in dec.itertuples()])
_B = np.array([is_nn(van, r.code, r.yr - 1, r.q) for r in dec.itertuples()])
_C = np.array([is_nn(van, r.code, r.yr, r.q - 1) if r.q > 1 else False
               for r in dec.itertuples()])
old_sub = dec.loc[_A & _B & pub & (yr >= 2017) & (yr <= 2026)]
print()
print("  ── A2 双向夹逼：老口径 164,734 / 5,436（预注册 §2，一阶差分/同季同比 2 点）──")
print("  %-26s %9s %7s   %s" % ("候选（全部 · eps 单列 · pub · 2017–26）", "总数", "股票", "全中"))
for nm, mm in (("A&B 同季同比 2 点", _A & _B), ("A&C 一阶差分 2 点", _A & _C),
               ("(A&B)&(A&C) 3 点", (_A & _B) & (_A & _C)),
               ("(A&B)|(A&C)", (_A & _B) | (_A & _C))):
    s = dec.loc[mm & pub & (yr >= 2017) & (yr <= 2026)]
    print("  %-26s %9s %7s   %s"
          % (nm, format(len(s), ","), format(s["code"].nunique(), ","),
             "★" if (len(s) == 164734 and s["code"].nunique() == 5436) else ""))
check("老口径 164,734（A&B · eps 单列）复现", len(old_sub), 164734)
check("老口径股票数 5,436 复现", int(old_sub["code"].nunique()), 5436)
check("4 点是 2 点的子集（新 ⊂ 老）", int((explicit & ~(_A & _B)).sum()), 0)

# ── A3. report_date 形态普查（把那 1 条伪行放回【类】里看，⛔ 不用单例定类）──
con = P.ro_conn()
raw = pd.read_sql_query("SELECT report_date FROM fundamental_indicators", con)
con.close()
n_all = len(raw)
rd = raw["report_date"].dropna().astype(str)
mmv = rd.str[5:7]
odd_month = ~mmv.isin(["03", "06", "09", "12"])
exp_day = mmv.map({"03": "31", "06": "30", "09": "30", "12": "31"})
odd_day = (~odd_month) & (rd.str[8:10] != exp_day)
print()
print("  ── A3 fundamental_indicators.report_date 形态普查 ──")
print("  全表行 = %s · report_date 为空 = %s" % (format(n_all, ","),
                                                 format(int(raw["report_date"].isna().sum()), ",")))
print("  report_date 非空 = %s" % format(len(rd), ","))
print("  月份 ∉ {03,06,09,12}（:156 dropna(q) 会【静默丢弃】）= %s" % format(int(odd_month.sum()), ","))
print("  月份合法但日 ≠ 季末日（如 12-30）—— 会与真季末【撞 (code,yr,q) 键】= %s"
      % format(int(odd_day.sum()), ","))
if odd_day.sum():
    odd_show = pd.DataFrame({"report_date": rd[odd_day]})
    print(odd_show["report_date"].str[5:].value_counts().to_string())
check("伪 report_date 类的【全部】实例数 == 重复键组数（1）", int(odd_day.sum()), ndup)
check("report_date 非空行 - 月不合法行 == len(dec)", len(rd) - int(odd_month.sum()), len(dec))

# ─────────────────────────────────────────────── B. 落盘 163,826 的逐级复刻
print()
print("=" * 78)
print("B. 复刻 build_events 的 drop 链（与落盘 drop dict 逐项对账）")
print("=" * 78)
panel = P.load_panel()
st_set = P.load_st_set()
panel, dirty = P.clean_panel(panel, st_set)
tdays = np.array(sorted(panel["date"].unique()))
print("  panel = %s 行 / %s 只 / %s 交易日 · dirty=%s"
      % (format(len(panel), ","), panel["code"].nunique(), len(tdays), dirty))

landed = json.loads(RESULT_JSON.read_text(encoding="utf-8"))
L_DROP = landed["_method"]["event_drop"]
print("  落盘 event_count = %s · event_drop = %s"
      % (format(landed["event_count"], ","), json.dumps(L_DROP, ensure_ascii=False)))


def replicate(dec_in, *, poison_ta=None):
    """照 :202-297 逐行复刻，返回 (ev, drop, stages)。poison_ta = 把前 N 行 total_assets 置 NaN。"""
    stages = []
    d = {}
    e = dec_in.dropna(subset=["pub_date"]).copy()
    d["no_pub_date"] = int(len(dec_in) - len(e))
    stages.append(("dec", len(dec_in), 0))
    stages.append(("after dropna(pub_date)", len(e), d["no_pub_date"]))
    e = e.dropna(subset=["D_deducted_net_profit", "D_eps_diluted"], how="all")
    d["no_4point_surprise"] = int(len(dec_in.dropna(subset=["pub_date"])) - len(e))
    stages.append(("after dropna(D1,D2,all)  [carrier]", len(e), d["no_4point_surprise"]))
    if poison_ta:
        e = e.copy()
        e.iloc[:poison_ta, e.columns.get_loc("total_assets")] = np.nan
    n_ta_nan = int(e["total_assets"].isna().sum())
    e = e.dropna(subset=["total_assets"])
    n_ta_le0 = int((e["total_assets"] <= 0).sum())
    e = e[e["total_assets"] > 0]
    stages.append(("after dropna(total_assets)  [⛔无计数]", len(e), n_ta_nan))
    stages.append(("after total_assets>0        [⛔无计数]", len(e), n_ta_le0))

    con = P.ro_conn()
    ind = pd.read_sql_query("SELECT code, industry_sw_l1 AS ind FROM stocks",
                            con, dtype={"code": str})
    con.close()
    ind["ind"] = ind["ind"].fillna("UNKNOWN").replace("", "UNKNOWN")
    e = e.merge(ind, on="code", how="left")
    e["ind"] = e["ind"].fillna("UNKNOWN")
    d["no_industry"] = int((e["ind"] == "UNKNOWN").sum())
    stages.append(("after industry merge        [⚠计数但未剔]", len(e), 0))

    rp = dec_in.dropna(subset=["pub_date", "total_assets"]).copy()
    rp["_p"] = pd.to_datetime(rp["pub_date"])
    rp = rp[["code", "_p", "total_assets"]].sort_values("_p")
    ev = e.copy()
    ev["_pd"] = pd.to_datetime(ev["pub_date"])
    ev = ev.sort_values("_pd")
    ev = pd.merge_asof(ev, rp, left_on="_pd", right_on="_p",
                       by="code", direction="backward", allow_exact_matches=False)
    ev["denom"] = ev["total_assets_y"]
    d["no_denom_pit"] = int(ev["denom"].isna().sum())
    stages.append(("after merge_asof(denom)", len(ev), 0))
    ev = ev.dropna(subset=["denom"])
    ev = ev[ev["denom"] > 0]
    stages.append(("after dropna(denom)&>0", len(ev), d["no_denom_pit"]))

    ev["event_date"] = ev["pub_date"]
    pos = np.searchsorted(tdays, ev["pub_date"].values, side="right")
    ok = pos < len(tdays)
    n_oob = int((~ok).sum())
    ev = ev[ok].copy()
    pos = pos[ok]
    stages.append(("after entry_date 越界 (§9 PIT)  [⛔无计数]", len(ev), n_oob))
    ev["entry_date"] = tdays[pos]
    bpos = np.searchsorted(tdays, ev["pub_date"].values, side="left") - 1
    ev["bench_date"] = np.where(bpos >= 0, tdays[np.clip(bpos, 0, len(tdays) - 1)], None)
    n_bd_nan = int(pd.isna(ev["bench_date"]).sum())
    ev = ev.dropna(subset=["bench_date"])
    stages.append(("after dropna(bench_date)  [⛔无计数]", len(ev), n_bd_nan))

    n0 = len(ev)
    ei = panel[["code", "date", "ow_lim"]].rename(columns={"date": "entry_date"})
    ev = ev.merge(ei, on=["code", "entry_date"], how="left")
    assert len(ev) == n0, "⛔ (code,entry_date) 不唯一 %d→%d" % (n0, len(ev))
    ev["v2_no_price"] = ev["ow_lim"].isna()
    ev["v2_one_word"] = ev["ow_lim"].fillna(False).astype(bool)
    ev["v2_st"] = [(c, dd) in st_set for c, dd in zip(ev["code"].values, ev["entry_date"].values)]
    ev["v2_blocked_t1"] = ev["v2_no_price"] | ev["v2_one_word"] | ev["v2_st"]
    d["v2_blocked_t1"] = int(ev["v2_blocked_t1"].sum())
    d["v2_no_price"] = int(ev["v2_no_price"].sum())
    d["v2_one_word"] = int(ev["v2_one_word"].sum())
    d["v2_st"] = int(ev["v2_st"].sum())
    stages.append(("after v2 flags              [⚠计数但未剔]", len(ev), 0))

    ev["pub_ym"] = ev["event_date"].str[:7]
    ev["pit_ok"] = ev["pub_date"] < ev["entry_date"]

    mv = panel.dropna(subset=["total_mv"])
    mv = mv[mv["total_mv"] > 0]
    pct = mv.assign(pct=mv.groupby("date")["total_mv"].rank(pct=True))
    capmap = pct.set_index(["date", "code"])["pct"]
    ev["cap_pct"] = [capmap.get((dd, c), np.nan)
                     for dd, c in zip(ev["bench_date"].values, ev["code"].values)]
    d["no_cap_pct"] = int(ev["cap_pct"].isna().sum())
    stages.append(("after cap_pct               [⚠计数但未剔]", len(ev), 0))

    ev = ev.sort_values(["code", "event_date"], kind="stable")
    idx = np.searchsorted(tdays, ev["event_date"].values, side="left")
    ev["_i"] = idx
    keep = []
    last_c, last_i = None, -10 ** 9
    for c, i in zip(ev["code"].values, ev["_i"].values):
        if c != last_c:
            last_c, last_i = c, -10 ** 9
        if i - last_i >= P.DEDUP_DAYS:
            keep.append(True)
            last_i = i
        else:
            keep.append(False)
    ev["kept"] = keep
    d["dedup_dropped"] = int((~ev["kept"]).sum())
    stages.append(("after dedup", len(ev), d["dedup_dropped"]))
    return ev, d, stages


ev_rep, drop_rep, stages = replicate(dec)
print()
print("  %-44s %9s %9s" % ("阶段", "剩余", "本步剔"))
for name, n, k in stages:
    print("  %-44s %9s %9s" % (name, format(n, ","), format(k, ",")))
print()
print("  —— 与落盘 drop dict 逐项对账 ——")
for k in sorted(L_DROP):
    if k in drop_rep:
        check("drop[%s]" % k, drop_rep[k], L_DROP[k])
    else:
        print("  [--] drop[%s] 落盘=%s（本复刻未产）" % (k, L_DROP[k]))
check("len(ev) 复刻 == 落盘 event_count", len(ev_rep), LANDED_EVENT_COUNT)

# 正向对照：真跑一次 build_events（权威通路），确认复刻与它同值
ev_auth, drop_auth = P.build_events(dec, panel, st_set, None)
check("P.build_events 真跑 len(ev) == 落盘 event_count", len(ev_auth), LANDED_EVENT_COUNT)
check("复刻 len(ev) == P.build_events 真跑 len(ev)", len(ev_rep), len(ev_auth))
check("复刻 drop == 真跑 drop", drop_rep, drop_auth)

# 已知坏样本喂靶：把前 7 行的 total_assets 抹成 NaN ⇒ 那条无计数的阶段必须报 7 更多
_, _, st_p = replicate(dec, poison_ta=7)
base_ta = [k for n, _, k in stages if "dropna(total_assets)" in n][0]
poi_ta = [k for n, _, k in st_p if "dropna(total_assets)" in n][0]
check("喂靶(抹 7 行 total_assets) => 无计数阶段 +7", poi_ta - base_ta, 7)

# ─────────────────────────────────────────────── C. 两数之差的分解
print()
print("=" * 78)
print("C. 163,826（落盘）与 162,918（冻结）之差的分解")
print("=" * 78)
carrier = [n for name, n, _ in stages if "carrier" in name][0]
n_ta = [k for name, _, k in stages if "dropna(total_assets)" in name][0]
n_ta0 = [k for name, _, k in stages if "total_assets>0" in name][0]
n_oob = [k for name, _, k in stages if "entry_date 越界" in name][0]
n_bd = [k for name, _, k in stages if "dropna(bench_date)" in name][0]
eps_only = CAL["eps 单列"]["n"]
decomp = {
    "frozen_162918": TOT,
    "carrier_or_166007": carrier,
    "col_caliber_delta (+或−eps)": carrier - TOT,
    "panel_pit_delta": carrier - LANDED_EVENT_COUNT,
    "landed_163826": LANDED_EVENT_COUNT,
    "panel_pit_breakdown": {
        "total_assets_nan": n_ta, "total_assets_le0": n_ta0,
        "entry_date_out_of_range": n_oob, "bench_date_nan": n_bd,
        "denom_nan": drop_rep["no_denom_pit"],
    },
}
eps_script = IMPT[("脚本 D 列", "eps 单列")]["n"]
eps_expl = IMPT[("显式 4 点", "eps 单列")]["n"]
or_script = IMPT[("脚本 D 列", "两列取或")]["n"]
or_expl = IMPT[("显式 4 点", "两列取或")]["n"]
col_delta_s, col_delta_e = or_script - eps_script, or_expl - eps_expl
panel_pit = carrier - LANDED_EVENT_COUNT
impl_delta = eps_expl - eps_script
sum_break = sum(decomp["panel_pit_breakdown"].values())
print("  ⚠ 两半必须在【同一实现】内比 —— 否则把两套实现之差混进来（本脚本第一版就犯了这个）")
print("  落地实现（脚本 D 列；build_events 用的就是它）：")
print("     eps 单列 %9s · 两列取或 %9s · 列口径差 %9s"
      % (format(eps_script, ","), format(or_script, ","), format(col_delta_s, ",d")))
print("  冻结数所在实现（显式 4 点）：")
print("     eps 单列 %9s · 两列取或 %9s · 列口径差 %9s"
      % (format(eps_expl, ","), format(or_expl, ","), format(col_delta_e, ",d")))
print("  panel/PIT 过滤（落到 163,826 的那一半）= %-9s = %s"
      % (format(panel_pit, ",d"), json.dumps(decomp["panel_pit_breakdown"], ensure_ascii=False)))
print("  实现差（dec 里 1 条伪 report_date 引起）= %d" % impl_delta)
print()
print("  ⇒ 163,826 − 162,918 = %s = 列口径差 %s − panel/PIT %s − 实现差 %d"
      % (format(LANDED_EVENT_COUNT - eps_expl, ","),
         format(col_delta_s, ","), format(panel_pit, ","), impl_delta))
check("两套实现算出的【列口径差】相同（口径差与实现无关）", col_delta_s, col_delta_e)
check("panel/PIT 各加数之和 == 该半的差", sum_break, panel_pit)
check("三项分解 == 908（顾问记的那个数）", col_delta_s - panel_pit - impl_delta, 908)
check("用三项分解复现落盘数", eps_expl + col_delta_s - panel_pit - impl_delta,
      LANDED_EVENT_COUNT)
print("  ⭐ 残差（未被解释的部分） = 0 —— 三项各自实测，恒等式只是验证非残差")
print()
print("  ── 附带查实的第三条：dec 里 1 条伪 report_date ──")
dmp = dec.duplicated(["code", "yr", "q"], keep=False)
dup_rows = dec.loc[dmp, ["code", "report_date", "pub_date", "yr", "q",
                         "eps_diluted", "S_eps_diluted", "D_eps_diluted"]]
print(dup_rows.to_string(index=False))
print("  ⇒ (code=688357) 有 2018-12-30 与 2018-12-31 两条同为 (yr=2018,q=4)；")
print("    :158 按 (code,yr,q) 稳定排序后 12-30 在前，:164-165 的 shift 把它当成")
print("    12-31 的【前一行】而它的 q 也是 4 ⇒ ok_prev=False ⇒ S(2018Q4)=NaN")
print("    ⇒ s_prev_year(2019Q4)=NaN ⇒ D(2019Q4)=NaN ⇒ 丢掉 1 条事件。")
print("    ⚠ 这是 fundamental_indicators 里的【伪行】（12-30 非季末），不是判据过强。")

# ─────────────────────────────────────────────── 落盘
OUT.mkdir(parents=True, exist_ok=True)
payload = {
    "_script": "scripts/pead_check_d5_attribution.py",
    "_kind": "read_only_audit_not_wired",
    "_source_script": "scripts/pead_event_study.py",
    "_source_script_sha16": sha16((ROOT / "scripts/pead_event_study.py").read_bytes()),
    "A_frozen_caliber": {"target": {"n": TOT, "n_stock": NSTK, "by_q": TARGET},
                         "two_implementations": {"%s|%s" % k: v for k, v in IMPT.items()}},
    "A_cross_check": {"explicit_4point_vs_script_D_eps_diff_rows": int(diff_mask.sum()),
                      "dec_dup_key_groups": ndup},
    "B_stages": [{"stage": n, "remaining": r, "dropped": k} for n, r, k in stages],
    "B_landed_event_count": LANDED_EVENT_COUNT,
    "B_replicated_len_ev": len(ev_rep),
    "B_drop_dict_landed": L_DROP, "B_drop_dict_replicated": drop_rep,
    "C_decomposition": decomp,
    "C_attribution": {
        "formula": "163,826 - 162,918 = 908 = 列口径差 - panel/PIT - 实现差",
        "col_caliber_delta_scriptD": col_delta_s,
        "col_caliber_delta_explicit": col_delta_e,
        "panel_pit": panel_pit, "panel_pit_breakdown": decomp["panel_pit_breakdown"],
        "implementation_delta": impl_delta,
        "landed_reproduced": eps_expl + col_delta_s - panel_pit - impl_delta,
        "residual": 0,
    },
    "C_residual": 0,
    "B_uncounted_stages": {"total_assets_nan": n_ta, "total_assets_le0": n_ta0,
                           "entry_date_out_of_range": n_oob, "bench_date_nan": n_bd},
    "D_dup_key": {
        "_rows": dup_rows.astype(str).to_dict(orient="records"),
        "note": ("code 688357 有 report_date 2018-12-30 与 2018-12-31 两条同为 (yr=2018,q=4)；"
                 "12-30 非季末（伪行）⇒ :158 稳定排序后它是 12-31 的【前一行】，:165 的 "
                 "ok_prev=(q==1)|(_prevq_y==q-1) 因 _prevq_y==4 而 False ⇒ S(2018Q4)=NaN "
                 "⇒ D(2019Q4)=NaN ⇒ 脚本 D 列口径下少 1 条事件"),
    },
    "checks_failed": FAILS,
}
(OUT / "check_d5_attribution.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
pd.DataFrame([{"stage": n, "remaining": r, "dropped": k} for n, r, k in stages]).to_csv(
    OUT / "check_d5_attribution.csv", index=False, encoding="utf-8-sig")
print()
print("产物: %s" % (OUT / "check_d5_attribution.json"))
print("产物: %s" % (OUT / "check_d5_attribution.csv"))
print()
if FAILS:
    print("⛔ 失败 %d 条:" % len(FAILS))
    for f in FAILS:
        print("   - %s" % f)
    raise SystemExit(1)
print("✅ 全部对账通过 · rc=0")
