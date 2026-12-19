#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STEP 装配 → 逐件二进制 STL (OCP StlAPI_Writer, 世界坐标, deflection 0.3mm)

    py -3 step_to_stl_parts.py <step> <out_dir> [deflection_mm=0.3]

与 extract_step_v2.py 同内核 (TopLoc 放置变换在 OneShape 层已含), 输出 part_%02d.stl 序号 =
solid 遍历序 (与 npz inst 一致)。仅标准库+OCP。
"""
import os
import sys

from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.StlAPI import StlAPI_Writer
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone


def main():
    step, out = sys.argv[1], sys.argv[2]
    defl = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
    ang = float(sys.argv[4]) if len(sys.argv) > 4 else 0.35
    os.makedirs(out, exist_ok=True)
    r = STEPControl_Reader()
    assert r.ReadFile(step) == IFSelect_RetDone, f"read fail: {step}"
    r.TransferRoots()
    sh = r.OneShape()
    exp = TopExp_Explorer(sh, TopAbs_SOLID)
    writer = StlAPI_Writer()
    writer.ASCIIMode = False    # OCP 属性 (非方法), 默认二进制, 显式写死
    n = 0
    while exp.More():
        solid = exp.Current()
        BRepMesh_IncrementalMesh(solid, defl, False, ang, True)   # 预网格化 (与 extract_v2 同弦高语义)
        fn = os.path.join(out, "part_%02d.stl" % n)
        assert writer.Write(exp.Current(), fn), f"write fail {fn}"
        sz = os.path.getsize(fn)
        print(f"part_{n:02d}.stl  {(sz - 84) // 50} tris  {sz/1e6:.2f} MB")
        n += 1
        exp.Next()
    print(f"done: {n} parts -> {out} (deflection {defl}mm — 若需精确控制请用 BRepMesh 预网格化)")


if __name__ == "__main__":
    main()
