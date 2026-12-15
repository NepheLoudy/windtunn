# -*- coding: utf-8 -*-
"""fin_sym.py — fin 件变换关系判定: fin_1 施加 8 候选变换后与 fin_3 点云匹配 (网格哈希最近点, 抽样 1/13)"""
import struct, statistics, os

BASE = r'D:\WindTunnelSuite\openfoam\airframe-sweep\cfd_geom_multi'
os_path = os.path.join

def verts(p):
    d = open(p, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    out = []
    for i in range(n):
        v = struct.unpack('<12fH', d[84 + i * 50:84 + i * 50 + 50])
        out.extend((v[3:6], v[6:9], v[9:12]))
    return out

F = {k: verts(os_path(BASE, k + '.stl')) for k in ['fin_1', 'fin_2', 'fin_3', 'fin_4']}

def T(name):
    if name == 'I':    return lambda y, z: (y, z)
    if name == 'My':   return lambda y, z: (-y, z)
    if name == 'Mz':   return lambda y, z: (y, -z)
    if name == 'R180': return lambda y, z: (-y, -z)
    if name == 'D':    return lambda y, z: (z, y)
    if name == 'A':    return lambda y, z: (-z, -y)
    if name == 'R90':  return lambda y, z: (-z, y)
    if name == 'R270': return lambda y, z: (z, -y)

def mindist(P, Q, stride=13):
    cell = 0.002
    def key(x, y, z): return (int(x / cell), int(y / cell), int(z / cell))
    grid = {}
    for x, y, z in Q:
        grid.setdefault(key(x, y, z), []).append((x, y, z))
    ds = []
    for x, y, z in P[::stride]:
        kx, ky, kz = key(x, y, z)
        cand = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    cand.extend(grid.get((kx + dx, ky + dy, kz + dz), []))
        if not cand:
            ds.append(0.004)
            continue
        ds.append(min((x - a) ** 2 + (y - b) ** 2 + (z - c) ** 2 for a, b, c in cand) ** 0.5)
    return statistics.median(ds), max(ds), len(ds)

print('=== fin_1 施加候选变换后 vs fin_3 (抽样 1/13) ===')
for tname in ['I', 'My', 'Mz', 'R180', 'D', 'A', 'R90', 'R270']:
    t = T(tname)
    P = [(v[0],) + t(v[1], v[2]) for v in F['fin_1'][::13]]
    med, mx, n = mindist(P, F['fin_3'])
    tag = '  <<<< 命中' if med < 0.002 else ''
    print('%-5s: median %.4f mm  max %.4f mm%s' % (tname, med * 1000, mx * 1000, tag))

print()
print('=== 同法验 fin_1 -> fin_2 / fin_4 (对照组, 应 y 镜或 z 镜命中) ===')
for tname in ['My', 'Mz']:
    t = T(tname)
    for tgt in ['fin_2', 'fin_4']:
        P = [(v[0],) + t(v[1], v[2]) for v in F['fin_1'][::13]]
        med, mx, n = mindist(P, F[tgt])
        print('%-5s fin_1->%s: median %.4f mm  max %.4f mm' % (tname, tgt, med * 1000, mx * 1000))
