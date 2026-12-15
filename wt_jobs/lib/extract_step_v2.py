# -*- coding: utf-8 -*-
"""extract_v2_fixed.py — 双镖 STEP 正确提取器 v2 (2026-12-15)
v1 事故根因 (曼波视觉指正 + grep 实锤): 三角化节点从未应用 TopLoc 放置变换
   → 装配零件塌在局部原点 (头部一坨 / 部件不连续 / 筒身不可见)。
v2 修复:
  1) TopExp_Explorer 逐 solid (累积 Location) + BRepMesh 单件细网格;
  2) BRep_Tool.Triangulation_s(face, loc) 节点一律 p.Transformed(loc.Transformation());
  3) BRepMesh 拒铺的 B 样条面 → BRepAdaptor_Surface 参数网格采样兜底 (同样带 loc);
  4) 逐件审计: 世界坐标 bbox / 三角数 / 是否有非零放置平移 → 沿轴连续性一眼判定。
输出: wt_jobs/tmp/render/{sj,alu}_v2.npz + _v2_report.txt
"""
import numpy as np
import sys
from OCP.STEPControl import STEPControl_Reader
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID, TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRep import BRep_Tool
from OCP.TopLoc import TopLoc_Location
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_BSplineSurface, GeomAbs_BezierSurface
from OCP.IFSelect import IFSelect_RetDone

DEFLECT = 0.05   # mm, 弦高
ANGLE = 0.10     # rad

def extract(step_path, out_npz, out_report):
    r = STEPControl_Reader()
    assert r.ReadFile(step_path) == IFSelect_RetDone, 'read fail'
    r.TransferRoots()
    sh = r.OneShape()
    exp = TopExp_Explorer(sh, TopAbs_SOLID)
    solids = []
    while exp.More():
        solids.append(TopoDS.Solid(exp.Current()))
        exp.Next()

    all_v, all_f, all_i = [], [], []
    voff = 0  # 全局顶点偏移: 面索引是件内局部号, 拼接时必须平移
    rep = open(out_report, 'w', encoding='utf-8')
    rep.write('solid  ntri  nface_none  hasLoc  world_bbox(x)  world_bbox(y)  world_bbox(z)\n')
    for si, sol in enumerate(solids):
        BRepMesh_IncrementalMesh(sol, DEFLECT, False, ANGLE, True)
        fe = TopExp_Explorer(sol, TopAbs_FACE)
        verts, faces, n_none, n_bs_fallback, loc_used = [], [], 0, 0, False
        while fe.More():
            face = TopoDS.Face(fe.Current())
            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation_s(face, loc)
            base = len(verts)
            if tri is None or tri.NbTriangles() == 0:
                # 兜底: B 样条/Bezier 面 BRepMesh 拒铺 → 参数网格采样
                st = BRep_Tool.Surface_s(face)
                ad = BRepAdaptor_Surface(face, True)
                if ad.GetType() in (GeomAbs_BSplineSurface, GeomAbs_BezierSurface):
                    u0, u1, v0, v1 = ad.FirstUParameter(), ad.LastUParameter(), ad.FirstVParameter(), ad.LastVParameter()
                    NU, NV = 24, 24
                    trsf = loc.Transformation()
                    grid = []
                    for a in range(NU + 1):
                        u = u0 + (u1 - u0) * a / NU
                        row = []
                        for b in range(NV + 1):
                            v = v0 + (v1 - v0) * b / NV
                            p = ad.Value(u, v)
                            p = p.Transformed(trsf)
                            row.append([p.X(), p.Y(), p.Z()])
                        grid.append(row)
                    for a in range(NU):
                        for b in range(NV):
                            i00 = base + a * (NV + 1) + b
                            i10 = i00 + (NV + 1)
                            faces += [[i00, i10, i00 + 1], [i00 + 1, i10, i10 + 1]]
                            n_bs_fallback += 2
                    for row in grid:
                        verts += row
                else:
                    n_none += 1
                fe.Next()
                continue
            if not loc.IsIdentity():
                loc_used = True
            trsf = loc.Transformation()
            nv = tri.NbNodes()
            for j in range(1, nv + 1):
                p = tri.Node(j).Transformed(trsf)
                verts.append([p.X(), p.Y(), p.Z()])
            for t in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(t).Get()
                faces.append([base + a - 1, base + b - 1, base + c - 1])
            fe.Next()
        P = np.asarray(verts, dtype=np.float32)
        F = np.asarray(faces, dtype=np.int64)
        if len(P) == 0:
            rep.write('#%02d  EMPTY\n' % si)
            continue
        b0, b1 = P.min(0), P.max(0)
        rep.write('#%02d  %6d  %3d  %d  bs%+d  [%7.1f,%7.1f]  [%7.1f,%7.1f]  [%7.1f,%7.1f]\n' % (
            si, len(F), n_none, 1 if loc_used else 0, n_bs_fallback,
            b0[0], b1[0], b0[1], b1[1], b0[2], b1[2]))
        all_v.append(P)
        all_f.append(F + voff)
        all_i.append(np.full(len(F), si, dtype=np.int64))
        voff += len(P)
    rep.close()
    V = np.vstack(all_v)
    F = np.vstack(all_f)
    I = np.concatenate(all_i)
    np.savez_compressed(out_npz, verts=V, faces=F, inst=I)
    print('saved', out_npz, '| verts=%d faces=%d solids=%d' % (len(V), len(F), len(solids)))

if len(sys.argv) >= 4:
    extract(sys.argv[1], sys.argv[2], sys.argv[3])
else:
    extract(r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v2_newdarts\sanjiao_dart.step',
            r'D:\WindTunnelSuite\wt_jobs\tmp\render\sj_v2.npz',
            r'D:\WindTunnelSuite\wt_jobs\tmp\render\sj_v2_report.txt')
    extract(r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v2_newdarts\orig_alu_super.step',
            r'D:\WindTunnelSuite\wt_jobs\tmp\render\alu_v2.npz',
            r'D:\WindTunnelSuite\wt_jobs\tmp\render\alu_v2_report.txt')
