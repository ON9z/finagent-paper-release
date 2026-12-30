# 收口跑 C —— §5 复现命令（12 条）

> 落盘 2026-11-06。原文产出 = 收口 lane（2026-11-06 00:04Z），消息被截断 ⇒ 本件为落盘版。
> ⚠ 命令逐字保留；今日复核写在文末「补注」。

## 5. 复现命令

全部在 `C:/Users/<USER>\finagent` 下跑。`python` = **3.14.6**（`C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe`）。

```bash
cd /c/Users/<USER>/finagent

# ① 权威计数（唯一权威；⛔ 不要手搓正则）
date '+%Y-%m-%d %H:%M:%S %Z'
python -X utf8 scripts/backlog_status.py --open

# ② 用同一把尺子列未收口项（互证 30）
python -X utf8 logs/tmp/closure_lane_open30_dump.py

# ③ 计数器看不见的行（7 行：5 条真未收口 + N1b 欠翻 + 1 条非 id）
python -X utf8 logs/tmp/closure_lane_blindspot2.py

# ④ A147 量具复核（旧仪器 3 件 vs 放宽中文后 1 件）
python -X utf8 logs/tmp/closure_lane_a147_recount.py

# ⑤ A145 候选行扫描（1171 件 / 32 行候选，须逐条人读）
python -X utf8 logs/tmp/closure_lane_a145_sweep.py

# ⑥ 各条状态格尾部（分类复核）
python -X utf8 logs/tmp/closure_lane_tails.py "A95,W26,W57,W62,A177"

# ⑦ A95 的内存条件（本笔 4.17 GB < 5 GB）
python -X utf8 - <<'PY'
import ctypes
class M(ctypes.Structure):
    _fields_=[('dwLength',ctypes.c_ulong),('dwMemoryLoad',ctypes.c_ulong),
              ('ullTotalPhys',ctypes.c_ulonglong),('ullAvailPhys',ctypes.c_ulonglong),
              ('ullTotalPageFile',ctypes.c_ulonglong),('ullAvailPageFile',ctypes.c_ulonglong),
              ('ullTotalVirtual',ctypes.c_ulonglong),('ullAvailVirtual',ctypes.c_ulonglong),
              ('ullAvailExtendedVirtual',ctypes.c_ulonglong)]
m=M(); m.dwLength=ctypes.sizeof(M)
ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
print('AvailPhys_GB=%.2f'%(m.ullAvailPhys/1024**3))
PY

# ⑧ W72 的前置（ollama）
curl -s -o /dev/null -w "%{http_code}\n" --max-time 5 http://127.0.0.1:11434/api/tags   # 本笔 000

# ⑨ #45 / PEAD 硬门（rc=0 但 verdict=blocked）
python -X utf8 scripts/pead_check_closure.py
sha256sum docs/pead-residual-20261004/check_closure_audit.json
#    预期 = 14a90bd98cbaa727db2013cc0982a099fa5c39f35e741fe28e38c1e84c52d409

# ⑩ A135 ②：备份到底含不含分钟线
ls -la --block-size=M /d/FinAgentData/backups/*/minute_bars.db
python -X utf8 -c "import json;print(json.load(open(r'<EXCLUDED_DATA_ROOT>/backups/20261105_161455/manifest.json',encoding='utf-8'))['items'])"

# ⑪ A95 的代码侧修复仍在
grep -n "_bt_for" src/agent/param_tuner.py

# ⑫ 账本 6 闸（本轮未改账本，无需跑；若改了账本格，这 6 个是唯一合法集合）
python -X utf8 -m pytest tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py \
  tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py \
  tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py -q
```

---

## 补注（2026-11-06 复核）

**④ 已当场复跑**：`python -X utf8 logs/tmp/closure_lane_a147_recount.py` → 末两行 `violations (old instrument, non-process): 3` / `violations (new instrument, non-process): 1`；唯一剩下的件 = `docs/llm-lifecycle-paper-20261029/PAPER-DRAFT.md`。

**⑦ 已当场复跑**：`AvailPhys_GB=5.81`（今晨同一查询 = 4.17）。⚠ 这是**单点瞬时读数**，⛔ 不能当稳定窗口。

**⑨ 已当场复跑**：`sha256sum` → `14a90bd98cbaa727db2013cc0982a099fa5c39f35e741fe28e38c1e84c52d409`，与前手记录**逐字节相同**。`scripts/pead_check_closure.py` 本轮**未重跑**（沿用 2026-11-06 的 rc=0 / `closure_verdict=blocked`）。

**⑩ 已当场复跑**：`manifest.json` 的 items → `{'分钟线训练数据(大)': 'skipped (large, use --all)'}`；`ls` → 只有 `20261030_160809` 一份（13,217 MB）。

**⑪ 已当场复跑**：`grep -n "_bt_for" src/agent/param_tuner.py` → `192:def _bt_for(h: int) -> "FactorBacktester":` · `229:` · `232:`。

**②③⑥ 已当场复跑（rc 全 0，三个脚本都只 `print`、不写盘）**
- ② `closure_lane_open30_dump.py` → `TOTAL 630 OPEN(parser header) 30 OPEN(predicate) 30`（31 行输出）
- ③ `closure_lane_blindspot2.py` → `Counter({'unknown': 31, 'done': 11, 'open': 7, 'not_todo': 1})`（61 行输出）
- ⑥ `closure_lane_tails.py "A95,W26,W57,W62,A177"` → rc=0，15 行输出

**⑤ 未复跑**：`closure_lane_a145_sweep.py` 只 `print` 不写盘，但它的输出是 32 行候选、须逐条人读 ⇒ 本轮不跑，标「未核」。
