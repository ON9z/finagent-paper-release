"""重训模型: 日线LSTM + 分钟LSTM。

调用 trainer 的两个入口:
  1. train_on_real_data() — 日线模型 (用真实分钟数据聚合日线)
  2. train_minute_model()  — 分钟模型

训练配置已含反过拟合措施:
  - Dropout 0.5 (LSTMPredictor FC层)
  - patience 5 (早停)
  - 类别权重平衡
  - ReduceLROnPlateau (LR调度)
  - 3日加权标签 (compute_target horizon=3)
  - 资金流代理特征 (VWAP偏离 + 大单代理 + is_missing)
"""

import sys, time, gc
sys.path.insert(0, ".")
import torch

print(f"=== 模型重训 {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
print(f"GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}")
print()

from src.ml.trainer import TrainingDataPipeline

trainer = TrainingDataPipeline()

# ── 重训前备份现有模型(防坏模型覆盖) ──
# .bak_YYYYMMDD 每日只留一份(同日重复重训不覆盖备份), 回滚时 copy 回来即可。
import os as _os, shutil as _sh
from src.utils.config_loader import get_data_dir as _gdd


def _backup_model(name: str) -> None:
    for suffix in (".pt", ".meta.json"):
        p = str(_gdd() / "models" / (name + suffix))
        if not _os.path.exists(p):
            continue
        bak = p + ".bak_" + time.strftime("%Y%m%d")
        if not _os.path.exists(bak):
            _sh.copy2(p, bak)
            print(f"[backup] {name}{suffix} -> {bak}")


_backup_model("ml_model_real")
_backup_model("ml_model_minute")

# 1. 日线模型
print("=" * 60)
print("[1/2] 训练日线 LSTM 模型 (真实分钟数据聚合)")
print("=" * 60)
try:
    gc.collect(); torch.cuda.empty_cache()
    result_daily = trainer.train_on_real_data()
    print(f"\n日线模型结果: {result_daily}")
except Exception as e:
    print(f"\n日线模型训练失败: {e}")
    import traceback; traceback.print_exc()

print()

# 2. 分钟模型
print("=" * 60)
print("[2/2] 训练分钟 LSTM 模型")
print("=" * 60)
try:
    gc.collect(); torch.cuda.empty_cache()
    result_minute = trainer.train_minute_model()
    print(f"\n分钟模型结果: {result_minute}")
except Exception as e:
    print(f"\n分钟模型训练失败: {e}")
    import traceback; traceback.print_exc()

print(f"\n=== 重训完成 {time.strftime('%H:%M:%S')} ===")

# 推送训练完成(飞书/微信)
try:
    from src.utils.notify import get_notifier
    msg_parts = []
    if 'result_daily' in dir() and isinstance(result_daily, dict):
        msg_parts.append(f"日线 test_acc={result_daily.get('test_acc', 'N/A')}")
    if 'result_minute' in dir() and isinstance(result_minute, dict):
        msg_parts.append(f"分钟 test_acc={result_minute.get('test_accuracy', 'N/A')}")
    get_notifier().send("模型重训完成", "\n".join(msg_parts) if msg_parts else "无结果")
except Exception as e:
    print(f"推送失败: {e}")
