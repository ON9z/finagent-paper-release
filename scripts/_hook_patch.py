# -*- coding: utf-8 -*-
"""把 pre-commit 里「逐个 pytest」改成「一次 pytest + --junitxml 判定」（⚠ 在副本上改，⛔ 不动原文件）。

## 依据（外部顾问 2026-09-29 项①，逐字要点）
- ⭐ **判定⛔ 不解析 pytest 人类输出，用 `--junitxml`**
- ⭐ **`_grfail` 用【换行】分隔**（⛔ 不用空格拼 ⇒ 文件名有空格也不裂）
- ⭐ **按 testcase 的 `file` 属性分组**（⛔ 不解析 `::id`）⇒ 参数化 id 里的空格/斜杠/中文不影响
- ⭐ **fail closed**：pytest 非零但 XML **缺失/不可解析/无失败节点** ⇒ **按全量失败处理**
- ⭐ 缺预期文件 ⇒ **红并报 `missing`**，⛔ 不许静默跳过
- ⚠ 失败时判定**不回退**逐个跑；回退只用于**展示**（本版⛔ 不做回退，直接从 XML 取文本）
"""
from __future__ import annotations

import pathlib
import sys

P = pathlib.Path(r"C:/Users/<USER>\finagent\logs\tmp\pre-commit.work")
t = P.read_text(encoding="utf-8", errors="replace")

OLD = '''        if [ -f "$_grroot/tests/$_grt.py" ]; then
            if ! _o=$(cd "$_grroot" && "$PY" -X utf8 -m pytest "tests/$_grt.py" -q 2>&1); then
                _grfail="$_grfail $_grt"
                _grout="$_grout
--- $_grt ---
$(echo "$_o" | tail -6)"
            fi
        fi
    done
'''

NEW = '''        # ⭐⭐ 2026-09-29 改（外部顾问项①）：这一轮**只收集**，不跑
        #   ⚠ 原来这里【逐个】启动 python+pytest（12 次）⇒ 实测 20,800 ms；
        #     合并成一次 ⇒ 16,277 ms（省 4.5 s/次）。
        if [ -f "$_grroot/tests/$_grt.py" ]; then
            _grtests="$_grtests tests/$_grt.py"
        else
            # ⭐ 缺预期文件 ⇒ **红**（⛔ 不许静默跳过）—— 顾问喂靶 ⑥
            _grmissing="$_grmissing $_grt"
        fi
    done
    # ⭐⭐ 判定：**一次** pytest + `--junitxml`（⛔ 不解析人类输出）——顾问项①的核心
    _grtests=$(echo "$_grtests")
    if [ -n "$_grmissing" ]; then
        _grfail="missing:$_grmissing"
    elif [ -n "$_grtests" ]; then
        _xmlf="${TMPDIR:-/tmp}/_finagent_gr_$$.xml"
        if ! _o=$(cd "$_grroot" && "$PY" -X utf8 -m pytest $_grtests -q --tb=short --junitxml="$_xmlf" 2>&1); then
            # ⭐ **fail closed**：pytest 非零却解析不出红文件 ⇒ 按【全量失败】处理（⛔ 不放行）
            _grfail=$(cd "$_grroot" && "$PY" -X utf8 - "$_xmlf" <<'GATE_PY'
import sys, xml.etree.ElementTree as ET
try:
    root = ET.parse(sys.argv[1]).getroot()
except Exception:
    print("__XML_PARSE_FAILED__"); raise SystemExit
bad = []
for tc in root.iter("testcase"):
    if tc.find("failure") is None and tc.find("error") is None:
        continue
    # ⭐ 按 testcase 的 `file` 属性分组（⛔ 不解析 ::id）⇒ 参数化 id 里的空格/中文不影响
    f = tc.get("file") or (tc.get("classname", "").replace(".", "/") + ".py")
    if f not in bad:
        bad.append(f)
print("\\n".join(bad))
GATE_PY
)
            if [ -z "$_grfail" ] || [ "$_grfail" = "__XML_PARSE_FAILED__" ]; then
                _grfail="__GATE_PARSE_FAILED__"
                _grout="pytest 非零，但 XML 缺失/不可解析/无失败节点 ⇒ **按全量失败处理**（fail closed）"
            else
                # ⭐ 展示：只从 XML 取红文件的**失败文本尾 6 行**（⚠ 只给人看，⛔ 不参与判定）
                _grout=$(cd "$_grroot" && "$PY" -X utf8 - "$_xmlf" <<'GATE_SHOW'
import sys, xml.etree.ElementTree as ET
from collections import OrderedDict
try:
    root = ET.parse(sys.argv[1]).getroot()
except Exception:
    raise SystemExit
bad = OrderedDict()
for tc in root.iter("testcase"):
    node = tc.find("failure") or tc.find("error")
    if node is None:
        continue
    f = tc.get("file") or (tc.get("classname", "").replace(".", "/") + ".py")
    txt = (node.get("message") or "") + "\\n" + (node.text or "")
    bad.setdefault(f, []).append(txt)
for f, texts in bad.items():
    print("--- %s ---" % f)
    for x in texts:
        print("\\n".join(x.splitlines()[-6:]))
GATE_SHOW
)
                # ⚠ 兜底：XML 说红但抽不出文本 ⇒ 仍要报出文件名（⛔ 不许变成空）
                if [ -z "$_grout" ]; then _grout="$_grfail"; fi
            fi
        else
            _grfail=""; _grout=""
        fi
        rm -f "${_xmlf:-}" 2>/dev/null
    fi
'''

if OLD not in t:
    print("  ⛔ 锚点没匹配 ⇒ ⛔ 不改")
    sys.exit(1)

# ⚠ 变量初始化（⚠ 原来没有这两个变量）
ANCHOR = '    _grfail=""\n    _grout=""\n'
if ANCHOR not in t:
    print("  ⛔ 找不到初始化锚点 ⇒ ⛔ 不改"); sys.exit(2)
t = t.replace(ANCHOR, '    _grfail=""\n    _grout=""\n    _grtests=""\n    _grmissing=""\n', 1)
t = t.replace(OLD, NEW, 1)
P.write_text(t, encoding="utf-8")
back = P.read_text(encoding="utf-8", errors="replace")
print("  补丁后 %d -> %d 字节 · _grtests 在位=%s · junitxml 在位=%s · fail closed 在位=%s"
      % (len(t.encode()), len(back.encode()),
         "_grtests" in back, "--junitxml" in back, "__GATE_PARSE_FAILED__" in back))
