#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mirror-symmetry audit for cfd_geom_multi dart CFD geometry (units: meters in STL, report mm).

Stage A  per-part y-mirror self test (point-cloud) + mirror vs other parts
Stage A2 per-part self-symmetry under 4 candidate transforms (point-cloud)
Stage B  assembly symmetry-plane candidate screening (point-to-point upper bound)
Stage C  assembly exact mirror closure: point-to-triangle (Ericson) with centroid-KDTree accel,
         per-part breakdown -- run for ALL candidates, no threshold skip
Stage D  fin pairwise mirror tests (point-cloud AND point-to-triangle), fin_3 adhesion diagnosis
Stage E  brute-force validation of accelerated point-triangle routine (128 random points)
No sampling anywhere: all unique vertices are used (sampling rate 100%).
"""
import struct, glob, os, json, sys, time
import numpy as np
from scipy.spatial import cKDTree

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

GEOM = r"D:\WindTunnelSuite\openfoam\airframe-sweep\cfd_geom_multi"
MM = 1000.0

TRI_DT = np.dtype([('n', '<3f4'), ('v1', '<3f4'), ('v2', '<3f4'), ('v3', '<3f4'), ('attr', '<u2')])

def load_tris(path):
    d = open(path, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    if len(d) != 84 + 50 * n:
        raise ValueError(f"{os.path.basename(path)}: size {len(d)} != 84+50*{n}")
    recs = np.frombuffer(d, dtype=TRI_DT, count=n, offset=84)
    v = np.empty((n, 3, 3), dtype=np.float64)
    for i, name in enumerate(('v1', 'v2', 'v3')):
        v[:, i, :] = recs[name]
    return v

def pt_tri_dist2(P, A, B, C):
    """Ericson 5.1.5 closest-point-on-triangle, vectorized. P,A,B,C: (m,3) -> (m,) squared distance."""
    AB = B - A; AC = C - A
    AP = P - A; BP = P - B; CP = P - C
    d1 = np.einsum('ij,ij->i', AB, AP); d2 = np.einsum('ij,ij->i', AC, AP)
    d3 = np.einsum('ij,ij->i', AB, BP); d4 = np.einsum('ij,ij->i', AC, BP)
    d5 = np.einsum('ij,ij->i', AB, CP); d6 = np.einsum('ij,ij->i', AC, CP)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    m = len(P)
    dist2 = np.empty(m)
    rA = (d1 <= 0) & (d2 <= 0)
    rB = (d3 >= 0) & (d4 <= d3)
    rC = (d6 >= 0) & (d5 <= d6)
    rAB = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    rBC = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    rCA = (va <= 0) & ((d4 - d3) >= 0) & ((d6 - d5) >= 0)
    rest = ~(rA | rB | rC | rAB | rBC | rCA)
    for mask, D in ((rA, AP), (rB, BP), (rC, CP)):
        if mask.any():
            dist2[mask] = (D[mask] ** 2).sum(1)
    if rAB.any():
        num = d1[rAB]; den = num - d3[rAB]
        t = num / np.where(den != 0, den, 1.0)
        Q = A[rAB] + t[:, None] * AB[rAB]
        dist2[rAB] = ((P[rAB] - Q) ** 2).sum(1)
    if rBC.any():
        num = d2[rBC]; den = num - d6[rBC]
        w = num / np.where(den != 0, den, 1.0)
        Q = A[rBC] + w[:, None] * AC[rBC]
        dist2[rBC] = ((P[rBC] - Q) ** 2).sum(1)
    if rCA.any():
        u = d4[rCA] - d3[rCA]; s = d6[rCA] - d5[rCA]
        w = u / np.where(u + s != 0, u + s, 1.0)
        Q = B[rCA] + w[:, None] * (C[rCA] - B[rCA])
        dist2[rCA] = ((P[rCA] - Q) ** 2).sum(1)
    if rest.any():
        Pr = P[rest]; Ar = A[rest]; Br = B[rest]; Cr = C[rest]
        dv = np.minimum(np.minimum(((Pr - Ar) ** 2).sum(1), ((Pr - Br) ** 2).sum(1)),
                        ((Pr - Cr) ** 2).sum(1))
        den = va[rest] + vb[rest] + vc[rest]
        ok = np.abs(den) > 1e-30
        if ok.any():
            vv = vb[rest][ok] / den[ok]; ww = vc[rest][ok] / den[ok]
            Q = Ar[ok] + vv[:, None] * AB[rest][ok] + ww[:, None] * AC[rest][ok]
            proj = ((Pr[ok] - Q) ** 2).sum(1)
            dv[ok] = np.minimum(dv[ok], proj)
        dist2[rest] = dv
    return dist2

class TriMesh:
    def __init__(self, tris):
        self.A = np.ascontiguousarray(tris[:, 0, :])
        self.B = np.ascontiguousarray(tris[:, 1, :])
        self.C = np.ascontiguousarray(tris[:, 2, :])
        self.cent = (self.A + self.B + self.C) / 3.0
        self.tree = cKDTree(self.cent)

    def nearest_dist(self, Q, k=48, batch=8192):
        out = np.empty(len(Q))
        for i in range(0, len(Q), batch):
            q = Q[i:i + batch]
            dc, ic = self.tree.query(q, k=k, workers=-1)
            if ic.ndim == 1:
                ic = ic[:, None]
            m_, kk = ic.shape
            P = np.repeat(q, kk, axis=0)
            idx = ic.ravel()
            d2 = pt_tri_dist2(P, self.A[idx], self.B[idx], self.C[idx]).reshape(m_, kk)
            out[i:i + batch] = np.sqrt(d2.min(1))
        return out

    def brute_dist(self, Q, batch=8):
        out = np.empty(len(Q))
        ntri = len(self.A)
        for i in range(0, len(Q), batch):
            q = Q[i:i + batch]
            m_ = len(q)
            P = np.repeat(q, ntri, axis=0)
            A = np.tile(self.A, (m_, 1)); B = np.tile(self.B, (m_, 1)); C = np.tile(self.C, (m_, 1))
            d2 = pt_tri_dist2(P, A, B, C).reshape(m_, ntri)
            out[i:i + batch] = np.sqrt(d2.min(1))
        return out

# ---------------- load everything ----------------
t0 = time.time()
files = sorted(glob.glob(os.path.join(GEOM, '*.stl')))
names = [os.path.basename(f)[:-4] for f in files]
parts_tris = []
parts_uverts = []
all_v = []
all_pid = []
ntri_list = []
for i, f in enumerate(files):
    v = load_tris(f)
    parts_tris.append(v)
    u = np.unique(v.reshape(-1, 3), axis=0)
    parts_uverts.append(u)
    all_v.append(v.reshape(-1, 3))
    all_pid.append(np.full(len(v) * 3, i))
    ntri_list.append(len(v))
V = np.vstack(all_v); Pid = np.concatenate(all_pid)
Uq, first_idx, inv = np.unique(V, axis=0, return_index=True, return_inverse=True)
upart = Pid[first_idx]
assembly_tris = np.vstack(parts_tris)
mesh = TriMesh(assembly_tris)
tree_u = cKDTree(Uq)
print(f"loaded {len(files)} parts, {len(assembly_tris)} triangles total, {len(Uq)} unique assembly verts ({time.time()-t0:.1f}s)")

ABc = assembly_tris[:, 1, :] - assembly_tris[:, 0, :]
ACc = assembly_tris[:, 2, :] - assembly_tris[:, 0, :]
cr = np.cross(ABc, ACc)
area2 = np.linalg.norm(cr, axis=1)
print(f"degenerate triangles (area<1e-16 m2): {(area2 < 1e-16).sum()}")

MIRROR_Y = np.array([1.0, -1.0, 1.0])

def stats(d):
    return dict(max=float(np.max(d)) * MM,
                p999=float(np.percentile(d, 99.9)) * MM,
                p99=float(np.percentile(d, 99.)) * MM,
                mean=float(np.mean(d)) * MM)

result = {'files': names, 'ntri': ntri_list, 'nverts': [len(u) for u in parts_uverts]}

# ---------------- transforms ----------------
def T_ymy(Vv):    return Vv * np.array([1.0, -1.0, 1.0])
def T_zmz(Vv):    return Vv * np.array([1.0, 1.0, -1.0])
def T_xmx(Vv):    return Vv * np.array([-1.0, 1.0, 1.0])
def T_diag1(Vv):  return Vv[:, [0, 2, 1]]                      # (y,z)->(z,y), plane y=z
def T_diag2(Vv):  return np.stack([-Vv[:, 2], -Vv[:, 1], Vv[:, 0]], axis=1)  # plane y=-z
def T_rot180(Vv): return Vv * np.array([1.0, -1.0, -1.0])      # C2 about x axis
def T_swapxy(Vv): return Vv[:, [1, 0, 2]]                      # task-literal plane x=y

# ---------------- Stage A: per-part y-mirror ----------------
print("\n=== Stage A: per-part y-mirror self test (point-cloud) ===")
print(f"{'part':<10}{'ntri':>7}{'nvert':>7}{'y-self max mm':>15}{'p99.9':>10}{'mirror->others max mm':>24}")
stageA = []
for i, nm in enumerate(names):
    u = parts_uverts[i]
    Q = u * MIRROR_Y
    d_self, _ = cKDTree(u).query(Q)
    dc, ic = tree_u.query(Q, k=min(16, len(Uq)), workers=-1)
    if dc.ndim == 1:
        dc = dc[:, None]; ic = ic[:, None]
    otherpart = upart[ic] != i
    d_oth = np.where(otherpart, dc, np.inf).min(1)
    d_oth = np.where(np.isinf(d_oth), np.nan, d_oth)
    row = dict(name=nm, ntri=ntri_list[i], nvert=len(u),
               self_max_mm=float(d_self.max()) * MM, self_p999_mm=float(np.percentile(d_self, 99.9)) * MM,
               others_max_mm=(None if np.all(np.isnan(d_oth)) else float(np.nanmax(d_oth)) * MM),
               others_nan_pct=float(np.isnan(d_oth).mean()) * 100)
    stageA.append(row)
    print(f"{nm:<10}{row['ntri']:>7}{row['nvert']:>7}{row['self_max_mm']:>15.5f}{row['self_p999_mm']:>10.5f}"
          f"{(float('nan') if row['others_max_mm'] is None else row['others_max_mm']):>24.5f}")
result['stageA'] = stageA

# ---------------- Stage A2: per-part self-symmetry under 4 transforms ----------------
print("\n=== Stage A2: per-part self-mirror max (point-cloud, mm) under 4 transforms ===")
A2_T = [('y->-y', T_ymy), ('z->-z', T_zmz), ('diag(y=z)', T_diag1), ('rot180', T_rot180)]
hdr = f"{'part':<10}" + "".join(f"{lab:>14}" for lab, _ in A2_T)
print(hdr)
stageA2 = []
for i, nm in enumerate(names):
    u = parts_uverts[i]
    row = dict(name=nm)
    vals = []
    for lab, T in A2_T:
        d, _ = cKDTree(u).query(T(u))
        row[lab] = float(d.max()) * MM
        vals.append(row[lab])
    stageA2.append(row)
    print(f"{nm:<10}" + "".join(f"{v:>14.5f}" for v in vals))
result['stageA2'] = stageA2

# ---------------- Stage B: candidate screening (point-to-point) ----------------
print("\n=== Stage B: assembly symmetry-plane candidates, point-to-point upper bound (mm) ===")
CANDS = [
    ('y->-y   (plane y=0)', T_ymy),
    ('x->-x   (plane x=0)', T_xmx),
    ('z->-z   (plane z=0)', T_zmz),
    ('(y,z)->(z,y)    (plane y=z)', T_diag1),
    ('(y,z)->(-z,-y)  (plane y=-z)', T_diag2),
    ('(x,y,z)->(y,x,z) (plane x=y)', T_swapxy),
    ('rot180 about x (not mirror, control)', T_rot180),
]
stageB = []
for label, T in CANDS:
    Q = T(Uq)
    d, _ = tree_u.query(Q, workers=-1)
    st = stats(d)
    st.update(label=label, kind='pp')
    stageB.append(st)
    print(f"{label:<38} max={st['max']:>12.5f}  p99.9={st['p999']:>12.6f}  mean={st['mean']:>12.6f}")
result['stageB'] = stageB

# ---------------- Stage C: exact point-to-triangle for ALL candidates ----------------
print("\n=== Stage C: assembly exact mirror closure, point-to-triangle (mm) ===")
stageC = []
for label, T in CANDS:
    Q = T(Uq)
    d = mesh.nearest_dist(Q, k=48)
    per_part = []
    for i, nm in enumerate(names):
        msk = upart == i
        per_part.append(dict(name=nm, max_mm=float(d[msk].max()) * MM))
    st = stats(d)
    st.update(label=label, kind='exact',
              n_gt_1um=int((d > 1e-6).sum()), n_gt_10um=int((d > 1e-5).sum()),
              n_gt_1mm=int((d > 1e-3).sum()), per_part=per_part,
              worst=sorted(per_part, key=lambda r: -r['max_mm'])[:8])
    stageC.append(st)
    print(f"{label:<38} max={st['max']:>12.6f}  p99.9={st['p999']:>12.6f}  mean={st['mean']:>12.6f}"
          f"  pts>1um:{st['n_gt_1um']}  pts>10um:{st['n_gt_10um']}  pts>1mm:{st['n_gt_1mm']}")
    print("   worst parts (mm): " + ", ".join(f"{w['name']}={w['max_mm']:.5f}" for w in st['worst'][:5]))
result['stageC'] = stageC

# ---------------- Stage D: fin pairwise ----------------
print("\n=== Stage D: fin pairwise mirror tests (cloud / exact surface, mm) ===")
fidx = {nm: i for i, nm in enumerate(names)}
def pair_test(na, nb, T):
    ua = parts_uverts[fidx[na]]; ub = parts_uverts[fidx[nb]]
    tb = parts_tris[fidx[nb]]
    meshB = TriMesh(tb)
    dA_pp, _ = cKDTree(ub).query(T(ua))
    dB_pp, _ = cKDTree(ua).query(T(ub))
    dA_ex = meshB.nearest_dist(T(ua), k=32)
    meshA = TriMesh(parts_tris[fidx[na]])
    dB_ex = meshA.nearest_dist(T(ub), k=32)
    return (float(dA_pp.max()) * MM, float(dB_pp.max()) * MM,
            float(dA_ex.max()) * MM, float(dB_ex.max()) * MM)
tests = [
    ('fin_1', 'fin_4', 'y->-y', T_ymy),
    ('fin_2', 'fin_3', 'y->-y', T_ymy),
    ('fin_1', 'fin_2', 'z->-z', T_zmz),
    ('fin_4', 'fin_3', 'z->-z', T_zmz),
    ('fin_1', 'fin_3', 'rot180', T_rot180),
    ('fin_1', 'fin_3', 'diag2(y=-z)', T_diag2),
    ('fin_2', 'fin_4', 'rot180', T_rot180),
    ('fin_2', 'fin_4', 'diag1(y=z)', T_diag1),
    ('fin_1', 'fin_3', 'diag1(y=z)', T_diag1),
]
stageD = []
for na, nb, tl, T in tests:
    m1, m2, e1, e2 = pair_test(na, nb, T)
    stageD.append(dict(a=na, b=nb, transform=tl, pp_ab_mm=m1, pp_ba_mm=m2, exact_ab_mm=e1, exact_ba_mm=e2))
    print(f"{na} <-> {nb}  [{tl:<14}] pp max: {m1:.5f}/{m2:.5f}   exact surface max: {e1:.5f}/{e2:.5f}")
result['stageD'] = stageD

# ---------------- Stage D2: fin PCA pose diagnosis ----------------
print("\n=== Stage D2: fin principal-axis pose (PCA on vertices) ===")
stageD2 = []
for nm in ('fin_1', 'fin_2', 'fin_3', 'fin_4'):
    u = parts_uverts[fidx[nm]]
    c = u.mean(0)
    X = u - c
    # weight by area-ish: just vertex cloud PCA (mesh roughly uniform)
    cov = (X.T @ X) / len(X)
    w, Qv = np.linalg.eigh(cov)  # ascending
    row = dict(name=nm, centroid=[float(v) for v in c],
               eigvals_mm2=[float(v) * MM * MM for v in w],
               axes=[[float(v) for v in Qv[:, j]] for j in (2, 1, 0)])  # major, mid, minor
    stageD2.append(row)
    ax = row['axes']
    print(f"{nm}: centroid=({c[0]*MM:.3f},{c[1]*MM:.3f},{c[2]*MM:.3f}) mm  "
          f"sqrt(eig) mm: major={np.sqrt(w[2])*MM:.3f} mid={np.sqrt(w[1])*MM:.3f} minor={np.sqrt(w[0])*MM:.3f}")
    print(f"     major axis dir: ({ax[0][0]:+.4f},{ax[0][1]:+.4f},{ax[0][2]:+.4f})  "
          f"minor(board-normal) dir: ({ax[2][0]:+.4f},{ax[2][1]:+.4f},{ax[2][2]:+.4f})")
result['stageD2'] = stageD2

# ---------------- Stage E: validation ----------------
print("\n=== Stage E: brute-force validation of KDTree-accelerated point-triangle ===")
rng = np.random.default_rng(20261215)
sel = rng.choice(len(Uq), 128, replace=False)
Qe = Uq[sel]
d_fast = mesh.nearest_dist(Qe, k=48, batch=128)
d_brute = mesh.brute_dist(Qe)
diff = np.abs(d_fast - d_brute)
print(f"128 random points: max|fast-brute| = {diff.max()*MM:.3e} mm  (fast >= brute always: {bool((d_fast >= d_brute - 1e-12).all())})")
result['stageE'] = dict(n_points=128, max_abs_diff_mm=float(diff.max()) * MM,
                        fast_geq_brute=bool((d_fast >= d_brute - 1e-12).all()))

with open(r"D:\WindTunnelSuite\wt_jobs\tools\geom_sym_result.json", 'w', encoding='utf-8') as f:
    json.dump(result, f, indent=1, ensure_ascii=False)
print(f"\nJSON written. total {time.time()-t0:.1f}s")
