#!/bin/bash
# S847 —— C 臂滚动 checkpoint 的原子留档（**修掉 S846 的 I/O 空转**；⛔ 不改训练器、⛔ 不占 GPU、只读）
#
# ## 为什么另起一份（⛔ 不原地改 `_s846`：它在跑）
# `_s846::archive_one()` 的**顺序**是「先 cp 到 .tmp ⇒ 再比 sha ⇒ 才发现盘上那份已经一样」。
# 而源 `_ckpt/` 在整段 epoch 内**只存最新一份、长时间不换** ⇒ 每 20 s 就**白复制一次 161 MB**：
#       cp 读 161 MB + 写 161 MB · sha(临时件) 读 161 MB · sha(盘上件) 读 161 MB · rm 161 MB
# 实测节律见 `_s846_atomic_traj.log`：每 **21 s 一行**「已存在且 sha 相同（幂等，无动作）」——
# 那行字说的是「没做动作」，而它**刚刚做了 3 次 161 MB 读写**。
# ⚠ 这不是「只是浪费」：训练侧已实测 `power.draw 33 W / 上限 55 W`、进程常驻只 367 MB 而私有 13.27 GB
#   ⇒ **主机侧换页在关键路径上**，再叠 ~23 MB/s 纯浪费的读会直接进步时。
#
# ## 本件的修法：**先判「要不要动」，再动**
# ① 稳态（源没换份）⇒ **零 I/O**：用 `(size, mtime)` 给源拍签名，签名没变且上次已验过 ⇒ 整轮跳过。
# ② 源换了份 ⇒ 才做核验；且核验时**先读两边 sha 比**（322 MB 读、无写），相等就不复制。
# ③ 真要复制才走 `_s846` 那套原子流程（.tmp → 三条自证 → mv），逻辑逐条保留。
#
# ## 心跳（⛔ 不许「只在变化时打日志」—— 那样「在等」与「死了」长得完全一样）
# 每 90 轮（30 min）打一行心跳，写清「源签名未变 / 已跳过 N 轮」。
#
# ## 停止条件
# 最终 adapter 出现 ⇒ 补最后一份 ⇒ 退出。24 h 上限。⛔ 不调用 os.kill。
#
#   用法：bash scripts/_s847_ckpt_traj_atomic2_20261107.sh [once]
set -u
M="logs/tmp/_mc4"
ARM="$M/arms_v9c200_s2048_r2_20261106"
CK="$ARM/_ckpt"
TR="$M/_traj_C"
LOG="$M/_s847_atomic2_traj.log"
MAN="$M/_s846_atomic_manifest.txt"        # ⚠ 沿用同一份清单：⛔ 不另起第二份真相
FINAL="$ARM/adapter_model.safetensors"
PY="C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
STAMP=$$
ONCE="${1:-}"

log() { echo "[$(date '+%F %T')] $*" >> "$LOG"; }
st_of() { grep -oE '"opt_step"[[:space:]]*:[[:space:]]*[0-9]+' "$1" 2>/dev/null | grep -oE '[0-9]+$'; }
sha()   { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }

ntensors() {
  "$PY" -I -c "
import json,struct,sys
try:
    with open(sys.argv[1],'rb') as f:
        n=struct.unpack('<Q',f.read(8))[0]
        if n<=0 or n>1<<24: print('ERR'); sys.exit()
        h=json.loads(f.read(n))
    h.pop('__metadata__',None); print(len(h))
except Exception:
    print('ERR')
" "$1"
}

is_complete() {                     # $1=dir ; 文件名末尾即步号
  local d="$1" want="${1##*_}" f
  for f in adapter_model.safetensors adapter_config.json STATE.json rng.pt; do
    [ -s "$d/$f" ] || return 1
  done
  [ "$(st_of "$d/STATE.json")" = "$want" ] || return 1
  [ "$(ntensors "$d/adapter_model.safetensors")" = "392" ] || return 1
  return 0
}

# 源签名：adapter 的 (字节数, mtime) + STATE 的 (字节数, mtime)。⛔ 不用 sha 当签名（那正是我们要省的 I/O）
src_sig() {
  stat -c '%s %Y' "$CK/adapter_model.safetensors" "$CK/STATE.json" 2>/dev/null | tr '\n' '/'
}

do_copy() {                         # 完整复制一个 step（_s846 的三条自证逐条保留）
  local st="$1" dst="$TR/step_$1" tmp="$TR/.tmp_${STAMP}_$1" f
  local pre; pre=$(st_of "$CK/STATE.json")
  [ "$pre" = "$st" ] || { log "⚠ 进入时源已是 $pre（要 $st）⇒ 跳过"; return 1; }

  rm -rf "$tmp"; mkdir -p "$tmp"
  for f in adapter_model.safetensors adapter_config.json STATE.json rng.pt; do
    cp "$CK/$f" "$tmp/$f" 2>/dev/null || { log "⛔ step $st：cp $f 失败 ⇒ 丢弃临时件"; rm -rf "$tmp"; return 1; }
  done

  local post; post=$(st_of "$CK/STATE.json")
  if [ "$post" != "$st" ]; then log "⚠ step $st：复制期间源换到 $post ⇒ 丢弃（换份竞态）"; rm -rf "$tmp"; return 1; fi
  if [ "$(st_of "$tmp/STATE.json")" != "$st" ]; then log "⛔ step $st：临时件 STATE 不符 ⇒ 丢弃"; rm -rf "$tmp"; return 1; fi
  local nt; nt=$(ntensors "$tmp/adapter_model.safetensors")
  if [ "$nt" != "392" ]; then log "⛔ step $st：临时件张量数=$nt（期望 392）⇒ 丢弃"; rm -rf "$tmp"; return 1; fi

  local shaW; shaW=$(sha "$tmp/adapter_model.safetensors")
  if [ -z "$shaW" ]; then log "⛔ step $st：sha256 算不出 ⇒ 丢弃"; rm -rf "$tmp"; return 1; fi

  if [ -d "$dst" ]; then
    if is_complete "$dst"; then
      local shaD; shaD=$(sha "$dst/adapter_model.safetensors")
      if [ "$shaD" = "$shaW" ]; then
        log "✓ step $st：盘上件与本次复制 sha 相同（幂等，无动作） $shaW"
        grep -q "^$st " "$MAN" 2>/dev/null || echo "$st existed $shaW $(date '+%F %T')" >> "$MAN"
        rm -rf "$tmp"; return 0
      fi
      log "⛔⛔ step $st：**盘上那份与本次复制 sha 不同** ⇒ 保留两份"
      log "      盘上 $shaD"
      log "      本次 $shaW（前后 opt_step 一致、张量数 392）"
      mv "$tmp" "${dst}_v2" || { log "⛔ 留 v2 失败"; rm -rf "$tmp"; return 1; }
      echo "$st v2 $shaW $(date '+%F %T')" >> "$MAN"
      return 2
    fi
    log "⚠ step $st：已有目录不完整 ⇒ 删掉重放"
    rm -rf "$dst"
  fi
  mv "$tmp" "$dst" || { log "⛔ step $st：mv 落位失败"; rm -rf "$tmp"; return 1; }
  log "✓ step $st 已原子留档  sha=$shaW  bytes=$(stat -c %s "$dst/adapter_model.safetensors")  tensors=$nt"
  echo "$st main $shaW $(date '+%F %T')" >> "$MAN"
  return 0
}

# 核心：**先判要不要动**
settle() {                          # $1=st  $2=sig
  local st="$1" sig="$2" dst="$TR/step_$1" shaS shaD
  if [ -d "$dst" ] && is_complete "$dst"; then
    # ① 先读两边 sha 比（322 MB 读、⛔ 无写）—— 相等就结束，不复制
    shaS=$(sha "$CK/adapter_model.safetensors"); shaD=$(sha "$dst/adapter_model.safetensors")
    if [ -n "$shaS" ] && [ "$shaS" = "$shaD" ]; then
      return 0                      # 静默：稳态不刷日志，由心跳负责「我还活着」
    fi
    log "⚠ step $st：源与盘上件 sha 不同（源 ${shaS:0:12}… / 盘 ${shaD:0:12}…）⇒ 走完整复制"
  fi
  do_copy "$st"
}

log "===== S847 原子留档 v2 启动（pid=$$；⛔ 已接管 _s846 的职责，稳态零 I/O）====="
mkdir -p "$TR"
find "$TR" -maxdepth 1 -name '.tmp_*' -mmin +60 -exec rm -rf {} + 2>/dev/null

LAST_SIG=""; LAST_ST=""
SKIP=0; ITER=0
for i in $(seq 1 4320); do              # 20 s × 4320 = 24 h
  ITER=$((ITER+1))
  if [ -f "$CK/STATE.json" ]; then
    st=$(st_of "$CK/STATE.json")
    sig=$(src_sig)
    if [ -n "${st:-}" ]; then
      if [ "$sig" = "$LAST_SIG" ] && [ "$st" = "$LAST_ST" ]; then
        SKIP=$((SKIP+1))                # 稳态：零复制、零 sha、零 stat 以外的一切
      else
        settle "$st" "$sig"
        LAST_SIG="$sig"; LAST_ST="$st"; SKIP=0
      fi
    fi
  fi
  if [ "$((ITER % 90))" -eq 0 ]; then
    log "⏱ 心跳：源 opt_step=${LAST_ST:-?} 签名未变已跳过 $SKIP 轮 · 轨迹 $(ls -1d "$TR"/step_* 2>/dev/null | wc -l) 份"
  fi
  if [ -f "$FINAL" ]; then
    log "最终 adapter 已出现 ⇒ 补最后一份并退出"
    [ -f "$CK/STATE.json" ] && settle "$(st_of "$CK/STATE.json")" "$(src_sig)"
    break
  fi
  [ "$ONCE" = "once" ] && { log "（once 模式，退出）"; break; }
  [ "$i" -eq 4320 ] && { log "⛔ 24h 到点 ⇒ 退出（已留档的都在）"; break; }
  sleep 20
done

log "===== S847 结束 · step_* 共 $(ls -1d "$TR"/step_* 2>/dev/null | wc -l) 份 ====="
