' hidden wrapper: task WT_nuc2_j3_guard -> wscript (window style 0, no console flash)
' j3_nuc2_guard.bat: ssh NUC2 WSL 跑 j3_watch.sh (~5s), bWaitOnReturn=True 同 j4_guard-hidden.vbs
CreateObject("WScript.Shell").Run """D:\WindTunnelSuite\wt_jobs\jobs\j3_nuc2_guard.bat""", 0, True
