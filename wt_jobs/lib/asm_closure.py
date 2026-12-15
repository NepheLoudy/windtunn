# -*- coding: utf-8 -*-
"""asm_closure.py — 整装配镜像闭包检验 (y 镜=β 对称 / z 镜=α 对称): 全件顶点并集施镜像后最近点距离分布"""
import struct, statistics, os

BASES = [
    ('multi(10-30)', r'D:\WindTunnelSuite\openfoam\airframe-sweep\cfd_geom_multi'),
    ('multi_parallel(11-18, 产线)', r'D:\WindTunnelSuite\openfoam\airframe-sweep\cad\v1\cfd_geom_multi_parallel'),
]

def verts(p):
    d = open(p, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    out = []
    for i in range(n):
        v = struct.unpack('<12fH', d[84 + i * 50:84 + i * 50 + 50])
        out.extend((v[3:6], v[6:9], v[9:12]))
    return out

def closure(P, mirror):
    cell = 0.0015
    def key(x, y, z): return (int(x / cell), int(y / cell), int(z / cell))
    grid = {}
    for x, y, z in P:
        grid.setdefault(key(x, y, z), []).append((x, y, z))
    ds = []
    for x, y, z in P[::7]:
        my, mz = mirror(y, z)
        kx, ky, kz = key(x, my, mz)
        cand = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    cand.extend(grid.get((kx + dx, ky + dy, kz + dz), []))
        if not cand:
            ds.append(cell * 3.0)
            continue
        ds.append(min((x - a) ** 2 + (my - b) ** 2 + (mz - c) ** 2 for a, b, c in cand) ** 0.5)
    return statistics.median(ds) * 1000, max(ds) * 1000, sum(1 for d in ds if d > 0.001)

for tag, base in BASES:
    names = sorted(f[:-4] for f in os.listdir(base) if f.endswith('.stl'))
    P = []
    for nm in names:
        P.extend(verts(os.path.join(base, nm + '.stl')))
    print('=== %s: %d 件, %d 顶点 ===' % (tag, len(names), len(P)))
    for mtag, mir in [('y→−y (β 对称面)', lambda y, z: (-y, z)),
                      ('z→−z (α 俯仰面)', lambda y, z: (y, -z)),
                      ('y↔z 互换', lambda y, z: (z, y))]:
        med, mx, nmiss = closure(P, mir)
        pct = 100.0 * nmiss / (len(P) // 7)
        print('  %-18s: median %6.2fmm  max %6.2fmm  无近邻点 %.2f%%' % (mtag, med, mx, pct))
    print()
