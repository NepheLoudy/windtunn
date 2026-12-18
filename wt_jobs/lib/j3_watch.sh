#!/usr/bin/env bash
# j3_watch.sh — 判定包自愈守望: 按分配清单补拉 run_pack, 幂等 (cron / 循环 / 远程 ssh 三用)
#   2026-12-19 evt_181: NUC2 判定批 driver 无声死亡 (解算跑完但没人后处理, 全批 0 结果, 死因无留痕) 后的防复发
#   —— 纪律: 进程不在 ≠ 完成; 完成只认 status.json 的 done。
#   分配清单 (默认 ~/j3_assign.txt): 每行一个 PACK_ID; `KEY=VALUE` 行 = 下面任一环境变量的覆盖; # 注释
#        J3_WORK    工作根 (默认 ~/sweep_pack_work)      J3_REPO 仓库 (默认 ~/windtunnel)
#        MAX_STREAMS 并发包数 (默认 2)   PACK_NP 每包 rank 数 (默认 6)
#        J3_STAGGER  两次拉起最小间隔秒 (默认 240 — 错开两包的 snappy 内存峰值)
#        J3_MAX_LAUNCH 单包最多自动拉起次数 (默认 3; 超了留给人)
set -u
ASSIGN=${J3_ASSIGN:-$HOME/j3_assign.txt}
[ -f "$ASSIGN" ] || { echo "无分配清单 $ASSIGN"; exit 0; }
# 全局互斥锁 (2026-12-19 verifier 修正: cron / WSL 循环 / 桌面 ssh 三路守望并发时, 双方都看到
# 「无进程 + n=0」会双发同一包, launches 计数还会互相覆盖) — 抢不到锁直接退出, 下轮再来。
LOCK_DIR=${J3_LOCK:-${WORK:-$HOME/sweep_pack_work}/.j3_watch.lock}
mkdir -p "$(dirname "$LOCK_DIR")"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  # 陈旧锁 (>180s) 接管: 守望本体只做 pgrep+setsid, 正常 <5s; 崩溃残留不能永久堵死补拉
  if [ -n "$(find "$LOCK_DIR" -maxdepth 0 -newermt '-180 seconds' 2>/dev/null)" ]; then exit 0; fi
  rmdir "$LOCK_DIR" 2>/dev/null && mkdir "$LOCK_DIR" 2>/dev/null || exit 0
fi
trap 'rmdir "$LOCK_DIR" 2>/dev/null' EXIT
for kv in $(grep -E '^[A-Z_][A-Z0-9_]*=' "$ASSIGN"); do export "$kv"; done
WORK=${J3_WORK:-$HOME/sweep_pack_work}
REPO=${J3_REPO:-$HOME/windtunnel}
MAXS=${MAX_STREAMS:-2}
NPR=${PACK_NP:-6}
STAGGER=${J3_STAGGER:-240}
MAXL=${J3_MAX_LAUNCH:-3}
STATE=$WORK/.j3_watch_state
mkdir -p "$WORK" "$STATE"
PACKS=$(grep -vE '^\s*(#|$)' "$ASSIGN" | grep -v '=')
[ -n "$PACKS" ] || { echo "清单里没有包名"; exit 0; }
now=$(date +%s)
running=0
for P in $PACKS; do
  # pgrep 不带尾随空格 (verifier: 手动 `bash run_pack.sh P` 无 WORK_ROOT 参数时旧模式匹配不到 → 误判死亡重拉)
  pgrep -f "run_pack.sh $P( |$)" >/dev/null 2>&1 && running=$((running + 1))
done
last=0
[ -f "$STATE/last_launch" ] && last=$(cat "$STATE/last_launch")
for P in $PACKS; do
  ST="$WORK/$P/status.json"
  if [ -f "$ST" ] && grep -q '"status":"done"' "$ST"; then continue; fi
  if pgrep -f "run_pack.sh $P( |$)" >/dev/null 2>&1; then continue; fi
  n=0
  [ -f "$STATE/$P.launches" ] && n=$(cat "$STATE/$P.launches")
  if [ "$n" -ge "$MAXL" ]; then
    echo "$(date '+%F %T') $P 已自动拉起 $n 次仍未完成 — 停止重拉, 等人工"; continue
  fi
  if [ "$running" -ge "$MAXS" ]; then
    echo "$(date '+%F %T') $P 待命 (并发已满 $running/$MAXS)"; continue
  fi
  if [ "$last" -gt 0 ] && [ $((now - last)) -lt "$STAGGER" ]; then
    echo "$(date '+%F %T') $P 待命 (错峰, 距上次拉起 $((now - last))s < ${STAGGER}s)"; continue
  fi
  mkdir -p "$WORK/$P"
  # setsid -f: 叉出即回, 不留中间 shell 攥着调用方 (ssh) 的管道 — 否则 ssh 会挂到包跑完
  setsid -f bash -c 'cd "$1" && exec env PACK_NP="$2" bash ./run_pack.sh "$3" "$4"' _ \
    "$REPO/openfoam/airframe-sweep/sweep_packs" "$NPR" "$P" "$WORK" \
    > "$WORK/$P/launch.log" 2>&1 < /dev/null
  echo $((n + 1)) > "$STATE/$P.launches"
  echo "$now" > "$STATE/last_launch"
  last=$now
  running=$((running + 1))
  echo "$(date '+%F %T') 拉起 $P (第 $((n + 1)) 次, NP=$NPR)"
done
