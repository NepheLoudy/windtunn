#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按包定义生成 δ 位形几何目录 (幂等) — run_pack.sh 发车前自动调用, 也可手动:

    python3 prep_judge_geom.py sweep_packs/packs/<PACK_ID>.json

包字段 (相对 openfoam/airframe-sweep/):
    fin       [d1,d2,d3,d4]  四舵独立角 deg (fin_k 象限编号 1:(+y,+z) 2:(+y,-z) 3:(-y,-z) 4:(-y,+z),
                              正角 = 绕外径向铰链轴右手正转; 全零/缺省 = 零舵位形)
    assembly  airframe_assembly.json (带舵包必给; control_surfaces 顺序 = fin 顺序)
    geom_dir  输出目录 (STL 不进 git, 每台机器发车前本地生成)
生成: 全零 → 拷贝 assembly 同目录全部 STL; 非零 → deflect_stl.py --angles (argv 直传, 无 shell 引号层)。
幂等: <geom_dir>/.fin 内容 == 本次舵角串 且 STL 齐全 → 跳过; 不一致 → 整目录重建
      (防旧位形几何被静默复用 — 2026-12-18 NUC2 判定批旧 de 位形几何就是这么混进来的)。
依赖: 仅标准库。
"""
import json
import os
import shutil
import subprocess
import sys


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    pj = os.path.abspath(sys.argv[1])
    sweep = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # airframe-sweep/
    p = json.load(open(pj, encoding="utf-8"))
    fin = [float(x) for x in (p.get("fin") or [0.0, 0.0, 0.0, 0.0])]
    if len(fin) != 4:
        sys.exit(f"{pj}: fin 必须是 4 个舵角, 得到 {fin}")
    gd = p.get("geom_dir", "")
    if not gd:
        sys.exit(f"{pj}: 包缺 geom_dir")
    geom = gd if os.path.isabs(gd) else os.path.join(sweep, gd)

    # 破坏性动作前的两道闸 (2026-12-19 事故: 零舵 smoke 包只给了现成 geom_dir, 被 rmtree 清空了
    # git 里的归一真源几何 cfd_*/): ① 没有 assembly 就什么都不碰; ② 只清理/重建生成区 cad/judge_geom/。
    asm_path = p.get("assembly", "")
    if not asm_path:
        sys.exit(f"{pj}: 包无 assembly — 不是生成型 δ 位形包, prep 拒绝处理 (geom_dir 应为现成几何)")
    gen_root = os.path.join(sweep, "cad", "judge_geom") + os.sep
    if not (os.path.abspath(geom) + os.sep).startswith(gen_root):
        sys.exit(f"{pj}: geom_dir={gd} 不在生成区 cad/judge_geom/ 下 — 拒绝清理/重建真源几何目录")

    def resolve(rel):
        return rel if os.path.isabs(rel) else os.path.join(sweep, rel)

    key = ",".join("%g" % x for x in fin)
    marker = os.path.join(geom, ".fin")
    stls = [f for f in os.listdir(geom)] if os.path.isdir(geom) else []
    if stls and os.path.exists(marker) and open(marker, encoding="utf-8").read().strip() == key \
            and len([f for f in stls if f.endswith(".stl")]) >= 5:
        print(f"[prep] {p['pack_id']}: 几何已在且舵角一致 ({key}) → {geom}")
        return 0
    os.makedirs(geom, exist_ok=True)
    for f in stls:                       # 只清本工具产物 (*.stl / .fin), 不 rmtree
        if f.lower().endswith(".stl") or f == ".fin":
            os.remove(os.path.join(geom, f))

    if all(abs(x) < 1e-9 for x in fin):
        src = os.path.dirname(resolve(asm_path))
        n = 0
        for f in sorted(os.listdir(src)):
            if f.lower().endswith(".stl"):
                shutil.copyfile(os.path.join(src, f), os.path.join(geom, f))
                n += 1
        print(f"[prep] {p['pack_id']}: 零舵位形 ← 拷贝 {src} ({n} 件 STL)")
    else:
        asm = json.load(open(resolve(asm_path), encoding="utf-8"))
        names = [s["name"] for s in asm["control_surfaces"]]
        if len(names) != 4:
            sys.exit(f"{asm_path}: control_surfaces 应为 4 面, 得到 {names}")
        angles = json.dumps(dict(zip(names, fin)))
        print(f"[prep] {p['pack_id']}: δ={angles} ← deflect_stl.py")
        subprocess.run([sys.executable, os.path.join(sweep, "deflect_stl.py"), resolve(asm_path),
                        "--angles", angles, "--out", geom], check=True)
    with open(marker, "w", encoding="utf-8") as f:
        f.write(key + "\n")
    print(f"[prep] -> {geom}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
