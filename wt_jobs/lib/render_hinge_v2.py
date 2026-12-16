# -*- coding: utf-8 -*-
"""render_hinge_v2.py — 双镖转轴叠加渲染 (v2 世界坐标, 2026-12-16)
在 V2 渲染器基础上叠加铰链轴线 (黄) + 轴点 (红叉), 供曼波目检裁决。
轴线数据: hinge_sj_v2.json / hinge_alu_v2.json (extract_step_v2 管线世界系拟合)。"""
import json
import numpy as np
import vtk
from vtk.util import numpy_support as ns

def render(npz, axis, hinge_json, out_png, title):
    D = np.load(npz)
    V, F, I = D['verts'], D['faces'], D['inst']
    mn, mx = V.min(0), V.max(0)
    ctr = (mn + mx) / 2
    diag = float(np.linalg.norm(mx - mn))
    ai = {'X': 0, 'Y': 1, 'Z': 2}[axis]
    H = json.load(open(hinge_json))
    nseg = int(I.max()) + 1
    # 舵面段高亮: 三角翼 #05/19/20/21; 龙骨 #37-40
    fins = set([5, 19, 20, 21]) if 'sj' in hinge_json else set([37, 38, 39, 40])

    actors = []
    for k in range(nseg):
        faces = F[I == k]
        if len(faces) == 0:
            continue
        pd = vtk.vtkPolyData()
        pts = vtk.vtkPoints()
        pts.SetData(ns.numpy_to_vtk(V.copy(), deep=True))
        pd.SetPoints(pts)
        f3 = np.hstack([np.full((len(faces), 1), 3, dtype=np.int64), faces.astype(np.int64)]).ravel()
        cells = vtk.vtkCellArray()
        cells.SetCells(len(faces), ns.numpy_to_vtkIdTypeArray(f3, deep=True))
        pd.SetPolys(cells)
        mp = vtk.vtkPolyDataMapper()
        mp.SetInputData(pd)
        ac = vtk.vtkActor()
        ac.SetMapper(mp)
        if k in fins:
            ac.GetProperty().SetColor(0.95, 0.72, 0.12)  # 舵面金
        else:
            ac.GetProperty().SetColor(0.55, 0.60, 0.68)
            ac.GetProperty().SetOpacity(0.45)
        ac.GetProperty().SetAmbient(0.22)
        ac.GetProperty().SetDiffuse(0.85)
        actors.append(ac)

    # 铰链轴线: 每轴 ±L
    L = diag * 0.28
    for name, h in H.items():
        p = np.array(h['point'])
        a = np.array(h['axis'])
        src = vtk.vtkLineSource()
        src.SetPoint1(*(p - a * L))
        src.SetPoint2(*(p + a * L))
        src.SetResolution(8)
        mp = vtk.vtkPolyDataMapper()
        mp.SetInputConnection(src.GetOutputPort())
        ac = vtk.vtkActor()
        ac.SetMapper(mp)
        ac.GetProperty().SetColor(1.0, 0.15, 0.1)
        ac.GetProperty().SetLineWidth(5)
        actors.append(ac)
        # 轴点球
        sph = vtk.vtkSphereSource()
        sph.SetCenter(*p)
        sph.SetRadius(diag * 0.008)
        mp2 = vtk.vtkPolyDataMapper()
        mp2.SetInputConnection(sph.GetOutputPort())
        ac2 = vtk.vtkActor()
        ac2.SetMapper(mp2)
        ac2.GetProperty().SetColor(0.1, 0.1, 0.9)
        actors.append(ac2)

    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for ac in actors:
        ren.AddActor(ac)
    cam = ren.GetActiveCamera()
    if ai == 2:
        dv = (0.72, -0.95, 0.55); up = (0, 0, 1)
    else:
        dv = (0.55, -0.9, 0.7); up = (0, 1, 0)
    cam.SetPosition(ctr[0] + dv[0] * diag, ctr[1] + dv[1] * diag, ctr[2] + dv[2] * diag)
    cam.SetFocalPoint(*ctr)
    cam.SetViewUp(*up)
    ren.ResetCamera()
    cam.Zoom(0.9)
    ren.ResetCameraClippingRange()
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(1400, 1500)
    rw.AddRenderer(ren)
    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(out_png)
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    rw.Finalize()
    print('saved', out_png)

render(r'D:\WindTunnelSuite\wt_jobs\tmp\render\sj_v2.npz', 'Z',
       r'D:\WindTunnelSuite\wt_jobs\tmp\hinge_sj_v2.json',
       r'D:\WindTunnelSuite\wt_jobs\tmp\render\HINGE_sj.png', 'sanjiao hinge axes')
render(r'D:\WindTunnelSuite\wt_jobs\tmp\render\alu_v2.npz', 'Y',
       r'D:\WindTunnelSuite\wt_jobs\tmp\hinge_alu_v2.json',
       r'D:\WindTunnelSuite\wt_jobs\tmp\render\HINGE_alu.png', 'alu keel hinge axes')
