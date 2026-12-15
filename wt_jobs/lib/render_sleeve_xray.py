# -*- coding: utf-8 -*-
"""render_sleeve_xray.py — body_01/02 单件透视渲染: 失配带全貌 (evt_168 目检)
只渲染 body_01 (钢蓝+红带) 与 body_02 (半透明), 其余件全部剥掉 → 红带无遮挡。
视图: ISO / SIDE(-y) / TOP / 上下半剖切 (clip y>0 与 y<0)"""
import struct, os
import numpy as np
import vtk
from vtk.util import numpy_support as ns

BASE = r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v1\cfd_geom_multi_parallel'
OUT = r'D:\WindTunnelSuite\wt_jobs\tmp\render'

def load(nm):
    d = open(os.path.join(BASE, nm + '.stl'), 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    arr = np.frombuffer(d[84:84 + n * 50], dtype=np.uint8).reshape(n, 50)
    return arr[:, 12:48].copy().view('<f4').reshape(n, 3, 3).astype(np.float64)

def make_actor(tris, color, opacity=1.0, band=None):
    n = len(tris)
    v = tris.reshape(-1, 3)
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(v.copy(), deep=True))
    pd.SetPoints(pts)
    cells = vtk.vtkCellArray()
    f3 = np.hstack([np.full((n, 1), 3, dtype=np.int64), np.arange(n * 3).reshape(n, 3).astype(np.int64)]).ravel()
    cells.SetCells(n, ns.numpy_to_vtkIdTypeArray(f3, deep=True))
    pd.SetPolys(cells)
    # 带内面片拆双色: 用 scalar
    mp = vtk.vtkPolyDataMapper()
    mp.SetInputData(pd)
    if band is not None:
        scal = band.astype(np.uint8)
        pd.GetCellData().SetScalars(ns.numpy_to_vtk(scal, deep=True))
        mp.SetScalarModeToUseCellData()
        mp.SetColorModeToMapScalars()
        lut = vtk.vtkLookupTable()
        lut.SetNumberOfColors(2)
        lut.Build()
        lut.SetTableValue(0, *color, 1.0)   # 0 = 非带 → 钢蓝
        lut.SetTableValue(1, 0.90, 0.16, 0.16, 1.0)  # 1 = 带 → 红
        mp.SetLookupTable(lut)
        mp.SetScalarRange(0, 1)
    else:
        mp.SetInputData(pd)
    ac = vtk.vtkActor()
    ac.SetMapper(mp)
    ac.GetProperty().SetSpecular(0.3); ac.GetProperty().SetSpecularPower(22)
    ac.GetProperty().SetAmbient(0.25); ac.GetProperty().SetDiffuse(0.85)
    if opacity < 1.0:
        ac.GetProperty().SetOpacity(opacity)
    return ac

t01 = load('body_01'); t02 = load('body_02')
n = len(t01)
v01 = t01.reshape(-1, 3)
ymm = v01[:, 1] * 1000; xmm = v01[:, 0] * 1000
band = ((ymm > -14.6) & (ymm < -11.8) & (xmm > 45) & (xmm < 132)).reshape(n, 3).all(axis=1)
print('band tris:', band.sum(), '/', n)

A01 = make_actor(t01, (0.45, 0.55, 0.68), band=band)
A02 = make_actor(t02, (0.75, 0.80, 0.86), opacity=0.35)

allv = np.vstack([t01.reshape(-1, 3), t02.reshape(-1, 3)])
mn, mx = allv.min(0), allv.max(0)
ctr = (mn + mx) / 2; diag = float(np.linalg.norm(mx - mn))

def shoot(label, camfn, actors, size=(1500, 1100)):
    ren = vtk.vtkRenderer(); ren.SetBackground(1, 1, 1)
    for ac in actors: ren.AddActor(ac)
    cam = ren.GetActiveCamera(); camfn(cam, ren)
    ren.ResetCameraClippingRange()
    rw = vtk.vtkRenderWindow(); rw.SetOffScreenRendering(1); rw.SetSize(*size)
    rw.AddRenderer(ren); rw.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(rw); w2i.Update()
    wr = vtk.vtkPNGWriter()
    out = os.path.join(OUT, 'XRAY_%s.png' % label)
    wr.SetFileName(out); wr.SetInputConnection(w2i.GetOutputPort()); wr.Write()
    print('saved', out); rw.Finalize()

# ISO (鼻朝右: +x 向右, 从 -y 侧上方看)
def iso(cam, ren):
    cam.SetPosition(ctr[0] + 0.5 * diag, ctr[1] - 1.2 * diag, ctr[2] + 0.55 * diag)
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, 0, 1); cam.SetViewAngle(24)
    ren.ResetCamera(); cam.Zoom(0.95)
shoot('ISO', iso, [A02, A01])

# SIDE 从 -y 正对 (红带全可见)
def side_neg(cam, ren):
    cam.SetPosition(ctr[0], ctr[1] - 2.5 * diag, ctr[2])
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, 0, 1)
    cam.SetParallelProjection(True); cam.SetParallelScale(diag * 0.60)
    ren.ResetCamera(); cam.Zoom(0.95)
shoot('SIDE_yNEG', side_neg, [A02, A01])

# TOP 沿 z 上看 (x 右 y 下 → 红带在下方)
def top(cam, ren):
    cam.SetPosition(ctr[0], ctr[1], ctr[2] + 2.6 * diag)
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, -1, 0)
    cam.SetParallelProjection(True); cam.SetParallelScale(diag * 0.62)
    ren.ResetCamera(); cam.Zoom(0.95)
shoot('TOP', top, [A02, A01])

# 剖切: clip y<0 半边 (保留 -y 侧 → 红带内侧可见) 与 y>0 半边 (镜像对照)
def clip_half(keep_neg):
    vf = vtk.vtkQuadric()
    vf.SetPlaneEq(0, 1 if not keep_neg else 0, 0, -ctr[1] if not keep_neg else 0, 0)
    # 用 vtkClipPolyData 对 body_01
    return vf

def half_neg(cam, ren):
    clip = vtk.vtkClipPolyData()
    clip.SetClipFunction(_mk_plane(0, -1, 0, ctr[1] + 0.002))
    clip.SetInputData(_pd01); clip.Update()
    mp = vtk.vtkPolyDataMapper(); mp.SetInputConnection(clip.GetOutputPort())
    ac = vtk.vtkActor(); ac.SetMapper(mp)
    ac.GetProperty().SetColor(0.45, 0.55, 0.68)
    ren.AddActor(ac)

def _mk_plane(nx, ny, nz, d):
    pl = vtk.vtkPlane()
    pl.SetNormal(nx, ny, nz); pl.SetConstant(d)
    return pl

# 重建 body_01 polydata 供剖切
def build_pd(tris):
    n = len(tris)
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(tris.reshape(-1, 3).copy(), deep=True))
    pd.SetPoints(pts)
    cells = vtk.vtkCellArray()
    f3 = np.hstack([np.full((n, 1), 3, dtype=np.int64), np.arange(n * 3).reshape(n, 3).astype(np.int64)]).ravel()
    cells.SetCells(n, ns.numpy_to_vtkIdTypeArray(f3, deep=True))
    pd.SetPolys(cells)
    return pd

_pd01 = build_pd(t01)
_pd02 = build_pd(t02)

def half(label, normal_y, color_actor_build):
    ren = vtk.vtkRenderer(); ren.SetBackground(1, 1, 1)
    # body_02 半透明全量
    ren.AddActor(A02)
    clip = vtk.vtkClipPolyData()
    pl = vtk.vtkPlane()
    pl.SetNormal(0, normal_y, 0)
    pl.SetOrigin(ctr[0], ctr[1] - 0.001 * normal_y, ctr[2])  # 过弹轴的 y 截面, 保 normal 指向侧
    clip.SetClipFunction(pl); clip.SetInputData(_pd01); clip.Update()
    mp = vtk.vtkPolyDataMapper(); mp.SetInputConnection(clip.GetOutputPort())
    ac = vtk.vtkActor(); ac.SetMapper(mp); ac.GetProperty().SetColor(0.45, 0.55, 0.68)
    ac.GetProperty().SetSpecular(0.3); ac.GetProperty().SetAmbient(0.25)
    ren.AddActor(ac)
    cam = ren.GetActiveCamera()
    cam.SetPosition(ctr[0] + 0.3 * diag, ctr[1] - 1.6 * diag, ctr[2] + 0.4 * diag)
    cam.SetFocalPoint(*ctr); cam.SetViewUp(0, 0, 1); cam.SetViewAngle(24)
    ren.ResetCamera(); cam.Zoom(0.95)
    ren.ResetCameraClippingRange()
    rw = vtk.vtkRenderWindow(); rw.SetOffScreenRendering(1); rw.SetSize(1500, 1100)
    rw.AddRenderer(ren); rw.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(rw); w2i.Update()
    wr = vtk.vtkPNGWriter()
    out = os.path.join(OUT, 'XRAY_%s.png' % label)
    wr.SetFileName(out); wr.SetInputConnection(w2i.GetOutputPort()); wr.Write()
    print('saved', out); rw.Finalize()

half('CLIP_yNEG_保下半', -1, None)   # 保留 y < ctr → 含红带侧
half('CLIP_yPOS_保上半', 1, None)    # 保留 y > ctr → 对照无特征
print('xray done')
