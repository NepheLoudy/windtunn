#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 0 survey: parse binary STLs in cfd_geom_multi, per-file stats + axis check."""
import struct, glob, os
import numpy as np

GEOM = r"D:\WindTunnelSuite\openfoam\airframe-sweep\cfd_geom_multi"

TRI_DT = np.dtype([('n', '<3f4'), ('v1', '<3f4'), ('v2', '<3f4'), ('v3', '<3f4'), ('attr', '<u2')])

def load_tris(path):
    d = open(path, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    expect = 84 + 50 * n
    if len(d) != expect:
        raise ValueError(f"{os.path.basename(path)}: size mismatch file={len(d)} expected={expect} ntri={n}")
    recs = np.frombuffer(d, dtype=TRI_DT, count=n, offset=84)
    v = np.empty((n, 3, 3), dtype=np.float64)
    for i, name in enumerate(('v1', 'v2', 'v3')):
        v[:, i, :] = recs[name]
    return v

files = sorted(glob.glob(os.path.join(GEOM, '*.stl')))
print(f"{'file':<14}{'ntri':>8}{'nvert':>8}   bbox min (m)                bbox max (m)               extent(m) Lx,Ly,Lz")
allv = []
for f in files:
    v = load_tris(f)
    u = np.unique(v.reshape(-1, 3), axis=0)
    allv.append(u)
    mn = u.min(0); mx = u.max(0)
    ext = mx - mn
    print(f"{os.path.basename(f):<14}{len(v):>8}{len(u):>8}   "
          f"[{mn[0]:+9.5f} {mn[1]:+9.5f} {mn[2]:+9.5f}] [{mx[0]:+9.5f} {mx[1]:+9.5f} {mx[2]:+9.5f}]  "
          f"{ext[0]:.4f},{ext[1]:.4f},{ext[2]:.4f}")

A = np.vstack(allv)
mn = A.min(0); mx = A.max(0)
print(f"\nASSEMBLY: {len(A)} unique verts, {len(files)} files")
print(f"assembly bbox min {mn}, max {mx}")
print(f"assembly extent (x,y,z) = {mx - mn}")
print(f"|x| max {np.abs(A[:,0]).max():.5f}  |y| max {np.abs(A[:,1]).max():.5f}  |z| max {np.abs(A[:,2]).max():.5f}")
print(f"mean |x| {np.abs(A[:,0]).mean():.5f}  mean |y| {np.abs(A[:,1]).mean():.5f}  mean |z| {np.abs(A[:,2]).mean():.5f}")
for ax, name in ((0, 'x'), (1, 'y'), (2, 'z')):
    q = np.percentile(np.abs(A[:, ax]), [50, 90, 99])
    print(f"|{name}| p50/p90/p99 = {q[0]:.5f}/{q[1]:.5f}/{q[2]:.5f}")
