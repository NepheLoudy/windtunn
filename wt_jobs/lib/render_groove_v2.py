# -*- coding: utf-8 -*-
"""render_groove_v2.py — 凹槽目检 v2: 用 vtkClip 双平面截出 8mm 厚的环段实体 (带体积感)"""
import struct, os
import numpy as np
import vtk
from vtk.util import numpy_support as ns

BASE = r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v1\cfd_geom_multi_parallel'
OUT = r'C:\Users\nebula\.zcode\v2\visualizations\c5747797432d92939d8fa4c4a94897498730d8c0d2edd0d6f7ee59e20814b176'

def load_pd(nm):
    d = open(os.path.join(BASE, nm + '.stl'), 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    arr = np.frombuffer(d[84:84 + n * 50], dtype=np.uint8).reshape(n, 50)
    tris = arr[:, 12:48].copy().view('<f4').reshape(n, 3, 3).astype(np.float64)
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(tris.reshape(-1, 3).copy(), deep=True))
    pd.SetPoints(pts)
    cells = vtk.vtkCellArray()
    f3 = np.hstack([np.full((n, 1), 3, dtype=np.int64), np.arange(n * 3).reshape(n, 3).astype(np.int64)]).ravel()
    cells.SetCells(n, ns.numpy_to_vtkIdTypeArray(f3, deep=True))
    pd.SetPolys(cells)
    return pd, tris

pd01, t01 = load_pd('body_01')
pd02, t02 = load_pd('body_02')

# 标量: body_01 带内=1(红)
c1 = t01.mean(axis=1)
ymm = c1[:, 1] * 1000; xmm = c1[:, 0] * 1000
band = ((ymm > -14.6) & (ymm < -11.8) & (xmm > 45) & (xmm < 132)).astype(np.uint8)
pd01.GetCellData().SetScalars(ns.numpy_to_vtk(band, deep=True))

X0, X1 = 0.050, 0.072   # 22mm 厚环段
def clip_x(pd, x0, x1):
    c1 = vtk.vtkClipPolyData(); p1 = vtk.vtkPlane()
    p1.SetNormal(1, 0, 0); p1.SetOrigin(x0, 0, 0)      # 保 x>x0 (实测语义: 法向正侧保留)
    c1.SetClipFunction(p1); c1.SetInputData(pd); c1.Update()
    c2 = vtk.vtkClipPolyData(); p2 = vtk.vtkPlane()
    p2.SetNormal(-1, 0, 0); p2.SetOrigin(x1, 0, 0)     # 保 x<x1
    c2.SetClipFunction(p2); c2.SetInputData(c1.GetOutput()); c2.Update()
    return c2.GetOutput()

s01 = clip_x(pd01, X0, X1)
s02 = clip_x(pd02, X0, X1)

def mk_actor(pd_in, color, opacity=1.0, use_scalar=False):
    mp = vtk.vtkPolyDataMapper(); mp.SetInputData(pd_in)
    if use_scalar:
        lut = vtk.vtkLookupTable(); lut.SetNumberOfColors(2); lut.Build()
        lut.SetTableValue(0, *color, 1.0)
        lut.SetTableValue(1, 0.92, 0.15, 0.15, 1.0)
        mp.SetLookupTable(lut); mp.SetScalarRange(0, 1); mp.SetColorModeToMapScalars()
        mp.SetScalarModeToUseCellData()
    ac = vtk.vtkActor(); ac.SetMapper(mp)
    pr = ac.GetProperty()
    pr.SetSpecular(0.35); pr.SetSpecularPower(28); pr.SetAmbient(0.2); pr.SetDiffuse(0.9)
    if opacity < 1.0: pr.SetOpacity(opacity)
    return ac

A01 = mk_actor(s01, (0.40, 0.52, 0.66), use_scalar=True)
A02 = mk_actor(s02, (0.72, 0.78, 0.85), opacity=0.45)

def shoot(label, actors, camfn, size=(1300, 1300)):
    ren = vtk.vtkRenderer(); ren.SetBackground(1, 1, 1)
    for ac in actors: ren.AddActor(ac)
    cam = ren.GetActiveCamera(); camfn(cam, ren)
    ren.ResetCameraClippingRange()
    rw = vtk.vtkRenderWindow(); rw.SetOffScreenRendering(1); rw.SetSize(*size)
    rw.AddRenderer(ren); rw.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(rw); w2i.Update()
    wr = vtk.vtkPNGWriter()
    out = os.path.join(OUT, 'GROOVE2_%s.png' % label)
    wr.SetFileName(out); wr.SetInputConnection(w2i.GetOutputPort()); wr.Write()
    print('saved', out); rw.Finalize()

# 截面正视角 (从鼻端 +x 往尾看: 截面正对, 上=+z, 右=-y? → viewUp z, 相机在 +x)
def sec_cam(cam, ren):
    cam.SetPosition(0.072 + 0.25, 0.0, 0.0)
    cam.SetFocalPoint(0.061, 0.0, 0.0)
    cam.SetViewUp(0, 1, 0)   # 画面上方=+y → 凹槽(−y)在画面下方
    cam.SetParallelProjection(True); cam.SetParallelScale(0.032)
shoot('SECTION', [A02, A01], sec_cam)

# 同截面换个 up: 凹槽朝上
def sec_cam_up(cam, ren):
    cam.SetPosition(0.072 + 0.25, 0.0, 0.0)
    cam.SetFocalPoint(0.061, 0.0, 0.0)
    cam.SetViewUp(0, -1, 0)  # 画面上方=−y → 凹槽在上方
    cam.SetParallelProjection(True); cam.SetParallelScale(0.032)
shoot('SECTION_槽朝上', [A02, A01], sec_cam_up)

# 斜 45° 截面视角
def sec_iso(cam, ren):
    cam.SetPosition(0.072 + 0.14, -0.10, 0.10)
    cam.SetFocalPoint(0.061, 0.0, 0.0)
    cam.SetViewUp(0, 0, 1)
    cam.SetViewAngle(30)
shoot('SECTION_ISO', [A02, A01], sec_iso)
print('done')
