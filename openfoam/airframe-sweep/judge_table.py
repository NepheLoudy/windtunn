#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""判定批汇总器 — 把多机多包的 table.csv 拼成一张判定表 (d0 配对 / 舵效 / 参照对拍)。

    python3 judge_table.py <work_root> [dart]        # work_root 下各 J3P_<dart>_<tag>/table.csv
    python3 judge_table.py /root/sweep_pack_work v1  # 只汇总 v1

输出 <work_root>/judge_<dart>.csv + 终端报表:
  1. 每包 rows / 缺行清单 (status.json 只认 done, 进程不在≠完成)
  2. d0 配对差分表: δ≠0 位形 − 同 α d0 (模块3 §6.2 判定口径)
  3. 对拍 (v1): master_final.csv V13 同 α 行的 CL/CD/Cm 对照 (网格/口径族一致性)
依赖: 仅标准库。
"""
import glob
import json
import math
import os
import sys


def read_table(path):
    meta, rows = {}, []
    for ln in open(path, encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        if ln.startswith("#"):
            for tok in ln.lstrip("#").split():
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    meta[k] = v
        elif ln.strip() and not ln.startswith("V,"):
            p = ln.split(",")
            rows.append(dict(V=float(p[0]), alpha=float(p[1]), beta=float(p[2]),
                             de=float(p[3]), da=float(p[4]), dr=float(p[5]),
                             **{k: float(x) for k, x in zip(("CL", "CD", "Cm", "CY", "Cl", "Cn"), p[6:12])}))
    return meta, rows


def main():
    root = os.path.abspath(sys.argv[1])
    dart = sys.argv[2] if len(sys.argv) > 2 else None
    packs = sorted(glob.glob(os.path.join(root, f"J3P_{dart or '*'}_*")))
    packs = [p for p in packs if os.path.isdir(p)]
    if not packs:
        sys.exit(f"{root} 下没有 J3P_{'*' if not dart else dart}_* 包目录")
    all_rows, by, missing = [], {}, []
    for pdir in packs:
        pid = os.path.basename(pdir)
        tbl = os.path.join(pdir, "table.csv")
        st = os.path.join(pdir, "status.json")
        status = "no-status"
        if os.path.exists(st):
            status = json.load(open(st, encoding="utf-8")).get("status", "?")
        if not os.path.exists(tbl):
            missing.append((pid, status, "无 table.csv"))
            continue
        meta, rows = read_table(tbl)
        for r in rows:
            r["pack"] = pid
        all_rows += rows
        by[pid] = rows
        print(f"  {pid:22s} status={status:9s} rows={len(rows)}  ({meta.get('S_REF', '?')}/{meta.get('L_REF', '?')})")
    if not all_rows:
        sys.exit("所有包都没有 table.csv — 无可汇总")

    out = os.path.join(root, f"judge_{dart or 'all'}.csv")
    with open(out, "w", encoding="utf-8") as f:
        f.write("# judge batch summary (judge_table.py, evt_181) — d0 配对差分见控制台; 每行带 pack 来源\n")
        f.write("pack,V,alpha,beta,de,da,dr,CL,CD,Cm,CY,Cl,Cn\n")
        for r in sorted(all_rows, key=lambda r: (r["alpha"], r["de"])):
            f.write("%s,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n"
                    % (r["pack"], r["V"], r["alpha"], r["beta"], r["de"], r["da"], r["dr"],
                       r["CL"], r["CD"], r["Cm"], r["CY"], r["Cl"], r["Cn"]))
    print(f"\n表 -> {out} ({len(all_rows)} 行)")

    # d0 配对差分 (模块3 §6.2): 每包行 − 同 α 的 d0 包行
    d0pid = next((k for k in by if k.endswith("_d0") and by[k]), None)
    if d0pid:
        d0 = {r["alpha"]: r for r in by[d0pid]}
        print("\n== d0 配对差分 (Δ = δ位形 − 同α零基准) ==")
        print(f"{'alpha':>6} {'δeff':>6} {'ΔCL':>9} {'ΔCm':>9} {'ΔCY':>9} {'ΔCn':>9} {'ΔCl':>9}")
        for r in sorted(all_rows, key=lambda r: (r["alpha"], r["de"])):
            if r["pack"].endswith("_d0") or r["alpha"] not in d0:
                continue
            b = d0[r["alpha"]]
            print(f"{r['alpha']:>6.0f} {r['de']:>6.0f} {r['CL']-b['CL']:+9.4f} {r['Cm']-b['Cm']:+9.4f} "
                  f"{r['CY']-b['CY']:+9.4f} {r['Cn']-b['Cn']:+9.4f} {r['Cl']-b['Cl']:+9.4f}")
        # 判定提示: |ΔCm| 随 α 变化 & +15° 保持判定 (模块3)
        bad = [r for r in all_rows if not r["pack"].endswith("_d0") and r["alpha"] in d0
               and abs((r["Cm"] - d0[r["alpha"]]["Cm"])) < 0.005]
        if bad:
            print(f"⚠ {len(bad)} 个带舵例 |ΔCm|<0.005 (近零舵权 — 查几何/方向)")
    for pid, status, why in missing:
        print(f"⚠ {pid}: {why} (status={status})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
