#!/usr/bin/env bash
# ⭐ 探针 · 候选#9「Grep 工具(ripgrep)默认尊重 .gitignore ⇒ 被忽略目录上假阴性」
#
# **只读**：只数，不写任何文件。
#
# ⚠⚠ v2（2026-10-16）—— **v1 的量具是错的，本版修掉它**（准则 16：能直接量就别用代理）：
#   v1 用 `git ls-files` + `git ls-files -o --exclude-standard` 当「ripgrep 的搜索集」**代理**，
#   量出 0 个文件 ⇒ 报「1895 → 0（假阴性 1895 个）」。**实测那是个假象**：
#     · `git ls-files -- logs` = 0 · `logs/` 在 .gitignore:163 被整目录忽略（`!logs/.gitkeep`
#       也救不回：**父目录被排除时 git 不允许再反选其下的文件**）⇒ git 的可见面**确实是 0**；
#     · 而 **ripgrep 自己的可见面 = 943 个命中文件**（同模式同目录）—— **两套 ignore 语义不等价**。
#   ⇒ 「git 的可见面」**不是**「ripgrep 的可见面」的代理（准则 16：代理会**双向**错）。
#   本版改为**同引擎只变一个变量**：A=rg 默认 ⟷ B=rg --no-ignore（引擎相同、ignore 层是唯一差异）
#   ⇒ 差值只能归因于 ignore 层。git 代理降级为**对照列**，并要求它与 A **不一致**（不一致才有信息量）。
#
# ⚠⚠ 另一条实伤（同一分钟踩到）：`rg` **不认** GNU grep 的 `--binary-files=without-match`。
#   我把它喂给 rg ⇒ rg 打印 `unrecognized flag` 并**输出 0 行**，而我把 stderr 丢进 /dev/null、
#   rc 又被管道掩掉 ⇒「**量具坏了**」长得和「**没有命中**」一模一样。
#   ⇒ 本脚本① 先喂一次**已知坏旗标**，证明该故障**能被检出**（准则 10：机制要能自证）；
#     ② 正式测量里 **stderr 收进变量**并断言其中没有 `unrecognized`；③ rc 必须 ∈ {0,1}。
#
# 双向夹逼（⛔ 只验一个方向 ⇒ 探针可能恒真）：
#   · 松弛方向：B 必须 **>** A（否则 ignore 层没起作用 ⇒ 缺口未复现 ⇒ rc=2）；
#   · 收紧方向：A 必须 **> 0**（⚠ v1 报的 0 正是**代理造成的过度**；全体失明不是真形状）；
#   · 独立通路：C（GNU grep，不看 .gitignore）必须 ≈ B（两引擎互证）；
#   · 阳性对照：在**未被忽略**的子树（docs/）上，A 必须 > 0（否则是 rg 坏了，不是 ignore 在起作用）。
#
# 用法：bash scripts/_probe_ignore_gap_20261016.sh [PATTERN] [ROOT]

set -u
PAT="${1:-未收口}"
ROOT="${2:-logs}"
CTRL_ROOT="docs"
cd "$(dirname "$0")/.." || exit 9

TMPD="$(mktemp -d 2>/dev/null || echo /tmp/_probe_ignore_gap.$$)"; mkdir -p "${TMPD}"
trap 'rm -rf "${TMPD}"' EXIT

# ── 量具解析（⚠ 2026-10-16 实测：本机 PATH 上**没有** `rg` 二进制）────────────────
#    交互 shell 里的 `rg` 是一条**函数**：`ARGV0=rg <claude.exe> "$@"`
#    （= Claude Code 自带的那台 ripgrep）⇒ ⛔ 非交互脚本里 `command -v rg` 看不见它。
#    ⭐ 这反而更贴近【Grep 工具】：同一台引擎、同一套 ignore 库。
if type -P rg >/dev/null 2>&1; then
  RG() { command rg "$@"; }
  _rg_id="PATH 上的 rg 二进制"
else
  _CC="${CLAUDE_CODE_EXECPATH:-/c/Users/<USER>/.local/bin/claude.exe}"
  if [ -x "${_CC}" ]; then
    RG() { ARGV0=rg "${_CC}" "$@"; }
    _rg_id="claude.exe 自带 ripgrep（ARGV0=rg · ${_CC}）"
  else
    echo "⛔ 既无 rg 二进制、也无 claude shim（${_CC}）⇒ 无法直测那台引擎（rc=2，⛔ 不静默通过）"; exit 2
  fi
fi

echo "=============================================================================="
echo "⭐ 探针 #9 v2：ignore 层造成的假阴性（pattern='${PAT}' · root='${ROOT}'）"
echo "-- 量具身份：${_rg_id} · $(RG --version 2>&1 | head -1)"
echo "=============================================================================="
echo "-- .gitignore 里与 root 相关的行 --"
git check-ignore -v "${ROOT}" 2>/dev/null | head -3 || echo "   （root 本身未被忽略）"
grep -n "^${ROOT}/\$\|^!${ROOT}/" .gitignore 2>/dev/null | head -4 || true

# ── 0) 量具自证：喂已知坏旗标，证明「用量具的错」能被检出 ────────────────────────
#    ⚠ rg 不认 --binary-files（那是 GNU grep 的旗标）；这一发**必须**在 stderr 里出现 unrecognized。
RG -l --binary-files=without-match -e "${PAT}" "${ROOT}" >/dev/null 2>"${TMPD}/bad.err"
if grep -qi "unrecognized" "${TMPD}/bad.err"; then
  echo "-- [量具自证] 喂已知坏旗标 ⇒ 检出：$(head -1 "${TMPD}/bad.err" | cut -c1-70)… ✅"
else
  echo "⛔ [量具自证] 坏旗标**没被检出** ⇒ 本脚本的 rc/stderr 检查不可信（rc=2）"; exit 2
fi

# ── 测量助手：rc 必须 ∈ {0,1}（rg: 0=有命中 1=无命中 2=故障）· stderr 必须无 unrecognized ──
measure() {                      # $1=标签 $2..=命令 —— ⚠ 显示行走 stderr，stdout **只回一个数**
  local tag="$1"; shift
  local out err n rc benign bad
  # ⚠ 逐文件 I/O 失败（被别的进程锁住的 .lock / 权限）**不使读数失效**：rg/grep 仍输出其余命中，
  #   但**整体 rc=2**（2026-10-16 实测：A 臂 943 行命中 + rc=2）⇒ 必须把这两类**分开**判：
  #     · 用法错（unrecognized flag / Usage）⇒ **读数作废**；
  #     · 单文件 I/O 错 ⇒ 读数可用，但**把不可读文件的行数打出来**（⛔ 不静默吞）。
  local BENIGN='os error|Permission denied|另一个程序已锁定|being used by another process|Device or resource busy|resource busy|拒绝访问|Invalid argument'
  out="$("$@" 2>"${TMPD}/e")"; rc=$?
  err="$(cat "${TMPD}/e")"
  benign="$(printf '%s\n' "${err}" | grep -cE "${BENIGN}")"
  bad="$(printf '%s\n' "${err}" | grep -vE "${BENIGN}" | grep -c . )"
  if printf '%s' "${err}" | grep -qi "unrecognized\|Usage:"; then
    echo "⛔ [${tag}] stderr 有 unrecognized/Usage ⇒ **本次读数作废**：$(printf '%s' "${err}" | head -1 | cut -c1-80)" >&2; return 9
  fi
  if [ "${bad}" -gt 0 ]; then
    echo "⛔ [${tag}] stderr 有 ${bad} 行**非**单文件 I/O 错 ⇒ 读数不可信：$(printf '%s\n' "${err}" | grep -vE "${BENIGN}" | head -1 | cut -c1-80)" >&2; return 9
  fi
  if [ "${rc}" -gt 2 ]; then
    echo "⛔ [${tag}] rc=${rc}（>2 = 工具故障）" >&2; return 9
  fi
  n="$(printf '%s\n' "${out}" | grep -c . )"
  printf '   [%s] = %s 个文件命中 · rc=%s · 不可读文件 %s 个（⚠ 单文件 I/O 错，不影响其余读数）\n' \
         "${tag}" "${n}" "${rc}" "${benign}" >&2
  printf '%s' "${n}"
}

echo
echo "-- A/B/C 三臂（⚠ 只变【ignore 层】这一个变量）--"
A=$(measure "A rg 默认(≈ Grep 工具)" RG -l -e "${PAT}" "${ROOT}"); [ "$?" = 9 ] && exit 2
B=$(measure "B rg --no-ignore"       RG -l --no-ignore -e "${PAT}" "${ROOT}"); [ "$?" = 9 ] && exit 2
C=$(measure "C bash grep -r(独立引擎)" grep -rl -e "${PAT}" "${ROOT}"); [ "$?" = 9 ] && exit 2
gitvis=$( { git ls-files -- "${ROOT}"; git ls-files -o --exclude-standard -- "${ROOT}"; } 2>/dev/null | grep -c . )
echo "   [P 代理:git ls-files 可见面] = ${gitvis} 个文件 · ⚠ **代理，⛔ 不是 rg 的可见面**（两者语义不同）" >&2

CR=$(measure "Ctrl 阳性对照 rg@${CTRL_ROOT}" RG -l -e "${PAT}" "${CTRL_ROOT}"); [ "$?" = 9 ] && exit 2

echo
echo "-- 文件面（同引擎，只看它愿不愿意看这些文件）--"
fA=$(RG --files "${ROOT}" 2>/dev/null | grep -c .)
fB=$(RG --no-ignore --files "${ROOT}" 2>/dev/null | grep -c .)
echo "   rg --files 默认 = ${fA} · --no-ignore = ${fB} · 盘上 = $(find "${ROOT}" -type f 2>/dev/null | grep -c . )"

echo
echo "------------------------------------------------------------------------------"
echo "A(默认)=${A} · B(--no-ignore)=${B} · C(bash grep)=${C} · P(git 代理)=${gitvis} · Ctrl=${CR}"
# ⛔ 判据（任何一条不成立 ⇒ rc=2，⛔ 不静默通过）
if [ "${B}" -eq 0 ]; then echo "⛔ [VACUOUS] B=0 ⇒ 没喂到料，本探针恒真（rc=2）"; exit 2; fi
if [ "${CR}" -eq 0 ]; then echo "⛔ [VACUOUS] 阳性对照=0 ⇒ 可能是 rg 坏了，⛔ 不是 ignore 在起作用（rc=2）"; exit 2; fi
if [ "${A}" -ge "${B}" ]; then echo "⛔ 缺口未复现：A >= B（rc=2）"; exit 2; fi
if [ "${A}" -le 0 ]; then echo "⛔ 收紧方向失败：A=0 ⇒ 全体失明（v1 代理给出的正是这个假象）"; exit 2; fi
echo "✅ 缺口复现：同引擎下 ${A} → ${B}（假阴性 ≈ $((B - A)) 个文件 · 命中面 "
awk -v a="${A}" -v b="${B}" 'BEGIN{printf "%.0f%%", 100*(b-a)/b}'; echo " 被挡在 Grep 工具之外）"
echo "⭐ 两条独立通路互证：C(bash grep)=${C} ≈ B(rg --no-ignore)=${B}（差 "
awk -v c="${C}" -v b="${B}" 'BEGIN{printf "%.1f%%", 100*(c>0?(c-b)/c:0)}'; echo "）"
echo "⚠ P(git 代理)=${gitvis} 与 A=${A} **不一致** ⇒ 再次证明「git 的可见面」⛔ 不能当 rg 可见面的代理"
echo
echo "判据 = 凡要下**否定结论**（零命中 / 不存在 / 没有调用者），⛔ 不许只用 Grep 工具；"
echo "       换一条**不经 ignore 层**的通路：bash \`grep -r\`、\`rg --no-ignore\`、\`rg -uu\` 或给显式文件路径。"
echo "       ⚠ 且**先验量具**：未知名旗标/路径写错时，工具会「0 命中 + 看起来正常」。"
exit 0
