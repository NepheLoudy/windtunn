# -*- coding: utf-8 -*-
"""hinge_find3.py — 转轴识别 v3: 正则运行时构造 (绕开文件写入通道的双转义事故)
今天教训链: heredoc 剥反斜杠 / Write 加双反斜杠 — 正则一律用 chr(92) 拼接, 文件里零反斜杠字面量。
"""
import io, re
import numpy as np

BS = chr(92)  # backslash
Q = chr(39)   # single quote

def rx(pieces):
    return re.compile(''.join(pieces))

# r"#(\d+)=CYLINDRICAL_SURFACE\('[^']*',#(\d+),([0-9.eE+-]+)\)"
P_CYL = rx(['#(', BS, 'd+)=CYLINDRICAL_SURFACE', BS, '(', Q, '[^', Q, ']*', Q, ',#(', BS, 'd+),([0-9.eE+-]+)', BS, ')'])
P_A2P = rx(['#(', BS, 'd+)=AXIS2_PLACEMENT_3D', BS, '(', Q, '[^', Q, ']*', Q, ',#(', BS, 'd+),#(', BS, 'd+)(?:,#(', BS, 'd+))?', BS, ')'])
P_PT = rx(['#(', BS, 'd+)=CARTESIAN_POINT', BS, '(', Q, '[^', Q, ']*', Q, ',', BS, '(([^)]*)', BS, ')'])
P_DIR = rx(['#(', BS, 'd+)=DIRECTION', BS, '(', BS, "s*'", BS, "s*[^',]*',", BS, 's*', BS, '(', BS, 's*([0-9.eE+-]+),', BS, 's*([0-9.eE+-]+),', BS, 's*([0-9.eE+-]+)', BS, 's*', BS, ')', BS, ')'])
P_FACE = rx(['#(', BS, 'd+)=ADVANCED_FACE', BS, '(([^;]*?)', BS, ');'])
P_SHELL = rx(['#(', BS, 'd+)=CLOSED_SHELL', BS, '(', Q, '[^', Q, ']*', Q, ',', BS, '(([^)]*)', BS, ')'])
P_BREP = rx(['#(', BS, 'd+)=MANIFOLD_SOLID_BREP', BS, '(', Q, '([^', Q, ']*)', Q, ',#(', BS, 'd+)', BS, ')'])
HASH = re.compile('#(' + BS + 'd+)')

def name_of(raw):
    s = raw.replace(BS + 'X2' + BS, '').replace(BS + 'X0' + BS, '')
    if re.fullmatch('([0-9A-F]{4})+', s):
        try:
            return bytes.fromhex(s).decode('utf-16-be', 'ignore')
        except Exception:
            pass
    return raw

def analyze(path, tag):
    txt = io.open(path, encoding='utf-8', errors='replace').read().replace(chr(10), ' ')
    pts = {int(m.group(1)): np.array([float(x) for x in m.group(2).split(',')])
           for m in P_PT.finditer(txt) if len(m.group(2).split(',')) == 3}
    cyl = {int(m.group(1)): (int(m.group(2)), float(m.group(3))) for m in P_CYL.finditer(txt)}
    a2p = {int(m.group(1)): (int(m.group(2)), int(m.group(3))) for m in P_A2P.finditer(txt)}
    dirs = {int(m.group(1)): np.array([float(m.group(2)), float(m.group(3)), float(m.group(4))])
            for m in P_DIR.finditer(txt)}
    face_binds = {int(m.group(1)): [int(x) for x in HASH.findall(m.group(2))]
                  for m in P_FACE.finditer(txt)}
    shell_faces = {int(m.group(1)): [int(x) for x in HASH.findall(m.group(2))]
                   for m in P_SHELL.finditer(txt)}
    breps = [(int(m.group(1)), name_of(m.group(2)), int(m.group(3))) for m in P_BREP.finditer(txt)]
    print('parse: pts=%d cyl=%d a2p=%d faces=%d shells=%d breps=%d' % (
        len(pts), len(cyl), len(a2p), len(face_binds), len(shell_faces), len(breps)))

    pins = []
    for sid, nm, shell in breps:
        for fid in shell_faces.get(shell, []):
            for ref in face_binds.get(fid, []):
                if ref in cyl:
                    place, r = cyl[ref]
                    if place in a2p:
                        pid, did = a2p[place]
                        p, d = pts.get(pid), dirs.get(did)
                        if p is not None and d is not None:
                            d = d / (np.linalg.norm(d) or 1)
                            pins.append(dict(r=r, pos=p, dir=d, solid=sid, name=nm))
    print('=== %s: cylinder faces on solids = %d | radius set = %s' % (
        tag, len(pins), sorted(set(round(p['r'], 2) for p in pins))[:16]))
    cand = [p for p in pins if 0.5 <= p['r'] <= 4.0]
    print('pin candidates (r 0.5~4): %d' % len(cand))

    groups = []
    for p in cand:
        placed = False
        for g in groups:
            if abs(float(np.dot(g[0]['dir'], p['dir']))) > 0.94:
                g.append(p); placed = True; break
        if not placed:
            groups.append([p])
    print('direction clusters: %d' % len(groups))
    for gi, g in enumerate(groups):
        ref = g[0]['dir']
        ds = np.array([p['dir'] if np.dot(p['dir'], ref) > 0 else -p['dir'] for p in g])
        mean_dir = ds.mean(0); mean_dir /= np.linalg.norm(mean_dir)
        pos = np.array([p['pos'] for p in g])
        ctr = pos.mean(0)
        rel = pos - ctr
        along = rel @ mean_dir
        perp = rel - np.outer(along, mean_dir)
        dev = np.linalg.norm(perp, axis=1)
        print('  G%d: n=%d dir=(%.2f,%.2f,%.2f) collinear-residual max=%.2fmm along %.1f..%.1f' % (
            gi, len(g), *mean_dir, dev.max(), along.min(), along.max()))
        for p, a, dv in zip(g, along, dev):
            print('     r=%.2f pos=(%.1f,%.1f,%.1f) dev=%.2f solid#%d %s' % (
                p['r'], *p['pos'], dv, p['solid'], p['name'][:18]))
    return cand

if __name__ == '__main__':
    analyze(r'D:' + BS + 'WindTunnelSuite' + BS + 'openfoam' + BS + 'airframe-sweep' + BS + 'cad' + BS + 'v2_newdarts' + BS + 'sanjiao_dart.step', 'SANJIAO')
    print()
    analyze(r'D:' + BS + 'WindTunnelSuite' + BS + 'openfoam' + BS + 'airframe-sweep' + BS + 'cad' + BS + 'v2_newdarts' + BS + 'orig_alu_dart.step', 'ORIG-ALU')
