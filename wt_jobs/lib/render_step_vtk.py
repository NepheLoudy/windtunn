# -*- coding: utf-8 -*-
"""render_v2_vtk.py — 双镖 v2 数据 VTK 渲染 (2026-12-15)
真 z-buffer 遮挡 + 语义配色 + CAD 同款视图 (ISO/SIDE/FRONT/TOP)。
视图约定: 弹轴竖直朝上 (鼻朝上), ISO 斜视 — 与 CAD 默认姿态一致。"""
import numpy as np
import vtk
from vtk.util import numpy_support as ns

PAL_BODY = (0.42, 0.50, 0.62)
PAL_WING = (0.62, 0.68, 0.75)
PAL_HEAD = (0.92, 0.58, 0.16)
PAL_SERVO = (0.28, 0.58, 0.34)
PAL_HORN = (0.58, 0.38, 0.68)
PAL_GREY = (0.55, 0.57, 0.60)

def render(npz, axis, out_prefix, name):
    D = np.load(npz)
    V, F, I = D['verts'], D['faces'], D['inst']
    mn, mx = V.min(0), V.max(0)
    ctr = (mn + mx) / 2
    diag = float(np.linalg.norm(mx - mn))
    ai = {'X': 0, 'Y': 1, 'Z': 2}[axis]
    # 语义配色: 按世界 bbox
    colors = {}
    face_masks = {}
    for k in range(int(I.max()) + 1):
        fm = I == k
        face_masks[k] = fm
        if not fm.any():
            colors[k] = PAL_GREY
            continue
        P = V[np.unique(F[fm])]
        b0, b1 = P.min(0), P.max(0)
        sz = b1 - b0
        thin = sz.min() / max(sz.max(), 1e-9)
        span = sz[ai]
        rmax = max((np.linalg.norm(P[:, [j for j in range(3) if j != ai]] - ctr[[j for j in range(3) if j != ai]], axis=1).max()), 1e-9)
        along = (b0[ai] + b1[ai]) / 2 - mn[ai]
        frac = along / max(mx[ai] - mn[ai], 1e-9)
        if k == int(np.bincount(I).argmax()) or (span > 0.55 * (mx[ai] - mn[ai])):
            colors[k] = PAL_BODY                      # 弹身/主结构件
        elif thin < 0.10 and rmax > 30:
            colors[k] = PAL_WING                      # 薄大翼板
        elif frac < 0.42 and rmax > 8:
            colors[k] = PAL_HEAD                      # 头段功能件
        elif rmax < 15:
            colors[k] = PAL_SERVO if thin > 0.4 else PAL_HORN
        elif thin < 0.18:
            colors[k] = PAL_WING
        else:
            colors[k] = PAL_GREY

    # 每个 solid 一个 actor
    actors = []
    for k in range(int(I.max()) + 1):
        faces = F[face_masks[k]]
        if len(faces) == 0:
            continue
        if len(faces) == 0:
            continue
        pd = vtk.vtkPolyData()
        pts = vtk.vtkPoints()
        pts.SetData(ns.numpy_to_vtk(V.copy(), deep=True))
        pd.SetPoints(pts)
        cells = vtk.vtkCellArray()
        f3 = np.hstack([np.full((len(faces), 1), 3, dtype=np.int64), faces.astype(np.int64)]).ravel()
        cells.SetCells(len(faces), ns.numpy_to_vtkIdTypeArray(f3, deep=True))
        pd.SetPolys(cells)
        mp = vtk.vtkPolyDataMapper()
        mp.SetInputData(pd)
        ac = vtk.vtkActor()
        ac.SetMapper(mp)
        c = colors[k]
        ac.GetProperty().SetColor(*c)
        ac.GetProperty().SetSpecular(0.25)
        ac.GetProperty().SetSpecularPower(18)
        ac.GetProperty().SetAmbient(0.24)
        ac.GetProperty().SetDiffuse(0.86)
        actors.append(ac)

    views = [('ISO', (0.75, -1.0, 0.45), axis), ('SIDE', None, axis), ('TOP', None, axis)]
    for label, dirv, upa in views:
        ren = vtk.vtkRenderer()
        ren.SetBackground(1, 1, 1)
        for ac in actors:
            ren.AddActor(ac)
        cam = ren.GetActiveCamera()
        focal = tuple(float(x) for x in ctr)
        if label == 'ISO':
            pos = (focal[0] + dirv[0] * diag, focal[1] + dirv[1] * diag, focal[2] + dirv[2] * diag)
            up = [0, 0, 0]; up[ai] = 1
            cam.SetPosition(*pos); cam.SetFocalPoint(*focal); cam.SetViewUp(*up)
            cam.SetViewAngle(24)
        elif label == 'SIDE':
            others = [j for j in range(3) if j != ai]
            cam.SetPosition(focal[0] + (diag if others[0] == 0 else 0) * 2.2 + (diag if others[1] == 0 else 0) * 2.2,
                            focal[1] + (diag if others[0] == 1 else 0) * 2.2 + (diag if others[1] == 1 else 0) * 2.2,
                            focal[2] + (diag if others[0] == 2 else 0) * 2.2 + (diag if others[1] == 2 else 0) * 2.2)
            cam.SetFocalPoint(*focal)
            up = [0, 0, 0]; up[ai] = 1
            cam.SetViewUp(*up)
            cam.SetParallelProjection(True)
            cam.SetParallelScale(diag * 0.58)
        else:  # TOP: 沿弹轴看
            pos = [focal[0], focal[1], focal[2]]; pos[ai] += diag * 2.2
            cam.SetPosition(*pos); cam.SetFocalPoint(*focal)
            others = [j for j in range(3) if j != ai]
            up = [0, 0, 0]; up[others[0]] = 1
            cam.SetViewUp(*up)
            cam.SetParallelProjection(True)
            cam.SetParallelScale(diag * 0.58)
        ren.ResetCamera()
        cam.Zoom(0.92)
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
        out = '%s_%s.png' % (out_prefix, label)
        wr.SetFileName(out)
        wr.SetInputConnection(w2i.GetOutputPort())
        wr.Write()
        print('saved', out)
        rw.Finalize()

render(r'D:\WindTunnelSuite\wt_jobs\tmp\render\sj_v2.npz', 'Z',
       r'D:\WindTunnelSuite\wt_jobs\tmp\render\V2sj', '三角翼制导镖')
render(r'D:\WindTunnelSuite\wt_jobs\tmp\render\alu_v2.npz', 'Y',
       r'D:\WindTunnelSuite\wt_jobs\tmp\render\V2alu', '起源铝龙骨super')
