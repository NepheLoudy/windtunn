@echo off
rem NUC2 判定包自愈守望 (2026-12-19 evt_181): ssh 进 NUC2 WSL 跑 j3_watch.sh (幂等, 缺进程补拉)
rem WSL/NUC2 不在线时 ssh 直接失败退出 — 不唤醒任何东西 (探活不唤醒纪律)
ssh -p 2222 -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=no root@192.168.138.50 "bash /root/j3_watch.sh" >> "D:\WindTunnelSuite\wt_jobs\out\nuc2_j3_guard.log" 2>&1
