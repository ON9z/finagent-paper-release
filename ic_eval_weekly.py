"""周度因子 IC 评估 — 监控特征有效性（alive/dead 转换）。

每周运行一次，输出各因子的截面 IC + alive/reversed/dead 分类，
报告写入日志，用于及时发现特征失效（如反转市下动量特征集体 reversed）。

用法:
    python ic_eval_weekly.py
"""
import subprocess
import sys
from datetime import datetime

# ⚠ 2026-10-08 修复：本脚本 2026-08-29 起【连续 6 周】rc=1，报告里 6 条 traceback 全在
#    第 23 行 `print(result.stdout)` —— UnicodeEncodeError: 'gbk' codec can't encode U+FFFD。
#    根因（已实测）：内层脚本按 GBK 出字，本脚本按 utf-8 解码 ⇒ 58 个 U+FFFD ⇒
#    再 print 到 GBK 控制台就炸。修法 = 两侧各自强制 UTF-8（本仓既有惯例）。
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, ".")

print(f"=== 周度因子 IC 评估 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===", flush=True)

result = subprocess.run(
    [sys.executable, "scripts/eval_factor_ic.py", "--top", "200", "--days", "120"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=r"C:/Users/<USER>\finagent",
)

print(result.stdout)
if result.returncode != 0:
    print("ERR:", result.stderr[-1500:])
