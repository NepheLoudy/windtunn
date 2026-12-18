@echo off
rem 注册 NUC2 判定包自愈守望任务 (每 10 分钟, 隐藏窗口) — 批次收官后 schtasks /Delete /TN WT_nuc2_j3_guard /F
schtasks /Create /F /TN "WT_nuc2_j3_guard" /TR "wscript.exe D:\WindTunnelSuite\wt_jobs\jobs\j3_nuc2_guard-hidden.vbs" /SC MINUTE /MO 10
