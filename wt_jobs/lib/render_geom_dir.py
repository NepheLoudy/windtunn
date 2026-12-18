#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CFD 几何目录渲染 (B 系, 离屏): 操纵面 fin_1..4 上色 + B 轴三联 + 侧/尾/轴测三视图。

    py -3 render_geom_dir.py <geom_dir> <out.png> [title]

用途: 归一后几何 / δ 位形几何的目检 (evt_181)。fin 配色: fin_1 红 (+y,+z) / fin_2 绿 (+y,-z) /
fin_3 蓝 (-y,-z) / fin_4 黄 (-y,+z); 其余件浅灰半透明。坐标: x 前弹轴 (红箭头), y 右 (绿), z 下 (蓝)。
"""
import os
import sys

import vtk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mass_props_stl import read_stl  # noqa: E402

FIN_COLOR = {"fin_1": (1.0, 0.25, 0.2), "fin_2": (0.2, 0.8, 0.25), "fin_3": (0.3, 0.45, 1.0), "fin_4": (1.0, 0.85, 0.2)}


def poly(tris):
    pts = vtk.vtkPoints()
    cells = vtk.vtkCellArray()
    for a, b, c in tris:
        i0 = pts.InsertNextPoint(*a)
        i1 = pts.InsertNextPoint(*b)
        i2 = pts.InsertNextPoint(*c)
        cells.InsertNextCell(3)
        cells.InsertCellPoint(i0)
        cells.InsertCellPoint(i1)
        cells.InsertCellPoint(i2)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    return pd


def main():
    gd, out = sys.argv[1], sys.argv[2]
    title = sys.argv[3] if len(sys.argv) > 3 else os.path.basename(os.path.normpath(gd))
    files = sorted(f for f in os.listdir(gd) if f.lower().endswith(".stl"))
    actors = []
    allp = []
    for f in files:
        tris = read_stl(os.path.join(gd, f))
        allp += [p for t in tris for p in t]
        name = f[:-4]
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(poly(tris))
        a = vtk.vtkActor()
        a.SetMapper(mapper)
        isfin = name in FIN_COLOR
        col = FIN_COLOR[name] if isfin else (0.78, 0.80, 0.84)
        a.GetProperty().SetColor(*col)
        a.GetProperty().SetOpacity(1.0 if isfin else 0.35)
        if isfin:
            a.GetProperty().SetEdgeVisibility(1)
            a.GetProperty().SetEdgeColor(0.1, 0.1, 0.1)
        actors.append(a)
    lo = [min(p[j] for p in allp) for j in range(3)]
    hi = [max(p[j] for p in allp) for j in range(3)]
    c = [(lo[j] + hi[j]) / 2 for j in range(3)]
    L = max(hi[j] - lo[j] for j in range(3))

    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(1800, 640)
    rw.SetMultiSamples(8)
    views = [("SIDE from +y (screen up = -z)", (c[0], c[1] + 4 * L, c[2]), (0, 0, -1)),
             ("REAR view (right = +y, down = +z)", (c[0] - 4 * L, c[1], c[2]), (0, 0, -1)),
             ("ISO", (c[0] + 2.6 * L, c[1] + 2.6 * L, c[2] - 2.2 * L), (0, 0, -1))]
    for i, (cap, pos, up) in enumerate(views):
        ren = vtk.vtkRenderer()
        ren.SetViewport(i / 3.0, 0.0, (i + 1) / 3.0, 1.0)
        ren.SetBackground(1.0, 1.0, 1.0)
        for a in actors:
            ren.AddActor(a)
        cam = ren.GetActiveCamera()
        cam.SetPosition(*pos)
        cam.SetFocalPoint(*c)
        cam.SetViewUp(*up)
        cam.ParallelProjectionOn()
        cam.SetParallelScale(0.62 * L)
        ren.ResetCameraClippingRange()
        ax = vtk.vtkAxesActor()
        ax.SetCylinderRadius(0.012 * L / (0.8 * 80.0))
        try:
            ax.GetXAxisShaftProperty().SetColor(1, 0, 0)
            ax.GetYAxisShaftProperty().SetColor(0, 0.6, 0)
            ax.GetZAxisShaftProperty().SetColor(0, 0, 1)
        except Exception:
            pass
        ax.SetScale(*(0.35 * L * 1.3 / 1.722,) * 3)
        ax.SetPosition(c[0] - 0.62 * L * 1.7, c[1] - 0.62 * L * 1.7, c[2] - 0.0)
        ren.AddActor(ax)
        t = vtk.vtkTextActor()
        t.SetInput(f"{title}  |  {cap}")
        t.GetTextProperty().SetFontSize(16)
        t.GetTextProperty().SetColor(0.1, 0.1, 0.1)
        t.SetPosition(12, 606)
        ren.AddActor2D(t)
        rw.AddRenderer(ren)
    w2i = vtk.vtkWindowToImageFilter()
    rw.Render()
    w2i.SetInput(rw)
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(out)
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    print("->", out, f"parts={len(files)} bbox lo={[round(x, 4) for x in lo]} hi={[round(x, 4) for x in hi]}")


if __name__ == "__main__":
    main()
