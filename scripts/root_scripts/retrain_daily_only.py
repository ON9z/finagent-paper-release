"""仅重训日线 LSTM 模型(分钟模型已判死下线, 跳过省时)。

修复 08-29 两件事:
  1. 日期 join bug: stock_daily_qfq.date 已从 YYYYMMDD 转 YYYY-MM-DD, 资金流/板块/市场特征恢复。
  2. 估值价值因子: valuation_baostock_hist 全宇宙回补后, _ENABLE_VALUATION_FEATURES 控制是否纳入。

用法:
    python retrain_daily_only.py --val on    # 纳入估值(默认)
    python retrain_daily_only.py --val off   # 不纳入估值
"""
import sys, time, gc
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, ".")
import torch

print(f"=== 日线模型重训 {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
print(f"GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}")

import argparse
p = argparse.ArgumentParser()
p.add_argument("--val", choices=["on", "off"], default="on")
args = p.parse_args()

from src.ml import trainer as T
T._ENABLE_VALUATION_FEATURES = (args.val == "on")
print(f"估值特征: {'开' if args.val == 'on' else '关'}")

from src.ml.trainer import TrainingDataPipeline
import os as _os, shutil as _sh
from src.utils.config_loader import get_data_dir as _gdd


def _backup_model(name):
    for suffix in (".pt", ".meta.json"):
        p = str(_gdd() / "models" / (name + suffix))
        if not _os.path.exists(p):
            continue
        bak = p + ".bak_" + time.strftime("%Y%m%d")
        if not _os.path.exists(bak):
            _sh.copy2(p, bak)
            print(f"[backup] {name}{suffix} -> {bak}")


_backup_model("ml_model_real")

trainer = TrainingDataPipeline()
gc.collect()
torch.cuda.empty_cache()
result = trainer.train_on_real_data()
print(f"\n日线模型结果: {result}")

try:
    from src.utils.notify import get_notifier
    msg = "无结果"
    if isinstance(result, dict):
        msg = f"日线 test_acc={result.get('test_acc','N/A')} test_auc={result.get('test_auc','N/A')} test_edge={result.get('test_edge','N/A')}"
    get_notifier().send("日线模型重训完成(修复日期join+估值)", msg)
except Exception as e:
    print(f"推送失败: {e}")
print(f"=== 完成 {time.strftime('%H:%M:%S')} ===")
