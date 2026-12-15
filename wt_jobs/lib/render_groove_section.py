# -*- coding: utf-8 -*-
"""render_groove_section.py — 凹槽目检图 (evt_168): 横截面剖视 + 3D 半剖
凹槽 = body_02 外壳 −y 侧 θ[−120°,−70°] 扇区 r≈20.7mm 的下沉段 (对面 +y 侧 r≈23.4mm)
view1: x=60mm 横截面 (切面朝 -x 看, 鼻朝右) — 凹槽 5 点钟方向 (下右)
view2: 3D 半剖 — 弹身沿 y=0 面剖开保 -y 侧, 凹槽+导轨槽全貌
"""
import struct, os
import numpy as np
import vtk
from vtk.util import numpy_support as ns

BASE = r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v1\cfd_geom_multi_parallel'
OUT = r'C:\Users\nebula\.zcode\v2\visualizations\c5747797432d92939d8fa4c4a94897498730d8c0d2edd0d6f7ee59e20814b176'
os.makedirs(OUT, exist_ok=True)

def load(nm):
    d = open(os.path.join(BASE, nm + '.stl'), 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    arr = np.frombuffer(d[84:84 + n * 50], dtype=np.uint8).reshape(n, 50)
    return arr[:, 12:48].copy().view('<f4').reshape(n, 3, 3).astype(np.float64)

def actor(tris, color, opacity=1.0, scalar=None):
    n = len(tris)
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(tris.reshape(-1, 3).copy(), deep=True))
    pd.SetPoints(pts)
    cells = vtk.vtkCellArray()
    f3 = np.hstack([np.full((n, 1), 3, dtype=np.int64), np.arange(n * 3).reshape(n, 3).astype(np.int64)]).ravel()
    cells.SetCells(n, ns.numpy_to_vtkIdTypeArray(f3, deep=True))
    pd.SetPolys(cells)
    mp = vtk.vtkPolyDataMapper()
    mp.SetInputData(pd)
    if scalar is not None:
        pd.GetCellData().SetScalars(ns.numpy_to_vtk(scalar.astype(np.uint8), deep=True))
        lut = vtk.vtkLookupTable(); lut.SetNumberOfColors(2); lut.Build()
        lut.SetTableValue(0, *color, 1.0)
        lut.SetTableValue(1, 0.92, 0.15, 0.15, 1.0)
        mp.SetLookupTable(lut); mp.SetScalarRange(0, 1)
    ac = vtk.vtkActor(); ac.SetMapper(mp)
    ac.GetProperty().SetSpecular(0.3); ac.GetProperty().SetSpecularPower(22)
    ac.GetProperty().SetAmbient(0.25); ac.GetProperty().SetDiffuse(0.85)
    if opacity < 1.0: ac.GetProperty().SetOpacity(opacity)
    return ac

def shoot(label, actors, camfn, size=(1300, 1300)):
    ren = vtk.vtkRenderer(); ren.SetBackground(1, 1, 1)
    for ac in actors: ren.AddActor(ac)
    cam = ren.GetActiveCamera(); camfn(cam, ren)
    ren.ResetCameraClippingRange()
    rw = vtk.vtkRenderWindow(); rw.SetOffScreenRendering(1); rw.SetSize(*size)
    rw.AddRenderer(ren); rw.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(rw); w2i.Update()
    wr = vtk.vtkPNGWriter()
    out = os.path.join(OUT, 'GROOVE_%s.png' % label)
    wr.SetFileName(out); wr.SetInputConnection(w2i.GetOutputPort()); wr.Write()
    print('saved', out); rw.Finalize()

# ============ view1: 横截面 ============
# body_01 (红高亮带) + body_02 (钢蓝), 都裁到 x∈[56,64] 这薄片
t01 = load('body_01'); t02 = load('body_02')
def slab(t, x0=0.056, x1=0.064):
    c = t.mean(axis=1)
    m = (c[:, 0] > x0) & (c[:, 0] < x1)
    return t[m]
s01 = slab(t01); s02 = slab(t02)
n = len(s01)
c1 = s01.mean(axis=1)
ymm = c1[:, 1] * 1000; xmm = c1[:, 0] * 1000
band = ((ymm > -14.6) & (ymm < -11.8) & (xmm > 45) & (xmm < 132))
sc = band.astype(np.uint8) if n else None
A01 = actor(s01, (0.45, 0.55, 0.68), scalar=sc)   # 带=红, 其余=蓝
A02 = actor(s02, (0.75, 0.80, 0.86), opacity=0.55)

def sec_cam(cam, ren):
    # 沿弹轴方向看截面: 相机在 -x 侧朝 +x 看 (鼻朝右出画面), 截面正对镜头
    cam.SetPosition(0.060 - 0.25, 0.0, 0.0)
    cam.SetFocalPoint(0.060, 0.0, 0.0)
    cam.SetViewUp(0, -1, 0)              # 画面上方 = -y (凹槽朝上可见)
    cam.SetParallelProjection(True); cam.SetParallelScale(0.035)
    ren.ResetCameraClippingRange()
shoot('SECTION_x60', [A02, A01], sec_cam, size=(1200, 1200))

# ============ view2: 3D 半剖 ============
# 弹身段 body_01/02 全量, 沿 y=0 剖开保 -y 侧 (clip: keep y<0), 鼻朝右
pd02v = vtk.vtkPolyData()
pts = vtk.vtkPoints(); pts.SetData(ns.numpy_to_vtk(t02.reshape(-1, 3).copy(), deep=True))
pd02v.SetPoints(pts)
n2 = len(t02)
cells = vtk.vtkCellArray()
f3 = np.hstack([np.full((n2, 1), 3, dtype=np.int64), np.arange(n2 * 3).reshape(n2, 3).astype(np.int64)]).ravel()
cells.SetCells(n2, ns.numpy_to_vtkIdTypeArray(f3, deep=True))
pd02v.SetPolys(cells)
clip = vtk.vtkClipPolyData()
pl = vtk.vtkPlane(); pl.SetNormal(0, 1, 0); pl.SetOrigin(0, 0.0005, 0)  # 保 y<0.5mm
clip.SetClipFunction(pl); clip.SetInputData(pd02v); clip.Update()
mp2 = vtk.vtkPolyDataMapper(); mp2.SetInputConnection(clip.GetOutputPort())
A02h = vtk.vtkActor(); A02h.SetMapper(mp2)
A02h.GetProperty().SetColor(0.72, 0.77, 0.83)
A02h.GetProperty().SetSpecular(0.3); A02h.GetProperty().SetAmbient(0.25)

# body_01 带标量
n = len(t01)
c1 = t01.mean(axis=1)
ymm = c1[:, 1] * 1000; xmm = c1[:, 0] * 1000
band_full = ((ymm > -14.6) & (ymm < -11.8) & (xmm > 45) & (xmm < 132))
A01f = actor(t01, (0.45, 0.55, 0.68), scalar=band_full.astype(np.uint8))
A01f.GetProperty().SetOpacity(1.0)

def half_cam(cam, ren):
    cam.SetPosition(0.05, -0.28, 0.20)
    cam.SetFocalPoint(0.030, 0, 0)
    cam.SetViewUp(0, 0, 1); cam.SetViewAngle(26)
    ren.ResetCamera(); cam.Zoom(0.95)
    ren.ResetCameraClippingRange()
shoot('HALFCUT_yNEG', [A02h, A01f], half_cam)

# ============ view3: 凹槽扇区特写 (贴身看槽底) ============
def groove_cam(cam, ren):
    cam.SetPosition(0.060, -0.045, -0.028)
    cam.SetFocalPoint(0.060, -0.014, 0.0)
    cam.SetViewUp(0, 0, 1); cam.SetViewAngle(30)
    ren.ResetCameraClippingRange()
shoot('GROOVE_CLOSEUP', [A02, actor(s01, (0.45,0.55,0.68), scalar=band.astype(np.uint8) if len(s01) else None)], groove_cam)
print('done')
