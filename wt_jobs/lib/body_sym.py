# -*- coding: utf-8 -*-
"""body_sym.py — body_01..26 逐件 y 自镜像检验 (两代几何对照): B 系原点=体积质心, y→−y 后最近点距离"""
import struct, statistics, os, sys

BASES = [
    ('multi(10-30, fin_3转置代)', r'D:\WindTunnelSuite\openfoam\airframe-sweep\cfd_geom_multi'),
    ('multi_parallel(11-18, 产线代)', r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v1\cfd_geom_multi_parallel'),
]

def verts(p):
    d = open(p, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    out = []
    for i in range(n):
        v = struct.unpack('<12fH', d[84 + i * 50:84 + i * 50 + 50])
        out.extend((v[3:6], v[6:9], v[9:12]))
    return out

def self_mirror_y(P):
    """P (顶点列表) 施加 y→−y 后与原点集的最近距离 (网格哈希, 抽样)"""
    cell = 0.002
    def key(x, y, z): return (int(x / cell), int(y / cell), int(z / cell))
    grid = {}
    for x, y, z in P:
        grid.setdefault(key(x, y, z), []).append((x, y, z))
    ds = []
    for x, y, z in P[::11]:
        kx, ky, kz = key(x, -y, z)
        cand = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    cand.extend(grid.get((kx + dx, ky + dy, kz + dz), []))
        if not cand:
            ds.append(cell * 2.0)
            continue
        ds.append(min((x - a) ** 2 + (-y - b) ** 2 + (z - c) ** 2 for a, b, c in cand) ** 0.5)
    return statistics.median(ds) * 1000, max(ds) * 1000

for tag, base in BASES:
    if not os.path.isdir(base):
        print(tag, '目录不存在'); continue
    names = sorted(f[:-4] for f in os.listdir(base) if f.startswith('body_') and f.endswith('.stl'))
    print('=== %s: %d 件 ===' % (tag, len(names)))
    bad = []
    for nm in names:
        P = verts(os.path.join(base, nm + '.stl'))
        med, mx = self_mirror_y(P)
        flag = ''
        if med > 0.5:
            flag = '  <<<< y 非自镜像'
            bad.append(nm)
        print('  %-8s ntri=%6d  y自镜像 med %6.2fmm  max %6.2fmm%s' % (nm, len(P) // 3, med, mx, flag))
    print('  结论: %s' % ('全部 y 自镜像 ✓' if not bad else '非自镜像件: ' + ', '.join(bad)))
    print()
