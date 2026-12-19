#!/usr/bin/env bash
# t4_queue.sh — 新镖 GPU LBM 量级快扫 (T4): sanjiao/alusuper × α 锚定扫描 (qianli 退场前产线, evt_184)
#   二进制: FluidX3D v4asm 修复版 (12-09 体素化抹除修复 + TYPE_X 精确匹配, evt_137 破案后现役)
#   几何: cfd_sanjiao / cfd_alusuper (normalize_dart B 系米制, 龙骨=v3) — LBM 晶格单位由 nx 重标,
#         setup.cpp GEOM_DIR/ALPHA/BETA/NX/NU/STEPS/TAG env 全参数化
#   队列: 两镖 × α{0, ±5, ±10, ±15} β=0, STEPS=120000 (T3 P0 长时序口径 1/10), SEED=1
#   幂等: forces_<tag>.csv 到步即跳; 锁防双发
#   用法: setsid -f bash ~/t4_queue.sh > ~/t4_queue.log 2>&1 < /dev/null
set -u
LOCK=/tmp/t4_queue.lock
if ! mkdir "$LOCK" 2>/dev/null; then echo "t4-already-running (lock $LOCK)"; exit 0; fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

BIN=~/fluidx3d_v3/FluidX3D-master/bin
mkdir -p "$BIN/out"
QLOG="$BIN/t4_queue.log"
log() { echo "[$(date '+%m-%d %H:%M:%S')] $*" | tee -a "$QLOG"; }

run_case() { # geom tag alpha steps
  local geom=$1 tag=$2 a=$3 steps=$4
  local out="$BIN/out/forces_${tag}.csv"
  if [ -f "$out" ] && [ "$(tail -1 "$out" | cut -d, -f1)" = "$steps" ]; then
    log "[skip] $tag (done)"; return 0
  fi
  rm -f "$out"
  local nx=440 nu=0.02 v=0.05        # Nx=440 档 (t2/t3 现役口径, Nx² 标尺 ±2%)
  log "[run] $tag α=$a geom=$geom steps=$steps nx=$nx"
  GEOM_DIR="$geom/" ALPHA=$a BETA=0 NX=$nx NU=$nu V_LBM=$v SEED=1 STEPS=$steps TAG=_$tag \
    timeout 36000 "$BIN/FluidX3D" > "$BIN/out/t4_${tag}.log" 2>&1 || { log "[FAIL] $tag rc=$?"; return 1; }
  log "[done] $tag -> forces_${tag}.csv ($(tail -1 "$out" | cut -d, -f1) steps)"
}

# 两镖 α 锚定扫描: 0/±5/±10/±15 (β=0), 各 120k 步 (~7 分钟/例 @5070, 16 例 ≈2h)
S=120000
for A in 0 5 -5 10 -10 15 -15; do
  run_case cfd_sanjiao  "sj_a${A}"   $A $S
done
for A in 0 5 -5 10 -10 15 -15; do
  run_case cfd_alusuper "alu_a${A}"  $A $S
done
log "T4-ALL-DONE"
