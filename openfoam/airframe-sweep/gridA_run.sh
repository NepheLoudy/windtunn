#!/usr/bin/env bash
# gridA_run.sh — 试验 A (evt_169): 网格 y 平移半格裁决涡不对称锁定源
# 四点: V15 α±27.5 β0 × {原位 s0, 平移半格 s1}; 顺序跑, 单槽纪律 (AUTOPILOT 铁律 2)
# 产出: 每例 CY/Cn → 对照表 gridA_result.csv
# 用法: 在 WSL 内 bash gridA_run.sh  (先 source /opt/openfoam12/etc/bashrc)
set -euo pipefail

REPO_WIN="/mnt/d/WindTunnelSuite"
AIR="$REPO_WIN/openfoam/airframe-sweep"
GEOM="$AIR/cad/v1/cfd_geom_multi_parallel"
WS="$HOME/gridA_1215"
L=0.2387
HALFCELL=$(awk -v l="$L" 'BEGIN{printf "%.6f", l/8}')   # 背景格 L/4 → 半格 L/8 ≈ 0.0298375
mkdir -p "$WS"
cd "$WS"

run_case () {  # $1=alpha $2=tag $3=shift
  local A="$1" TAG="$2" SH="$3"
  local CASE="V15_a${A}_${TAG}"
  echo "=== [$CASE] make (shift=$SH) ==="
  rm -rf "$CASE"
  GEOM_DIR="$GEOM" SURF_LEVEL=5 FIN_LEVEL=7 BOX_LEVEL=3 WT_YSHIFT="$SH" \
    bash "$AIR/make_case.sh" 15 "$A" 0 "$CASE"
  echo "=== [$CASE] blockMesh+snappy ==="
  cd "$CASE"
  blockMesh > log.blockMesh 2>&1
  foamRun -solver incompressibleFluid -postProcess -func writeMeshInfo >/dev/null 2>&1 || true
  snappyHexMesh -overwrite > log.snappy 2>&1
  echo "=== [$CASE] checkMesh ==="
  checkMesh -overwrite > log.checkMesh 2>&1 || true
  grep -h "cells:" log.snappy log.checkMesh | tail -1 || true
  echo "=== [$CASE] solve ==="
  foamRun -solver incompressibleFluid > log.foamRun 2>&1
  echo "=== [$CASE] post ==="
  postProcess -func forces -latestTime > log.post 2>&1 || foamRun -solver incompressibleFluid -postProcess -func forces >/dev/null 2>&1 || true
  # 系数提取走产线 post_process.py (Windows 侧 py -3 也可, 这里用 python3)
  python3 "$AIR/post_process.py" "$WS/$CASE" --tail 0.3 || true
  cd "$WS"
}

# 全四例
run_case "-27.5" s0 "0"
run_case "-27.5" s1 "$HALFCELL"
run_case  "27.5" s0 "0"
run_case  "27.5" s1 "$HALFCELL"

echo "=== 四例全部完成, 汇总 ==="
ls -d V15_a* | while read c; do
  echo "--- $c ---"
  tail -5 "$c/log.foamRun" 2>/dev/null | head -2 || true
done
