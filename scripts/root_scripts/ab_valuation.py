"""A/B: 估值价值因子(PE/PB/PS/PCF)是否增 signal(2026-08-29, Task #140)。

背景: 日线 ML 定论「瓶颈是特征非模型」(GBDT AUC 0.496), 缺失 Fama-French 价值因子。
全宇宙估值回补(valuation_baostock_hist)完成后, 用 GBDT 强基线 A/B 对比「有/无估值特征」,
只差「pe_ttm/pb/ps_ttm/pcf_ncf 四列」一个变量, 隔离出「估值是否增 signal」的答案。

用法(必须两个独立进程, 避免进程内 _DAILY_FEATURE_DF_CACHE 串臂):
    python ab_valuation.py --val on    # 有估值(52 特征)
    python ab_valuation.py --val off   # 无估值(48 特征, 基线)

判读: test AUC 提升 → 估值因子有信号, 纳入生产; 不变/下降 → 估值无信号, 弃用。
"""
import sys, argparse, time, json
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, ".")
import torch

p = argparse.ArgumentParser()
p.add_argument("--val", choices=["on", "off"], default="on")
args = p.parse_args()
arm = args.val

from src.ml import trainer as T
T._ENABLE_VALUATION_FEATURES = (arm == "on")

print(f"=== 估值 A/B 臂 [{arm}] 启动 {time.strftime('%Y-%m-%d %H:%M:%S')} "
      f"(估值特征={'开' if arm == 'on' else '关'}) ===")
print(f"GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}")

from src.ml.trainer import TrainingDataPipeline
res = TrainingDataPipeline().train_gbdt_baseline()

print("\n=== A/B RESULT (json) ===")
print(json.dumps(res, ensure_ascii=False, default=str, indent=2))

if isinstance(res, dict) and "test" in res:
    t = res["test"]
    print("\n=== 关键指标 ===")
    print(f"  n_feats = {res.get('n_feats')}")
    print(f"  test AUC  = {t.get('auc')}")
    print(f"  test edge = {t.get('edge')}")
    print(f"  test MCC  = {t.get('mcc')}")
    print(f"  test acc  = {t.get('acc')} (baseline {t.get('baseline')})")
print("=== DONE ===")
