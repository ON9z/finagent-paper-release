# ---------------------------------------------------------------------------
# 落仓 2026-10-30：原只存在于 C:/tmp/tclose5.awk 与 /tmp（⛔ 不在仓里、不在任何自动通路上）
# 来源：docs/mc4-surpass-teacher-caliber-20261019.md 附录 F / 附录订正 8 的「合计行闭合」量具 v5
# 本次落仓同时修一处【静默】：
#   旧版对一个「有合计行、但每一列都被跳过」的表【什么都不打印】，而它仍被计入 checked
#   ⇒ 全文 67 张「有合计行」的表里，有 20 张（30%）其实一列都没判、却读起来像已判过。
#   现改为打印 JANBULE，并在 GATE DENOMINATORS 里把 CHECKED / JANBULE 分开计数。
#   ⚠ 判决不变：本次修改前后 RED 集合逐条相同（10 张）。
# 自测（⚠ 已知坏样本必须真的红）—— 2026-10-31 起**可复跑**：
#   bash scripts/_selftest_table_total_closure_20261031.sh      # 应 6/6 · rc=0
#   负控：TCLOSE_AWK=<修前的尺> bash 同一脚本 ⇒ 应在 f3_cluster_ok 红 · rc=1（已实测 5/6）
#   ⚠ 旧注写的是「awk -f … <4 张夹具 md>」，而**盘上从来没有那 4 张夹具** ⇒ 那条自测不可复跑，
#     等于一句住在注释里的自测。夹具与断言现已落成上表那个脚本（六态：OK / MISMATCH / 两种 JANBULE / 多簇正 / 多簇负）。
# 已知盲区（10 张 RED 里已手工确认为假阳性的两类）：
#   ① 折行未识别：「其余 4 个工具 | 27」（is_collapsed 只认某些写法）
#   ② 小计行未识别：「⇒ **工具对**合计 | 179」（只排除了「其余…合计」）
#   ③ 多簇折叠 —— 2026-10-31 修（原只记在 `附录订正 9 ⑤`，⛔ 从未进本文件）：
#      「白酒/…/百货（**12 簇**） | 15」一行代表 12 个对象。旧版不认 ⇒ 只加 15 一次 ⇒ 短数 ⇒ 假 RED。
#      现改为 **按行标签自己声明的 N 展开**（`cluster_mult`），⛔ 不是跳过 ——
#      跳过会让它短数（照样假 RED），展开则把它变成一条**可判**的检查（N×值 vs 声明的合计）。
#      ⚠ 判据强度是【加严】：表自称 N 簇，就必须有 N 倍的关系；称错则由本尺判红。
#   ⇒ ⚠ ①② 仍未修 ⇒ 本尺的 RED 依旧只能叫「候选」，⛔ 不得写成「N 处缺陷」（见末尾汇总行）。
# ---------------------------------------------------------------------------
# TOTAL-CLOSURE GATE v5 -- caliber-corrected, fraction-aware, unknown=>JANBULE
# ONE source of truth: the table's OWN declared total row.
#   * NO external constants (216/194/-22 are lenient-only; reusing them is the bug)
#   * no declared total row            -> JANBULE (never RED)
#   * a cell that is non-empty but unparseable -> that COLUMN is JANBULE (never RED)
#   * addends with mixed denominators  -> that COLUMN is JANBULE
#   * "其余 ... 合计" is a SUBTOTAL row, never the table total
function pcell(s,   t,neg,p,a,b){
  P_NUM=0; P_DEN=0
  t=s; gsub(/[*`_ \t\r]/,"",t)
  if(t=="") return 0
  neg=0
  if(substr(t,1,1)=="-"){ neg=1; t=substr(t,2) }
  else if(index(t,"\342\210\222")==1){ neg=1; t=substr(t,4) }
  else if(index(t,"\342\200\223")==1){ neg=1; t=substr(t,4) }
  else if(substr(t,1,1)=="+"){ t=substr(t,2) }
  p=index(t,"/")
  if(p>0){
    a=substr(t,1,p-1); b=substr(t,p+1)
    if(a !~ /^[0-9.]+$/ || b !~ /^[0-9.]+$/) return 0
    P_NUM=(neg?-1:1)*(a+0); P_DEN=b+0; return 1
  }
  if(t !~ /^[0-9.]+$/) return 0
  if(length(t)>8) return 0
  P_NUM=(neg?-1:1)*(t+0); P_DEN=0; return 1
}
function decimals(s,   t){
  t=s; gsub(/[*`_ \t\r]/,"",t)
  if(index(t,"/")>0) sub(/\/.*/,"",t)
  if(index(t,".")==0) return 0
  sub(/[^.]*\./,"",t); gsub(/[^0-9]/,"",t)
  return length(t)
}
function is_total(c){ return (c ~ /合计|总计|全卷|Σ/) }
function is_collapsed(c){ return (c ~ /其余|各 ?[0-9]|×|小计/) }
# 多簇折叠：「白酒/…/百货（**12 簇**） | 15」一行代表 12 个对象 ⇒ 该行数值 ×12。
# ⚠ 只认【标签自己声明的】N 簇/个 —— 认不出就返回 1（⛔ 不猜），宁可漏判也不造数。
function cluster_mult(c,   t){
  t=c; gsub(/[*`_ \t\r]/,"",t)
  if(match(t, /[（(][0-9]+(簇|个)[）)]/)>0){
    t=substr(t,RSTART,RLENGTH); gsub(/[^0-9]/,"",t)
    if(t ~ /^[0-9]+$/ && t+0>1) return t+0
  }
  return 1
}
function is_na(t,   u){ u=t; gsub(/[*`_ \t\r]/,"",u); return (u=="" || u=="—" || u=="-" || u=="–" || u=="/" || u=="?") }
{ L[NR]=$0 }
END{
  ntab=0; nchk=0; nbad=0; nnod=0; ncolskip=0; nnone=0
  for(i=2;i<NR;i++){
    if(L[i] ~ /^\|[[:space:]:|-]+\|[[:space:]]*$/ && L[i-1] ~ /^\|/){
      h=i-1; j=i+1
      while(j<=NR && L[j] ~ /^\|/) j++
      if(j-1-h-1<2) continue
      ntab++
      NC=split(L[h],H,/\|/)-2
      tr=-1
      for(r=i+1;r<j;r++){ split(L[r],C,/\|/); if(is_total(C[2]) && C[2] !~ /其余/) tr=r }
      if(tr<0){ nnod++; printf "JANBULE  L%d-%d  无合计行\n", h, j-1; continue }
      nchk++
      split(L[tr],CT,/\|/)
      bad=""; okc=""
      for(r=i+1;r<j;r++){ split(L[r],C0,/\|/); MULT[r]=cluster_mult(C0[2]) }
      for(c=1;c<=NC;c++){
        if(!pcell(CT[c+1])){ ncolskip++; continue }
        tot=P_NUM; kk=decimals(CT[c+1]); tol=(kk?0.5*(10^-kk):0.51)+0.000001
        s=0; seen=0; den_ok=1; firstden=-1; unpar=0
        for(r=i+1;r<j;r++){
          if(r==tr) continue
          split(L[r],C,/\|/)
          if(is_collapsed(C[2])) continue
          if(is_na(C[c+1])) continue
          if(!pcell(C[c+1])){ unpar=1; break }
          if(firstden<0){ firstden=P_DEN } else if(P_DEN!=firstden){ den_ok=0; break }
          s+=P_NUM*MULT[r]; seen++
        }
        if(unpar || !den_ok || seen<2){ ncolskip++; continue }
        d=s-tot; if(d<0) d=-d
        if(d>tol) bad=bad sprintf(" col%d(%s) sum=%g stated=%g", c, H[c+1], s, tot)
        else okc=okc sprintf(" col%d(%s)=%g OK", c, H[c+1], tot)
      }
      if(bad!=""){ nbad++; printf "TOTAL-MISMATCH  L%d-%d %s\n", h, j-1, bad }
      else if(okc==""){ nnone++; printf "JANBULE  L%d-%d  有合计行但【无任何列可判】（分母不一致 / 可加项<2 / 有不可解析格）\n", h, j-1 }
      else if(VT) printf "OK  L%d-%d %s\n", h, j-1, okc
    }
  }
  printf "\n===== GATE DENOMINATORS =====\n"
  printf "tables_total          = %d\n", ntab
  printf "tables_with_total_row = %d   (declared)\n", nchk
  printf "  of which CHECKED    = %d\n", nchk-nnone
  printf "  of which JANBULE    = %d   (total row present, no checkable column)\n", nnone
  printf "tables_without_total  = %d   (JANBULE, never RED)\n", nnod
  printf "columns_skipped       = %d   (unparseable cell / mixed denominators / non-numeric total / <2 addends)\n", ncolskip
  printf "tables_red            = %d\n", nbad
  if(nbad>0) printf "  ⚠ 上面每一条都是【候选】，⛔ 不是「%d 处缺陷」—— 盲区 ①② 未修（折行 / 小计）\n", nbad
  if(nchk==0) printf "*** GATE DID NOT RUN (0 tables with a declared total) ***\n"
  else if(nchk-nnone==0) printf "*** GATE DID NOT RUN (0 tables actually checkable) ***\n"
}
