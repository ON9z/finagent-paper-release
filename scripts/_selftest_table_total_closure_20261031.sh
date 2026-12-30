#!/usr/bin/env bash
# 自测：scripts/_table_total_closure_20261030.awk
#
# 为什么要有这个文件
# ------------------
# 那把尺的头注从 2026-10-30 落仓起就写着「自测：awk -f … <4 张夹具 md> => 四行各一」，
# 但**盘上从来没有那 4 张夹具** ⇒ 那条自测【不可复跑】= 一条住在注释里的自测。
# 本文件把它变成一条命令可跑的断言，并且**六**态（比原注多两态：多簇展开的正/负）。
#
# ⚠ 入口条件不成立时也必须红（准则 10：『没跑』不等于『通过』）
#   awk 不在 / 尺文件不在 / 夹具目录建不出来 ⇒ rc=2（判不了），⛔ 不是 0。
#
# 用法：
#   bash scripts/_selftest_table_total_closure_20261031.sh          # 应 rc=0 · 6/6
#   TCLOSE_AWK=/tmp/old.awk bash scripts/_selftest_…sh               # 拿别的实现喂（负控）
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
AWK_BIN="${TCLOSE_AWK:-$HERE/_table_total_closure_20261030.awk}"
TMP="$(mktemp -d 2>/dev/null || echo "$HERE/../../logs/tmp/_tclose_self_$$")"
mkdir -p "$TMP" || { echo "rc=2 判不了：夹具目录建不出来"; exit 2; }

command -v awk >/dev/null 2>&1 || { echo "rc=2 判不了：没有 awk"; exit 2; }
[ -f "$AWK_BIN" ] || { echo "rc=2 判不了：尺文件不存在 $AWK_BIN"; exit 2; }

# ---- 夹具 ----------------------------------------------------------------
mk() { printf '\n%s\n' "$2" > "$TMP/$1.md"; }

mk f1_ok '| 对象 | 数 |
|---|---:|
| 甲 | 5 |
| 乙 | 6 |
| 合计 | 11 |'

mk f2_bad '| 对象 | 数 |
|---|---:|
| 甲 | 5 |
| 乙 | 6 |
| 合计 | 12 |'

# 多簇折叠：3 簇 × 10 + 4 = 34 ⇒ 展开对了才是 OK
mk f3_cluster_ok '| 行业 | 数 |
|---|---:|
| 甲/乙/丙（**3 簇**） | 10 |
| 丁 | 4 |
| 合计 | 34 |'

# 同上但合计写 24 ⇒ 必须是 RED（证明展开是一条**检查**，⛔ 不是免检通道）
mk f4_cluster_Nwrong '| 行业 | 数 |
|---|---:|
| 甲/乙/丙（**3 簇**） | 10 |
| 丁 | 4 |
| 合计 | 24 |'

mk f5_janbule_cols '| 对象 | 率 | 注 |
|---|---|---|
| 甲 | 1/3 | a |
| 乙 | 1/5 | b |
| 合计 | 8/15 | — |'

mk f6_no_total '| 对象 | 数 |
|---|---:|
| 甲 | 5 |
| 乙 | 6 |'

# ---- 断言 ----------------------------------------------------------------
# 期望 = 第一行判决的**首词**；⛔ 不比对整行（整行含 sum/stated，改格式会误红）
check() {
  local name="$1" want="$2" got
  got="$(awk -v VT=1 -f "$AWK_BIN" "$TMP/$name.md" 2>&1 \
        | grep -E '^(OK|TOTAL-MISMATCH|JANBULE)' | head -1 | awk '{print $1}')"
  if [ "$got" = "$want" ]; then
    printf 'PASS  %-20s => %s\n' "$name" "$got"
    return 0
  fi
  printf 'FAIL  %-20s => 期望 %s 实得 %s\n' "$name" "$want" "${got:-(无判决行)}"
  return 1
}

n=0; bad=0
for spec in \
  "f1_ok OK" \
  "f2_bad TOTAL-MISMATCH" \
  "f3_cluster_ok OK" \
  "f4_cluster_Nwrong TOTAL-MISMATCH" \
  "f5_janbule_cols JANBULE" \
  "f6_no_total JANBULE" ; do
  n=$((n+1))
  check ${spec} || bad=$((bad+1))
done

echo "---"
echo "self_test = $((n-bad))/$n"
if [ "$bad" -gt 0 ]; then
  echo "rc=1 有断言不成立"
  exit 1
fi
echo "rc=0"
