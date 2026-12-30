#!/bin/sh
# 安全提交包装器 —— 只为避开「`-m \"...\"` 里的反引号/括号被 shell 吃掉」。
# 用法:  sh scripts/gitmsg.sh <<'EOF'
#       标题
#
#       正文...
#       EOF
#
# 存在理由（09-18）: 我用 `git commit -m "..."` 写含反引号/括号的 message,
# **连续 3 次**被 shell 破坏(aac51ce 缺字 / b4db7bf 正文全丢 / 另一次误判失败)。
# 损伤发生在 git 收到 message **之前** ⇒ **commit-msg 钩子防不了** ⇒ 只能包装。
set -e
msg=$(cat)
if [ -z "$msg" ]; then echo "gitmsg: 空 message, 未提交" >&2; exit 1; fi
printf '%s\n' "$msg" | git commit -F -
