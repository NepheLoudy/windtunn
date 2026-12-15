# -*- coding: utf-8 -*-
"""viol_audit.py — 935 主表镜像违例逐条审计 (曼波 12-15 单): 逐条 V/alpha/beta/系数/左右值/差值 → CSV + 分通道统计
判据口径同 phys_check.py:
  beta 镜像 (δ=0, 同 V,α,|β|): CL/CD/Cm 偶 (差≤tol), CY/Cl/Cn 奇 (和≤tol)
  alpha 镜像 (δ=0, β=0, 同 V): CL/Cm/Cl/Cn 奇, CD 偶, CY 近零 (≤tol0)
  另附 beta=0 行的 CY 原始值全量 (供曼波核 zero 判据)
"""
import csv, io, sys

PATH = sys.argv[1] if len(sys.argv) > 1 else r'D:\WindTunnelSuite\wt_jobs\collect\master_final.csv'
OUT = sys.argv[2] if len(sys.argv) > 2 else r'D:\WindTunnelSuite\wt_jobs\violations_full.csv'
tol, tol0 = 0.05, 0.02
COEFS = ['CL', 'CD', 'Cm', 'CY', 'Cl', 'Cn']

rows = {}
for ln in io.open(PATH, encoding='utf-8', errors='replace'):
    f = ln.strip().split(',')
    if len(f) != 12 or not f[0]:
        continue
    try:
        key = (round(float(f[0]), 2), round(float(f[1]), 2), round(float(f[2]), 2),
               round(float(f[3]), 2), round(float(f[4]), 2), round(float(f[5]), 2))
        rows[key] = [float(x) for x in f[6:12]]
    except ValueError:
        continue

out = []
def rec(kind, V, a, b, coef, v_plus, v_minus, even):
    d = (v_plus - v_minus) if even else (v_plus + v_minus)
    out.append({'check': kind, 'V': V, 'alpha': a, 'beta': b, 'coef': coef,
                'val_plus': '%+.5f' % v_plus, 'val_minus': '%+.5f' % v_minus,
                'diff': '%+.5f' % d, 'abs_diff': '%.5f' % abs(d),
                'alpha_band': '>=15' if abs(a) >= 15 else '<15'})

# --- beta 镜像 ---
by_va = {}
for k, v in rows.items():
    V, a, b, de, da, dr = k
    if (de, da, dr) != (0.0, 0.0, 0.0):
        continue
    by_va.setdefault((V, a, round(abs(b), 2)), {})[round(b, 2)] = v
n_beta = 0
for (V, a, _ab), d in sorted(by_va.items()):
    for bb in sorted(d):
        if bb <= 0:
            continue
        p, m = d.get(bb), d.get(-bb)
        if not p or not m:
            continue
        n_beta += 1
        for j, (nm, ex) in enumerate(zip(COEFS, ['even', 'even', 'even', 'odd', 'odd', 'odd'])):
            if ex == 'even' and abs(p[j] - m[j]) > tol:
                rec('beta-mirror', V, a, bb, nm, p[j], m[j], True)
            elif ex == 'odd' and abs(p[j] + m[j]) > tol:
                rec('beta-mirror', V, a, bb, nm, p[j], m[j], False)

# --- alpha 镜像 (β=0) ---
by_vb = {}
for k, v in rows.items():
    V, a, b, de, da, dr = k
    if (de, da, dr) != (0.0, 0.0, 0.0) or abs(b) > 1e-9:
        continue
    by_vb.setdefault(V, {})[round(a, 2)] = v
n_alpha = 0
for V, d in sorted(by_vb.items()):
    for aa in sorted(d):
        if aa <= 0:
            continue
        p, m = d.get(aa), d.get(-aa)
        if not p or not m:
            continue
        n_alpha += 1
        for j, (nm, ex) in enumerate(zip(COEFS, ['odd', 'even', 'odd', 'zero', 'odd', 'odd'])):
            if ex == 'odd' and abs(p[j] + m[j]) > tol:
                rec('alpha-mirror', V, aa, 0.0, nm, p[j], m[j], False)
            elif ex == 'even' and abs(p[j] - m[j]) > tol:
                rec('alpha-mirror', V, aa, 0.0, nm, p[j], m[j], True)
            elif ex == 'zero' and max(abs(p[j]), abs(m[j])) > tol0:
                rec('alpha-cy-zero', V, aa, 0.0, nm, p[j], m[j], False)

with io.open(OUT, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ['check'])
    if out:
        w.writeheader()
        w.writerows(out)

# --- 统计 ---
print('rows=%d  beta-pairs=%d  alpha-pairs=%d  violations=%d -> %s' % (len(rows), n_beta, n_alpha, len(out), OUT))
from collections import Counter
c = Counter((v['check'], v['coef'], v['alpha_band']) for v in out)
print('\n== 按 check/coef/攻角带分组 ==')
for k in sorted(c):
    print('  %-14s %-3s |a|%s : %d 条' % (k[0], k[1], k[2], c[k]))
cV = Counter(v['V'] for v in out)
print('\n== 按 V ==')
for k in sorted(cV):
    print('  V%g: %d' % (k, cV[k]))
cA = Counter(v['alpha'] for v in out)
print('\n== 按 alpha ==')
for k in sorted(cA):
    print('  a%+.1f: %d' % (k, cA[k]))
