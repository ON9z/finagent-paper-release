"""Tier 2 受控 A/B 实验：真·分钟聚合特征在 119 只子集是否有增量信号。

基线 = 日线特征（FeatureEngineer.compute_all 全量）
增强 = 日线 + 6 个分钟聚合特征
方法论（防 Q1 四坑）：
  - 执行时滞：特征只用 t 日收盘前的分钟数据，预测 t+1~t+3 方向，无未来函数。
  - 数据耦合：挑 6 个正交特征（波动率/量分布/资金流偏离/路径效率/大单），再报逐特征 IC 供剪枝。
  - 噪声放大：对数收益（尺度无关），只保留有完整分钟数据的交易日。
  - 捷径过拟合：严格按日期时间切分(60/20/20)，股内建序列(不跨股票)，3 种子求均值±std。

不覆盖 ml_model_real.pt，不触碰生产 train_on_real_data 路径。
"""
import sys, time, sqlite3


def main():
    sys.path.insert(0, ".")
    sys.stdout.reconfigure(encoding="utf-8")

    import numpy as np
    import pandas as pd
    import torch

    from src.ml.trainer import FeatureEngineer, LSTMPredictor, DEVICE

    MDB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
    DDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    SEQ_LEN = 10
    SEEDS = [0, 1, 2]

    print(f"GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}", flush=True)

    # ── 1. 119 只子集 ──
    conn = sqlite3.connect(MDB)
    codes = [r[0] for r in conn.execute("SELECT DISTINCT code FROM minute_bars_hist").fetchall()]
    conn.close()
    print(f"[1] 分钟子集 {len(codes)} 只", flush=True)

    # ── 2. 日线数据（这 119 只）──
    conn = sqlite3.connect(DDB)
    ph = ",".join("?" * len(codes))
    daily = pd.read_sql_query(
        f"SELECT code, date, open, high, low, close, volume, amount "
        f"FROM stock_daily WHERE close>0 AND code IN ({ph}) ORDER BY code, date",
        conn, params=codes)
    conn.close()
    print(f"[2] 日线 {len(daily)} 行 / {daily['code'].nunique()} 只", flush=True)
    daily["date"] = daily["date"].astype(str).str[:10]
    daily["code"] = daily["code"].astype(str)

    # ── 3. 日线特征 + target（按股分组）──
    fe = FeatureEngineer()
    daily = daily.sort_values(["code", "date"])
    for c in ["open", "high", "low", "close", "volume", "amount"]:
        daily[c] = pd.to_numeric(daily[c], errors="coerce")
    daily = daily.dropna(subset=["close"])
    code_map = daily["code"]  # groupby.apply 会丢弃分组列，先保存再按 index 回填
    daily = daily.groupby("code", group_keys=False).apply(
        lambda g: fe.compute_target(fe.compute_all(g)))
    daily = daily.dropna()
    daily["code"] = code_map
    base_feats = fe.get_feature_columns(daily)
    print(f"[3] 日线特征 {len(base_feats)} 个；行数 {len(daily)}", flush=True)

    # ── 4. 分钟聚合特征 ──
    conn = sqlite3.connect(MDB)
    mb = pd.read_sql_query(
        "SELECT code, day, open, high, low, close, volume FROM minute_bars_hist "
        "WHERE close>0 ORDER BY code, day", conn)
    conn.close()
    mb["date"] = mb["day"].astype(str).str[:10]
    mb["code"] = mb["code"].astype(str)
    for c in ["open", "high", "low", "close", "volume"]:
        mb[c] = pd.to_numeric(mb[c], errors="coerce")
    mb = mb.sort_values(["code", "day"])

    # 逐股逐日向量化聚合
    mb["log_close"] = np.log(mb["close"].replace(0, np.nan))
    mb["logret"] = mb.groupby(["code", "date"])["log_close"].diff().fillna(0.0)
    mb["abs_logret"] = mb["logret"].abs()
    mb["logret2"] = mb["logret"] ** 2
    mb["amt"] = mb["volume"] * mb["close"]
    # 大单代理：当日量 > 3×中位量的 bar 成交量占比
    mb["med_vol"] = mb.groupby(["code", "date"])["volume"].transform("median")
    mb["large_vol"] = np.where(mb["volume"] > 3 * mb["med_vol"], mb["volume"], 0.0)
    # bar 位置（开盘/收盘量集中度，30 分钟 = 6 根）
    mb["bar_idx"] = mb.groupby(["code", "date"]).cumcount()
    mb["n_bars"] = mb.groupby(["code", "date"])["bar_idx"].transform("max") + 1
    mb["is_open"] = (mb["bar_idx"] < 6).astype(float)
    mb["is_close"] = (mb["bar_idx"] >= mb["n_bars"] - 6).astype(float)
    mb["open_vol"] = mb["volume"] * mb["is_open"]
    mb["close_vol"] = mb["volume"] * mb["is_close"]
    g_open = mb.groupby(["code", "date"])["open"].first().rename("day_open")
    g_close = mb.groupby(["code", "date"])["close"].last().rename("day_close")

    agg = mb.groupby(["code", "date"]).agg(
        realized_vol=("logret2", "sum"),
        path_sum_abs=("abs_logret", "sum"),
        total_vol=("volume", "sum"),
        sum_amt=("amt", "sum"),
        close=("close", "last"),
        open_vol=("open_vol", "sum"),
        close_vol=("close_vol", "sum"),
        large_vol=("large_vol", "sum"),
        n_bars=("n_bars", "first"),
    ).reset_index()
    agg = agg.merge(g_open, on=["code", "date"], how="left")
    agg = agg.merge(g_close, on=["code", "date"], how="left")

    vwap = agg["sum_amt"] / agg["total_vol"].replace(0, np.nan)
    agg["intraday_vwap_dev"] = (agg["close"] - vwap) / vwap.replace(0, np.nan)
    agg["open_vol_ratio"] = agg["open_vol"] / agg["total_vol"].replace(0, np.nan)
    agg["close_vol_ratio"] = agg["close_vol"] / agg["total_vol"].replace(0, np.nan)
    agg["large_order_ratio"] = agg["large_vol"] / agg["total_vol"].replace(0, np.nan)
    day_logret = np.log((agg["day_close"] / agg["day_open"].replace(0, np.nan)).replace(0, np.nan))
    agg["intraday_eff"] = day_logret.abs() / (agg["path_sum_abs"] + 1e-9)

    minute_feats = ["realized_vol", "intraday_vwap_dev", "open_vol_ratio",
                    "close_vol_ratio", "large_order_ratio", "intraday_eff"]
    mf = agg[["code", "date"] + minute_feats].copy()
    print(f"[4] 分钟特征 {len(mf)} 条 (code,date)", flush=True)

    # ── 5. 合并（只保留有完整分钟数据的交易日，避免 0 填充伪信号）──
    daily = daily.merge(mf, on=["code", "date"], how="left")
    daily = daily[daily["realized_vol"].notna()]
    print(f"[5] 合并后 {len(daily)} 行（均有分钟数据）", flush=True)

    aug_feats = base_feats + minute_feats
    print(f"[5] 增强特征 {len(aug_feats)} 个", flush=True)

    # ── 6. 日期时间切分 ──
    all_dates = sorted(daily["date"].unique())
    n_dates = len(all_dates)
    tr_dates = set(all_dates[:int(n_dates * 0.6)])
    va_dates = set(all_dates[int(n_dates * 0.6):int(n_dates * 0.8)])
    te_dates = set(all_dates[int(n_dates * 0.8):])
    print(f"[6] 日期切分 train={len(tr_dates)} val={len(va_dates)} test={len(te_dates)}", flush=True)

    y = daily["target"].values.astype(np.float32)
    dates = daily["date"].values
    codes_arr = daily["code"].values


    def build_sequences(X, mask):
        """股内建序列（不跨股票），mask 为全局布尔行掩码。"""
        pos = np.where(mask)[0]
        order = sorted(pos, key=lambda i: (codes_arr[i], dates[i]))
        Xs, ys = [], []
        i = 0
        while i < len(order):
            j = i
            while j < len(order) and codes_arr[order[j]] == codes_arr[order[i]]:
                j += 1
            block = order[i:j]  # 同一只股票连续窗口（按日期）
            for k in range(len(block) - SEQ_LEN):
                win = block[k:k + SEQ_LEN]
                Xs.append(X[win])
                ys.append(y[block[k + SEQ_LEN - 1]])
            i = j
        return np.array(Xs, dtype=np.float32), np.array(ys, dtype=np.float32)


    def train_eval(feats_list, seed):
        Xraw = daily[feats_list].values.astype(np.float32)
        Xraw = np.nan_to_num(Xraw, nan=0.0, posinf=1.0, neginf=-1.0)
        means = Xraw.mean(0)
        stds = Xraw.std(0) + 1e-8
        X = (Xraw - means) / stds
        X = np.nan_to_num(X, nan=0.0)

        tr_mask = np.isin(dates, list(tr_dates))
        va_mask = np.isin(dates, list(va_dates))
        te_mask = np.isin(dates, list(te_dates))
        Xtr, ytr = build_sequences(X, tr_mask)
        Xva, yva = build_sequences(X, va_mask)
        Xte, yte = build_sequences(X, te_mask)

        torch.manual_seed(seed); np.random.seed(seed)
        model = LSTMPredictor(len(feats_list), hidden_dim=64, num_layers=2).to(DEVICE)
        opt = torch.optim.Adam(model.parameters(), lr=0.001)
        crit = torch.nn.BCELoss()
        sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="max", factor=0.5, patience=3)

        Xt = torch.tensor(Xtr); yt = torch.tensor(ytr).unsqueeze(1)
        Xv = torch.tensor(Xva); yv = torch.tensor(yva).unsqueeze(1)
        Xe = torch.tensor(Xte); ye = torch.tensor(yte).unsqueeze(1)
        BS = 512

        best_val = 0; best_state = None; pc = 0; patience = 5
        for _ep in range(50):
            model.train()
            for i in range(0, len(Xt), BS):
                end = min(i + BS, len(Xt))
                opt.zero_grad()
                loss = crit(model(Xt[i:end].to(DEVICE)), yt[i:end].to(DEVICE))
                loss.backward(); opt.step()
            model.eval()
            with torch.no_grad():
                correct = total = 0
                for i in range(0, len(Xv), BS):
                    end = min(i + BS, len(Xv))
                    p = model(Xv[i:end].to(DEVICE))
                    correct += ((p > 0.5).float().squeeze() == yv[i:end].to(DEVICE).squeeze()).float().sum().item()
                    total += end - i
                acc = correct / total if total else 0
            sched.step(acc)
            if acc > best_val:
                best_val = acc; best_state = {k: v.clone() for k, v in model.state_dict().items()}; pc = 0
            else:
                pc += 1
                if pc >= patience:
                    break
        if best_state:
            model.load_state_dict(best_state)

        def ev(Xa, ya):
            model.eval()
            correct = total = 0
            with torch.no_grad():
                for i in range(0, len(Xa), BS):
                    end = min(i + BS, len(Xa))
                    p = model(Xa[i:end].to(DEVICE))
                    correct += ((p > 0.5).float().squeeze() == ya[i:end].to(DEVICE).squeeze()).float().sum().item()
                    total += end - i
            return correct / total if total else 0

        return ev(Xe, ye), ev(Xt, yt), len(Xte)


    # ── 7. A/B ──
    print(f"[7] 训练 A/B（各 {len(SEEDS)} 种子）", flush=True)
    results = {}
    for name, flist in [("基线(日线)", base_feats), ("增强(+分钟)", aug_feats)]:
        tests, trains = [], []
        for s in SEEDS:
            te, tr, nseq = train_eval(flist, s)
            tests.append(te); trains.append(tr)
            print(f"  {name} seed={s} test={te:.4f} train={tr:.4f} nseq={nseq}", flush=True)
        results[name] = (np.mean(tests), np.std(tests), np.mean(trains))
        print(f"  ==> {name}: test {np.mean(tests):.4f}±{np.std(tests):.4f}  "
              f"train {np.mean(trains):.4f}", flush=True)

    b = results["基线(日线)"][0]
    a = results["增强(+分钟)"][0]
    print(f"\n>>> 增量 = {a - b:+.4f} ({(a - b) * 100:+.2f}pp)", flush=True)

    # ── 8. 分钟特征 IC（train 集，对 3 日方向 target 的皮尔逊相关）──
    print("\n[8] 分钟特征 IC（train 集，对 target）", flush=True)
    tr_mask = np.isin(dates, list(tr_dates))
    for c in minute_feats:
        v = pd.to_numeric(daily.loc[tr_mask, c], errors="coerce")
        ic = v.corr(daily.loc[tr_mask, "target"])
        print(f"  {c}: IC={ic:+.4f}", flush=True)

    print(f"\n=== 完成 {time.strftime('%H:%M:%S')} ===", flush=True)


if __name__ == "__main__":
    main()
