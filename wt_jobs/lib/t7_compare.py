# -*- coding: utf-8 -*-
"""t7_compare.py — t7 (修复几何 LBM, nx440) 与 RANS 同点对比 (2026-12-05). 冒烟测试口径, 非 LBM 去留判决.
口径 (与 guidance_sim/aero/extract_damp.py 同源): lu_per_m = NX/0.2386, qbar_lu = 0.5*rho_lu*V_lbm^2, S_lu = S_REF*lu_per_m^2, L_lu = L_REF*lu_per_m
力矩: CSV 为 T_rep = T_true - c x F (kernel object_torque 混用坐标系, N1 工位核验), T_true = T_rep + c x F, c = (Nx/2, Ny/2, Nz/2)
域 (setup.cpp L78-80): Nx, Ny = Nz = round(Nx*120/220); 镖体 B 系原点(体积质心) 置于网格几何中心; 全六面 TYPE_E
"""
import csv, io, os, sys

ROOT = r'D:\WindTunnelSuite'
SUM = os.path.join(ROOT, 'wt_jobs', 'tmp', 't7_minival_summary.csv')
MASTER = os.path.join(ROOT, 'wt_jobs', 'collect', 'master_1205.csv')
NX, V_LBM, RHO_LU, DART_LEN = 440.0, 0.05, 1.0, 0.2386
S_REF, L_REF = 0.010306121, 0.1146           # aero_table.csv 头 (包围盒横径外接圆面积 / 横径)
NY = round(NX * 120.0 / 220.0)
LU_PER_M = NX / DART_LEN
QBAR = 0.5 * RHO_LU * V_LBM ** 2
S_LU, L_LU = S_REF * LU_PER_M ** 2, L_REF * LU_PER_M
C = (NX / 2.0, NY / 2.0, NY / 2.0)
A_DOM = NY * float(NY)
FLUX_DOM = RHO_LU * V_LBM ** 2 * A_DOM       # 全域截面动量通量 (lu/step)

def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

lbm = {}
for r in csv.DictReader(io.open(SUM, encoding='utf-8')):
    lbm[float(r['alpha'])] = dict(fx=float(r['fx']), fy=float(r['fy']), fz=float(r['fz']),
                                  tx=float(r['tx']), ty=float(r['ty']), tz=float(r['tz']), steps=int(r['steps']))
rans = {}
for ln in io.open(MASTER, encoding='utf-8'):
    f = ln.strip().split(',')
    if len(f) != 12:
        continue
    try:
        V, a, b = float(f[0]), float(f[1]), float(f[2])
    except ValueError:
        continue
    if abs(V - 20) < 1e-6 and abs(b) < 1e-6 and a in (0.0, 5.0, 10.0, 15.0) and all(float(x) == 0 for x in f[3:6]):
        rans[a] = [float(x) for x in f[6:12]]

print('lu_per_m=%.2f  S_lu=%.0f lu^2  L_lu=%.1f lu  qbar=%.6f  qS=%.2f  qSL=%.0f' % (LU_PER_M, S_LU, L_LU, QBAR, QBAR * S_LU, QBAR * S_LU * L_LU))
print('domain %dx%dx%d  A_dom=%d lu^2 (%.1f x %.1f mm)  rho*V^2*A_dom=%.1f lu' % (
    NX, NY, NY, A_DOM, NY / LU_PER_M * 1e3, NY / LU_PER_M * 1e3, FLUX_DOM))
print('dart: len %.1f lu (%.0f%% of Nx)  span %.1f lu (%.0f%% of Ny)  |  S_REF/A_dom=%.3f' % (
    DART_LEN * LU_PER_M, 100.0, L_REF * LU_PER_M, 100.0 * L_REF * LU_PER_M / NY, S_LU / A_DOM))
print()
print('a    | RANS: CL     CD      Cm     | LBM: CL      CD      Cm     | F/(rho V^2 A_dom)  -fz/-fx  tan(a)  Cm_ref(x)')
for a in sorted(lbm):
    d = lbm[a]
    F = (d['fx'], d['fy'], d['fz'])
    T = [t + c for t, c in zip((d['tx'], d['ty'], d['tz']), cross(C, F))]
    CL, CD, Cm = -d['fz'] / (QBAR * S_LU), -d['fx'] / (QBAR * S_LU), T[1] / (QBAR * S_LU * L_LU)
    import math
    tanA = math.tan(math.radians(a))
    xcp = -T[1] / d['fz'] if abs(d['fz']) > 1e-9 else float('nan')   # 力作用点相对域中心的 x (lu): M_y = -x*Fz (Fy 小)
    r = rans.get(a)
    rs = '%7.3f %7.4f %7.4f' % (r[0], r[1], r[1 + 1]) if r else '   (无 RANS 行)      '
    print('%4.0f | %s | %7.3f %7.2f %7.3f | %8.2f        %7.3f  %6.3f  %7.1f' % (
        a, rs, CL, CD, Cm, -d['fx'] / FLUX_DOM, (-d['fz'] / -d['fx']) if a else 0.0, tanA, xcp))
if 0.0 in rans and 5.0 in rans:
    print()
    print('RANS  dCL/da(0-5) = %.2f /rad   dCm/da(0-5) = %+.2f /rad' % (
        (rans[5.0][0] - rans[0.0][0]) / math.radians(5), (rans[5.0][2] - rans[0.0][2]) / math.radians(5)))
if 0.0 in lbm and 5.0 in lbm:
    def cl(a):
        return -lbm[a]['fz'] / (QBAR * S_LU)
    def cm(a):
        d = lbm[a]; F = (d['fx'], d['fy'], d['fz'])
        return (d['ty'] + cross(C, F)[1]) / (QBAR * S_LU * L_LU)
    print('LBM   dCL/da(0-5) = %.2f /rad   dCm/da(0-5) = %+.2f /rad' % (
        (cl(5.0) - cl(0.0)) / math.radians(5), (cm(5.0) - cm(0.0)) / math.radians(5)))
