#!/usr/bin/env bash
# ⭐ 探针 · 候选#2「经 harness 包装层的 eval 嵌套引号传 heredoc ⇒ body 被吃掉 ⇒ `python -` 挂死」
#
# **只读**：两段被执行的代码只 print，⛔ 不写文件；外层 `timeout` 兜底，⛔ 不会真挂住。
#
# ⚠ 本探针**不预设结论**：它把两层各自的 rc **原样报出来**。
#   rc=124 ⇒ 该层确实挂死（原判成立）；rc=0 ⇒ **本环境未复现**（原判的机制未在此重现）。
#   ⛔ 只跑「plain 层」就宣布「原判证伪」是**单侧**的 —— 必须两层都跑、都报。
#
# 用法：bash scripts/_probe_heredoc_layers_20261016.sh   （输出里逐层看 rc）

set -u
cd "$(dirname "$0")/.." || exit 9
TL=8

echo "=============================================================================="
echo "⭐ 探针 #2：heredoc 的两层（plain vs eval 嵌套引号）· timeout=${TL}s"
echo "=============================================================================="
echo "env 里与引号/解析相关的变量："
env | grep -E '^(BASH_ENV|SHELL|MSYS|OSTYPE)=' | sed 's/^/   /' || true

echo
echo "-- ① plain heredoc（预期 rc=0）--"
timeout "${TL}" bash -c "python -X utf8 - <<'PY'
print('   [plain] body 完整送达')
PY
"
rc1=$?
echo "   rc=${rc1}"

echo
echo "-- ② eval 嵌套引号层（原判说这一层会被吃掉 body）--"
timeout "${TL}" bash -c "eval 'python -X utf8 - <<'\''PY'\''
print(\"   [nested-eval] body 完整送达\")
PY
'"
rc2=$?
echo "   rc=${rc2}"

echo
echo "------------------------------------------------------------------------------"
printf '  ① plain      rc=%s  %s\n' "${rc1}" "$([ "${rc1}" -eq 0 ] && echo '送达' || echo '⚠ 未送达/异常')"
printf '  ② nested-eval rc=%s  %s\n' "${rc2}" "$([ "${rc2}" -eq 124 ] && echo '⛔ 挂死（原判在此层成立）' || ([ "${rc2}" -eq 0 ] && echo '⚠ 送达 ⇒ 原判的机制在【本环境】未复现' || echo '⚠ 异常 rc'))"
echo
echo "⚠ 读法：本脚本只证明「这两层在【本机本次】各自的行为」，⛔ 不证明 harness 包装层没有别的形态。"
[ "${rc1}" -eq 0 ] || exit 2
exit 0
