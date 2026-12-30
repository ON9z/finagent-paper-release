"""等价性探针：`_backtest_series` 的 2026-10-17 OOM 修复 —— 旧实现 vs 新实现，逐字节对拍。

★ 为什么要有这个文件（准则 10 / 「无回归必须拿改动前那一版同参实测」）：
  `_backtest_series` 是全部因子回测的热路径。2026-10-17 为了把峰值从 ~21GB 压进 15.7GB，
  换掉了两处整帧 `.copy()` 和 `f` 的写入时机。这类改动**读 diff 是判不了的** ——
  必须拿**改动前的那一版**跑**同一份输入**，比 `(r, raw, audit, contract)` 是否逐元素相同，
  以及**调用方的帧有没有被写脏**（`backtest()` 传的是 `self._data()["df"]` 这份缓存帧；
  `scripts/k3_pbo_only.py` 传 `df_raw` 且调用后复用 —— 这条契约是那两句 copy 唯一的作用）。

★ 旧版怎么来的：⛔ 不是 `git show HEAD:`（HEAD 缺 10-10/10-16 那几笔同文件的内存改动，
  会把别人的改动混进差异里）。本脚本**从当前文件反向替换**出旧版，并对每一处替换断言
  「恰好命中 1 次」—— 替换没命中就等于没测，必须当场红。

跑法（用带 pandas 的 3.11；`python`=3.14 没有 pandas）：
  C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
      scripts/_probe_backtester_oomfix_equiv.py
rc: 0 = 全部等价 · 1 = 有差异（打印第一处差异）· 2 = 探针自己坏了（替换没命中/构建失败）
"""
from __future__ import annotations

import importlib.util
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

NEW_PATH = os.path.join(ROOT, "src", "agent", "factor_backtester.py")
OLD_PATH = os.path.join(ROOT, "logs", "tmp", "_oomfix_old_factor_backtester.py")

# ── 旧版 = 当前文件做这几处反向替换（每处必须恰好命中 1 次） ──────────────────
REVERTS = [
    # 1) _data_contract 签名
    ("def _data_contract(df: pd.DataFrame, since: str, fvals=None) -> dict:",
     "def _data_contract(df: pd.DataFrame, since: str) -> dict:"),
    # 2) _data_contract 里 fvals 的取值分支
    ("    if fvals is None:\n"
     "        fvals = df[\"f\"].to_numpy(dtype=float, na_value=np.nan)\n"
     "    else:\n"
     "        fvals = np.asarray(fvals, dtype=float)\n"
     "        if len(fvals) != n:\n"
     "            raise ValueError(f\"_data_contract: fvals 长度 {len(fvals)} != df 行数 {n}\")\n",
     "    fvals = df[\"f\"].to_numpy(dtype=float, na_value=np.nan)\n"),
    # 3a) _backtest_series 序言：契约调用（新版带 fvals=，旧版靠先写 f 再查）
    ("        fvals = fv.to_numpy(dtype=float, na_value=np.nan)\n"
     "        contract = _data_contract(df, since, fvals=fvals)  # #3 数据契约预检(在 date>=since 过滤前, 才能查前视)\n",
     "        df = df.copy()\n"
     "        df[\"f\"] = fv.values\n"
     "        contract = _data_contract(df, since)  # #3 数据契约预检(在 date>=since 过滤前, 才能查前视)\n"),
    # 3b) 行过滤 + 列裁剪 ①（2026-10-17 起一次 `.loc[keep, cols]`；旧版是整帧 copy 两次）
    ("        FWD_COLS = (\"code\", \"date\", \"open\", \"close\", \"pre_close\", \"change_pct\",\n"
     "                    \"is_st\", \"amount\", \"total_mv\", \"industry\")\n"
     "        cols = [c for c in FWD_COLS if c in df.columns]\n"
     "        keep = (df[\"date\"] >= since).to_numpy()\n"
     "        df = df.loc[keep, cols]\n"
     "        df[\"f\"] = fvals[keep]\n",
     "        df = df[df[\"date\"] >= since].copy()\n"),
    # 4) 可买性过滤后那句 .copy()（2026-10-17 起这一行还兼做**列裁剪**，见 KEEP 上方注释）
    ("        KEEP = [\"date\", \"f\", \"fwd_ret\", \"amount\", \"total_mv\", \"is_st\", \"industry\"]\n"
     "        df = df.loc[(df[\"fwd_ret\"].notna() & buyable).to_numpy(), KEEP]\n",
     "        df = df[df[\"fwd_ret\"].notna() & buyable].copy()\n"),
]


def _make_old(src: str) -> str:
    out = src
    for i, (new, old) in enumerate(REVERTS, 1):
        c = out.count(new)
        if c != 1:
            print(f"[rc=2] 反向替换 #{i} 命中 {c} 次（必须恰好 1 次）—— 探针与源码已脱节")
            sys.exit(2)
        out = out.replace(new, old)
    return out


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ── 合成面板：覆盖 ST / 退市 / 停牌断档 / 一字涨停开盘 / 因子 NaN / 因子 inf ────
def build_panel() -> pd.DataFrame:
    rng = np.random.default_rng(20261017)
    dates = pd.bdate_range("2024-01-01", "2024-02-23").strftime("%Y-%m-%d").tolist()
    # ⚠ 必须 >= 30 只/日：`_backtest_series` 里两处 `if len(g) < 30: continue` /
    #   `if n_cov < 30: continue` —— 面板太小 ⇒ r 恒为 0 行 ⇒ 对拍恒真（空==空）。
    #   ⭐ 那条「0 行」的判据本身写在 main() 尾部（非退化场景必须 r>0），防止探针退化成恒真。
    codes = ["600000", "000001", "300001", "688001", "830001", "600519", "002594", "601318"]
    codes += [f"6{i:05d}" for i in range(10, 62)]
    rows = []
    for k, code in enumerate(codes):
        base = 5.0 + 30.0 * rng.random()
        px = base * np.exp(np.cumsum(rng.normal(0, 0.02, len(dates))))
        prev = np.concatenate([[base], px[:-1]])
        for i, d in enumerate(dates):
            vol = float(1e6 * (1 + rng.random()))
            rows.append({"code": code, "date": d,
                         "open": float(px[i] * (1 + rng.normal(0, 0.004))),
                         "high": float(px[i] * 1.01), "low": float(px[i] * 0.99),
                         "close": float(px[i]), "pre_close": float(prev[i]),
                         "change_pct": float((px[i] / prev[i] - 1) * 100),
                         "turnover": float(1.0 + rng.random()),
                         "volume": vol,
                         # amount = volume × close ⇒ U1 价量自洽能过；否则 U 系会红，
                         # 硬闸一红 `all_pass=False` 就与修复无关地恒假（不该在那条分支上对照）
                         "amount": vol * float(px[i]),
                         "total_mv": float(5e5 * (1 + k)), "circ_mv": float(4e5 * (1 + k)),
                         "pe_ttm": float(10 + rng.random() * 20), "pb": float(1 + rng.random() * 3)})
    df = pd.DataFrame(rows)

    # 300001 停牌断档：删掉中间 4 天 ⇒ 前向 h 日会落空/顺延
    susp = (df["code"] == "300001") & df["date"].isin(dates[20:24])
    df = df[~susp].reset_index(drop=True)

    # 688001 一字涨停开盘：某天 open 直接 +10%（>lim_frac ⇒ 不可买）
    m = (df["code"] == "688001") & (df["date"] == dates[25])
    df.loc[m, "open"] = df.loc[m, "pre_close"].values * 1.10

    # 601318 退市在 2024-02-05：删掉该日及以后的行（模拟源端，C1 才能过）
    dl = "2024-02-05"
    df = df[~((df["code"] == "601318") & (df["date"] >= dl))].reset_index(drop=True)

    df["is_st"] = df["code"] == "600519"
    df["delist"] = np.where(df["code"] == "601318", dl, "9999-12-31")
    df["industry"] = df["code"].map({"600000": "银行", "000001": "银行", "600519": "食品",
                                     "300001": "医药", "688001": "电子", "830001": "机械",
                                     "002594": "汽车", "601318": "保险"})
    return df


def build_fv(df: pd.DataFrame, with_inf: bool) -> pd.Series:
    rng = np.random.default_rng(7)
    v = rng.normal(0, 1, len(df))
    v[rng.random(len(df)) < 0.05] = np.nan          # 5% 缺失
    if with_inf:
        # ⚠ 位置要落在**所有非退化场景的 since 之后**（否则 C3 的 `sub` 掩码根本看不到它，
        #   而我原先把 inf 放在第 3 行 ⇒ 只有 since=2023 那个场景变红，其余全绿 —— 差点读成
        #   「C3 坏」。⛔ 这是「喂靶喂到了作用域外」那一类，不是等价性差异。
        v[df.index[df["date"] == "2024-01-22"][0]] = np.inf
    return pd.Series(v, index=df.index)


def _cmp(a, b, label: str) -> bool:
    if isinstance(a, pd.DataFrame):
        try:
            pd.testing.assert_frame_equal(a, b, check_exact=True)
            return True
        except AssertionError as e:
            print(f"[DIFF] {label}:\n{e}")
            return False
    if isinstance(a, dict):
        if set(a) != set(b):
            print(f"[DIFF] {label}: 键不同 {set(a) ^ set(b)}")
            return False
        for k in a:
            if not _cmp(a[k], b[k], f"{label}[{k}]"):
                return False
        return True
    if isinstance(a, tuple):
        return len(a) == len(b) and all(_cmp(x, y, f"{label}[{i}]") for i, (x, y) in enumerate(zip(a, b)))
    if isinstance(a, np.ndarray):
        ok = np.array_equal(a, b, equal_nan=True)
        if not ok:
            print(f"[DIFF] {label}: ndarray 不相等")
        return ok
    if a != b:
        print(f"[DIFF] {label}: {a!r} != {b!r}")
        return False
    return True


SCENARIOS = [
    dict(name="base lag1 h3", kw=dict(since="2024-01-15", h=3)),
    dict(name="entry_lag=0", kw=dict(since="2024-01-15", h=3, entry_lag=0)),
    dict(name="no sellable / fixed cost", kw=dict(since="2024-01-10", h=2, sellable_exit=False, dynamic_cost=False)),
    dict(name="neutralize sector,size", kw=dict(since="2024-01-10", h=4, neutralize="sector,size")),
    dict(name="since 早于全样本", kw=dict(since="2023-01-01", h=1)),
    dict(name="since 晚于全样本(空)", kw=dict(since="2030-01-01", h=3)),
]


def main(bad_mode: str = "") -> int:
    src = open(NEW_PATH, encoding="utf-8").read()
    old_src = _make_old(src)
    os.makedirs(os.path.dirname(OLD_PATH), exist_ok=True)
    with open(OLD_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(old_src)

    new_path = NEW_PATH
    if bad_mode:
        # 喂靶用：把「新版」破坏掉，探针**必须**变红。否则「全绿」等于恒真。
        #   f   = 故意把 `f` 写进**调用方**的帧（旧版那两句 copy 唯一在防的事）
        #   val = 故意让因子值差 1e-4（判据要能看见数值差异）
        BAD = {
            "f": ('        keep = (df["date"] >= since).to_numpy()\n'
                  '        df = df[keep]\n'
                  '        df["f"] = fvals[keep]\n',
                  '        df["f"] = fvals\n'
                  '        keep = (df["date"] >= since).to_numpy()\n'
                  '        df = df[keep]\n'),
            # ⚠ 别用 `* 1.0001` 当坏样本：`f` 在下游**只用于排名**（rank/空值筛/Spearman）
            #   ⇒ 单调缩放**逐元素改变数值、整体保持秩不变** ⇒ 输出完全相同，探针会「绿」，
            #   而那不是探针失灵，是这份输入对这类扰动**真的不敏感**（准则：负控的绿须先证明非平凡）。
            #   ⇒ 用**取负**，秩整个翻过来，`r` 必须变。
            "val": ('        df["f"] = fvals[keep]\n',
                    '        df["f"] = -fvals[keep]\n'),
        }[bad_mode]
        c = src.count(BAD[0])
        if c != 1:
            print(f"[rc=2] 喂靶替换命中 {c} 次（必须 1 次）")
            return 2
        new_path = os.path.join(ROOT, "logs", "tmp", f"_oomfix_bad_{bad_mode}_factor_backtester.py")
        with open(new_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(src.replace(*BAD))
        print(f"[喂靶] bad_mode={bad_mode} ⇒ 期望本次【红】")

    new_mod = _load("fb_new", new_path)
    old_mod = _load("fb_old", OLD_PATH)
    print(f"pandas {pd.__version__} · 旧版 {len(old_src)}B · 新版 {len(src)}B")

    panel = build_panel()
    print(f"面板 {panel.shape} · codes {panel['code'].nunique()} · dates {panel['date'].nunique()}")

    bad = 0
    for inf in (False, True):
        fv = build_fv(panel, with_inf=inf)
        for sc in SCENARIOS:
            df_old = panel.copy(deep=True)
            df_new = panel.copy(deep=True)
            fv_old = fv.copy()
            fv_new = fv.copy()
            kw = dict(sc["kw"])
            direction = "high"
            sel = 0.30

            r_o, raw_o, aud_o, con_o = old_mod.FactorBacktester(db_path=":memory:")._backtest_series(
                df_old, fv_old, direction=direction, selection=sel, **kw)
            r_n, raw_n, aud_n, con_n = new_mod.FactorBacktester(db_path=":memory:")._backtest_series(
                df_new, fv_new, direction=direction, selection=sel, **kw)

            ok = (_cmp(r_o, r_n, "r") and _cmp(raw_o, raw_n, "raw")
                  and _cmp(aud_o, aud_n, "audit") and _cmp(con_o, con_n, "contract"))

            # 契约：调用方的帧不得被写脏（列集合 + 值）
            same_cols = list(df_old.columns) == list(df_new.columns) == list(panel.columns)
            same_vals = df_old.equals(panel) and df_new.equals(panel)
            if not (same_cols and same_vals):
                print(f"[DIFF] 调用方帧被写脏: cols_ok={same_cols} vals_old={df_old.equals(panel)} vals_new={df_new.equals(panel)}")
                ok = False
            if not fv_old.equals(fv) or not fv_new.equals(fv):
                print("[DIFF] 调用方 fv 被写脏")
                ok = False

            nrow = len(r_o)
            # ⭐ 非退化断言：'since 晚于全样本' 本来就该 0 行，其余场景必须真的选出票来 ——
            #   否则「两边都是空」= 恒真，这个探针等于没跑（准则 10 / 负控必须非平凡）。
            if "晚于全样本" not in sc["name"] and nrow == 0:
                print(f"[DIFF] {sc['name']}: r=0 行 ⇒ 该场景退化为空对空，不构成等价证据")
                ok = False
            # 契约硬闸：inf=0 时 C1-C4 必须全过（否则说明面板本身不合法，对照落在错的分支上）
            if inf == 0 and not con_o.get("all_pass"):
                print(f"[DIFF] {sc['name']}: inf=0 但 contract.all_pass=False ⇒ 面板不合法")
                print("        ", [c["contract"] for c in con_o.get("checks", []) if not c["pass"]])
                ok = False
            # inf 落在 since 之后 ⇒ 除「晚于全样本」那个空场景外，C3 必须红
            if inf == 1 and "晚于全样本" not in sc["name"] and con_o.get("all_pass"):
                print(f"[DIFF] {sc['name']}: inf=1 但 contract.all_pass=True ⇒ C3 落空")
                ok = False
            flag = "OK " if ok else "BAD"
            print(f"  [{flag}] inf={int(inf)} · {sc['name']:<28} r={nrow} 行 · "
                  f"contract.all_pass={con_o.get('all_pass')} · audit 键={sorted(aud_o)}")
            bad += 0 if ok else 1

    if bad_mode:
        # 喂靶：坏样本下必须红。全绿 ⇒ 探针恒真 ⇒ 探针自己坏了（rc=2）。
        print(f"\n[喂靶] bad_mode={bad_mode} ⇒ {'已变红 ' + str(bad) + ' 个场景 ✓' if bad else '竟然全绿 ✗ 探针恒真'}")
        return 0 if bad else 2
    print(f"\n结果：{'全部等价' if bad == 0 else f'{bad} 个场景不一致'}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
