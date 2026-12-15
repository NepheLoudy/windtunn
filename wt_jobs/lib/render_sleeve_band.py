# -*- coding: utf-8 -*-
"""render_sleeve_band.py — 老镖体 body_01 −y 侧独有套筒带高亮渲染 (evt_168 CAD 目检辅助, 2026-12-15)

失配带定义 (asm_closure.py 实测): body_01 顶点 y∈[−14.5,−11.9]mm、x∈[46,131]mm 的面片;
其镜像位置 (+y 侧) 无对应物。渲染: 带内面片红高亮, body_01 其余钢蓝, 其他件浅灰。
视图: ISO 全装 / SIDE(−y 侧看) / SIDE(+y 侧看) / TOP(周向) / 失配带特写(轴向+径向剖面)。
"""
import struct, os
import numpy as np
import vtk
from vtk.util import numpy_support as ns

BASE = r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v1\cfd_geom_multi_parallel'
OUT = r'D:\WindTunnelSuite\wt_jobs\tmp\render'
os.makedirs(OUT, exist_ok=True)

# ---- 载入全部件 ----
names = sorted(f[:-4] for f in os.listdir(BASE) if f.endswith('.stl'))
allV, allF, allC = [], [], []   # colors: 0=普通 body, 1=body_01, 2=失配带
off = 0
for nm in names:
    d = open(os.path.join(BASE, nm + '.stl'), 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    arr = np.frombuffer(d[84:84 + n * 50], dtype=np.uint8).reshape(n, 50)
    tris = arr[:, 12:48].copy().view('<f4').reshape(n, 3, 3)
    v = tris.reshape(-1, 3).astype(np.float64)
    f = (np.arange(n * 3).reshape(n, 3) + off)
    col = 1 if nm == 'body_01' else 0
    if nm == 'body_01':
        # 面片级判定: 三顶点 y 均在失配带且 x 在带跨内 → 红
        ymm = v[:, 1] * 1000.0
        xmm = v[:, 0] * 1000.0
        band = (ymm > -14.6) & (ymm < -11.8) & (xmm > 45.0) & (xmm < 132.0)
        tri_band = band.reshape(n, 3).all(axis=1)
        colv = np.where(tri_band, 2, 1)
        allC.extend(colv.tolist())
    else:
        allC.extend([col] * n)
    allV.append(v); allF.append(f)
    off += n * 3

V = np.vstack(allV); F = np.vstack(allF); C = np.array(allC)
print('verts=%d tris=%d band_tris=%d' % (len(V), len(F), (C == 2).sum()))

PAL = {0: (0.82, 0.83, 0.85),      # 其他件浅灰
       1: (0.45, 0.55, 0.68),      # body_01 钢蓝
       2: (0.90, 0.16, 0.16)}      # 失配带红

# 飞行轴 = x (B 系, 鼻朝 −x? 实测 body_01 x∈[46,131] 中后段, 鼻锥 body_02/03 在 x 0~46)
mn, mx = V.min(0), V.max(0)
ctr = (mn + mx) / 2
diag = float(np.linalg.norm(mx - mn))
ai = 0  # x 轴 = 飞行轴

actors = []
for col in (0, 1, 2):
    fm = C == col
    if not fm.any():
        continue
    faces = F[fm]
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
    ac.GetProperty().SetColor(*PAL[col])
    ac.GetProperty().SetSpecular(0.3); ac.GetProperty().SetSpecularPower(22)
    ac.GetProperty().SetAmbient(0.22); ac.GetProperty().SetDiffuse(0.88)
    if col == 2:
        ac.GetProperty().SetLineWidth(2)
    actors.append(ac)

def shoot(label, camfn):
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for ac in actors:
        ren.AddActor(ac)
    cam = ren.GetActiveCamera()
    camfn(cam, ren)
    ren.ResetCameraClippingRange()
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1); rw.SetSize(1500, 1200)
    rw.AddRenderer(ren); rw.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(rw); w2i.Update()
    wr = vtk.vtkPNGWriter()
    out = os.path.join(OUT, 'SLEEVE_%s.png' % label)
    wr.SetFileName(out); wr.SetInputConnection(w2i.GetOutputPort()); wr.Write()
    print('saved', out)
    rw.Finalize()

# ISO 斜视 (鼻朝左, 从 −y 侧上方看)
def iso(cam, ren):
    cam.SetPosition(ctr[0] - 0.55 * diag, ctr[1] - 1.1 * diag, ctr[2] + 0.5 * diag)
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, 0, 1)
    cam.SetViewAngle(26); ren.ResetCamera(); cam.Zoom(0.95)
shoot('ISO', iso)

# SIDE 从 −y 侧看 (失配带正面) 与 +y 侧看 (对照: 应无对应特征)
def side_neg(cam, ren):
    cam.SetPosition(ctr[0], ctr[1] - 2.2 * diag, ctr[2])
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, 0, 1)
    cam.SetParallelProjection(True); cam.SetParallelScale(diag * 0.55); ren.ResetCamera(); cam.Zoom(0.95)
def side_pos(cam, ren):
    cam.SetPosition(ctr[0], ctr[1] + 2.2 * diag, ctr[2])
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, 0, 1)
    cam.SetParallelProjection(True); cam.SetParallelScale(diag * 0.55); ren.ResetCamera(); cam.Zoom(0.95)
shoot('SIDE_yNEG_带面', side_neg)
shoot('SIDE_yPOS_对照', side_pos)

# TOP 沿 y 从上看 (周向分布)
def top(cam, ren):
    cam.SetPosition(ctr[0], ctr[1], ctr[2] + 2.4 * diag)
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, -1, 0)
    cam.SetParallelProjection(True); cam.SetParallelScale(diag * 0.62); ren.ResetCamera(); cam.Zoom(0.95)
shoot('TOP_周向', top)

# 失配带特写: 只聚焦 x∈[40,140] 带, 从 −y 侧斜上 45°
def zoom(cam, ren):
    c2 = np.array([(45 + 132) / 2 * 0.001, ctr[1], ctr[2]])
    d2 = 0.14
    cam.SetPosition(c2[0] - 0.4 * d2, c2[1] - 1.3 * d2, c2[2] + 0.8 * d2)
    cam.SetFocalPoint(*c2); cam.SetViewUp(0, 0, 1)
    cam.SetParallelProjection(True); cam.SetParallelScale(d2 * 0.62)
    ren.ResetCameraClippingRange()
shoot('ZOOM_带特写', zoom)

print('all views done ->', OUT)
