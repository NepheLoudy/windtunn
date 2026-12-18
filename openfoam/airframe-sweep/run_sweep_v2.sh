#!/usr/bin/env bash
# 扫气引擎 v2: 网格复用 (同一 (alpha,beta,delta) 几何组的 V 扫描只建一次网格)
#   usage: SWEEP_V="15 20 25 30" SWEEP_ALPHA="..." SWEEP_BETA="..." OUT_CSV=<表路径> \
#          ./run_sweep_v2.sh <work_root> [nproc]
#   SWEEP_V/SWEEP_ALPHA/SWEEP_BETA 缺失即 FATAL (E1 守卫); OUT_CSV 未显式时守卫不拦、
#   会落默认交付正本路径 — 直跑必须显式带 OUT_CSV; 正规入口 = sweep_packs/run_pack.sh 领包
#   其余 env: GEOM_DIR (默认 cad/v1/cfd_geom_multi_parallel 真源) / SURF_LEVEL=5 / FIN_LEVEL=7 / BOX_LEVEL=3
#
# 断点续传: case 的 results.json 存在则跳过; 网格缓存: 首个 V 建网格, 其余 clone_case。
# endTime 按 |alpha| 分档: <=5° -> 600 | 7.5~12.5° -> 1000 | 15° -> 1500
set -euo pipefail

ROOT=${1:?usage: SWEEP_V=... SWEEP_ALPHA=... SWEEP_BETA=... ./run_sweep_v2.sh <root> [nproc]}
NP=${2:-8}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# 缺省即报错 (E1, 2026-11-19 审查): 默认旧域会静默写错行; 走 run_pack.sh 领包才是正规入口
# 守卫必须在默认赋值之前 (原版本赋值在前导致 ${OUT_CSV+x} 恒真, 直跑护栏名存实亡 — 11-19 复审修正)
if [ -z "${SWEEP_V:-}" ] || [ -z "${SWEEP_ALPHA:-}" ] || [ -z "${SWEEP_BETA:-}" ] || [ -z "${OUT_CSV+x}" ]; then
  echo "FATAL: 缺 env (SWEEP_V/SWEEP_ALPHA/SWEEP_BETA/OUT_CSV) — 请走 sweep_packs/run_pack.sh 领包, 不直接调本脚本" >&2
  exit 2
fi
OUT_CSV=${OUT_CSV}
SWEEP_V=${SWEEP_V}
SWEEP_ALPHA=${SWEEP_ALPHA}
SWEEP_BETA=${SWEEP_BETA}
GEOM=${GEOM_DIR:-"$HERE/cad/v1/cfd_geom_multi_parallel"}
SURF_LEVEL=${SURF_LEVEL:-5}
FIN_LEVEL=${FIN_LEVEL:-7}
BOX_LEVEL=${BOX_LEVEL:-3}
mkdir -p "$ROOT"

set +u
set +e
# OpenFOAM 环境自适应 (apt /opt → 源码编译 ~/OpenFOAM-12 → /usr/lib)
if [ -f /opt/openfoam12/etc/bashrc ]; then source /opt/openfoam12/etc/bashrc 2>/dev/null
elif [ -f "$HOME/OpenFOAM-12/etc/bashrc" ]; then source "$HOME/OpenFOAM-12/etc/bashrc" 2>/dev/null
elif [ -f /usr/lib/openfoam/openfoam12/etc/bashrc ]; then source /usr/lib/openfoam/openfoam12/etc/bashrc 2>/dev/null
fi
set -eu
# 无头机: MPI 的 hwloc_gl 插件 XOpenDisplay 会挂死
unset DISPLAY
export HWLOC_COMPONENTS=-gl

n_done=0; n_run=0; n_fail=0
# 多机安全: 启动时读结果表建已完工况集合 (同表并行扫气自动去重跳过)
# 键归一用 printf %g — ${B%.*} 对 β=±2.5 会截成 -2 与 tag b-2.5 失配 (2026-11-19 审查 B1)
declare -A DONE_SET
norm_key() { printf 'V%g_a%g_b%g' "$1" "$2" "$3"; }
if [ -f "$OUT_CSV" ]; then
  while IFS=, read -r V A B DE DA DR REST; do
    # 只吃数据行: 跳过注释/空行/列名行 (V 开头非数字) — 列名行喂 printf %g 会报错+set -e 炸脚本 (2026-11-19 07:00 值班)
    case "$V" in ''|'#'*) continue;; esac
    [[ "$V" =~ ^[0-9] ]] || continue
    DONE_SET[$(norm_key "$V" "$A" "$B")]=1
    DONE_SET["$(norm_key "${V%.*}" "${A%.*}" "${B%.*}")"]=1
  done < "$OUT_CSV"
  echo "表判重集: ${#DONE_SET[@]} 键"
fi
for A in $SWEEP_ALPHA; do
  for B in $SWEEP_BETA; do
    group_src=""
    warm_src=""     # 热启动场源: 组内最近一个「跑成功且收敛」的 case (空=冷启动)
    for V in $SWEEP_V; do
      tag="V${V}_a${A}_b${B}"
      CASE="$ROOT/case_$tag"
      n_run=$((n_run+1))
      if [ -f "$CASE/results.json" ]; then
        echo "[$n_run] $tag — 已完成, 跳过"; n_done=$((n_done+1)); continue
      fi
      if [ -n "${DONE_SET[$tag]:-}" ]; then
        echo "[$n_run] $tag — 表中已有(其他机器完成), 跳过"; n_done=$((n_done+1)); continue
      fi
      echo "===== [$n_run] $tag ====="
      if [ -z "$group_src" ]; then
        rm -rf "$CASE"
        if ! SURF_LEVEL=$SURF_LEVEL FIN_LEVEL=$FIN_LEVEL BOX_LEVEL=$BOX_LEVEL \
          GEOM_DIR="$GEOM" "$HERE/make_case.sh" "$V" "$A" "$B" "$CASE" > /dev/null; then
          echo "  MAKE FAILED — $CASE (几何/模板问题)"; n_fail=$((n_fail+1)); continue
        fi
        echo "  meshing (blockMesh+snappy)..."
        ( cd "$CASE" && blockMesh > log.blockMesh 2>&1 && snappyHexMesh -overwrite > log.snappy 2>&1 ) || {
          echo "  MESH FAILED — $CASE/log.snappy"; n_fail=$((n_fail+1)); continue; }
        # subsetMesh 剔除封闭腔 (2026-12-17 alusuper smoke 事故: 减重开口框内腔 8 个封闭区 → p 矩阵奇异 FPE;
        # topoSet regionToCell 以 insidePoint 定主区, subsetMesh 剔其余 — 对单连通网格是幂等 no-op)
        # (2026-12-19 evt_181 修: 子 shell 里不再重复 source /opt/openfoam12/etc/bashrc — 脚本开头已 source 过;
        #  在 set -u 下重复 source 会因 "ZSH_NAME: unbound variable" 直接杀掉子 shell, NUC2 上全批 SUBSET FAILED。
        #  环境自适应: 外层按 /opt → ~/OpenFOAM-12 → /usr/lib 三路探测)
        if [ -f "$CASE/system/topoSetDict" ] || cp "$HERE/case_template/system/topoSetDict.subset" "$CASE/system/topoSetDict" 2>/dev/null; then
          ( cd "$CASE" && unset DISPLAY; export HWLOC_COMPONENTS=-gl; \
            TOPOMAIN=$(cd "$HERE" && python3 -c "
import sys, os, struct, glob
g = sys.argv[1]
lo=[1e9]*3; hi=[-1e9]*3
for f in glob.glob(os.path.join(g,'*.stl')):
    d=open(f,'rb').read()
    if d[:5].lower()==b'solid' and b'facet' in d[:400]:
        pts=[tuple(float(x) for x in l.split()[1:4]) for l in d.decode('utf-8','ignore').splitlines() if l.strip().startswith('vertex')]
    else:
        n=struct.unpack('<I',d[80:84])[0]; pts=[]
        for i in range(n):
            v=struct.unpack('<12fH', d[84+i*50:84+i*50+50])[3:12]
            pts += [v[0:3], v[3:6], v[6:9]]
    for p in pts:
        for j in range(3):
            lo[j]=min(lo[j],p[j]); hi[j]=max(hi[j],p[j])
c=[(lo[j]+hi[j])/2 for j in range(3)]
l=(hi[0]-lo[0])
print('%.4f %.4f %.4f' % (lo[0]-1.5*l, c[1], c[2]))" "$GEOM") && \
            sed -i "s|__LOCINMESH__|$TOPOMAIN|" "$CASE/system/topoSetDict" && \
            topoSet > log.topoSet 2>&1 && \
            subsetMesh mainRegion -overwrite > log.subset 2>&1 && \
            echo "  subsetMesh done (closed-cell removal)" ) || {
            echo "  SUBSET FAILED — $CASE/log.topoSet"; n_fail=$((n_fail+1)); continue; }
        fi
        group_src="$CASE"
      else
        # clone 失败也须显式计数 (原裸跑: set -e 会整批退出, 分组口径不一致 — 11-19 复审修正)
        WARM_FROM="$warm_src" "$HERE/clone_case.sh" "$group_src" "$CASE" "$V" || {
          echo "  CLONE FAILED — $CASE"; n_fail=$((n_fail+1)); continue; }
      fi
      ET=600
      ia=$(awk -v a="$A" 'BEGIN{print (a<0?-a:a)}')
      if awk -v a="$ia" 'BEGIN{exit !(a>6.7)}'; then ET=1000; fi
      if awk -v a="$ia" 'BEGIN{exit !(a>13.7)}'; then ET=1500; fi
      # 包级 ET 地板 (2026-12-19 evt_182: 新镖轴向 smoke α=0 在 600 步未坐稳 Fx 全程/尾段均值差 2.7×,
      #  v1 分档配方对新镖不够; SWEEP_ET 由 run_pack 从包 env.ET 透传, 只抬不降)
      if [ -n "${SWEEP_ET:-}" ] && [ "$SWEEP_ET" -gt "$ET" ]; then ET=$SWEEP_ET; fi
      "$HERE/run_solve.sh" "$CASE" "$NP" "$ET" > "$ROOT/log.$tag" 2>&1 || {
        echo "  RUN FAILED — $ROOT/log.$tag"; n_fail=$((n_fail+1)); continue; }
      # 质心文件按镖体选 (2026-12-19 evt_180 修复C): 缺省 v1; run_pack 按包 mass_props 透传 MASS_PROPS
      python3 "$HERE/post_process.py" "$CASE" \
              --mass-props "${MASS_PROPS:-$HERE/cad/v1/cfd/mass_properties.json}" \
              --json "$CASE/results.json" --out "$OUT_CSV" || { echo "  POST FAILED"; n_fail=$((n_fail+1)); continue; }
      n_done=$((n_done+1))
      warm_src="$CASE"   # 成功+落表才作热启动源 (clone_case 内部还会再校 residual_rel)
      # 磁盘防护 (2026-11-23 NUC D 盘写满事故): 落表即清场数据, 保留 0/初始场+网格供 clone 复用
      # processor* ~3GB/例 是写满元凶; results.json+table.csv 已持久化, 收敛场仅热启动用 (可弃)
      if [ -z "${KEEP_CASE_DATA:-}" ]; then
        rm -rf "$CASE"/processor* "$CASE"/[1-9]* 2>/dev/null
        find "$CASE/postProcessing" -type f -name "forces.dat" ! -path "*/0/*" -delete 2>/dev/null
      fi
    done
  done
done
# 横幅与通知诚实化: 有失败必须显式说 (A3, 2026-11-19 审查)
if [ "$n_fail" -gt 0 ]; then
  echo "=== 扫气完成(有失败 $n_fail 例): $n_done/$n_run -> $OUT_CSV ==="
  "$HERE/notify_done.sh" "扫气批次完成(有失败 $n_fail 例)" "$n_done/$n_run 工况完成, 失败 $n_fail -> $OUT_CSV"
  exit 1   # 失败计数非零退出 → run_pack 聚合 partial
fi
echo "=== 扫气完成: $n_done/$n_run -> $OUT_CSV ==="
"$HERE/notify_done.sh" "扫气批次完成" "$n_done/$n_run 工况完成 -> $OUT_CSV (anchor/全表批次)"
