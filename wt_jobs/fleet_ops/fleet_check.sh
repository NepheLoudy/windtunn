#!/bin/bash
# fleet_check.sh — 产线体检 (2026-12-05): 队列根/领包/求解进程/负载/重启后新增结果; WORK_ROOT=$HOME/sweep_pack_work (qianli 与 WSL 通用)
# 用法: bash fleet_check.sh "<since YYYY-MM-DD HH:MM>" <PACK...>
SINCE=${1:?usage: fleet_check.sh "<since>" <PACK...>}
shift
cd "$HOME/sweep_pack_work" || { echo "NO WORK ROOT"; exit 9; }
echo "host=$(hostname) cpus=$(nproc) load=$(cut -d' ' -f1-3 /proc/loadavg) foamRun=$(pgrep -c -x foamRun)"
echo "queue roots: $(ps -eo pid,ppid,etime,args | grep 'pack_queu[e]' | grep -v 'bash -c' | awk '$2==1{print $1"("$3")"}' | tr '\n' ' ')"
echo "run_pack: $(ps -eo args | grep 'run_pac[k]' | grep -v 'bash -c' | awk '{print $3}' | tr '\n' ' ')"
for p in "$@"; do
  [ -d "$p" ] || { echo "  $p: (absent)"; continue; }
  n=$(find $p -name results.json -newermt "$SINCE" 2>/dev/null | wc -l)
  t=$(grep -c '^[0-9]' $p/table.csv 2>/dev/null)
  echo "  $p: rows=$t new_since_relaunch=$n last_result=$(find $p -name results.json -printf '%TT\n' 2>/dev/null | sort | tail -1 | cut -c1-8)"
done
tail -2 queue.log 2>/dev/null
