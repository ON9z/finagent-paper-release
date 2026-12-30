#!/bin/bash
# S846 —— C 臂滚动 checkpoint 的**原子**留档（⛔ 不改训练器、⛔ 不占 GPU、只读；与在跑的 `_s842` **并存**）
#
# ## 为什么另起一份（红队 2026-11-07 22:5x 指出 `_s842` 的三个缺陷，逐条对得上）
# ① **`src_sz == dst_sz` 是恒真的**：同一配方下每份 `adapter_model.safetensors` 字节数完全相同
#    （盘上 7 个臂里 `161533192` 出现 6 次）⇒ 这个检查只能抓截断，**抓不到它真正要防的那件事：
#    复制到了上一份 / 错步的 checkpoint**（尺寸一样，永远相等）。
# ② **部分复制会永久卡死**：`grab()` 先 `mkdir -p "$dst"` 再 `cp`，而入口判据是 `[ -d "$dst" ] && return 0`
#    ⇒ 一次 cp 中途失败 ⇒ 目录已在 ⇒ **永不重试**，日志只有一行「⛔ 留档失败」。而这条目录**看起来在工作**。
# ③ **读到换份的竞态**：先读 `STATE.json` 拿到 st，再逐份 `cp`。若 `cp` 期间训练器把 `_ckpt` 整体换到 st+20，
#    就会得到「STATE 是 st、权重是 st+20」的**混合件**，而两份的字节数一样 ⇒ ①那条检查看不出来。
#
# ## 本件的修法（三条都堵）
# ① 用 **sha256** 比，⛔ 不用字节数。
# ② **先写进 `.tmp_<pid>_<st>`，验完再 mv** ⇒ 目标目录要么不存在、要么完整；**从不留半份**。
#    已有的半份目录会被**先删掉**再放新件 ⇒ 死锁被解开（同时也让 `_s842` 重试）。
# ③ **前后各读一次源的 opt_step**，两次不等就丢弃本轮 ⇒ 换份竞态被**当场抓住**，⛔ 不是被假设不存在。
# ④ 额外验 safetensors 头部：张量数必须是 **392**（196 块 × {A,B}）。
#
# ## 停止条件
# 最终 adapter 出现 ⇒ 补最后一份 ⇒ 退出。24 h 上限（ETA 11-08 13:xx，留余量）。
# ⛔ 不调用 os.kill；判活只用文件。
#
#   用法：bash scripts/_s846_ckpt_traj_atomic_20261107.sh [once]
set -u
M="logs/tmp/_mc4"
ARM="$M/arms_v9c200_s2048_r2_20261106"
CK="$ARM/_ckpt"
TR="$M/_traj_C"
LOG="$M/_s846_atomic_traj.log"
MAN="$M/_s846_atomic_manifest.txt"
FINAL="$ARM/adapter_model.safetensors"
PY="C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
STAMP=$$
ONCE="${1:-}"

log() { echo "[$(date '+%F %T')] $*" >> "$LOG"; }
st_of() { grep -oE '"opt_step"[[:space:]]*:[[:space:]]*[0-9]+' "$1" 2>/dev/null | grep -oE '[0-9]+$'; }
sha()   { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }

# 验 safetensors 头：打印张量数（期望 392）。失败打印 ERR。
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

archive_one() {
  local st="$1" dst="$TR/step_$1" tmp="$TR/.tmp_${STAMP}_$1" f
  local pre; pre=$(st_of "$CK/STATE.json")
  [ "$pre" = "$st" ] || { log "⚠ 进入时源已是 $pre（要 $st）⇒ 跳过"; return 1; }

  rm -rf "$tmp"; mkdir -p "$tmp"
  for f in adapter_model.safetensors adapter_config.json STATE.json rng.pt; do
    cp "$CK/$f" "$tmp/$f" 2>/dev/null || { log "⛔ step $st：cp $f 失败 ⇒ 丢弃临时件"; rm -rf "$tmp"; return 1; }
  done

  # ①②③ 三条自证，少一条就不许落位
  local post; post=$(st_of "$CK/STATE.json")
  if [ "$post" != "$st" ]; then log "⚠ step $st：复制期间源换到 $post ⇒ 丢弃（换份竞态，正是本件要抓的）"; rm -rf "$tmp"; return 1; fi
  if [ "$(st_of "$tmp/STATE.json")" != "$st" ]; then log "⛔ step $st：临时件 STATE 不符 ⇒ 丢弃"; rm -rf "$tmp"; return 1; fi
  local nt; nt=$(ntensors "$tmp/adapter_model.safetensors")
  if [ "$nt" != "392" ]; then log "⛔ step $st：临时件张量数=$nt（期望 392）⇒ 丢弃"; rm -rf "$tmp"; return 1; fi

  local shaW; shaW=$(sha "$tmp/adapter_model.safetensors")
  if [ -z "$shaW" ]; then log "⛔ step $st：sha256 算不出 ⇒ 丢弃"; rm -rf "$tmp"; return 1; fi

  if [ -d "$dst" ]; then
    if is_complete "$dst"; then
      local shaD; shaD=$(sha "$dst/adapter_model.safetensors")
      if [ "$shaD" = "$shaW" ]; then
        log "✓ step $st：已存在且 sha 相同（幂等，无动作） $shaW"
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
    log "⚠ step $st：已有目录不完整 ⇒ 删掉重放（这一步同时解开了 _s842 的永久死锁）"
    rm -rf "$dst"
  fi
  mv "$tmp" "$dst" || { log "⛔ step $st：mv 落位失败"; rm -rf "$tmp"; return 1; }
  log "✓ step $st 已原子留档  sha=$shaW  bytes=$(stat -c %s "$dst/adapter_model.safetensors")  tensors=$nt"
  echo "$st main $shaW $(date '+%F %T')" >> "$MAN"
  return 0
}

log "===== S846 原子留档启动（pid=$$；与在跑的 _s842 并存）====="
mkdir -p "$TR"
find "$TR" -maxdepth 1 -name '.tmp_*' -mmin +60 -exec rm -rf {} + 2>/dev/null

for i in $(seq 1 4320); do              # 20 s × 4320 = 24 h
  if [ -f "$CK/STATE.json" ]; then
    st=$(st_of "$CK/STATE.json")
    [ -n "${st:-}" ] && archive_one "$st"
  fi
  if [ -f "$FINAL" ]; then
    log "最终 adapter 已出现 ⇒ 补最后一份并退出"
    [ -f "$CK/STATE.json" ] && archive_one "$(st_of "$CK/STATE.json")"
    break
  fi
  [ "$ONCE" = "once" ] && { log "（once 模式，退出）"; break; }
  [ "$i" -eq 4320 ] && { log "⛔ 24h 到点 ⇒ 退出（已留档的都在）"; break; }
  sleep 20
done

log "===== S846 结束 · step_* 共 $(ls -1d "$TR"/step_* 2>/dev/null | wc -l) 份 ====="
