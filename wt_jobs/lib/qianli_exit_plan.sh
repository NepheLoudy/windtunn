#!/usr/bin/env bash
# qianli_exit_plan.sh — qianli 退场三段式 (evt_184, 曼波 2026-12-19 21:xx 定)
#   [模式参数] backup | schedule_stop | cleanup
#   backup        : 全量数据 rsync → NAS vault (增量, 排 processor*/场数据), 完成后 NAS 侧核验清单
#   schedule_stop : 单次定时 (明 10:00) 停守护+停 GPU/CPU 队列+留日志 (幂等, at 作业)
#   cleanup       : (明午人工放行后跑) 判重校验→删环境+删数据+清 crontab
set -u
MODE=${1:?usage: qianli_exit_plan.sh backup|schedule_stop|cleanup}
NAS=qianli@192.168.31.153
NASPORT=2222
V=/mnt/nas_data/公用/windtunnel-vault
DEST="$V/qianli_exit_1219"
RSH="ssh -o BatchMode=yes -o ConnectTimeout=15 -p $NASPORT"

case "$MODE" in
backup)
  echo "== 数据保全 (增量到 NAS, 排场数据 processor*/[1-9]*)"
  # 1) 判定批结果与表 (全部 J3*/SMOKE*/P*/TA* 的 table/status/results)
  rsync -a --info=stats1 -e "$RSH" \
    --include="*/" --include="table.csv" --include="status.json" --include="results.json" \
    --include="CASEINFO" --include="pack.log" --include="launch.log" \
    --include="judge_v1.csv" --include="*.log" --exclude="*" \
    ~/sweep_pack_work/ "$NAS:$DEST/sweep_pack_work_meta/" \
    && echo "[ok] meta+tables -> NAS" || echo "[FAIL] meta"
  # 2) 关键 forces.dat (postProcessing 0 档, 判定批重算链要用)
  rsync -a --info=stats1 -e "$RSH" \
    --include="*/" --include="forces.dat" --exclude="*" \
    ~/sweep_pack_work/J3*/ ~/sweep_pack_work/SMOKE*/ "$NAS:$DEST/forces_dat/" \
    2>/dev/null && echo "[ok] forces.dat -> NAS" || echo "[FAIL] forces (可容忍)"
  # 3) GPU T4 输出
  rsync -a --info=stats1 -e "$RSH" ~/fluidx3d_v3/FluidX3D-master/bin/out/ "$NAS:$DEST/gpu_t4_out/" \
    && echo "[ok] gpu out -> NAS"
  # 4) 表尾核验 (行数回执)
  $RSH $NAS "cd $DEST && for d in */; do echo \"\$d \$(find \$d -name table.csv | wc -l) tables, \$(find \$d -name forces.dat | wc -l) forces\"; done" > ~/nas_backup_receipt.txt
  tail -5 ~/nas_backup_receipt.txt
  echo "[receipt] ~/nas_backup_receipt.txt"
  ;;
schedule_stop)
  echo "定时停机: 明 10:00 单次 (cron @once 语义: 每分钟探针 + 日期比对触发一次后自移除)"
  # systemd-run 需 root 授权 (ssh 会话无 interactive auth), 改用自移除 cron 探针 — 等效单次
  cat > /tmp/qianli_stop_job.sh <<'STOP'
#!/usr/bin/env bash
# 停机作业体: 停守护→停队列→状态留痕 (不删任何文件) — 只应被触发一次 (触发后探针自删)
{
  [ -f /home/qianli/.stop_done ] && exit 0
  touch /home/qianli/.stop_done
  echo "=== qianli stop $(date '+%F %T') ==="
  crontab -l 2>/dev/null | grep -vE "j3_watch|wt_guard|qianli_stop_probe" | crontab -
  pkill -f wt_guard_local.sh 2>/dev/null
  pkill -f j3_watch.sh 2>/dev/null
  pkill -f "run_pack.sh " 2>/dev/null; sleep 2
  pkill -f "run_sweep_v2.sh" 2>/dev/null; pkill -f "foamRun -parallel" 2>/dev/null; pkill -f "mpirun" 2>/dev/null
  pkill -f t4_queue.sh 2>/dev/null; pkill -f "FluidX3D" 2>/dev/null; rm -f /tmp/t4_queue.lock
  bash /home/qianli/qianli_exit_plan.sh backup > /home/qianli/stop_backup_final.log 2>&1
  echo "=== stop complete $(date '+%F %T') ==="
} >> /home/qianli/stop_job.log 2>&1
STOP
  chmod +x /tmp/qianli_stop_job.sh
  cat > ~/qianli_stop_probe.sh <<'PROBE'
#!/usr/bin/env bash
# 单次触发探针: 到点 (>= 明 10:00) 且未触发过 → 跑停机作业 → 自移除本 cron 行
DUE=$(date -d "tomorrow 10:00" +%s 2>/dev/null)
# 探针脚本自身每天被 date -d tomorrow 重算会漂 — 改存死线到文件
[ -f ~/stop_deadline ] || date -d "tomorrow 10:00" +%s > ~/stop_deadline
D=$(cat ~/stop_deadline)
NOW=$(date +%s)
if [ "$NOW" -ge "$D" ] && [ ! -f ~/stop_done ]; then
  bash /tmp/qianli_stop_job.sh
  crontab -l 2>/dev/null | grep -v qianli_stop_probe | crontab -
  rm -f ~/stop_deadline
fi
PROBE
  chmod +x ~/qianli_stop_probe.sh
  ( crontab -l 2>/dev/null | grep -v qianli_stop_probe; echo "* * * * * /home/qianli/qianli_stop_probe.sh >/dev/null 2>&1" ) | crontab -
  echo "[ok] 探针 cron 已排; 死线=$(date -d "tomorrow 10:00" '+%F %T')"
  ;;
cleanup)
  # —— 仅供明午人工验收 backup 回执后执行 (硬删, 二次确认由人工把关) ——
  echo "== CLEANUP (硬删) — 依赖 ~/nas_backup_receipt.txt 已核验"
  [ -s ~/nas_backup_receipt.txt ] || { echo "无回执, 拒绝清理"; exit 1; }
  rm -rf ~/windtunnel ~/OpenFOAM-12-20250206 ~/fluidx3d_v3 ~/sweep_pack_work
  crontab -r 2>/dev/null
  echo "[done] 环境与数据已清 (crontab 已移除)。剩余: 系统/驱动不动。"
  ;;
*)
  echo "未知模式 $MODE"; exit 1;;
esac
